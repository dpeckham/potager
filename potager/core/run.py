"""One run of one agent, from the claim to the record of it all. What kind of job it is follows from the agent's `when`.

  issue    builds what was asked for, and opens a pull request
  pull     a gate: says whether a pull request may be merged
  failed   repairs a pull request that was sent back
  ready    merges one that every gate said yes to
  merged   reviews one afterwards. What it finds becomes an issue
  others   look after one thing on the base branch, and open a pull request with what they repaired
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

from . import asking, flow, phases, records, trials, updates
from .basics import BASE, HERE, LOCAL, MACHINE, MIRROR, NOTHING, OURS, PERSONS, PROJECT, REFUSED, TESTS, Stuck, agents, another_way, app, as_app, base, dumps, folder, gh, hidden, last, mirror, not_here, objects, off, out, persons_git, refresh, settings, sha, tell
from .github import SERVER
from .work import Work, with_pictures

PICTURES, PICTURE = 8, 10_000_000  # how many a run can show, and how many bytes each can have. They are kept in git


class Refused(Exception):
    """A script looked at a pull request, and it isn't good enough. The message says why."""


class Asks(Stuck):
    """Only a person can say how it goes on. `decisions` are what they choose between, and `details` what it is based on."""

    def __init__(self, why, details, decisions):
        super().__init__(f"{why}\n\n{details}")
        self.why, self.details, self.decisions = why, details, decisions


def shared(*names):
    return "\n".join((HERE / "agents/_shared" / f"{name}.md").read_text().strip() for name in names)


class Run(Work):
    """`again` is the record of a finished build to do once more with a trial's setup. Its work is compared, and never lands."""

    def __init__(self, name, number=None, trial=None, again=None, *, rerun=False):
        if name not in agents():
            if name in off():
                raise Stuck(f"{name} is off. [agents.{name}] in .potager/potager.toml turns it on")
            raise Stuck(f"there is no agent called {name}. " + (f"These are on: {', '.join(agents())}" if agents() else "None is on"))
        not_here()  # a mistake in machine.toml could mean another tool than the person wants
        super().__init__(name)
        self.rerun = rerun
        self.folder = folder(name)
        self.by_itself, self.asks, self.cant = False, f"{name} asks: ", f"{name} couldn't do its job"  # the titles of its issues
        self.name, self.number, self.trial, self.again, self.item, self.pull = name, number, trial, again, None, None
        self.setup, self.prompt, mark = self.told(name, trial)
        self.shown = None  # its pictures, once somebody is told something
        self.record = {"run": self.id, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "agent": name, "machine": MACHINE, "folder": f"days/{records.today()}/{self.id}",
                       "tool": self.setup.get("tool", ""), "model": self.setup.get("model", ""),
                       "setup": mark,
                       "potager": out(["git", "log", "-1", "--format=%h", "--", ".potager"], PROJECT)}

    @staticmethod
    def told(name, trial=None):
        """An agent's settings and prompt, with a trial's in their place, and a mark that changes when either does."""
        setup = another_way(agents()[name], trials.change(trial) if trial else {})
        prompt = next((p for p in (HERE / "trials" / (trial or "-") / "prompt.md", folder(name) / "prompt.md") if p.is_file()), None)
        text = prompt.read_text().strip() if prompt else ""
        rules = dumps(settings().get("deny", []))
        return setup, text, hashlib.sha256((dumps(setup) + text + shared("every-agent", "needs-human") + rules).encode()).hexdigest()[:10]

    def script(self, name, *args):
        """One of the agent's own scripts. It is the project's, not something an agent just wrote, so it can use the potager's login.

        The checkout is in POTAGER_PLACE. It doesn't start there, for the reason that `call` gives."""
        path = self.folder / name
        if not path.is_file():
            return None
        env = {**as_app(), "POTAGER_RUN_DIR": str(self.dir), "POTAGER_PLACE": str(getattr(self, "place", "")), "POTAGER_AGENT": self.name,
               "POTAGER_START": getattr(self, "start", ""), PERSONS: persons_git()}
        if self.pull:
            env.update(POTAGER_PULL=str(self.pull.number), POTAGER_COMMIT=self.pull.sha)
        self.child = subprocess.Popen([str(path), *args], cwd=PROJECT, env=env, text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, start_new_session=True)
        said, wrong = self.child.communicate()
        code, self.child = self.child.returncode, None
        if code == NOTHING:
            self.say(said.strip() or "nothing to do")
            raise SystemExit(NOTHING)
        if code == REFUSED and self.pull:
            raise Refused(said.strip() or f"{self.name} said no, and not why")
        if code:
            raise Stuck(f"{self.name}/{name} failed: {last(wrong or said, 1500)}")
        return said.strip()

    # --- what is asked

    def conversation(self, item):
        """An issue or a pull request in words, with its pictures."""
        title, body = item.words
        text = f"# {title} (#{item.number})\n\n{plain(body)}"
        for _, who, said in item.said:
            text += f"\n\n## {'The potager' if OURS in said else who} said\n\n{plain(said)}"
        text += f"\n\n{flow.LEFT_OUT}" * len(item.lost)
        return with_pictures(text, self.dir / "pictures")

    def issue(self, number):
        """An issue, open or closed, or nothing if there is none or it is a stranger's."""
        done = gh("issue", "view", str(number), "--json", flow.ISSUE + ",state", check=False)
        data = json.loads(done.stdout) if done.returncode == 0 else None
        return flow.Item(data) if data and flow.trusted(data) else None

    def about(self, item):
        """What the record says this run was for."""
        item.requested_by  # looked up now: once the work is paid for, not getting an answer would lose it. Without it this run hasn't begun
        self.item = item
        self.record.update(number=item.number, title=item.words[0], url=item.url)  # other agents are told what was done
        if not self.pull or not self.pull.agent or self.pull.issue:  # what an agent does by itself, nobody asked for
            self.record["asked"] = item.data["createdAt"]
        self.say(f"#{item.number}: {item.title}")

    def due(self):
        """Reads the pull request after claiming it and again before each merge attempt."""
        if not self.number:
            raise SystemExit(f"which pull request? `potager run {self.name} NUMBER`")
        previous = self.pull
        self.pull = flow.one(self.number)
        if not self.pull:
            self.say(f"#{self.number} isn't from somebody who can write to the repository, or from the potager, so it is left alone")
            raise SystemExit(NOTHING)
        if self.rerun and self.pull.state != "OPEN":
            self.say("Only an open pull request can be reviewed again")
            raise SystemExit(NOTHING)
        if self.pull.pause:
            self.say(f"#{self.number}: {self.pull.pause}")
            raise SystemExit(NOTHING)
        if previous and previous.sha != self.pull.sha:
            self.say(f"#{self.number} changed since it was approved")
            raise SystemExit(NOTHING)
        if not sha(self.pull.sha):
            refresh()
        asked = self.issue(self.pull.issue) if self.pull.issue else None
        self.asked_in = asked
        if not previous:
            self.record["pull"] = self.pull.number
            self.about(asked or self.pull)
        if self.pull.state == "OPEN":
            # Only this run forgets the previous verdict. All ordinary eligibility checks still apply.
            if self.rerun:
                self.pull.results.pop(self.name + flow.FIRST, None)
            stage = flow.stage(self.pull, {asked.number: asked} if asked and asked.data["state"] == "OPEN" else {})
            if self.name in stage.jobs:
                return
            if self.setup["when"] == "merged" and self.pull.result(self.name + flow.FIRST) == "success":
                self.say(f"{self.name} already passed on {self.pull.sha[:12]}. To review again, run .potager/potager run {self.name} {self.number} --rerun")
            else:
                self.say(f"there is nothing for {self.name} to do here: {stage.say}")
        elif self.setup["when"] == "merged" and self.pull.state == "MERGED" and not self.pull.draft and not self.pull.result(self.name):
            return
        else:
            self.say(f"it is {self.pull.state.lower()}, so there is nothing to do")
        raise SystemExit(NOTHING)

    def whole_story(self):
        """What a pull request is for, and what was said about it since."""
        if self.asked_in:
            return f"{self.conversation(self.asked_in)}\n\n---\n\nThe pull request for it:\n\n{self.conversation(self.pull)}"
        return self.conversation(self.pull)

    def scope(self):
        """A pattern for the only files that this work may change. Nothing means: the product or the potager, and not both.

        What an agent may change is about its own work, and an update is a person's."""
        if self.item and updates.asked_for(self.item):
            return ""
        by = self.pull.agent if self.pull else self.name
        return agents()[by].get("changes", "") if by in agents() else ""

    def errand(self):
        """What an agent that looks after something is told: where it is, and what is new since it last looked."""
        extra, since, new = self.script("before"), records.last_look(self.name), records.news(self.name)
        if extra is None and not new:
            self.say("nothing new since it last looked")
            raise SystemExit(NOTHING)
        where = f"You are in a checkout of `{base()}`."
        if since:
            where += f" You last looked at {since[:12]}. `git diff {since[:12]} HEAD` shows what changed since: {len(new)} pieces of work by others."
        else:
            where += " This is the first time you look at it."
        asked = "\n".join(f"- {i['title'].removeprefix(self.asks)}{'' if i['state'] == 'OPEN' else ' (closed: a person dealt with it, or doesn\'t want it)'}" for i in flow.titled(self.asks)[:20] if not flow.renamed(i))
        asked = asked and f"You asked a person about these before. Don't ask about the same thing again, also not in other words:\n\n{asked}"
        return "\n\n".join(p for p in (where, extra, asked) if p)

    # --- the work

    def work(self):
        refresh()
        flow.announce()
        kind = self.setup["when"]
        if self.again:
            return self.compare()
        if kind in ("issue", "pull", "failed", "ready", "merged") and not self.number:
            raise SystemExit(f"which one? `potager run {self.name} NUMBER`")
        self.claim(flow.job((self.name, str(self.number))))
        {"issue": self.build, "pull": self.gate, "failed": self.fix, "ready": self.merge, "merged": self.review}.get(kind, self.look_after)()

    def make(self, asked, rules):
        """The agent does what it was asked, and goes on until nothing is wrong. Returns whether there is anything to show for it."""
        self.texts["asked.md"] = asked
        self.record["start"] = self.start
        self.agent(self.setup, f"{self.prompt}\n\n{rules}\n\n---\n\n{asked}\n")
        did = self.script("after")
        if did and self.git("status", "--porcelain"):
            self.git("add", "-A")
            self.git("commit", "-qm", did)
        if self.unchanged(self.start):
            return False
        self.finish(asked, rules)
        return bool(mirror("diff", "--name-only", f"{self.base}...{self.head}"))  # what was sent back can have been taken out altogether

    def update(self, asked, rules):
        """Brings in the version of the potager that the issue asks for. git does it, and the agent only settles what git can't."""
        tree, conflicts = updates.merged(self.start, updates.asked_for(self.item))
        self.texts["asked.md"], self.record["start"] = asked, self.start
        with_it = mirror("commit-tree", tree, "-p", self.start, "-m", self.item.title)
        self.git("fetch", "-q", str(MIRROR), with_it)
        if conflicts:
            self.say(f"git can't settle {', '.join(conflicts)}, so the agent does")
            files = "\n".join(f"- `{path}`: {why}" for path, why in conflicts.items())
            self.git("read-tree", "-u", "--reset", with_it)
            self.agent(self.setup, f"{shared('settle-update')}\n\n{files}\n\n{rules}\n\n---\n\n{asked}\n")
            if self.git("rev-parse", "HEAD") == self.start and (asking.split(self.answer)[1] or not self.git("diff", "--name-only", with_it)):
                return False  # it asks something, or a person chose to leave it as it is
        else:
            self.git("reset", "-q", "--hard", with_it)
        self.finish(asked, rules)
        if not self.turns:  # an agent that repaired something says itself what became of it
            self.answer = "The newer potager is in, and everything this project changed in its own is still there."
        left = mirror("grep", "-lE", "^(<<<<<<<|>>>>>>>) ", self.head, "--", *conflicts, check=False).stdout.split() if conflicts else []
        if left:
            raise Stuck(f"{self.answer}\n\nBoth sides are still in these files, because the agent didn't settle them:\n\n" + "\n".join(f"- {path.split(':', 1)[1]}" for path in left))
        return bool(mirror("diff", "--name-only", f"{self.base}...{self.head}"))

    def unchanged(self, since):
        return self.git("rev-parse", "HEAD") == since and not self.git("status", "--porcelain")

    def finish(self, asked, rules):
        """Sends the work back to the agent for as long as something is wrong with it. What it says about it stays what it said first."""
        first = self.answer
        while True:
            wrong = self.problem(self.scope())
            if not wrong:
                break
            self.say("not right yet: " + wrong.splitlines()[0])
            before = self.git("rev-parse", "HEAD")
            self.agent(self.setup, f"{self.prompt}\n\nYou did this, but it isn't ready to land. Fix what is wrong with it:\n\n{wrong}\n\n{rules}\n\n---\n\nWhat was asked for:\n\n{asked}\n")
            if self.git("rev-parse", "HEAD") == before:  # it has nothing more to try, so going round again won't help
                raise Stuck(f"{hidden(self.answer)}\n\nWhat is still wrong: {wrong}")
        self.record["first_try"] = len(self.turns) <= 1
        self.answer = first or self.answer

    def compare(self):
        """A finished build once more, with a trial's setup."""
        self.item = flow.Item({"number": self.again["number"], "title": self.again["title"], "url": self.again.get("url", ""), "body": "", "comments": []})
        self.record.update({k: self.again[k] for k in ("number", "title", "url") if k in self.again}, trial=self.trial, again=self.again["run"])
        self.claim(flow.Job(f"trial-{self.trial}-{self.again['number']}"))
        self.say(f"#{self.item.number}: {self.item.title}")
        self.checkout(self.again["start"], alone=True)
        seen, pictures = LOCAL / "runs" / self.again["run"] / "pictures", self.dir / "pictures"  # an agent can open only its own run's
        if seen.is_dir():
            shutil.copytree(seen, pictures, dirs_exist_ok=True)
        if not self.make(self.again["asked_text"].replace(str(seen), str(pictures)), shared("every-agent", "needs-human")):
            raise Stuck(self.answer or "the agent changed nothing, and didn't say why")
        self.done("compared")

    def build(self):
        item = self.issue(self.number)
        if not item or "/pull/" in item.url:
            raise SystemExit(f"#{self.number} isn't an issue by somebody who can write to the repository, or by the potager. A pull request goes through the gates by itself")
        if item.data["state"] != "OPEN":
            raise SystemExit(f"#{self.number} is {item.data['state'].lower()}, so there is nothing to do")
        if item.pause:  # labels can change between choosing the job and claiming it
            raise SystemExit(f"#{self.number} is {item.pause[0].lower()}{item.pause[1:]}")
        if item.blockers:  # the same goes for a link and for the status
            raise SystemExit(f"#{self.number} is blocked by {flow.listing([name for name, _ in item.blockers])}. It is built once nothing open blocks it")
        if item.number in flow.drafts():
            raise SystemExit(f"#{self.number} is a draft. Give it another status on GitHub to have it built")
        if item.altered:
            raise SystemExit(item.altered)
        self.about(item)
        if item.wanted:
            flow.flag_question(item, False)
        asked = self.conversation(item)
        self.checkout(BASE)
        version = updates.asked_for(item)
        if version and updates.has(self.start, version):
            self.tell_issue("This project has that version already.", item.number)
            gh("issue", "close", str(item.number))
            return self.done("nothing")
        if not (self.update if version else self.make)(asked, shared("every-agent", "needs-human")):
            if re.match(r"\W*go on\b", self.answer, re.I) and any(OURS not in said for _, _, said in item.said):  # a person chose to leave it as it is
                self.tell_issue("It stays as it is, as you decided.", item.number)
                gh("issue", "close", str(item.number))
                return self.done("nothing")
            raise Stuck(self.answer or "the agent changed nothing, and didn't say why")
        self.open(item.title, f"{self.plainly()}\n\nCloses #{item.number}.")

    def look_after(self):
        """An agent that starts by itself. Nobody waits for it, so when it can't do its job, an issue says so until it can again."""
        self.by_itself = True
        if (self.folder / "run").is_file():  # a job for a script alone
            self.answer = self.script("run") or ""
            return self.done("done")
        asked = self.errand()
        self.record["looked"] = sha(BASE)
        self.checkout(BASE)
        command = self.settings["project"].get("full_check")
        if self.folder.name in TESTS and command:  # no agent is paid to watch tests pass
            wrong = self.full_check()
            if not wrong:
                records.note_pass(self.start, command, self.name)
                self.record.update(looked=self.start, tool="", model="")
                return self.done("passed")
            asked += f"\n\n{wrong}"
        if not self.make(asked, shared("scheduled-agents", "every-agent", "needs-human")):
            return self.done("nothing")
        line = re.sub(r"[*#`]", "", self.answer.splitlines()[0]).strip().rstrip(".") if self.answer else "work"
        self.open(f"{self.name}: {line}", asking.split(self.answer)[0])  # what it asks a person goes into an issue

    def open(self, title, text):
        """Publish the branch and give back the job in the same push."""
        branch = self.branch
        commit = self.deliver(branch, self.previous, release=True)
        self.claimed = (f"refs/heads/{branch}", commit)  # so that it goes away again if there is no pull request for it
        self.vouch(commit)
        if self.item:  # before there is a pull request, or this issue would seem to have something new to say about it
            self.tell_issue(f"{self.plainly()}\n\nIt is built. It goes into `{base()}` once it has passed the checks.\n\n{flow.BUILT}", self.item.number)
        self.record["pull"] = flow.propose(branch, title, f"{text}{self.pictures()}\n\n{self.small_print()}")
        self.claimed = None
        self.record["changed_potager"] = self.changed_potager
        self.done("proposed")

    def vouch(self, commit):
        """The check just passed here on exactly this version, so a gate that would do the same on such a machine needn't."""
        project, am = self.settings["project"], {*self.machine.get("is", [])}
        for name in flow.of_kind("pull"):
            setup = agents()[name]
            if not setup.get("tool") and not (folder(name) / "run").is_file() and flow.command(name, project) == project.get("check", "") and flow.runs_on(setup, am):
                flow.mark(commit, name, "success", f"Passed on {MACHINE}, where it was made")

    # --- a pull request on its way

    def gate(self):
        """Whether this may be merged, as far as this gate is concerned. A script or the project's check says so, or an agent that reviews."""
        self.due()
        if self.setup.get("tool"):
            try:
                extra = self.script("before")
            except SystemExit as done:  # its script sees nothing here for it to judge
                if done.code != NOTHING:
                    raise
                flow.mark(self.pull.sha, self.name, "success", "Nothing here for it to look at")
                return self.done("passed")
            return self.review_first(self.name, extra)
        self.checkout(self.pull.sha)
        try:
            if (self.folder / "run").is_file():
                self.answer = self.script("run") or ""
                wrong = ""
            else:
                wrong = self.problem(self.scope(), flow.command(self.name, self.settings["project"]))
        except Refused as refused:
            wrong = str(refused)
        if wrong:
            self.send_back(self.name, wrong)
        else:
            flow.mark(self.pull.sha, self.name, "success", f"Passed on {MACHINE}")
        self.done("sent back" if wrong else "passed", wrong)

    def send_back(self, name, wrong):
        """The comment is for whoever fixes it, on whichever machine. It is there before the result is, so that nobody starts without it."""
        wrong = hidden(wrong)  # here and below: before anything goes after it, because an unfinished key hides all that follows
        self.say("sent back: " + wrong.splitlines()[0])
        flow.comment("pr", self.pull.number, f"**Not ready yet**, says {name.removesuffix(flow.FIRST)}: {wrong.splitlines()[0]}\n\n<details><summary>All of it</summary>\n\n{wrong}\n\n</details>\n\n{sent_back(name, self.pull.sha)}")
        flow.mark(self.pull.sha, name, "failure", wrong)

    def fix(self):
        """Repairs what was sent back, or does what a person said about the pull request."""
        self.due()
        pull, asked_in = self.pull, self.asked_in
        spoke = OURS not in pull.last and bool(pull.said) or bool(asked_in and asked_in.said and OURS not in asked_in.last)
        bad = [name for name, (state, _) in pull.results.items() if state == "failure"]
        wrong = "\n\n".join(next((w for _, _, w in reversed(pull.said) if sent_back(name, pull.sha) in w), f"{name} said no.") for name in bad)
        wrong = re.sub(r"</?details>|<summary>.*?</summary>|<!--.*?-->", "", wrong, flags=re.S).strip()
        tries = self.setup.get("tries", 2)
        if not spoke and pull.count(flow.FIXED) >= tries:
            raise Asks(f"It was repaired {tries} times, and still isn't right.", wrong, self.decisions(self.setup, wrong, pull.sha))
        if pull.elsewhere:
            raise Stuck(f"It comes from another repository, where the potager can't change it.\n\n{wrong}")
        asked, rules = self.whole_story(), shared("every-agent", "needs-human")
        if spoke:
            flow.flag_question(pull, False)
            beside = [f"- `{c['path']}`, line {c.get('line') or c.get('original_line')}: {c['body']}" for c in flow.beside(pull.number)]
            wrong = "\n\n".join(w for w in (wrong, "A person said something about it. Do what the last thing said asks for." + ("\n\nWhat is written beside the code:\n\n" + with_pictures("\n".join(beside), self.dir / "pictures") if beside else "")) if w)
        self.texts["asked.md"] = f"{wrong}\n\n---\n\n{asked}"
        self.checkout(pull.sha)
        self.record["start"] = self.start
        self.agent(self.setup, f"{self.prompt}\n\n{wrong}\n\n{rules}\n\n---\n\nWhat was asked for:\n\n{asked}\n")
        if self.unchanged(self.start):
            if not (spoke and all(self.judged(name) for name in bad) and re.match(r"\W*go on\b", self.answer, re.I)):
                raise Stuck(self.answer or "the agent changed nothing, and didn't say why")
            if not bad:
                self.reply("Then it goes on as it is.", spoke)
                return self.done("nothing")
            # A reviewer looks once at each version. With a new one it looks again, and now it reads what the person accepted.
            self.git("commit", "-q", "--allow-empty", "-m", "Keep it as it is, as a person decided")
        self.finish(asked, rules)
        commit = self.deliver(pull.branch, pull.sha)
        self.vouch(commit)
        self.reply(f"{self.plainly()}{self.pictures()}\n\n{self.small_print()}\n\n{flow.FIXED}", spoke)
        self.done("fixed")

    @staticmethod
    def judged(name):
        """Did an agent say no, and not a script? A person can accept what an agent found. A check that fails still fails."""
        return bool(agents().get(name.removesuffix(flow.FIRST), {}).get("tool"))

    def decisions(self, setup, wrong, commit=None):
        """What a person could choose, now that repairing it didn't help. Without an answer that can be used there is nothing, and they get what was found as it is."""
        answer = self.answer
        try:
            if commit:
                self.checkout(commit)
            self.agent(setup, f"The potager couldn't get this right by itself, so a person has to decide how it goes on. Change nothing: look at what is wrong, and write "
                              f"what they have to decide.\n\n{shared('needs-human')}\n\n---\n\nWhat is wrong:\n\n{wrong}\n\n---\n\nWhat was asked for:\n\n{self.whole_story()}\n")
            found = asking.split(self.answer)[1]
            if not found:
                self.say("the agent gave no decisions that a script can read, so the person gets what was found as it is")
            return found
        except Stuck as stuck:
            self.say(f"no decisions could be written, so the person gets what was found as it is: {hidden(str(stuck))}")
            return []
        finally:
            self.answer = answer

    def reply(self, text, spoke):
        flow.comment("pr", self.pull.number, text)
        if spoke and self.asked_in and self.asked_in.said and OURS not in self.asked_in.last:
            flow.comment("issue", self.asked_in.number, plain(text))

    def merge(self):
        """No agent, and no judgement: every gate said yes to exactly these files. If the base moved on they are put together first, and looked at again."""
        self.due()
        pull = self.pull
        if mirror("merge-base", "--is-ancestor", BASE, pull.sha, check=False).returncode:
            return self.catch_up()
        again_for = self.whose_was_taken_out()  # before it is merged, because after that nothing would do this again
        flow.approve(pull)
        title, body = pull.words
        told = "" if body == flow.LEFT_OUT else plain(body.split("<sub>")[0])
        for wait in (3, 6, 0):  # GitHub needs a moment after something changed, and says no until then
            self.due()
            pull = self.pull
            if mirror("merge-base", "--is-ancestor", BASE, pull.sha, check=False).returncode:
                return self.catch_up()
            commit, why = flow.merge(pull, f"{title} (#{pull.number})", f"{told}\n\nAgent: {pull.agent or 'a person'}\nRun: {self.id}")
            if commit or not wait:
                break
            time.sleep(wait)
            refresh()
        if not commit:
            failing = [name for name, state in pull.others.items() if state == "failure"]
            if failing:
                self.send_back(self.name, f"{', '.join(failing)} failed on GitHub, and it doesn't merge this: {why}")
            else:
                # Pending is tried again once GitHub blocks it no more. Where it didn't block it and refuses all the same, only time can help.
                flow.mark(pull.sha, self.name, "pending" if pull.blocked else "error", f"GitHub doesn't merge it yet: {why}")
            self.say(f"GitHub didn't merge it: {why}")
            raise SystemExit(NOTHING)
        refresh()
        self.landed(commit, again_for)

    def whose_was_taken_out(self):
        """Who asked for what this pull request takes out, if it takes something out."""
        commit = self.pull.branch.removeprefix("potager/take-out-")
        broke = flow.landed_as(commit) if commit != self.pull.branch else None
        wanted = broke and (broke.issue and self.issue(broke.issue) or broke)
        return wanted.requested_by if wanted else ""

    def catch_up(self):
        """Merges the newest base into the pull request. git does it alone, in the mirror, so nothing in the work can run. The gates then look at the result."""
        pull = self.pull
        done = mirror("merge-tree", "--write-tree", "--name-only", "--no-messages", BASE, pull.sha, check=False)
        lines = [line for line in done.stdout.splitlines() if line]
        if done.returncode == 1 and lines:
            self.send_back(self.name, f"It conflicts with work that landed meanwhile, in {', '.join(lines[1:])}. Merge `{BASE}`, keep what both sides meant to do, and commit.")
            return self.done("sent back", "It conflicts with work that landed meanwhile")
        if done.returncode:
            raise Stuck(f"git couldn't merge it: {last(done.stderr or done.stdout, 600)}")
        if pull.elsewhere:
            raise Stuck("it comes from another repository and is behind, and the potager can't change it there")
        self.head = mirror("commit-tree", lines[0], "-p", pull.sha, "-p", BASE, "-m", f"Merge {base()} into {pull.branch}")
        commit = self.deliver(pull.branch, pull.sha)
        for name, agent in flow.gates(pull).items():
            if agents()[agent].get("tool") and pull.result(name) == "success":  # a reviewer read the same change; only what is under it is new
                flow.mark(commit, name, "success", "The same change, with newer work under it")
        self.say(f"{base()} moved on meanwhile, so it is checked again together with that")
        raise SystemExit(NOTHING)

    def landed(self, commit, again_for):
        """The end of the way. The record is of all the work on it, not only of this last step."""
        pull = self.pull
        mine = [r for r in records.runs() if r.get("pull") == pull.number and not r.get("trial")]
        spent = {}
        for r in mine:
            for kind, seconds in (r.get("phases") or {}).items():
                spent[kind] = round(spent.get(kind, 0) + seconds, 1)
        seconds, cost = sum(r["seconds"] for r in mine), sum(r.get("cost_usd", 0) for r in mine)
        repaired = [how for how, mark in (("fixed", flow.FIXED), ("tidied", flow.TIDIED)) if any(mark in said and OURS in said for _, _, said in pull.said)]
        self.record.update(commit=commit, by=pull.agent, repaired=repaired, total={
            "seconds": seconds, "phases": spent, "first_try": not repaired and all(r.get("first_try", True) for r in mine), **({"cost_usd": round(cost, 4)} if cost else {})})
        for name in flow.reviewers():
            if pull.result(name + flow.FIRST) == "success" and "tidied" not in repaired:
                flow.mark(pull.sha, name, "success", "Reviewed before it was merged")
        self.done("landed")
        if pull.branch.startswith("potager/"):
            self.push(pull.branch, pull.sha, "")
        if self.asked_in:
            self.tell_issue(f"Landed on `{base()}` in {commit}.", self.asked_in.number)
            gh("issue", "close", str(self.asked_in.number))
        if pull.branch.startswith("potager/take-out-"):  # not before now, or it would be built on top of what is broken
            title, body = pull.words
            flow.ask(f"Build again: {title.split('out: ', 1)[-1]}", f"This broke `{base()}`, so it was taken out. Build it again, so that the check passes with it. `git show` still has the commit.\n\n"
                     f"{body.replace(OURS, '').replace('<details><summary>', '').replace('</summary>', '').replace('</details>', '')}", (flow.WORK, flow.URGENT), again_for)

    # --- reviews

    def review(self):
        """Afterwards, so that nobody waits for it. It repairs nothing: what it finds is an issue, which is built like any other."""
        self.due()
        if self.pull.state == "OPEN":
            return self.review_first(self.name + flow.FIRST)
        pull = self.pull
        own = any(flow.TIDIED in said and OURS in said for _, _, said in pull.said)
        setup = another_way(self.setup, self.setup.get("recheck", {}) if own else {})
        self.checkout(pull.merged)
        where = f"This was merged as {pull.merged[:12]}. `git diff {pull.merged}^1 {pull.merged}` shows it. Change nothing: what you find is built by another agent."
        if own:
            repairs = [c for _, _, said in pull.said if flow.TIDIED in said for c in re.findall(r"\b[0-9a-f]{40}\b", said)]
            self.git("fetch", "-q", str(MIRROR), pull.sha)  # what was squashed isn't on the base branch
            where += f" A reviewer made a small repair to it, and nobody has looked at that. Look at it first: `git show {' '.join(repairs)}`."
        problems = self.verdict(setup, where)
        story = self.asked_in or pull
        depth = 1 + max((int(n) for n in flow.FOUND.findall(story.body)), default=0)
        filed = [self.file(p, depth, story) for p in problems]
        self.record.update(found=len(problems), serious=sum(bool(p.get("serious")) for p in problems))
        if filed:
            flow.comment("pr", pull.number, "A review found something:\n\n" + "\n".join(f"- {url}" for url in filed))
        flow.mark(pull.sha, self.name, "success", f"Found {len(problems)}" if problems else "Nothing wrong")
        self.done("reviewed")

    def file(self, problem, depth, story):
        """Makes an issue of a problem. It has to stand by itself, because whoever builds it has seen none of this."""
        pull, asks = self.pull, depth > 2  # a repair of a repair that is wrong again: more of the same won't help
        what = hidden(problem["what"])
        if asks:
            why = "This is the third time in a row that a repair needed a repair, so the potager stops here."
            found = self.decisions(self.setup, f"{problem['title']}\n\n{problem['what']}")
            what = asking.page(why, found, pictures=self.pictures()) + f"\n\n### What the review found\n\n{what}"
        title, body = story.words
        text = (f"{what}\n\n{'It is better taken out again than repaired.' if problem.get('take_out') else ''}\n\nFound in the review of #{pull.number}, which was merged as {pull.merged}. "
                f"That was for #{story.number}, {hidden(title)}:\n\n{quoted(hidden(plain(body)))}\n\n<!-- potager: found {depth} -->")
        url = flow.ask(problem["title"], text, () if asks else (flow.WORK, *([] if problem.get("take_out") else [flow.BUG]), *([flow.URGENT] if problem.get("serious") else [])), story.requested_by)
        if asks:
            tell(f"*A repair keeps going wrong:* {hidden(problem['title'])}\n{url}")
        return url

    def verdict(self, setup, where, *, before_merge=False):
        """The reviewer's answer, as a list of problems."""
        asked = self.whole_story()
        self.texts["asked.md"] = asked
        instructions = shared("reviewer", "pre-merge") if before_merge else shared("reviewer")
        self.agent(setup, f"{self.prompt}\n\n{where}\n\n{instructions}\n\n---\n\nWhat was asked for:\n\n{asked}\n")
        found = last_json(self.answer)
        problems = found.get("problems") if found else None
        if not isinstance(problems, list) or not all(isinstance(p, dict) and all(isinstance(p.get(k), str) and p[k].strip() for k in ("title", "what")) for p in problems):
            raise Stuck(f"the reviewer gave no answer that a script can read: {last(self.answer, 600)}")
        if before_merge:
            fields = (("examined", "Examined"), ("verified", "Behavior verified"), ("tests", "Test coverage and execution"), ("gaps", "Risks and untested scenarios"))
            for key, _ in fields:
                if not isinstance(found.get(key), str) or not found[key].strip():
                    raise Stuck(f"The reviewer omitted {key} from its written review.")
            notes = "\n\n".join(f"**{label}**\n\n{found[key].strip()}" for key, label in fields)
            return problems, notes
        return problems

    def review_first(self, name, extra=None):
        """Before merging, for what can't wait. A small repair it can make itself, and scripts say what is small."""
        pull, most = self.pull, self.setup.get("fix_lines", 20)
        may = self.setup.get("may_fix", "never") == "trivial" and not pull.elsewhere and not any(flow.TIDIED in said and OURS in said for _, _, said in pull.said)
        self.checkout(pull.sha)
        clash = self.git("merge", "-q", "--no-edit", self.base, check=False).returncode
        if clash:
            self.git("merge", "--abort", check=False)
        start = self.git("rev-parse", "HEAD")
        where = f"This is about to be merged. `git diff {BASE}...HEAD` shows it."
        if any(t.startswith(".potager/") for t in pull.touched()):
            where += " It changes the potager that builds the product, in `.potager`. A change there that wasn't asked for is a serious problem."
        if clash:
            where += f" It conflicts with `{BASE}`." + (" If what both sides meant is clear, merge that, settle it and commit. Otherwise it is a problem, and you say so." if may else " That is a problem.")
        where += (f" If all that is wrong is small, at most {most} lines in files it already changes and no tests, repair it and commit, and leave it out of the problems."
                  if may else " Change nothing.")
        problems, notes = self.verdict(self.setup, f"{where}\n\n{extra}" if extra else where, before_merge=True)
        wrong = "\n\n".join(f"{hidden(p['title'])}\n\n{hidden(p['what'])}" for p in problems)
        if clash and self.unchanged(start) and not wrong:
            wrong = f"It conflicts with work that landed meanwhile. Merge `{BASE}`, keep what both sides meant to do, and commit."
        if not wrong and not self.unchanged(start):
            wrong = self.problem(self.scope()) if may else "The reviewer changed something, and isn't meant to."
            if may and not wrong:
                wrong = self.beyond(pull, most)
            self.record["tidied"] = "refused" if wrong else "kept"
            if wrong:
                change = self.git("diff", start, "--", ".")[:6000]
                wrong = f"The reviewer's own repair wasn't taken: {hidden(wrong)}\n\nThis is what it wanted to change:\n\n```diff\n{change}\n```"
            else:
                commit = self.deliver(pull.branch, pull.sha)
                self.vouch(commit)
                flow.comment("pr", pull.number, f"The reviewer made a small repair itself, in {commit}.\n\n{self.small_print()}\n\n{flow.TIDIED}")
                flow.publish_review(pull, notes, repaired=commit)
                flow.mark(commit, name, "success", "Good, after a small repair by the reviewer")
                return self.done("passed")
        flow.publish_review(pull, notes, wrong)
        if wrong:
            self.send_back(name, wrong)
        else:
            flow.mark(pull.sha, name, "success", "Nothing wrong")
        self.done("sent back" if wrong else "passed", wrong)

    # --- telling and recording

    def plainly(self, text=""):
        """What the agent said, with what it asks in words and not as JSON."""
        return asking.told(*asking.split(text or self.answer))

    def small_print(self):
        seconds = round(time.time() - self.started)
        return (f"<sub>{summary({**self.record, 'seconds': seconds, 'turns': self.turns, 'cost_usd': sum(t.get('cost_usd', 0) for t in self.turns)})}. "
                f"What the agent was told and what it answered: `{self.record['folder']}` on the branch `{records.BRANCH}`.</sub>")

    def done(self, outcome, why=""):
        for key in ("tokens_in", "tokens_cached", "tokens_out", "cost_usd"):
            if any(key in t for t in self.turns):
                self.record[key] = round(sum(t.get(key, 0) for t in self.turns), 4)
        self.record.update(outcome=outcome, seconds=round(time.time() - self.started), turns=self.turns, checks=self.checks, said=self.plainly(why)[:4000],
                           landed=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        self.record["phases"] = phases.of_run(self.record["seconds"], self.turns, self.checks, self.landing)
        if outcome == "landed":
            total, own = self.record["total"], self.record["phases"]
            total["seconds"] += self.record["seconds"]
            total["phases"] = {k: round(total["phases"].get(k, 0) + own.get(k, 0), 1) for k in {**total["phases"], **own}}
        if outcome != "done" or self.answer:
            records.add({"runs": [self.record]}, {f"{self.record['folder']}/{name}": text for name, text in self.texts.items()})
        self.say(f"{outcome}. {summary(self.record)}")
        said, found = asking.split(re.split(r"^## +Couldn['’]t update ", self.answer, flags=re.M)[0])  # update-dependencies makes issues of those itself
        need = re.search(r"^\W*Needs a person:[\s*_]*(.+)", said, re.M | re.S)  # not \W after the colon: it would eat the dashes a key starts with
        if (need or found) and not self.item:
            text = need[1].strip() if need else ""
            title = f"{self.asks}{(text or found[0]['name']).splitlines()[0][:120]}"
            if title not in [i["title"] for i in flow.titled(title)]:
                url = flow.ask(title, asking.page(text, found, pictures=self.pictures()))
                tell(f"*The {self.name} agent needs you:* {asking.told(text, found)}\n{url}")

    def tell_issue(self, text, number):
        flow.comment("issue", number, f"{text.strip()}{self.pictures()}\n\n{self.small_print()}")

    def stuck(self, stuck):
        """Says so where it is seen: to the person who asked, or for what is nobody's fault, only in the result."""
        kind, details = self.setup["when"], ""
        if isinstance(stuck, Asks):
            why, details, found = hidden(stuck.why), hidden(stuck.details), stuck.decisions
        else:
            why, found = asking.split(str(stuck))
        short = asking.told(why, found) if found or not details else f"{why}\n\n{details}"
        if not self.again and self.item and kind == "issue":
            target, where = self.item, "issue"
            why = f"**This didn't land.**\n\n{why}"
        elif self.pull and kind == "failed":
            target, where = self.pull, "pr"
        else:
            target = None
        if target:
            login = self.item.asker
            if login:
                why += f"\n\n@{login} please reply here so work can resume."
            question = asking.page(why, found, details, self.pictures())
            flow.comment(where, target.number, f"{question}\n\n{self.small_print()}\n\n{flow.WAITING}")
            flow.assign(target.number, login)
            flow.flag_question(target, True)
            tell(f"*#{target.number} {hidden(target.title)}* needs you: {short[:1500]}\n{target.url}")
        elif self.pull:
            early = kind == "merged" and self.pull.state == "OPEN"
            flow.mark(self.pull.sha, self.name + (flow.FIRST if early else ""), "error", short)
        elif self.by_itself and not flow.titled(self.cant, "open"):
            again = "It tries again when it is due, and this is closed when that works."
            url = flow.ask(self.cant, asking.page(f"{why}\n\n{again}", found, pictures=self.pictures(), end="If the potager should change something, say so in a comment."))
            tell(f"*{self.cant}:* {short[:1500]}\n{url}")

    def works_again(self):
        """Closes the issue that said it couldn't do its job."""
        before = [r for r in records.runs() if r["agent"] == self.name and not r.get("trial") and r["run"] != self.id]
        if self.by_itself and before and before[-1]["outcome"] == "stuck":
            for issue in flow.titled(self.cant, "open"):
                flow.comment("issue", issue["number"], "It works again.")
                gh("issue", "close", str(issue["number"]))

    def pictures(self):
        """What the agent made to look at, ready to go under what it says. GitHub takes uploads from a person, and answers 404 to an
        app, so they are kept with the records and shown from there. Not being able to show them is no reason to stop."""
        if self.shown is None:
            self.shown, folder = "", getattr(self, "place", self.dir) / ".git/show"
            if folder.resolve() != folder:  # an agent led it somewhere else
                return ""
            found = [p for p in sorted(folder.glob("*")) if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4") and p.is_file() and not p.is_symlink()]
            found = [p for p in found if p.stat().st_mtime > self.started and p.stat().st_size <= PICTURE][:PICTURES]
            kept, shown = {}, []
            for n, path in enumerate(found, 1):
                file, name = f"shown-{n}{path.suffix.lower()}", hidden(re.sub(r"[\W_]+", " ", path.stem).strip())
                kept[f"{self.record['folder']}/{file}"] = Path(shutil.copy(path, self.dir / file))
                shown.append(f"{'' if path.suffix.lower() == '.mp4' else '!'}[{name}]({SERVER}/{app().repository}/raw/{records.BRANCH}/{self.record['folder']}/{file})")
            if kept:
                try:
                    records.add({}, kept)
                    self.shown = "\n\n" + "\n\n".join(shown)
                except Stuck as error:
                    self.say(f"the pictures couldn't be kept: {error}")
                    self.shown = f"\n\n(It made pictures, but they couldn't be put here. They are on {MACHINE}, in `{self.dir}`.)"
        return self.shown

    def execute(self):
        for number in (signal.SIGTERM, signal.SIGINT):
            signal.signal(number, lambda *_: sys.exit("stopped"))
        try:
            try:
                self.work()
            except SystemExit as done:
                if done.code == NOTHING:
                    self.works_again()
                raise
            self.works_again()
            return 0
        except Stuck as stuck:
            print(hidden(str(stuck)), file=sys.stderr)
            if not self.item and self.number:  # it didn't get as far as knowing what this is about
                return 1
            self.done("stuck", str(stuck))
            self.stuck(stuck)
            return 1
        finally:
            self.close()


def plain(text):
    """What was said, without the small print and what only the potager reads."""
    return re.sub(r"<!--.*?-->|<sub>.*?</sub>|<details>.*?</details>", "", text or "", flags=re.S).strip()


def quoted(text):
    return "\n".join(f"> {line}" for line in text.splitlines())


def sent_back(name, commit):
    return f"<!-- potager: sent back {name} {commit} -->"


def last_json(text):
    """The last JSON object in an answer."""
    return next((value for value, _, _ in reversed([*objects(text)])), None)


def summary(record):
    minutes, seconds = divmod(record["seconds"], 60)
    cost = f", ${record['cost_usd']:.2f}" if record.get("cost_usd") else ""
    turns = f", {len(record['turns'])} turn{'s' * (len(record['turns']) != 1)}" if record.get("turns") else ""
    return f"{record['agent']}: {minutes}m {seconds}s{turns}{cost}"
