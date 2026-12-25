"""The page with the numbers. It keeps nothing: every number is worked out from git and the records each time it is opened."""
import contextlib
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import time
import webbrowser

from . import phases, records, trials
from .basics import BASE, HERE, PROJECT, Stuck, agents, machine, mirror, refresh, settings, web

PAGE = HERE / "core/dashboard.html"


def gather():
    """`month` in a graph is every value of the last 30 days as it was seen. `day` and `week` are averages."""
    month = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(records.FULL)).strftime("%Y-%m-%dT%H:%M:%SZ")
    every, measured, releases, weights = records.runs(), records.measured(), records.releases(), settings().get("numbers", {})
    runs = [r for r in every if r["at"] >= month]
    by_commit = {r["commit"]: r for r in runs if r.get("commit")}
    history = [line.split("\0") for line in mirror("log", "--first-parent", "--reverse", "--format=%H%x00%s", BASE).splitlines()]
    titles = dict(history)
    undone = set(re.findall(r"reverts commit ([0-9a-f]{40})", mirror("log", "--format=%b", BASE)))
    last = releases[-1] if releases else None
    order = [c for c, _ in history]
    after = order.index(last[1]) + 1 if last and last[1] in order else 0
    seen = {c for commits in measured.values() for c, _ in commits}
    newest = max((order.index(c) for c in seen), default=-1)
    changes = [{"commit": c, "title": title, "agent": by_commit.get(c, {}).get("agent", ""), "url": by_commit.get(c, {}).get("url", ""),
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
    for size in ("day", "week"):
        for date, row in records.averages(size):
            graph(row)[size].append({"at": date, "title": f"{size.title()} of {date}: the average of {row['n']}", "value": round(row["sum"] / row["n"], 2)})
    for new, old, verdict in records.compared():
        graphs[("number", new["machine"], "", new["name"])].update(verdict=verdict, was=old["value"])
    worse = [g for g in graphs.values() if g.get("verdict") == "worse"]
    return {"project": PROJECT.name, "web": web(), "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
            "releases": [{"name": n, "commit": c, "at": at} for n, c, at in releases],
            "measured": [c for c in order if c in seen], "changes": changes[::-1], "graphs": list(graphs.values()), "advice": advise(worse, changes, seen),
            "agents": [about(name, setup, every, runs, undone) for name, setup in agents().items()],
            "delivered": sum(r["outcome"] == "landed" and bool(r.get("asked")) and not r.get("trial") for r in runs),
            "trials": trials.running(), "finished": trials.finished(), "phases": phases.PHASES,
            "runs": [{**{k: r.get(k) for k in ("at", "agent", "folder", "title", "url", "outcome", "seconds", "cost_usd", "said", "trial", "commit", "phases", "checks")},
                      "turns": [{k: t.get(k) for k in ("seconds", "phases", "tokens_in", "tokens_cached", "tokens_out", "cost_usd")} for t in r.get("turns", [])]}
                     for r in runs[::-1]]}


def advise(worse, changes, seen):
    """A suggestion with its reason. It never blocks a release."""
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
    return {"say": "Thumbs up", "why": "Nothing that counts got worse since the last release."}


def about(name, setup, every, runs, undone):
    mine, ever = ([r for r in rows if r["agent"] == name and not r.get("trial")] for rows in (runs, every))
    count = lambda what: sum(r["outcome"] == what for r in mine)
    behind = len(records.news(name)) if setup["when"] != "issue" and setup.get("tool") else None
    timed = [r["phases"] for r in mine if r.get("phases") is not None]  # not the runs from before this was kept
    return {"name": name, "about": setup["about"], "when": setup["when"], "tool": setup.get("tool", ""), "model": setup.get("model", ""), "runs": len(mine),
            "landed": count("landed"), "nothing": count("nothing"), "stuck": count("stuck"), "undone": sum(r.get("commit") in undone for r in mine),
            "seconds": sum(r["seconds"] for r in mine), "cost": sum(r.get("cost_usd", 0) for r in mine), "last": ever[-1]["at"] if ever else "", "behind": behind,
            "timed": len(timed), "phases": {kind: round(sum(p.get(kind, 0) for p in timed), 1) for kind in phases.PHASES} if timed else None}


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
        path.write_text(page())
        print(path)
        return 0
    mine = machine().get("dashboard", {})  # `host` is the address others reach this machine at. Without it, only this machine can look
    host, port = mine.get("host", "127.0.0.1"), mine.get("port", 8700)
    names = {"localhost", "127.0.0.1", host, *mine.get("names", [])}
    fresh = [0.0]

    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host", "").rsplit(":", 1)[0] not in names:  # so that a page somewhere else can't read it through your browser
                return self.send_error(403, "add this name to `names` under [dashboard] in .factory/local/machine.toml")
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
