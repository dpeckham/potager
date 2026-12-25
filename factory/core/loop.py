"""`factory` with no arguments: looks for work and starts each agent when it is due, until it is stopped.

It keeps nothing in memory that matters: what is due follows from git, GitHub and the records, so any number of machines can do this at once.
"""
import datetime
import fcntl
import json
import signal
import subprocess
import sys
import time

from . import records
from .basics import BASE, HERE, LOCAL, NOTHING, OURS, PROJECT, Stuck, agents, as_app, base, gh, lock, machine, mirror, out, refresh, sha, tell

UNITS = {"m": 60, "h": 3600, "d": 86400, "w": 604800}


def asked():
    """The open issues and pull requests that wait for the factory: the last word on them is a person's."""
    found = []
    for kind in ("issue", "pr"):
        for item in json.loads(gh(kind, "list", "--state", "open", "--limit", "100000", "--json", "number,body,comments")):
            words = [item["body"] or "", *(c["body"] for c in item["comments"])]
            if OURS not in words[-1]:
                found.append(item["number"])
    return sorted(found)


def is_due(name, when, started):
    if when == "main":
        return started.get(name, ("",))[0] != sha(BASE)
    last = max([datetime.datetime.fromisoformat(r["at"]).timestamp() for r in records.runs() if r["agent"] == name] + [started.get(name, ("", 0))[1]])
    return time.time() - last >= float(when[:-1]) * UNITS[when[-1]]


class Loop:
    def __init__(self):
        self.running, self.started, self.crashes, self.stopping, self.page = {}, {}, 0, False, None

    def start(self, *what):
        log = LOCAL / "loop" / f"{'-'.join(what)}.log"
        log.parent.mkdir(exist_ok=True)
        with open(log, "a") as f:
            self.running[what] = subprocess.Popen(["nice", sys.executable, str(HERE / "factory"), "run", *what], cwd=PROJECT, stdout=f, stderr=f, start_new_session=True)
        print(f"{time.strftime('%H:%M')} started {' '.join(what)}; follow it in {log}", flush=True)

    def finished(self):
        for what, process in list(self.running.items()):
            code = process.poll()
            if code is not None:
                del self.running[what]
                if code != NOTHING:
                    print(f"{time.strftime('%H:%M')} finished {' '.join(what)}", flush=True)
                self.crashes = self.crashes + 1 if code not in (0, 1, NOTHING) else 0
        if self.crashes >= 3:
            self.go_back()

    def go_back(self):
        """Three runs in a row that didn't even start: the factory itself is broken. The last change to it comes out, without asking an agent."""
        self.crashes = 0
        broken = mirror("rev-list", "-1", "--first-parent", BASE, "--", ".factory")
        before = sha(f"{broken}^1")
        if not before:
            return
        with lock("mirror"):
            tree = mirror("ls-tree", BASE).splitlines()
            old = mirror("ls-tree", before, ".factory")
            new = mirror("mktree", feed="\n".join([line for line in tree if not line.endswith("\t.factory")] + [old]) + "\n")
            commit = mirror("commit-tree", new, "-p", BASE, "-m", f"The factory goes back to before {broken[:12]}, because it stopped working")
            mirror("push", "-q", "origin", f"{commit}:refs/heads/{base()}")
        tell(f"The factory stopped working after {broken[:12]}, so it went back to the version before that.")

    def look(self):
        refresh()
        self.newest()
        free = machine().get("at_once", 2) - len(self.running)
        am = {*machine().get("is", [])}
        known = agents()
        if any(known.get(what[0], {}).get("alone") for what in self.running):
            return
        waiting = [("build", str(n)) for n in asked()] if "build" in known else []
        for name, setup in sorted(known.items(), key=lambda a: not a[1].get("alone")):  # people first, then what needs the machine to itself
            here = not setup.get("on") or setup["on"] in am
            if setup["when"] != "issue" and here and (name,) not in self.running and is_due(name, setup["when"], self.started):
                waiting.append((name,))
        taken = {b.rsplit("/", 1)[1] for b in mirror("for-each-ref", "--format=%(refname)", "refs/remotes/origin/factory/").split()}
        for what in waiting:
            if free <= 0:
                break
            if what in self.running or what[-1] in taken:
                continue
            alone = known[what[0]].get("alone")  # it needs the machine to itself, so what runs is finished first and nothing new starts
            if alone and self.running:
                break
            self.started[what[0]] = (sha(BASE), time.time())
            self.start(*what)
            free = 0 if alone else free - 1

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
                self.finished()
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
