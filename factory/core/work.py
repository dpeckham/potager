"""One piece of work: a checkout of its own, an agent that can reach nothing else, the fast check, and the branch it goes to."""
import contextlib
import html
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

from . import flow, phases
from .github import ALONE
from .basics import (BASE, HERE, LOCAL, MACHINE, mirror_path, storage, PROJECT, SAFE, SECRET, TAKEN, Stuck, alive, app, as_app, gh, lock, machine, mirror, out, refresh,
                     hidden, last, settings, sha)
from .sandbox import Missing, confined

# All that an agent and the project's own commands inherit from this machine.
PLAIN = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TZ")
FACTORY = r"\.factory/|\.agents/|\.claude/|\.github/|(?:AGENTS|CLAUDE)\.md\Z"  # what a change that touches .factory may also change
KEPT = ("checkouts", "logins", "loop", "mirror.git", "repos", "runs")  # the factory's own folders in .factory/local. To a Mac, Logins is the same
UPLOADED = re.compile(r"https://github\.com/user-attachments/assets/[\w.-]+")
TESTS = re.compile(r"(^|/)(tests?|specs?|__tests__|testing)/|(^|/)(test_|conftest)|[._-](tests?|specs?)\.[^/]*$", re.I)
KINDS = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp", "video/mp4": ".mp4", "video/quicktime": ".mov"}


def with_pictures(text, folder):
    """Agents can't open the pictures on a private issue, so they are fetched."""
    def fetch(found):
        address = found[0]
        try:
            page = gh("api", "markdown", "-f", f"text=![]({address})", "-f", "mode=gfm", "-f", f"context={app().repository}")
            signed = next((html.unescape(u) for u in re.findall(r'src="([^"]+)"', page) if html.unescape(u) != address), address)
            with urllib.request.urlopen(signed, timeout=60) as answer:
                kind = KINDS[answer.headers.get_content_type()]
                folder.mkdir(exist_ok=True)
                path = folder / (address.rsplit("/", 1)[1].split(".")[0] + kind)
                path.write_bytes(answer.read())
            return str(path)
        except (OSError, KeyError, Stuck) as error:
            print(f"a picture couldn't be fetched: {address}: {error}")
            return f"{address} (this picture couldn't be fetched)"
    return UPLOADED.sub(fetch, text or "")


class Work:
    def __init__(self, name):
        self.started, self.settings, self.machine = time.time(), settings(), machine()
        for again in itertools.count(1):  # one process can do more than one thing in a second
            self.id = time.strftime("%Y%m%d-%H%M%S-") + f"{name}-{os.getpid()}" + (f"-{again}" if again > 1 else "")
            self.dir = LOCAL / "runs" / self.id
            with contextlib.suppress(FileExistsError):
                self.dir.mkdir(parents=True)
                break
        (self.dir / "pid").write_text(str(os.getpid()))
        self.child, self.claimed, self.user, self.head, self.turns, self.texts, self.answer = None, None, None, "", [], {}, ""
        self.checks, self.landing, self.phases = [], 0, phases.own(self.settings)
        as_app()  # signs in, or says what is missing
        self.author = app().author()

    def say(self, text):
        print(f"[{time.time() - self.started:5.0f}s] {text}", flush=True)

    # --- one machine does each job

    @staticmethod
    def transaction(*changes):
        """All refs move together, and only from the commits we saw."""
        leases = [f"--force-with-lease={ref}:{old}" for ref, old, new in changes]
        return mirror("push", "-q", "--atomic", *leases, "origin", *(f"{new}:{ref}" for ref, old, new in changes), check=False)

    def claim(self, job):
        """Each acquisition changes VERSION too. If two machines saw room for conflicting jobs on
        different refs, only one push wins. The other reads the new set and checks again."""
        ref = flow.CLAIMS + job.name
        self.job = job
        output = job.resource if job.resource.startswith("issue-") else job.name
        self.branch = f"factory/{output}"
        details = json.dumps(dict(resource=job.resource, mode=job.mode, named=job.named))
        mine = mirror("commit-tree", f"{BASE}^{{tree}}", "-m", f"factory claim {MACHINE} {os.getpid()} {os.urandom(12).hex()} {details}")
        for attempt in range(8):
            # Read the version before fetching the claims. A remote listing needn't be a snapshot.
            version = sha(flow.VERSION)
            refresh()
            hidden, heads = flow.branches(flow.CLAIMS), flow.branches()
            open_ = flow.proposed(flow.everybodys("pr", "open", "headRefName,isCrossRepository", "--head", self.branch)) if output in heads else {}
            active = flow.claims(open_, hidden, heads)
            blocker = active.blocker(job)
            if blocker:
                by = active[blocker]
                prefix = flow.CLAIMS if blocker in hidden else "refs/heads/factory/"
                print(f"{blocker} is being worked on by {by}. If that run stopped, run git push origin --delete {prefix}{blocker}."
                      if by else f"{blocker} is in a pull request already", file=sys.stderr)
                raise SystemExit(TAKEN)
            old = hidden.get(job.name, ("",))[0]
            done = self.transaction((flow.VERSION, version, mine), (ref, old, mine))
            if not done.returncode:
                self.claimed = (ref, mine)
                self.previous = heads.get(output, ("",))[0]
                return
            if not re.search(r"stale info|fetch first|cannot lock ref|atomic push failed|failed to update ref", done.stderr):
                raise Stuck(f"couldn't claim {job.name}: {last(done.stderr, 800)}")
        print(f"couldn't claim {job.name}: {done.stderr.strip()}", file=sys.stderr)
        raise SystemExit(TAKEN)

    @staticmethod
    def push(branch, old, new):
        """Moves a branch on GitHub from what it was seen at. If somebody else moved it meanwhile, it stays as it is."""
        return mirror("push", "-q", f"--force-with-lease=refs/heads/{branch}:{old}", "origin", f"{new}:refs/heads/{branch}", check=False)

    def close(self):
        if self.child and self.child.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(self.child.pid, signal.SIGTERM)
            self.child.wait()
        if self.claimed:
            ref, mine = self.claimed
            self.transaction((ref, mine, ""))
        if self.head:
            mirror("update-ref", "-d", f"refs/factory/{self.id}", check=False)
        (self.dir / "pid").unlink(missing_ok=True)
        if self.user:
            self.user.unlink(missing_ok=True)

    # --- a checkout of its own, kept between jobs so that builds start warm

    def checkout(self, start, alone=False):
        """`alone` is for doing a finished job again: nothing that came after it can be seen."""
        home, number = storage() / "checkouts", 0
        home.mkdir(exist_ok=True)
        with lock("checkouts"):
            while True:
                number += 1
                user = home / f"{number}.pid"
                if not user.is_file() or not alive(user.read_text()):
                    user.write_text(str(os.getpid()))
                    break
        self.user, self.place, self.alone = user, home / str(number), alone
        self.make_room(home)
        inside = self.place / ".git"
        if inside.is_symlink() or inside.is_file():  # an agent led it somewhere else
            inside.unlink()
        if not inside.is_dir():
            self.place.mkdir(exist_ok=True)
            self.git("init", "-q")
        for ref in self.git("for-each-ref", "--format=%(refname)").split():
            self.git("update-ref", "-d", ref)
        for leftover in ("merge", "revert", "rebase", "cherry-pick"):
            self.git(leftover, "--abort", check=False)
        self.base = sha(start)
        self.git("fetch", "-q", str(mirror_path()), f"+{self.base}:{BASE}")
        self.git("checkout", "-q", "-f", "--detach", BASE)
        self.git("clean", "-qfd")
        shutil.rmtree(self.place / ".git/show", ignore_errors=True)  # pictures of the job before
        if (self.place / ".git/show").is_symlink():
            (self.place / ".git/show").unlink()
        self.fetch()
        if alone:
            self.git("reflog", "expire", "--expire=now", "--all")
        self.start = self.git("rev-parse", "HEAD")

    def make_room(self, home):
        """What builds leave behind makes the next one faster, but it grows without end. When the disk fills up, it goes."""
        full = lambda: shutil.disk_usage(home).free < .2 * shutil.disk_usage(home).total
        with lock("checkouts"):
            for place in [p for p in sorted(home.iterdir()) if (p / ".git").is_dir()]:
                user = home / f"{place.name}.pid"
                if full() and (place == self.place or not user.is_file() or not alive(user.read_text())):
                    self.say(f"the disk is filling up, so what builds left in checkout {place.name} is cleared")
                    self.git("clean", "-qffdX", place=place)

    def git(self, *args, check=True, place=None):
        """git in a checkout. It does what the setup there says, which can be to start a program, and an agent can write that. So it is in the sandbox too."""
        place = place or self.place
        try:  # worked out here, because this is most of what a run starts, and tools/shield is a Python of its own each time
            line, env = confined(["git", *SAFE, *args], [str(mirror_path())] if args[0] == "fetch" else [], [str(place)], self.env(), place)
        except Missing as missing:
            raise Stuck(str(missing)) from None
        done = out(line, place, env, check=False)
        if check and done.returncode:
            raise Stuck(f"`git {args[0]}` in the checkout failed: {last(done.stderr or done.stdout, 1500)}")
        return done.stdout.strip() if check else done

    def shield(self, *reach):
        return [sys.executable, str(HERE / "tools/shield"), *map(str, reach), "--"]

    def fetch(self):
        if not self.alone:
            self.base = sha(BASE)
            self.git("fetch", "-q", "--force", str(mirror_path()), f"+{self.base}:{BASE}")

    def hand_over(self):
        """Brings the work to where no agent can reach. What is checked about it there is what lands, whatever git in the checkout says."""
        head = self.git("rev-parse", "HEAD")
        if not re.fullmatch(r"[0-9a-f]{40,64}", head):
            raise Stuck(f"the checkout has no commit: {hidden(head)[:200]}")
        reader = shlex.join([*self.shield("--read", self.place, "--read", mirror_path()), "git-upload-pack"])
        with lock("mirror"):
            out(["git", *SAFE, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules", "--upload-pack", reader,
                 str(self.place), f"+{head}:refs/factory/{self.id}"], mirror_path(), self.env())
        return head

    def env(self):
        """No login is in it, for git or GitHub."""
        empty = self.dir / "no-login"
        empty.mkdir(exist_ok=True)
        own = {**self.settings.get("env", {}), **self.machine.get("env", {})}
        return {**{k: os.environ[k] for k in PLAIN if k in os.environ}, **self.author, "GH_CONFIG_DIR": str(empty), **ALONE,
                "FACTORY_REACH": json.dumps(self.reach()),
                **{k: str(v).replace("{local}", str(storage())) for k, v in own.items()}}

    def reach(self):
        temporary = self.dir / "tmp"  # a Mac's sandbox has no temporary folder of its own to give
        pictures = self.dir / "pictures"  # of the issue or the pull request
        for folder in (temporary, pictures):
            folder.mkdir(exist_ok=True)
        reach = {"confine": True, "read": [str(pictures)], "write": [str(temporary)], "cover": [str(PROJECT), str(LOCAL)]}
        for source in (self.settings.get("reach", {}), self.machine.get("reach", {})):
            reach["confine"] = source.get("confine", reach["confine"])
            for key in ("read", "write"):
                reach[key] += [self.own_folder(p) if "{local}" in p else p for p in source.get(key, [])]
        return reach

    def own_folder(self, path):
        """A folder in .factory/local that a build may have for itself, such as a cache. It is made, because the sandbox leaves out what isn't there.

        The app's key and the logins are in there too, so it is never all of it, or a folder the factory uses."""
        folder = Path(path.replace("{local}", str(storage()))).resolve()  # an agent can have put a link in a folder it may write in
        inside = folder.relative_to(storage()).parts if folder.is_relative_to(storage()) else ()
        if not inside or inside[0].lower() in KEPT or folder.exists() and not folder.is_dir():
            raise Stuck(f"[reach] can name a folder of its own in {{local}}, such as {{local}}/cache, but not {path}")
        folder.mkdir(parents=True, exist_ok=True)
        return str(folder)

    def call(self, command, env, name, cwd):
        """Runs an agent, or something an agent wrote. If the factory is stopped, it is stopped too.

        Nothing outside the sandbox may be looked up from inside a checkout. A program can be a stand-in, such as mise's `python3`, that first
        does what a file in the current folder says, and an agent can write that file."""
        log = self.dir / f"{name}.log"
        with open(log, "w") as f:
            self.child = subprocess.Popen([str(c) for c in command], cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=f,
                                          stderr=subprocess.STDOUT, start_new_session=True)
            code = self.child.wait()
        self.child = None
        return code, log.read_text(errors="replace")

    def shielded(self, command, name, extra=None):
        """One of the project's own commands. It runs code an agent wrote, so it can reach no more than the agent could."""
        line = [*self.shield("--read", HERE / "probes", "--write", self.place), *(["sh", "-c", command] if isinstance(command, str) else command)]
        return self.call(line, {**self.env(), **(extra or {})}, name, self.place)

    def denied(self, setup):
        """What an agent may not do: what nobody may, and what its own settings add."""
        rules = [*self.settings.get("deny", []), *setup.get("deny", [])]
        for rule in rules:
            if set(rule) not in ({"run", "why"}, {"edit", "why"}) or not all(isinstance(v, str) and v for v in rule.values()):
                raise Stuck(f"a [[deny]] needs `why`, and either `run` or `edit`. This one is different: {json.dumps(rule)}")
        return rules

    def agent(self, setup, text):
        tool, turn = setup["tool"], len(self.turns) + 1
        launcher, mine = HERE / "tools" / tool, self.machine.get(tool, {})
        if not launcher.is_file():
            raise Stuck(f"there is no {tool} in .factory/tools")
        login = Path(mine.get("login") or LOCAL / "logins" / tool).expanduser()
        login.mkdir(parents=True, exist_ok=True)
        folder = self.dir / f"turn-{turn}"
        folder.mkdir()
        (folder / "prompt.md").write_text(text)
        (folder / "policy.json").write_text(json.dumps(self.denied(setup)))
        self.say(f"{tool} {setup.get('model', '')} is working (turn {turn}); follow it in {folder / 'trace.jsonl'}")
        before = time.time()
        code, log = self.call([launcher], {
            **self.env(), **mine.get("env", {}), "FACTORY_RUN_DIR": str(folder), "FACTORY_WORKDIR": str(self.place), "FACTORY_TOOL_HOME": str(login),
            "FACTORY_TOOL_VERSION": self.settings.get("tools", {}).get(tool, "latest"),
            "FACTORY_MODEL": setup.get("model", ""), "FACTORY_EFFORT": setup.get("effort", ""), "FACTORY_SHIELD": str(HERE / "tools/shield")},
            f"turn-{turn}/agent", folder)
        read = lambda file: json.loads((folder / file).read_text()) if (folder / file).is_file() else {}
        ended = time.time()
        self.turns.append({"seconds": round(ended - before), **read("usage.json"), "spent": read("spent.json"),
                           "phases": phases.of_turn(folder / "trace.jsonl", before, ended, self.phases)})
        answer = folder / "result.md"
        self.answer = answer.read_text().strip() if answer.is_file() else ""
        self.texts.update({f"prompt-{turn}.md": text, f"answer-{turn}.md": self.answer})
        if code:
            raise Stuck(f"{tool} stopped with an error ({code}): {last(self.answer or log, 1500)}")

    # --- is it ready?

    def problem(self, only="", command=None):
        """The fast check, on the work together with the newest base. Returns what is wrong, in words for the agent.

        `only` is a pattern for the files it may change. A change that touches `.factory` is one to the factory, and may only touch what belongs
        to that. Any other may touch anything. `command` is another check than the project's own."""
        if not self.alone:
            with contextlib.suppress(Stuck):
                refresh()
            self.fetch()
        if self.git("status", "--porcelain"):
            return "There are changes that aren't committed:\n\n" + self.git("status", "--short")
        conflicts = self.git("merge", "-q", "--no-edit", self.base, check=False).returncode
        if conflicts:
            self.git("merge", "--abort", check=False)
        else:
            self.head = self.hand_over()
        if conflicts or mirror("merge-base", "--is-ancestor", self.base, self.head, check=False).returncode:
            return f"It conflicts with work that landed meanwhile. Merge `{BASE}`, keep what both sides meant to do, and commit."
        touched = mirror("diff", "--name-status", "--no-renames", "-z", f"{self.base}...{self.head}").split("\0")[1::2]
        ours = [t for t in touched if t.startswith(".factory/")]
        self.changed_factory = bool(ours)
        wrong = [t for t in touched if not re.match(FACTORY, t)] if ours else []
        if wrong:
            return ("A change can't alter both the factory and the product. Keep what was asked for, and take the other out.\n\nThe factory:\n\n"
                    + "\n".join(ours) + "\n\nThe product:\n\n" + "\n".join(wrong))
        if only and (wrong := [t for t in touched if not re.match(only, t)]):
            return "This work may only change some files. Take these out:\n\n" + "\n".join(wrong)
        # Of a merge, that is what isn't from either side: what was written to settle it.
        for line in mirror("log", "-p", "--diff-merges=remerge", "--format=", f"{self.base}..{self.head}").splitlines():
            if line.startswith("+") and SECRET.search(line):
                return "A commit has what looks like a password or key in it. Take it out of the history of your commits, not only the last one."
        if ours:  # does the changed factory still start?
            code, log = self.attempt([self.place / ".factory/factory", "agents", "--names"], "factory")
            if code:
                return f"The factory doesn't start with this change:\n\n```\n{last(log, 3000)}\n```"
            if len(ours) == len(touched):
                return ""
        return self.fast_check(command)

    def full_check(self):
        """All the tests, on what is checked out. Returns what is wrong, in words for the agent. What they leave behind is cleared away."""
        wrong = self.fast_check(self.settings["project"]["full_check"], "`full_check`")
        self.git("checkout", "-q", "-f", "--detach", self.start)
        self.git("clean", "-qfd")
        return wrong

    def attempt(self, command, name):
        """One go at the fast check. All of them are kept, because one that takes long or fails is worth knowing about."""
        before = time.time()
        code, log = self.shielded(command, name)
        self.checks.append({"seconds": round(time.time() - before, 1), "passed": not code})
        return code, log

    def fast_check(self, command=None, what="The fast check"):
        command = self.settings["project"].get("check") if command is None else command
        if command:
            self.say(f"checking: {command}")
            code, log = self.attempt(command, "check")
            if code:
                return f"{what}, `{command}`, failed with {code}:\n\n```\n{last(log, 6000)}\n```"
        return ""

    # --- where it goes

    def deliver(self, branch, old, release=False):
        """Puts the finished work on its branch on GitHub, and returns its commit. What is there is exactly what was checked.

        The newest commit is made again, so that its time says when the work was delivered."""
        before = time.time()
        parents = mirror("log", "-1", "--format=%P", self.head).split()
        fresh = mirror("commit-tree", f"{self.head}^{{tree}}", *(a for p in parents for a in ("-p", p)), "-F", "-", feed=mirror("log", "-1", "--format=%B", self.head) + "\n")
        if release:
            ref, mine = self.claimed
            refresh()
            owner = sha(ref)
            if owner and owner != mine:
                raise Stuck(f"another run took {self.job.name}, so this work was left out")
            if not owner:
                # A cleanup removed our claim. Compete for it again, keeping the original branch lease.
                self.claim(self.job)
                ref, mine = self.claimed
            done = self.transaction((f"refs/heads/{branch}", old, fresh), (ref, mine, ""))
        else:
            done = self.push(branch, old, fresh)
        self.landing += time.time() - before
        if done.returncode:
            if re.search(r"stale info|fetch first|non-fast-forward|cannot lock ref", done.stderr):
                raise Stuck(f"somebody changed the branch {branch} meanwhile, so this work was left out")
            raise Stuck(f"it is built and checked, but GitHub didn't take it: {last(done.stderr, 800)}")
        mirror("update-ref", f"refs/remotes/origin/{branch}", fresh)
        return fresh

    # --- what a reviewer may change itself

    def beyond(self, pull, allowed):
        """Why what a reviewer changed is more than a small repair, or nothing. The scripts decide this, so it doesn't depend on the reviewer's judgement.

        A conflict isn't measured in lines, but only the files that have it may be settled."""
        merged = mirror("merge-tree", "--write-tree", "--name-only", "--no-messages", self.base, pull.sha, check=False).stdout.split("\n")
        tree, conflicts = merged[0], {f for f in merged[1:] if f}
        if not re.fullmatch(r"[0-9a-f]{40,64}", tree):
            return "it couldn't be compared with what was there"
        lines, touched = 0, {*pull.touched()}
        check = re.findall(r"[\w./-]+", self.settings["project"].get("check", ""))
        for row in mirror("diff", "--numstat", "--no-renames", "-z", tree, self.head).split("\0"):
            if not row:
                continue
            added, removed, path = row.split("\t", 2)
            if TESTS.search(path) or path.startswith((".factory/", ".github/")) or path.removeprefix("./") in [c.removeprefix("./") for c in check]:
                return f"it changes {path}, which is part of what decides whether the work is good"
            if path not in touched:
                return f"it changes {path}, which the pull request leaves alone"
            if path not in conflicts:
                lines += int(added) + int(removed) if added != "-" else allowed + 1
        return f"it changes {lines} lines, and {allowed} is the most" if lines > allowed else ""
