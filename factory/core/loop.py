"""`factory` with no arguments: looks for work and starts each agent when it is due, until it is stopped.

It keeps nothing in memory that matters: what is due follows from git, GitHub and the records, so any number of machines can do this at once.
What issues and pull requests need next is in flow.py. Here it is only decided what to start now.
"""
import datetime
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
import uuid

from . import flow, outdated, records
from .basics import BASE, HERE, LOCAL, MACHINE, NOTHING, PROJECT, TAKEN, Stuck, agents, as_app, base, last, lock, machine, mirror, not_here, out, refresh, sha, tell, working, targeting, targets
from .github import Away, Refused

UNITS = {"m": 60, "h": 3600, "d": 86400, "w": 604800}


AGAIN = 300  # seconds before a job is started again when nothing about it changed
PERMITTED = 3600  # seconds between looks at what the apps may do, when they lack nothing
WENT_BACK = "The factory goes back to before"
HELD = "FACTORY_LOCK"  # how a factory that reloads hands the lock it holds to its new self
STOPS = (signal.SIGTERM, signal.SIGINT)


# Which missing permissions `notify` was sent about, so that each is sent once, however often the factory starts.
TOLD = LOCAL / "told-lacking.json"

# What the factory that runs here is doing, and what a person asked it to run. The queue is emptied, so it is where no build can have a folder.
STATE, ASKED = LOCAL / "loop.json", LOCAL / "loop" / "asked"


def inherited(path):
    """The descriptor of the lock that a factory which reloads left open for this one, or None.

    Anyone can set the variable, so it counts only when the descriptor really is that file. The lock is still taken on it afterwards."""
    try:
        number = int(os.environ.pop(HELD, ""))
        return number if os.path.samestat(os.fstat(number), path.stat()) else None
    except (ValueError, OverflowError, OSError):
        return None


def scheduled(when):
    """Does an agent with this `when` run by the clock?"""
    return when[-1:] in UNITS and when[:-1].replace(".", "", 1).isdigit()


def last_start(name, runs, previous):
    return max([datetime.datetime.fromisoformat(r["at"]).timestamp() for r in runs if r["agent"] == name] + [previous[1]])


def due_at(name, when, runs, started):
    """(the last time a scheduled agent started, or 0, and when it is due again), in seconds since 1970."""
    last = last_start(name, runs, started.get(name, ("", 0)))
    return last, last + float(when[:-1]) * UNITS[when[-1]]


def schedule_key(name, repo):
    return f"{name}@{repo}" if repo else name


def target(what):
    return what[2] if len(what) == 3 and what[1] == "--repo" else ""


def key(what):
    return schedule_key(what[0], target(what))


def is_due(what, when, started, head):
    previous = started.get(key(what), ("", 0))
    if when == "main":
        return previous[0] != head
    name = what[0]
    return time.time() >= due_at(name, when, records.runs(), {name: previous})[1]


def live():
    """What the factory that runs here says it is doing, as `Loop.state` has it. Nothing, when none runs."""
    try:
        state = json.loads(STATE.read_text())
    except (OSError, ValueError):
        return None
    return state if working(state["pid"]) else None


def asked():
    """The agents a person asked to run now, which haven't started yet."""
    def clicked(path):
        try:
            return path.stat().st_mtime
        except FileNotFoundError:  # it started just now
            return 0
    return sorted(ASKED.iterdir(), key=clicked) if ASKED.is_dir() else []


def ask_to_run(name):
    """The factory starts it in the next slot that is free."""
    ASKED.mkdir(parents=True, exist_ok=True)
    (ASKED / name).touch()


class Loop:
    def __init__(self):
        self.running, self.started, self.tried, self.crashes, self.stopping, self.page = {}, {}, {}, 0, False, None
        self.requests = {}
        mine = LOCAL / "machine-id"  # tells this machine from another one that has the same name
        if not mine.is_file():
            LOCAL.mkdir(exist_ok=True)
            mine.write_text(uuid.uuid4().hex)
        self.id = mine.read_text()
        self.code, self.commit = outdated.version(), outdated.head()  # of the factory in memory
        self.seen, self.reload, self.told = self.code, False, None  # the newest one that was looked at
        self.unread = ""  # why it isn't known which issues are drafts
        self.hurdles, self.unpulled = [], []  # why that one can't take over, and why what is new can't be pulled
        self.lacking, self.compared, self.warned = None, 0, ""  # what `flow.lacking` found, or None when GitHub didn't say; when; and what was printed

    def start(self, *what):
        log = LOCAL / "loop" / ("-".join(what).replace("/", "+") + ".log")
        log.parent.mkdir(exist_ok=True)
        with open(log, "a") as f:
            self.running[what] = subprocess.Popen(["nice", sys.executable, str(HERE / "factory"), "run", *what], cwd=PROJECT, stdout=f, stderr=f, start_new_session=True)
        print(f"{time.strftime('%H:%M')} started {' '.join(what)}; follow it in {log}", flush=True)

    def state(self):
        return {"pid": os.getpid(), "running": [what[0] for what in self.running], "started": self.started, "commit": self.commit, "reload": self.reload,
                "hurdles": self.hurdles, "unpulled": self.unpulled, "lacking": self.lacking or []}

    def save(self):
        """For the dashboard, which is a process of its own."""
        new = STATE.with_suffix(".new")
        new.write_text(json.dumps(self.state()))
        new.replace(STATE)

    def finished(self):
        """Clears away what is done. Returns whether anything was, because then there may be something new to do."""
        before = len(self.running)
        for what, process in list(self.running.items()):
            code = process.poll()
            if code is not None:
                del self.running[what]
                if code == TAKEN:  # another machine was first. For some jobs, such as measuring, it is this one's turn afterwards
                    self.started.pop(key(what), None)
                elif code != NOTHING:
                    print(f"{time.strftime('%H:%M')} finished {' '.join(what)}", flush=True)
                self.crashes = self.crashes + 1 if code not in (0, 1, NOTHING, TAKEN) else 0
        if self.crashes >= 3:
            self.go_back()
        return len(self.running) < before

    def go_back(self):
        """Three runs in a row that didn't even start: the factory itself is broken. The last change to it comes out, without asking an agent.

        It goes straight to the end of the way, since what checks a pull request may be what broke. What comes back was checked when it landed."""
        self.crashes = 0
        refresh()
        broken = mirror("rev-list", "-1", "--first-parent", BASE, "--", ".factory")
        before = sha(f"{broken}^1")
        parts = [c for c in (broken, sha(f"{broken}^2")) if c]  # a person who merged it can have called that something else
        if not before or WENT_BACK in mirror("log", "--no-walk", "--format=%B", *parts):  # another machine was first, and going back twice brings it in again
            return
        with lock("mirror"):
            tree = mirror("ls-tree", BASE).splitlines()
            old = mirror("ls-tree", before, ".factory")
            new = mirror("mktree", feed="\n".join([line for line in tree if not line.endswith("\t.factory")] + [old]) + "\n")
            title, branch = f"{WENT_BACK} {broken[:12]}, because it stopped working", f"factory/go-back-{broken[:12]}"
            commit = mirror("commit-tree", new, "-p", BASE, "-m", title)
        if mirror("push", "-q", f"--force-with-lease=refs/heads/{branch}:", "origin", f"{commit}:refs/heads/{branch}", check=False).returncode:
            return  # another machine is doing it
        for name in flow.of_kind("pull"):
            flow.mark(commit, name, "success", "What it goes back to was checked before")
        pull = flow.one(flow.propose(branch, title, f"Three runs in a row on {MACHINE} didn't even start."))
        flow.approve(pull)
        landed, why = flow.merge(pull, title, "")
        mirror("push", "-q", "origin", f":refs/heads/{branch}", check=False) if landed else None
        tell(f"The factory stopped working after {broken[:12]}, so " + ("it went back to the version before that." if landed else f"it has to go back to the version before that, but GitHub doesn't merge it: {why}\n{pull.url}"))

    def compare(self):
        """Warns when an app lacks a permission. The factory goes on, since this project may not need it yet."""
        if self.lacking == [] and time.time() - self.compared < PERMITTED:
            return
        self.compared = time.time()
        try:
            self.lacking = flow.lacking(again=True)
        except (Stuck, Refused):  # it can't be told now, so nothing is said to be missing. The next look asks again
            self.lacking = None
            return
        said = flow.lacking_as_text(self.lacking)
        if said != self.warned:
            print(said or "the factory's apps have the permissions they need now", flush=True)
            self.warned = said
        self.tell_lacking(said)

    def tell_lacking(self, said):
        """Sends the warning with `notify`, if something is missing that wasn't when it was last sent."""
        now = sorted(f"{one['app']}: {permission}" for one in self.lacking for permission in one["missing"])
        try:
            told = json.loads(TOLD.read_text())
        except (OSError, ValueError):
            told = []
        if now == told:
            return
        TOLD.write_text(json.dumps(now))  # before it is sent: one that can't be sent isn't tried over and over
        if set(now) - set(told):
            try:
                tell(said)
            except OSError as error:
                print(f"couldn't reach anybody: {error}", flush=True)

    def look(self):
        refresh()
        self.newest()
        self.save()  # what comes next can fail, and the dashboard has to know this all the same
        self.say_outdated()
        flow.announce()
        flow.report([" ".join(what) for what in self.running], self.id)
        known, am, most = agents(), {*machine().get("is", [])}, machine().get("at_once", 2)
        if self.reload or any(known.get(what[0], {}).get("alone") for what in self.running):
            return
        now = flow.now()
        if now.unread and now.unread != self.unread:
            print(now.unread, flush=True)
        self.unread = now.unread
        quick = lambda what: known[what[0]]["when"] in ("ready", "pull")
        waiting = flow.jobs(now, am)  # people first, then what needs the machine to itself
        afterwards = flow.unreviewed(now, am)
        wanted = []  # what a person pressed Run now for goes before everything, and waits for a slot like everything
        idle = not_here()
        claims, heads = {"": now.claims}, {"": sha(BASE)}
        for path in asked():
            setup = known.get(path.name)
            if setup and scheduled(setup["when"]) and flow.runs_on(setup, am):
                self.requests.setdefault(path.name, set(targets(path.name, setup)))
            else:
                path.unlink(missing_ok=True)
        for name, setup in sorted(known.items(), key=lambda a: not a[1].get("alone")):
            when = setup["when"]
            if name in idle or when in ("issue", "pull", "failed", "ready", "merged") or not flow.runs_on(setup, am):
                continue
            for repo in targets(name, setup):
                # Even this repo needs an explicit target, or the CLI would run the whole list again.
                what = (name, "--repo", repo) if setup.get("repo") else (name,)
                requested = repo in self.requests.get(name, ())
                if what in self.running:
                    continue
                if repo and not requested and scheduled(when):
                    # A daily caretaker needn't fetch every target every thirty seconds.
                    if time.time() < due_at(key(what), when, [], self.started)[1]:
                        continue
                with targeting(repo):
                    try:
                        if repo not in heads:
                            refresh()
                            branches = flow.branches()
                            pulls = flow.everybodys("pr", "open", "headRefName,isCrossRepository", "--limit", "1000") if branches else []
                            claims[repo] = flow.claims(flow.proposed(pulls), heads=branches)
                            heads[repo] = sha(BASE)
                        if not requested and not is_due(what, when, self.started, heads[repo]):
                            continue
                    except Stuck as error:
                        print(f"{name} in {repo or PROJECT.name}: {error}", flush=True)
                        continue
                if requested:
                    wanted.append((what, None))
                else:
                    if not setup.get("alone"):
                        waiting, afterwards = waiting + afterwards, []
                    waiting.append((what, None))
        for what, why in wanted + waiting + afterwards:
            # What only checks or merges is almost done and somebody waits for it, so there is always room for one of those beside long builds.
            if len(self.running) >= most + quick(what) or quick(what) and len(self.running) >= most and any(quick(w) for w in self.running):
                continue
            job = flow.job(what)
            if claims[target(what)].blocker(job) or any(target(other) == target(what) and job.conflicts(flow.job(other)) for other in self.running):
                continue
            tried = self.tried.get(what)
            if why is not None and tried and tried[0] == why and time.time() - tried[1] < AGAIN:
                continue
            alone = known[what[0]].get("alone")  # it needs the machine to itself, so what runs is finished first and nothing new starts
            if alone and self.running:
                break
            self.started[key(what)], self.tried[what] = (heads[target(what)], time.time()), (why, time.time())
            self.start(*what)
            self.save()  # before the request goes, so that the dashboard never sees neither
            if what[0] in self.requests:
                self.requests[what[0]].discard(target(what))
                if not self.requests[what[0]]:
                    del self.requests[what[0]]
                    (ASKED / what[0]).unlink(missing_ok=True)
            if alone:
                break

    def show(self):
        """The dashboard is up for as long as the factory is, in a process of its own."""
        if self.page:
            self.page.terminate()
            self.page.wait()
        self.page = subprocess.Popen([sys.executable, str(HERE / "factory"), "dashboard", "--quiet"], cwd=PROJECT, start_new_session=True)

    def say_outdated(self):
        said = outdated.notice(self.state())
        if said and said != self.told:
            print(outdated.as_text(said), flush=True)
        self.told = said

    def newest(self):
        """The factory itself changes on the base branch too. This folder follows it, unless somebody is working in it."""
        checked, self.reload = self.reload, False  # it stays off when somebody is at work here, or when that can't be told
        self.hurdles, self.unpulled = [], []
        if outdated.in_use():
            return
        pulled = out(["git", "pull", "-q", "--ff-only", "origin", base()], PROJECT, as_app(), check=False)
        new = outdated.version()
        if new == self.code:
            self.commit, self.seen = outdated.head(), new
        else:
            if new != self.seen or not checked:  # one that couldn't take over is tried again, since the cause can be on this machine
                self.seen, self.hurdles = new, self.cannot_start()
            self.reload = not self.hurdles
        if pulled.returncode:
            self.unpulled = [outdated.reason(f"What is new can't be pulled: {last(pulled.stderr or pulled.stdout, 500)}", "Once that is solved, this works:", f"git pull --ff-only origin {base()}")]

    def cannot_start(self):
        """Why the factory in this folder can't take over from this one. Nothing, when it can."""
        # One that can't even start would leave nothing running, and nothing to take the change out again.
        tried = out([sys.executable, HERE / "factory", "agents", "--names"], PROJECT, check=False)
        if tried.returncode:
            return [outdated.reason(f"Each run uses the new one already, but as the factory that starts them the new one doesn't start, so the old one goes on: {last(tried.stderr or tried.stdout, 1500)}",
                                    f"Repair it on {base()}, or on this machine if the cause is here. This shows whether it starts:", f"{sys.executable} .factory/factory agents --names")]
        # An older loop, as going back can bring, has its queue in a folder that a build may have for itself. It deletes the files
        # there, and stops at a folder. What it runs is the new code all the same, since each run is a process of its own.
        if re.search(r'^STATE, ASKED = .*LOCAL / "asked"', (HERE / "core" / "loop.py").read_text(), re.M):
            return [outdated.reason("Each run uses the new one already, but it can't take over, because it is an older one that would delete what is in .factory/local/asked.",
                                    "It catches up when a newer one lands. To run this one all the same, stop the factory, move that folder away if it is there, and start it again.")]
        return []

    def may_reload(self):
        """Is what was checked still what is here? Somebody can have started to work in this folder since the last look."""
        if self.reload:
            try:
                self.reload = not outdated.in_use() and outdated.version() == self.seen
            except Stuck:  # it can't be told, such as with settings that are half written. The next look says why
                self.reload = False
        return self.reload

    def become_new(self, held):
        """Replaces this process with one that runs the new code. The number stays, and so does the lock, so no other factory can start in between."""
        self.page.terminate()
        self.page.wait()
        if HELD in (HERE / "core" / "loop.py").read_text():
            os.set_inheritable(held.fileno(), True)
            os.environ[HELD] = str(held.fileno())
        else:  # an older one, which going back can bring: it takes the lock itself, so this one lets go, and it doesn't know that stopping is held back
            for number in STOPS:
                signal.signal(number, signal.SIG_DFL)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, STOPS)
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, str(HERE / "factory")])

    def serve(self):
        path = LOCAL / "loop.lock"
        held = inherited(path)  # there is one when this is a reload
        with open(path if held is None else held, "w") as f:
            os.set_inheritable(f.fileno(), False)
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Stuck("the factory is already running here")
            for number in STOPS:
                signal.signal(number, lambda *_: setattr(self, "stopping", True))
            signal.pthread_sigmask(signal.SIG_UNBLOCK, STOPS)  # a reload holds them back until here
            if held is not None:
                self.started = (live() or {}).get("started", {})
                print("reloaded; the new factory runs now", flush=True)
            else:
                try:  # somebody just started it, so they can do something about what is wrong. A reload has nobody there, and goes on trying
                    wrong = flow.signs_in()
                except Stuck as stuck:
                    if not isinstance(stuck.__cause__, Away):
                        raise
                    wrong = ""  # that passes, and the first look says it
                if wrong:
                    raise Stuck(wrong)
                for old in asked():  # a click was for the factory that ran then
                    old.unlink(missing_ok=True)
            print(f"{PROJECT.name}: {', '.join(agents())}. Ctrl-C stops it.", flush=True)
            self.compare()  # at every start, and after a reload, since an update can need more than the old one did
            self.save()
            self.show()
            looked, said, wanted = 0, "", []
            while not self.stopping and (self.running or not self.may_reload()):
                if self.finished():
                    self.save()
                    looked = min(looked, time.time() - 27)  # what comes next needn't wait for the next look
                if wanted != (wanted := asked()):
                    looked = min(looked, time.time() - 30)
                if time.time() - looked > 30:
                    looked = time.time()
                    self.compare()
                    self.save()
                    try:
                        self.look()
                        self.save()
                        said = ""
                    except Stuck as stuck:  # GitHub can be away for a while; that passes
                        if str(stuck) != said:
                            said = str(stuck)
                            print(said, flush=True)
                time.sleep(1)
            signal.pthread_sigmask(signal.SIG_BLOCK, STOPS)
            if not self.stopping:
                self.become_new(f)
            for process in [*self.running.values(), self.page]:
                process.terminate()
            for process in [*self.running.values(), self.page]:
                process.wait()
            STATE.unlink(missing_ok=True)
        return 0
