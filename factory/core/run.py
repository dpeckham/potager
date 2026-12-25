"""One run of one agent: its `before` script, the agent, its `after` script, the check, landing, and the record of it all."""
import hashlib
import json
import re
import shutil
import signal
import subprocess
import sys
import time

from . import phases, records, trials
from .basics import BASE, HERE, MACHINE, NOTHING, OURS, PROJECT, Stuck, agents, as_app, base, dumps, gh, out, refresh, settings, sha, tell
from .work import Work, with_pictures


FACTORY = r"\.factory/|\.agents/|\.claude/|\.github/|AGENTS\.md|CLAUDE\.md"  # what a request about the factory may change


def shared(name):
    return (HERE / "agents/_shared" / f"{name}.md").read_text().strip()


class Run(Work):
    """`again` is the record of a finished build to do once more with a trial's setup. Its work is compared, and never lands."""

    def __init__(self, name, number=None, trial=None, again=None):
        self.folder = HERE / "agents" / name
        if name not in agents():
            raise Stuck(f"there is no agent called {name}. There are: {', '.join(agents())}")
        super().__init__(name)
        self.name, self.number, self.trial, self.again, self.item = name, number, trial, again, None
        self.setup, self.prompt, mark = self.told(name, trial)
        self.record = {"run": self.id, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "agent": name, "machine": MACHINE, "folder": f"days/{records.today()}/{self.id}",
                       "tool": self.setup.get("tool", ""), "model": self.setup.get("model", ""),
                       "setup": mark,
                       "factory": out(["git", "log", "-1", "--format=%h", "--", ".factory"], PROJECT)}

    @staticmethod
    def told(name, trial=None):
        """An agent's settings and prompt, with a trial's in their place, and a mark that changes when either does."""
        setup = {**agents()[name], **(trials.change(trial) if trial else {})}
        prompt = next((p for p in (HERE / "trials" / (trial or "-") / "prompt.md", HERE / "agents" / name / "prompt.md") if p.is_file()), None)
        text = prompt.read_text().strip() if prompt else ""
        rules = dumps(settings().get("deny", []))
        return setup, text, hashlib.sha256((dumps(setup) + text + shared("every-agent") + rules).encode()).hexdigest()[:10]

    def script(self, name, *args):
        """One of the agent's own scripts. It is the project's, not something an agent just wrote, so it can use the factory's login.

        The checkout is in FACTORY_PLACE. It doesn't start there, for the reason that `call` gives."""
        path = self.folder / name
        if not path.is_file():
            return None
        env = {**as_app(), "FACTORY_RUN_DIR": str(self.dir), "FACTORY_PLACE": str(getattr(self, "place", "")), "FACTORY_AGENT": self.name}
        self.child = subprocess.Popen([str(path), *args], cwd=PROJECT, env=env, text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, start_new_session=True)
        said, wrong = self.child.communicate()
        code, self.child = self.child.returncode, None
        if code == NOTHING:
            self.say(said.strip() or "nothing to do")
            raise SystemExit(NOTHING)
        if code:
            raise Stuck(f"{self.name}/{name} failed: {(wrong or said).strip()[-1500:]}")
        return said.strip()

    # --- what is asked

    def request(self):
        """An issue or a pull request, with its conversation and its pictures."""
        self.is_pull = gh("pr", "view", str(self.number), "--json", "number", check=False).returncode == 0
        kind, fields = ("pr", ",headRefName") if self.is_pull else ("issue", "")
        self.item = json.loads(gh(kind, "view", str(self.number), "--json", "title,body,comments,url,state,createdAt" + fields))
        if self.item["state"] != "OPEN":
            raise SystemExit(f"#{self.number} is {self.item['state'].lower()}, so there is nothing to do")
        self.record.update(number=self.number, title=self.item["title"], url=self.item["url"], asked=self.item["createdAt"])
        text = f"# {self.item['title']} (#{self.number})\n\n{self.item['body'] or ''}"
        for comment in self.item["comments"]:
            text += f"\n\n## {'The factory' if OURS in comment['body'] else comment['author']['login']} said\n\n{comment['body'].split('<details>')[0].strip()}"
        return with_pictures(text, self.dir / "pictures")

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
        return "\n\n".join(p for p in (where, extra) if p)

    # --- the work

    def work(self):
        refresh()
        if self.again:
            asked, start, self.item = self.again["asked_text"], self.again["start"], {"title": self.again["title"]}
            self.record.update({k: self.again[k] for k in ("number", "title", "url") if k in self.again}, trial=self.trial, again=self.again["run"])
            self.is_pull = False
            self.claim(f"trial-{self.trial}-{self.again['number']}")
        elif self.setup["when"] == "issue":
            asked = self.request()
            start = f"refs/pull/{self.number}" if self.is_pull else BASE
            self.claim(self.number)
        else:
            self.claim(self.name)
            asked, start = None, BASE
        if asked is not None:
            self.say(f"#{self.number or self.again['number']}: {self.item['title']}")
        if (self.folder / "run").is_file():  # a job for a script alone
            self.answer = self.script("run") or ""
            return self.done("done")
        if asked is None:
            asked = self.errand()
            self.record["looked"] = sha(BASE)
        self.texts["asked.md"] = asked
        self.checkout(start, alone=bool(self.again))
        self.record["start"] = self.start
        rules = shared("every-agent") if self.item else shared("scheduled-agents") + "\n" + shared("every-agent")
        built = self.item and self.is_pull
        if not built:
            self.agent(self.setup, f"{self.prompt}\n\n{rules}\n\n---\n\n{asked}\n")
            did = self.script("after")
            if did and self.git("status", "--porcelain"):
                self.git("add", "-A")
                self.git("commit", "-qm", did)
        first = self.answer
        if not built and self.git("rev-parse", "HEAD") == self.start and not self.git("status", "--porcelain"):
            if self.item:
                raise Stuck(first or "the agent changed nothing, and didn't say why")
            return self.done("nothing")
        only = self.setup.get("changes", "")
        if self.item and self.item["title"].lower().startswith("factory:"):
            only = FACTORY
        while True:
            wrong = self.problem(only)
            if not wrong:
                self.record["first_try"] = len(self.turns) <= 1
                if self.again:
                    self.answer = first
                    return self.done("compared")
                commit = self.land(self.message(first))
                if commit:
                    break
                self.say(f"{base()} moved on meanwhile, so it is checked again")
                continue
            self.say("not right yet: " + wrong.splitlines()[0])
            before = self.git("rev-parse", "HEAD")
            self.agent(self.setup, f"{shared('sent-back')}\n\n{wrong}\n\n{rules}\n\n---\n\nWhat was asked for:\n\n{asked}\n")
            if self.git("rev-parse", "HEAD") == before:  # it has nothing more to try, so going round again won't help
                raise Stuck(f"{self.answer}\n\nWhat is still wrong: {wrong}")
        self.answer = first or self.answer
        self.record["commit"] = commit
        self.done("landed")

    def message(self, answer):
        """What it says in the history of the base branch."""
        if self.item:
            title = f"{self.item['title']} (#{self.number})"
        else:
            title = f"{self.name}: " + (re.sub(r"[*#`]", "", answer.splitlines()[0]).strip().rstrip(".") if answer else "work")
        return f"{title}\n\n{answer}\n\nAgent: {self.name}\nRun: {self.id}"

    # --- telling and recording

    def done(self, outcome, why=""):
        for key in ("tokens_in", "tokens_cached", "tokens_out", "cost_usd"):
            if any(key in t for t in self.turns):
                self.record[key] = round(sum(t.get(key, 0) for t in self.turns), 4)
        self.record.update(outcome=outcome, seconds=round(time.time() - self.started), turns=self.turns, checks=self.checks, said=(why or self.answer)[:4000],
                           landed=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        self.record["phases"] = phases.of_run(self.record["seconds"], self.turns, self.checks, self.landing)
        if outcome != "done" or self.answer:
            records.add({"runs": [self.record]}, {f"{self.record['folder']}/{name}": text for name, text in self.texts.items()})
        took = summary(self.record)
        self.say(f"{outcome}. {took}")
        if self.item and not self.again:
            self.reply(outcome, why, took)
        need = re.search(r"^\W*Needs a person:\W*(.+)", self.answer, re.M | re.S)
        if need and not self.item:
            text = need[1].strip()
            url = gh("issue", "create", "--title", f"{self.name} asks: {text.splitlines()[0][:120]}", "--body", f"{text}\n\nAnswer in a comment, and the factory goes on.\n\n{OURS}")
            tell(f"*The {self.name} agent needs you:* {text}\n{url}")

    def reply(self, outcome, why, took):
        kind, number = "pr" if self.is_pull else "issue", str(self.number)
        body = f"{self.answer}\n\nLanded on `{base()}` in {self.record['commit']}." if outcome == "landed" else f"**This didn't land.**\n\n{why}"
        body = f"{body.strip()}\n\n<sub>{took}. What the agent was told and what it answered: `{self.record['folder']}` on the branch `{records.BRANCH}`.</sub>\n\n{OURS}"
        shown = [a for p in self.pictures() for a in ("--attach", str(p))]
        if not shown or gh(kind, "comment", number, "--body", body, *shown, check=False).returncode:
            if shown:  # GitHub lets only some apps upload
                self.say(f"the pictures couldn't be added to #{number}. They are in {self.dir}")
                body = body.replace("\n\n<sub>", f"\n\n(It made pictures, but GitHub didn't take them from this app. They are on {MACHINE}, in `{self.dir}`.)\n\n<sub>", 1)
            gh(kind, "comment", number, "--body", body)
        if outcome == "landed" and not self.is_pull:  # GitHub marks a pull request merged by itself, once its commits are in the base
            gh("issue", "close", number)
        if outcome == "stuck":
            tell(f"*#{number} {self.item['title']}* needs you: {why[:1500]}\n{self.item['url']}")

    def pictures(self):
        """The ones the agent made of its work. It keeps them out of the commits."""
        shown = getattr(self, "place", self.dir) / ".git/show"
        if shown.resolve() != shown:  # an agent led it somewhere else
            return []
        found = [p for p in sorted(shown.glob("*")) if p.suffix in (".png", ".jpg", ".gif", ".webp", ".mp4") and p.is_file() and not p.is_symlink()]
        return [shutil.copy(p, self.dir) for p in found if p.stat().st_mtime > self.started]

    def execute(self):
        for number in (signal.SIGTERM, signal.SIGINT):
            signal.signal(number, lambda *_: sys.exit("stopped"))
        try:
            self.work()
            return 0
        except Stuck as stuck:
            print(stuck, file=sys.stderr)
            if "run" not in self.record or (not self.item and self.setup["when"] == "issue"):
                return 1
            self.done("stuck", str(stuck))
            return 1
        finally:
            self.close()


def summary(record):
    minutes, seconds = divmod(record["seconds"], 60)
    cost = f", ${record['cost_usd']:.2f}" if record.get("cost_usd") else ""
    turns = f", {len(record['turns'])} turn{'s' * (len(record['turns']) != 1)}" if record.get("turns") else ""
    return f"{record['agent']}: {minutes}m {seconds}s{turns}{cost}"
