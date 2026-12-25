"""`factory` with no arguments: looks for work and starts each agent when it is due, until it is stopped.

It keeps nothing in memory that matters: what is due follows from git, GitHub and the records, so any number of machines can do this at once.
What issues and pull requests need next is in flow.py. Here it is only decided what to start now.
"""
import datetime
import fcntl
import signal
import subprocess
import sys
import time
import uuid

from . import flow, records
from .basics import BASE, HERE, LOCAL, MACHINE, NOTHING, PROJECT, TAKEN, Stuck, agents, as_app, base, lock, machine, mirror, out, refresh, sha, tell

UNITS = {"m": 60, "h": 3600, "d": 86400, "w": 604800}


AGAIN = 300  # seconds before a job is started again when nothing about it changed
WENT_BACK = "The factory goes back to before"


def is_due(name, setup, started):
    when = setup["when"]
    if when == "main":
        return started.get(name, ("",))[0] != sha(BASE)
    last = max([datetime.datetime.fromisoformat(r["at"]).timestamp() for r in records.runs()
                if r["agent"] == name and (not setup.get("each") or r["machine"] == MACHINE)] + [started.get(name, ("", 0))[1]])
    return time.time() - last >= float(when[:-1]) * UNITS[when[-1]]


class Loop:
    def __init__(self):
        self.running, self.started, self.tried, self.crashes, self.stopping, self.page = {}, {}, {}, 0, False, None
        mine = LOCAL / "machine-id"  # tells this machine from another one that has the same name
        if not mine.is_file():
            LOCAL.mkdir(exist_ok=True)
            mine.write_text(uuid.uuid4().hex)
        self.id = mine.read_text()

    def start(self, *what):
        log = LOCAL / "loop" / f"{'-'.join(what)}.log"
        log.parent.mkdir(exist_ok=True)
        with open(log, "a") as f:
            self.running[what] = subprocess.Popen(["nice", sys.executable, str(HERE / "factory"), "run", *what], cwd=PROJECT, stdout=f, stderr=f, start_new_session=True)
        print(f"{time.strftime('%H:%M')} started {' '.join(what)}; follow it in {log}", flush=True)

    def finished(self):
        """Clears away what is done. Returns whether anything was, because then there may be something new to do."""
        before = len(self.running)
        for what, process in list(self.running.items()):
            code = process.poll()
            if code is not None:
                del self.running[what]
                if code == TAKEN:  # another machine was first. For some jobs, such as measuring, it is this one's turn afterwards
                    self.started.pop(what[0], None)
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
        if not before or WENT_BACK in mirror("log", "-2", "--format=%B", broken):  # another machine was first, and going back twice brings it in again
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

    def look(self):
        refresh()
        self.newest()
        flow.report([" ".join(what) for what in self.running], self.id)
        known, am, most = agents(), {*machine().get("is", [])}, machine().get("at_once", 2)
        if any(known.get(what[0], {}).get("alone") for what in self.running):
            return
        self.beside(known, am)
        busy = [what for what in self.running if not known.get(what[0], {}).get("each")]
        now = flow.now()
        quick = lambda what: known[what[0]]["when"] in ("ready", "pull")
        waiting = flow.jobs(now, am)  # people first, then what needs the machine to itself
        afterwards = flow.unreviewed(now, am)
        for name, setup in sorted(known.items(), key=lambda a: not a[1].get("alone")):
            here = not setup.get("on") or setup["on"] in am
            if setup["when"] not in ("issue", "pull", "failed", "ready", "merged") and here and not setup.get("each") and is_due(name, setup, self.started):
                if not setup.get("alone"):  # reviews go between measuring and the agents that look after something
                    waiting, afterwards = waiting + afterwards, []
                waiting.append(((name,), None))
        for what, why in waiting + afterwards:
            # What only checks or merges is almost done and somebody waits for it, so there is always room for one of those beside long builds.
            if len(busy) >= most + quick(what) or quick(what) and len(busy) >= most and any(quick(w) for w in busy):
                continue
            if what in self.running or flow.lock(what) in now.claims or flow.lock(what) in map(flow.lock, self.running):
                continue
            tried = self.tried.get(what)
            if why is not None and tried and tried[0] == why and time.time() - tried[1] < AGAIN:
                continue
            alone = known[what[0]].get("alone")  # it needs the machine to itself, so what runs is finished first and nothing new starts
            if alone and self.running:
                break
            self.started[what[0]], self.tried[what] = (sha(BASE), time.time()), (why, time.time())
            self.start(*what)
            busy.append(what)
            if alone:
                break

    def beside(self, known, am):
        """What every machine does for itself, such as clearing its disk. It doesn't wait for room, because it is needed most when there is none."""
        for name, setup in known.items():
            if setup.get("each") and (name,) not in self.running and (not setup.get("on") or setup["on"] in am) and is_due(name, setup, self.started):
                self.started[name] = (sha(BASE), time.time())
                self.start(name)

    def show(self):
        """The dashboard is up for as long as the factory is, in a process of its own."""
        if self.page:
            self.page.terminate()
            self.page.wait()
        self.page = subprocess.Popen([sys.executable, str(HERE / "factory"), "dashboard", "--quiet"], cwd=PROJECT, start_new_session=True)

    def newest(self):
        """The factory itself changes on the base branch too. This folder follows it, unless somebody is working in it."""
        if out(["git", "branch", "--show-current"], PROJECT) == base() and not out(["git", "status", "--porcelain", "--untracked-files=no"], PROJECT):
            before = out(["git", "rev-parse", "HEAD:.factory"], PROJECT)
            out(["git", "pull", "-q", "--ff-only", "origin", base()], PROJECT, as_app(), check=False)
            if out(["git", "rev-parse", "HEAD:.factory"], PROJECT) != before:
                print("the factory changed; the next runs use the new one", flush=True)
                self.show()

    def serve(self):
        with open(LOCAL / "loop.lock", "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Stuck("the factory is already running here")
            for number in (signal.SIGTERM, signal.SIGINT):
                signal.signal(number, lambda *_: setattr(self, "stopping", True))
            print(f"{PROJECT.name}: {', '.join(agents())}. Ctrl-C stops it.", flush=True)
            self.show()
            looked, said = 0, ""
            while not self.stopping:
                if self.finished():
                    looked = min(looked, time.time() - 27)  # what comes next needn't wait for the next look
                if time.time() - looked > 30:
                    looked = time.time()
                    try:
                        self.look()
                        said = ""
                    except Stuck as stuck:  # GitHub can be away for a while; that passes
                        if str(stuck) != said:
                            said = str(stuck)
                            print(said, flush=True)
                time.sleep(1)
            for process in [*self.running.values(), self.page]:
                process.terminate()
            for process in [*self.running.values(), self.page]:
                process.wait()
        return 0
