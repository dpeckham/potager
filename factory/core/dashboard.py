"""The page with the numbers. It keeps nothing: every number is worked out from git and the records each time it is opened.

The one thing a person can do on it is press Run now, which leaves a request for the factory that runs here."""
import contextlib
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import time
import urllib.parse
import webbrowser

from . import disk, flow, loop, phases, records, trials
from .basics import BASE, HERE, PROJECT, Stuck, agents, machine, mirror, refresh, settings, sha, web

PAGE = HERE / "core/dashboard.html"


WHEN = {"issue": ("when asked", "On new issue"), "pull": ("every pull request", "On pull request"), "failed": ("when one is sent back", "On sent back"),
        "ready": ("when every check passed", "On checks passed"), "merged": ("after merge", "After merge"), "main": ("when something lands", "On land")}


def gather():
    """`month` in a graph is every value of the last 30 days as it was seen. `day` and `week` are averages."""
    month = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(records.FULL)).strftime("%Y-%m-%dT%H:%M:%SZ")
    wanted = {p.name for p in loop.asked()}  # before what runs: one that starts in between is in the second
    state = loop.live()
    every, measured, releases, weights = records.runs(), records.measured(), records.releases(), settings().get("numbers", {})
    runs = [r for r in every if r["at"] >= month]
    by_commit = {r["commit"]: r for r in runs if r.get("commit")}
    try:
        now = flow.now()
    except Stuck:  # GitHub is away: the numbers are still worth showing
        now = None
    reviewed = {p.merged: all(p.result(name) == "success" for name in flow.reviewers()) for p in now.merged} if now else {}
    history = [line.split("\0") for line in mirror("log", "--first-parent", "--reverse", "--format=%H%x00%s", BASE).splitlines()]
    titles = dict(history)
    undone = set(re.findall(r"reverts commit ([0-9a-f]{40})", mirror("log", "--format=%b", BASE)))
    last = releases[-1] if releases else None
    order = [c for c, _ in history]
    after = order.index(last[1]) + 1 if last and last[1] in order else 0
    seen = {c for commits in measured.values() for c, _ in commits}
    newest = max((order.index(c) for c in seen), default=-1)
    changes = [{"commit": c, "title": title, "agent": records.maker(by_commit[c]) if c in by_commit else "", "reviewed": reviewed.get(c), "url": by_commit.get(c, {}).get("url", ""),
                "measured": n <= newest, "undone": c in undone} for n, (c, title) in enumerate(history) if n >= after]
    graphs = {}

    def graph(what):
        key = tuple(what.get(k, "") for k in ("of", "machine", "agent", "name"))
        return graphs.setdefault(key, {**{k: what.get(k, "") for k in ("of", "machine", "agent", "name", "unit", "better", "group")},
                                       "counts": weights.get(what["name"], "important"), "month": [], "day": [], "week": []})
    for r in records.numbers():
        if r["at"] >= month and r["commit"] in titles:
            what, value = next(records.values({"numbers": [r]}))
            graph(what)["month"].append({"at": r["at"], "title": titles[r["commit"]], "value": value})
    for r in runs:
        for what, value in records.values({"runs": [r]}):
            title = f"#{r['number']} {r['title']}" if r.get("title") else (r.get("said") or r["outcome"]).split("\n")[0][:100]
            graph(what)["month"].append({"at": r["landed"], "title": title, "value": round(value, 2)})
    disks = [r for r in records.disks() if r["at"] >= month]
    for r in disks:
        for what, value in records.values({"disk": [r]}):
            why = [f"{f['gb']:.1f} GB: {f['what']}" for f in r["found"] if what["name"] in ("bloat", f["cause"])][:3]
            graph(what)["month"].append({"at": r["at"], "title": "; ".join(why) or "Nothing was left", "value": round(value, 2)})
    for size in ("day", "week"):
        for date, row in records.averages(size):
            graph(row)[size].append({"at": date, "title": f"{size.title()} of {date}: the average of {row['n']}", "value": round(row["sum"] / row["n"], 2)})
    for new, old, verdict in records.compared():
        graphs[("number", new["machine"], "", new["name"])].update(verdict=verdict, was=old["value"])
    worse = [g for g in graphs.values() if g.get("verdict") == "worse"]
    full, head = settings()["project"].get("full_check"), sha(BASE)
    untested = head[:9] if full and records.untested(head, full) else ""
    return {"project": PROJECT.name, "board": board(now) if now else None, "repairs": repairs(runs, undone),
            "may_fix": any(s.get("may_fix") == "trivial" for s in agents().values()), "web": web(), "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
            "releases": [{"name": n, "commit": c, "at": at} for n, c, at in releases],
            "measured": [c for c in order if c in seen], "changes": changes[::-1], "graphs": list(graphs.values()), "advice": advise(worse, changes, seen, untested),
            "live": bool(state), "agents": [{**about(name, setup, runs, undone), **schedule(name, setup, every, state, wanted, now)} for name, setup in agents().items()],
            "delivered": sum(r["outcome"] == "landed" and bool(r.get("asked")) and not r.get("trial") for r in runs),
            "disk": bloat(disks), "trials": trials.running(), "finished": trials.finished(), "phases": phases.PHASES,
            "runs": [{**{k: r.get(k) for k in ("at", "agent", "folder", "title", "url", "outcome", "seconds", "cost_usd", "said", "trial", "commit", "phases", "checks", "pull", "tidied", "found", "disk")},
                      "turns": [{k: t.get(k) for k in ("seconds", "phases", "tokens_in", "tokens_cached", "tokens_out", "cost_usd")} for t in r.get("turns", [])]}
                     for r in runs[::-1]]}


def bloat(rows):
    """What was left on each machine, and by whom, so that it is clear what to repair. `rows` are days, oldest first."""
    who = {}
    for r in rows:
        for f in r["found"]:
            row = who.setdefault((r["machine"], f["cause"], f["agent"]), {"machine": r["machine"], "cause": disk.CAUSES[f["cause"]], "agent": f["agent"], "times": 0, "gb": 0, "last": ""})
            row.update(times=row["times"] + 1, gb=round(row["gb"] + f["gb"], 2), last=r["at"])
    return {"machines": list({r["machine"]: r for r in rows}.values()), "from": sorted(who.values(), key=lambda row: -row["gb"])}


def advise(worse, changes, seen, untested=""):
    """A suggestion with its reason. It never blocks a release. `untested` is the latest commit, if `full_check` hasn't passed on it."""
    advice = judged(worse, changes, seen)
    if untested:
        if advice["say"] == "Thumbs up":
            advice["say"] = "Can't tell yet"
        advice["why"] += f" `full_check` hasn't passed on the latest commit, {untested}, yet."
    return advice


def judged(worse, changes, seen):
    names = lambda rows: ", ".join(c["name"] for c in rows)
    critical, important = ([c for c in worse if c["counts"] == level] for level in ("critical", "important"))
    if not changes:
        return {"say": "Nothing to release", "why": "Nothing landed since the last release."}
    if not seen:
        return {"say": "Can't tell yet", "why": "Nothing has been measured."}
    if critical:
        return {"say": "Thumbs down", "why": f"Worse than the last release, and it counts as critical: {names(critical)}."}
    if important:
        return {"say": "Needs more thought", "why": f"Worse than the last release: {names(important)}."}
    if not changes[-1]["measured"]:
        return {"say": "Can't tell yet", "why": "Nothing that counts got worse so far, but the newest changes haven't been measured."}
    waiting = sum(c["reviewed"] is False for c in changes)
    if waiting:
        return {"say": "Can't tell yet", "why": f"Nothing that counts got worse, but {waiting} change{'s haven' if waiting > 1 else ' hasn'}'t been reviewed."}
    return {"say": "Thumbs up", "why": "Nothing that counts got worse since the last release."}


def board(now):
    """What a person wants to know about everything that is on its way, in the order they want to know it."""
    groups = {"you": [], "moving": [], "waiting": []}
    machines, need = flow.hosts(), lambda name: agents()[name].get("on")

    def add(group, item, say, by=""):
        groups[group].append({"number": item.number, "title": item.title, "url": item.url, "say": say, "machine": by})

    for pull in now.pulls:
        if pull.draft:
            continue
        stage = flow.stage(pull, now.issues)
        at = {name: now.claims.get(flow.lock((name, str(pull.number)))) for name in stage.jobs}
        busy = ", ".join(sorted({by for by in at.values() if by}))
        absent = [f"{name} needs {missing}" for name in stage.jobs if not at[name] and (missing := away(need(name), machines))]
        if absent and not busy:
            add("waiting", pull, f"{'; '.join(absent)}.")
        else:
            add(stage.group, pull, f"{stage.say}{', on ' + busy if busy else ''}.", busy)
    proposed = {p.issue for p in now.pulls}
    for item in now.issues.values():
        by = now.claims.get(flow.for_issue(item.number))
        if item.number in proposed:
            continue
        if by:
            silent = by in machines and machines[by]["old"] >= flow.AWAY
            add("waiting" if silent else "moving", item, f"It was being built on {by}, last seen {ago(machines[by]['old'])}. Delete the branch factory/{flow.for_issue(item.number)} to let another machine start again."
                if silent else f"Being built on {by}.", by)
        elif not item.wanted:
            add("you", item, "Its pull request was closed. Say what you would like instead, or close this too." if flow.BUILT in item.last else flow.question(item.last))
        else:
            absent = [a for a in (away(kind, machines) for kind in sorted({*item.needs, *(need(b) for b in flow.of_kind("issue") if need(b))})) if a]
            add("waiting" if absent else "moving", item, f"Building it needs {', and '.join(absent)}." if absent else "Next to be built.")
    names = {"you": "Needs you", "moving": "Moving", "waiting": "Waiting"}
    return [{"key": key, "name": names[key], "items": items} for key, items in groups.items()]


def ago(seconds):
    hours = seconds / 3600
    return f"{hours / 24:.0f} days ago" if hours >= 48 else f"{hours:.0f} hours ago" if hours >= 2 else f"{hours * 60:.0f} minutes ago"


def away(kind, machines):
    """What is missing, when no machine of a kind is there. Nothing, when there is one."""
    fits = {name: m["old"] for name, m in machines.items() if kind in m["is"]}
    if not kind or any(old < flow.AWAY for old in fits.values()):
        return ""
    if not fits:
        return f"a machine that is “{kind}”, and there is none"
    name = min(fits, key=fits.get)
    return f"{name}, last seen {ago(fits[name])}"


def repairs(runs, undone):
    """How small repairs by the reviewer itself work out, beside the other ways a pull request goes. Whether they are worth having is for a person to see."""
    ways = {"none": "Good as it was", "tidied": "Repaired by the reviewer", "fixed": "Sent back to be fixed"}
    rows = {way: {"way": name, "pulls": 0, "reviewed": 0, "problems": 0, "serious": 0, "undone": 0, "seconds": 0, "cost": 0} for way, name in ways.items()}
    looks = {r["pull"]: r for r in runs if r["outcome"] == "reviewed"}
    for r in runs:
        if r["outcome"] != "landed" or "total" not in r:
            continue
        done, look = r.get("repaired", []), looks.get(r["pull"], {})
        row = rows["fixed" if "fixed" in done else "tidied" if "tidied" in done else "none"]
        for key, value in (("pulls", 1), ("reviewed", bool(look)), ("problems", look.get("found", 0)), ("serious", look.get("serious", 0)),
                           ("undone", r["commit"] in undone), ("seconds", r["total"]["seconds"]), ("cost", r["total"].get("cost_usd", 0))):
            row[key] += value
    tried = [r for r in runs if r.get("tidied")]
    return {"ways": list(rows.values()), "kept": sum(r["tidied"] == "kept" for r in tried), "refused": sum(r["tidied"] == "refused" for r in tried),
            "since": min((r["at"] for r in tried), default="")}


def about(name, setup, runs, undone):
    mine = [r for r in runs if r["agent"] == name and not r.get("trial")]
    count = lambda what: sum(r["outcome"] == what for r in mine)
    own = {r["commit"] for r in runs if r["outcome"] == "landed" and records.maker(r) == name and r.get("commit")}
    behind = len(records.news(name)) if setup.get("tool") and setup["when"] not in ("issue", "pull", "failed", "merged") else None
    timed = [r["phases"] for r in mine if r.get("phases") is not None]  # not the runs from before this was kept
    return {"name": name, "about": setup["about"], "when": setup["when"], "each": bool(setup.get("each")), "tool": setup.get("tool", ""), "model": setup.get("model", ""), "runs": len(mine),
            "landed": len(own), "nothing": count("nothing"), "stuck": count("stuck"), "undone": len(own & undone),
            "seconds": sum(r["seconds"] for r in mine), "cost": sum(r.get("cost_usd", 0) for r in mine), "behind": behind,
            "timed": len(timed), "phases": {kind: round(sum(p.get(kind, 0) for p in timed), 1) for kind in phases.PHASES} if timed else None}


def schedule(name, setup, every, state, wanted, now):
    """When an agent runs, and for one that runs by the clock, when next. `state` is what the factory here says, if one runs."""
    when, started = setup["when"], (state or {}).get("started", {})
    words, trigger = WHEN.get(when, (f"every {when}", ""))
    found = {"schedule": words, "scheduled": loop.scheduled(when), "alone": bool(setup.get("alone")), "on": setup.get("on", ""),
             "here": flow.runs_on(setup, {*machine().get("is", [])}), "next": {"state": "event", "say": trigger}}
    last = max([r["at"] for r in loop.runs_of(name, setup, every) if not r.get("trial")], default="")
    if name in started and when != "main":  # a run that found nothing to do leaves no record, but it did run
        last = max(last, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started[name][1])))
    found["last"] = last
    if found["scheduled"]:
        # A pull request it opened keeps its claim, with no machine: it isn't at work, but it can't start again yet.
        claim = flow.lock((name,))
        found["held"] = bool(now) and any(p.branch == f"factory/{claim}" for p in now.pulls)
        before, due = loop.due_at(name, setup, every, started)
        if name in (state or {}).get("running", []) or now and now.claims.get(claim):
            found["next"] = {"state": "running"}
        elif state and name in wanted:
            found["next"] = {"state": "queued"}
        elif time.time() >= due:
            found["next"] = {"state": "due", "overdue": round(time.time() - due) if before else None}
        else:
            found["next"] = {"state": "upcoming", "at": datetime.datetime.fromtimestamp(due, datetime.timezone.utc).isoformat(timespec="seconds")}
    return found


def run_now(name):
    """Queues a scheduled agent. Returns why not, or nothing."""
    setup = agents().get(name)
    if not setup or not loop.scheduled(setup["when"]):
        return 404, "there is no scheduled agent of that name"
    state = loop.live()
    if not state:
        return 409, "the factory isn't running here"
    if not flow.runs_on(setup, {*machine().get("is", [])}):
        return 409, f"it runs only on a machine that is {setup['on']}"
    if name not in state["running"]:
        loop.ask_to_run(name)
    return 202, "queued"


def page(data=None):
    # "<" is written another way, so that nothing in the records can end the script it sits in
    return PAGE.read_text().replace("/*DATA*/null", json.dumps(data or gather()).replace("<", "\\u003c"))


def answer(path):
    """What an address gives: (kind, text), or nothing. /api is everything the page shows, and /api/<part> is one part of it."""
    data = gather()
    if path == "/":
        return "text/html", page(data)
    parts = path.strip("/").split("/")
    if parts[0] != "api" or len(parts) > 2 or parts[1:] and parts[1] not in data:
        return None
    return "application/json", json.dumps(data[parts[1]] if parts[1:] else data, ensure_ascii=False)


def serve(*args):
    if args[:1] == ("--file",):
        refresh()
        path = Path(args[1] if len(args) > 1 else "factory-dashboard.html").resolve()
        path.write_text(page({**gather(), "live": False}))  # a file can't ask for anything
        print(path)
        return 0
    mine = machine().get("dashboard", {})  # `host` is the address others reach this machine at. Without it, only this machine can look
    host, port = mine.get("host", "127.0.0.1"), mine.get("port", 8700)
    names = {"localhost", "127.0.0.1", host, *mine.get("names", [])}
    fresh = [0.0]

    class Page(BaseHTTPRequestHandler):
        def known(self):
            if self.headers.get("Host", "").rsplit(":", 1)[0] in names:  # so that a page somewhere else can't read it through your browser
                return True
            self.send_error(403, "add this name to `names` under [dashboard] in .factory/local/machine.toml")

        def do_POST(self):
            if not self.known():
                return
            # Only this page sends this header: a browser asks first before another site may, and the answer to that is no.
            if self.headers.get("X-Factory") != "run":
                return self.send_error(403)
            parts = self.path.strip("/").split("/")
            code, why = run_now(urllib.parse.unquote(parts[2])) if len(parts) == 3 and parts[:2] == ["api", "run"] else (404, "nothing is there")
            if code != 202:
                return self.send_error(code, why)
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            if not self.known():
                return
            if time.time() - fresh[0] > 15:
                fresh[0] = time.time()
                with contextlib.suppress(Stuck):  # GitHub is away: what is known here is still worth showing
                    refresh()
            found = answer(self.path.split("?")[0])
            if not found:
                return self.send_error(404)
            body = found[1].encode()
            self.send_response(200)
            self.send_header("Content-Type", f"{found[0]}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    address = f"http://{'localhost' if host == '127.0.0.1' else host}:{port}/"
    try:
        server = ThreadingHTTPServer((host, port), Page)
    except OSError as error:
        raise Stuck(f"the dashboard can't use {address}: {error.strerror}. If the factory runs here, it is already showing it")
    print(f"the dashboard is at {address}, and its data at {address}api", flush=True)
    if args != ("--quiet",):
        webbrowser.open(address)
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()
    return 0
