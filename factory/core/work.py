"""One piece of work: a checkout of its own, an agent that can reach nothing else, the fast check, and the branch it goes to."""
import contextlib
import html
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import time
import urllib.request

from . import disk, flow, phases
from .github import ALONE
from .basics import (BASE, HERE, LOCAL, MACHINE, MIRROR, PROJECT, SAFE, SECRET, TAKEN, Stuck, app, as_app, gh, hidden, hold, in_mirror, last, lock, machine, mirror, out,
                     refresh, settings, sha)

# All that an agent and the project's own commands inherit from this machine.
PLAIN = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TZ")
FACTORY = r"\.factory/|\.agents/|\.claude/|\.github/|(?:AGENTS|CLAUDE)\.md\Z"  # what a change that touches .factory may also change
KEPT = ("checkouts", "logins", "loop", "main-build", "mirror.git", "runs")  # the factory's own folders in .factory/local. To a Mac, Logins is the same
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
        as_app()  # signs in, or says what is missing
        self.author = app().author()
        for again in itertools.count(1):  # one process can do more than one thing in a second
            self.id = time.strftime("%Y%m%d-%H%M%S-") + f"{name}-{os.getpid()}" + (f"-{again}" if again > 1 else "")
            self.dir = LOCAL / "runs" / self.id
            with contextlib.suppress(FileExistsError):
                self.dir.mkdir(parents=True)
                break
        self.running = hold(self.dir / "pid", wait=True)
        self.running.write(str(os.getpid()))
        self.running.flush()
        self.child, self.claimed, self.slot, self.place, self.head, self.turns, self.texts, self.answer = None, None, None, None, "", [], {}, ""
        self.checks, self.landing, self.phases = [], 0, phases.own(self.settings)

    def say(self, text):
        print(f"[{time.time() - self.started:5.0f}s] {text}", flush=True)

    # --- one machine does each job

    def claim(self, what):
        """The first machine to push the branch has the job. Each claim is a commit of its own, so two can't look the same.

        It takes over from a run on this machine that died, and from work whose pull request was closed or never came."""
        branch = f"factory/{what}"
        mine = mirror("commit-tree", f"{BASE}^{{tree}}", "-p", BASE, "-m", f"factory claim {MACHINE} {os.getpid()} {self.id}")
        done = self.push(branch, "", mine)
        if done.returncode:
            refresh()
            old = flow.branches().get(str(what), ("",))[0]
            by = flow.claims([flow.Pull(p) for p in flow.listed("pr", "open", flow.PULL, "--head", branch)]).get(str(what))
            if by is None:
                done = self.push(branch, old, mine)
            if done.returncode:
                print(f"{what} is being worked on by {by}. (If that is not so, delete the branch {branch}.)" if by else
                      f"{what} is in a pull request already" if by == "" else f"couldn't claim {what}: {done.stderr.strip()}", file=sys.stderr)
                raise SystemExit(TAKEN)
        self.claimed = (branch, mine)

    @staticmethod
    def push(branch, old, new):
        """Moves a branch on GitHub from what it was seen at. If somebody else moved it meanwhile, it stays as it is."""
        return mirror("push", "-q", f"--force-with-lease=refs/heads/{branch}:{old}", "origin", f"{new}:refs/heads/{branch}", check=False)

    def close(self):
        """Every run ends here, however it went. Only its log stays."""
        if self.child and self.child.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(self.child.pid, signal.SIGTERM)
            self.child.wait()
        if self.claimed:
            branch, mine = self.claimed
            self.push(branch, mine, "")
        if self.head:
            mirror("update-ref", "-d", f"refs/factory/{self.id}", check=False)
        for left in filter(None, (self.place, self.dir / "tmp", self.dir / "no-login")):
            if not disk.remove(left):
                self.say(f"couldn't clear {left}, so the `disk` agent does it later")
        (self.dir / "pid").unlink(missing_ok=True)
        self.running.close()
        if self.slot:
            self.slot.close()

    # --- a checkout of its own, which goes away with the job

    def checkout(self, start, alone=False, only=None, fresh=False):
        """`alone` is for doing a finished job again: nothing that came after it can be seen. `only` is the one checkout that will do, and False is
        returned if it is taken. It starts from a copy of the build of the base branch, if there is one for this checkout, or from nothing if `fresh`."""
        taken = disk.take(self.id, only)
        if not taken:
            return False
        (self.seat, self.slot), self.alone = taken, alone
        self.place = disk.CHECKOUTS / str(self.seat)
        if disk.built(self.seat) and not fresh and not alone:  # a build of a later commit would show what came after
            try:
                disk.copy(disk.BUILDS / str(self.seat), self.place)
                self.set_up(start)
                return True
            except Stuck as stuck:  # it is slower without, and no reason to stop
                self.say(f"starting without the build of the base branch: {stuck}")
                (disk.BUILDS / f"{self.seat}.json").unlink(missing_ok=True)  # so that it is made again
                if not disk.remove(self.place):
                    raise
        self.set_up(start)
        return True

    def set_up(self, start):
        """Puts the checkout at `start`, on top of the build that was copied there, if one was."""
        if not self.place.is_dir():
            self.place.mkdir()
            self.git("init", "-q")
        for ref in self.git("for-each-ref", "--format=%(refname)").split():
            self.git("update-ref", "-d", ref)
        self.base = sha(start)
        self.git("fetch", "-q", str(MIRROR), f"+{self.base}:{BASE}")
        self.git("checkout", "-q", "-f", "--detach", BASE)
        self.git("clean", "-qfd")
        self.fetch()
        if self.alone:
            self.git("reflog", "expire", "--expire=now", "--all")
        self.start = self.git("rev-parse", "HEAD")

    def keep(self, made):
        """Puts this checkout, with what was built in it, in the place of the build that jobs start from. `made` is when that was last built from nothing."""
        target, about = disk.BUILDS / str(self.seat), disk.BUILDS / f"{self.seat}.json"
        if disk.linked(disk.BUILDS):
            raise Stuck(f"no build is kept, because {disk.BUILDS} is reached through a link")
        disk.BUILDS.mkdir(exist_ok=True)
        if target.is_file() and not target.is_symlink() or not disk.plain(about) and not about.is_symlink():  # a link is only taken away
            raise Stuck(f"no build is kept, because what is in {disk.BUILDS} under its name isn't one. Take it away")
        about.unlink(missing_ok=True)  # while it is missing, nobody starts from what is there
        if not disk.remove(target):
            raise Stuck(f"the old build in {target} can't be taken away")
        self.place.rename(target)
        about.write_text(json.dumps({"commit": self.base, "made": made}))

    def git(self, *args, check=True):
        """git in a checkout. It does what the setup there says, which can be to start a program, and an agent can write that. So it is in the sandbox too.

        It is told where the repository is: left to look for one, it goes upwards, and finds the project's when the checkout's own is damaged."""
        own = [f"--git-dir={self.place / '.git'}", f"--work-tree={self.place}"]
        done = out([*self.shield("--write", self.place, *(["--read", MIRROR] if args[0] == "fetch" else [])), "git", *SAFE, *own, *args], self.place, self.env(), check=False)
        if check and done.returncode:
            raise Stuck(f"`git {args[0]}` in the checkout failed: {last(done.stderr or done.stdout, 1500)}")
        return done.stdout.strip() if check else done

    def shield(self, *reach):
        return [sys.executable, str(HERE / "tools/shield"), *map(str, reach), "--"]

    def fetch(self):
        if not self.alone:
            self.base = sha(BASE)
            self.git("fetch", "-q", "--force", str(MIRROR), f"+{self.base}:{BASE}")

    def hand_over(self):
        """Brings the work to where no agent can reach. What is checked about it there is what lands, whatever git in the checkout says."""
        head = self.git("rev-parse", "HEAD")
        if not re.fullmatch(r"[0-9a-f]{40,64}", head):
            raise Stuck(f"the checkout has no commit: {hidden(head)[:200]}")
        reader = shlex.join([*self.shield("--read", self.place, "--read", MIRROR), "git-upload-pack"])
        with lock("mirror"):
            out([*in_mirror(), "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules", "--upload-pack", reader,
                 str(self.place), f"+{head}:refs/factory/{self.id}"], MIRROR, self.env())
        return head

    def env(self):
        """No login is in it, for git or GitHub."""
        empty = self.dir / "no-login"
        empty.mkdir(exist_ok=True)
        own = {**self.settings.get("env", {}), **self.machine.get("env", {})}
        return {**{k: os.environ[k] for k in PLAIN if k in os.environ}, **self.author, "GH_CONFIG_DIR": str(empty), **ALONE,
                "FACTORY_REACH": json.dumps(self.reach()),
                **{k: str(v).replace("{local}", str(LOCAL)) for k, v in own.items()}}

    def reach(self):
        temporary = self.dir / "tmp"  # a Mac's sandbox has no temporary folder of its own to give
        temporary.mkdir(exist_ok=True)
        reach = {"confine": True, "read": [], "write": [str(temporary)], "cover": [str(PROJECT), str(LOCAL)]}
        for source in (self.settings.get("reach", {}), self.machine.get("reach", {})):
            reach["confine"] = source.get("confine", reach["confine"])
            for key in ("read", "write"):
                reach[key] += [self.own_folder(p) if "{local}" in p else p for p in source.get(key, [])]
        return reach

    def own_folder(self, path):
        """A folder in .factory/local that a build may have for itself, such as a cache. It is made, because the sandbox leaves out what isn't there.

        The app's key and the logins are in there too, so it is never all of it, or a folder the factory uses."""
        folder = Path(path.replace("{local}", str(LOCAL))).resolve()  # an agent can have put a link in a folder it may write in
        inside = folder.relative_to(LOCAL).parts if folder.is_relative_to(LOCAL) else ()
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
        with contextlib.suppress(ProcessLookupError, PermissionError):  # what it started and left running. There is usually none
            os.killpg(self.child.pid, signal.SIGKILL)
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

    def deliver(self, branch, old):
        """Puts the finished work on its branch on GitHub, and returns its commit. What is there is exactly what was checked.

        The newest commit is made again, so that its time says when the work was delivered."""
        before = time.time()
        parents = mirror("log", "-1", "--format=%P", self.head).split()
        fresh = mirror("commit-tree", f"{self.head}^{{tree}}", *(a for p in parents for a in ("-p", p)), "-F", "-", feed=mirror("log", "-1", "--format=%B", self.head) + "\n")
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
