"""What happened, kept in git on a branch of its own, `potager-records`. Every machine adds to it and nothing else is needed to know it all.

  days/<day>/         the last 30 days, in full: runs.jsonl, numbers.jsonl, passed.jsonl, and a folder for each run with what the agent was told and answered,
                      and the pictures it made
  averages/day/       one average a day for every number, for the last 3 months
  averages/week/      one average a week, for the last 12 months
  kept/               the few older lines still needed: the last release's numbers, where each agent last looked,
                      and each tests agent's and release's last pass of all the tests

It doesn't grow for ever. What is older than that is taken out, and each month the branch starts a new history.
"""
import datetime
import json
from pathlib import Path
import re
import tempfile
import time

from . import phases
from .basics import BASE, HERE, MACHINE, TESTS, Stuck, agents, dumps, folder as agent_folder, hidden, last, lock, machine, mirror, sha

BRANCH, REF = "potager-records", "refs/remotes/origin/potager-records"
ABOUT = "# What the potager did\n\n" + "\n".join(line.strip() for line in __doc__.strip().splitlines()[2:]) + "\n\n`potager dashboard` draws it.\n"
FULL, KEEP = 30, {"day": 92, "week": 366}  # in days


def today():
    return datetime.datetime.now(datetime.timezone.utc).date()


def paths(ref, folder=""):
    done = mirror("ls-tree", "-r", "--name-only", ref, "--", *([folder] if folder else []), check=False)
    return done.stdout.splitlines() if done.returncode == 0 else []


def lines(ref, names):
    return [json.loads(line) for line in mirror("show", *(f"{ref}:{n}" for n in names)).splitlines() if line] if names else []


def read(name, ref=REF):
    return lines(ref, [p for p in paths(ref) if re.fullmatch(rf"kept/{name}\.jsonl|days/[\d-]+/{name}\.jsonl", p)])


def runs():
    return sorted(read("runs"), key=lambda r: r["at"])


def numbers():
    return sorted(read("numbers"), key=lambda r: r["at"])


def text(run, name):
    """What a run was told or answered. It is empty once it is more than a month old."""
    return mirror("show", f"{REF}:{run['folder']}/{name}", check=False).stdout


def averages(size):
    """[(date, row)], oldest first. A row's average is sum / n."""
    return [(p.split("/")[-1][:10], row) for p in paths(REF, f"averages/{size}") for row in lines(REF, [p])]


def redacted(value):
    """Hide secrets before encoding so an unfinished key stops at the end of its field."""
    if isinstance(value, str):
        return hidden(value)
    if isinstance(value, dict):
        return {redacted(k): redacted(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redacted(v) for v in value]
    return value


def add(rows, files=None):
    """Adds lines, and whole files beside them. If another machine was first, it goes after that one."""
    with lock("records"), tempfile.TemporaryDirectory() as folder:
        for attempt in range(1, 1000):
            mirror("fetch", "-q", "origin", f"+refs/heads/{BRANCH}:{REF}", check=False)
            parent, env, day = sha(REF), {"GIT_INDEX_FILE": f"{folder}/index-{attempt}"}, today()
            if parent:
                mirror("read-tree", parent, env=env)
            there = set(paths(parent)) if parent else set()
            old = lambda path: lines(parent, [path]) if path in there else []
            texts = {"README.md": ABOUT, **(files or {})}
            for name, new in rows.items():
                texts[f"days/{day}/{name}.jsonl"] = old(f"days/{day}/{name}.jsonl") + new
            for size, first in (("day", day), ("week", day - datetime.timedelta(day.weekday()))):
                path = f"averages/{size}/{first}.jsonl"
                texts[path] = averaged(old(path), rows)
            gone = outdated(there, day)
            if any(p.startswith("days/") for p in gone):
                texts.update(kept(parent, gone, rows))
            for path, text in texts.items():
                if isinstance(text, Path):  # a picture
                    blob = mirror("hash-object", "-w", "--no-filters", text)
                    mirror("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
                    continue
                text = hidden(text) if isinstance(text, str) else "".join(dumps(redacted(r)) + "\n" for r in text)
                blob = mirror("hash-object", "-w", "--stdin", feed=text)
                mirror("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
            if gone:
                mirror("update-index", "--index-info", feed="".join(f"0 {'0' * 40}\t{p}\n" for p in gone), env=env)
            same_month = parent and mirror("log", "-1", "--format=%cd", "--date=format-local:%Y-%m", parent, env={"TZ": "UTC"}) == f"{day:%Y-%m}"
            commit = mirror("commit-tree", mirror("write-tree", env=env), *(["-p", parent] if same_month else []), "-m", f"Records from {MACHINE}")
            done = mirror("push", "-q", f"--force-with-lease=refs/heads/{BRANCH}:{parent}", "origin", f"{commit}:refs/heads/{BRANCH}", check=False)
            if done.returncode == 0:
                mirror("update-ref", REF, commit)
                return
            if not re.search(r"stale info|fetch first|cannot lock ref|rejected", done.stderr):
                break
        raise Stuck(f"the record couldn't be saved: {last(done.stderr, 600)}")


# --- how it stays small

def values(rows):
    """Every number worth an average, from what was measured and from what the agents did: (what it is, value)."""
    for r in rows.get("numbers", []):
        yield {"of": "number", **{k: r.get(k, "") for k in ("name", "machine", "unit", "better", "group")}}, r["value"]
    for r in rows.get("runs", []):
        if r.get("trial"):
            continue
        for of in ["agent"] + ["request"] * bool(r["outcome"] == "landed" and r.get("asked")):
            for name, value in measures({**r, **r.get("total", {})} if of == "request" else r).items():  # a request is all the work on it
                if value is not None and (of == "request" or name in ("minutes", "cost")):
                    yield {"of": of, "name": name, **({"agent": r["agent"]} if of == "agent" else {})}, value


def measures(r):
    since = lambda key: datetime.datetime.fromisoformat(r[key]).timestamp()
    return {"minutes": r["seconds"] / 60, "cost": r.get("cost_usd"), "waited": (since("landed") - since("asked")) / 60 if r.get("asked") else None,
            "first": 100 * bool(r.get("first_try")), **split(r)}


def split(r):
    """The minutes of a run in the AI, in programs, and in the one program that every request waits for. A run from before this was kept has none."""
    spent = r.get("phases")
    if spent is None:
        return {}
    return {"ai": spent.get("ai", 0) / 60, "programs": phases.programs(spent) / 60, "check": spent.get("check", 0) / 60}


def averaged(before, rows):
    """One line for every number: all that was seen of it in this day or week, added up, and how often it was seen."""
    key = lambda row: dumps(sorted((k, v) for k, v in row.items() if k in ("of", "name", "machine", "agent")))
    found = {key(row): dict(row) for row in before}
    for what, value in values(rows):
        row = found.setdefault(key(what), {**what, "sum": 0, "n": 0})
        row["sum"], row["n"] = round(row["sum"] + value, 4), row["n"] + 1
    return list(found.values())


def outdated(there, day):
    def old(path):
        found = re.match(r"(?:days|averages/(day|week))/(\d{4}-\d\d-\d\d)", path)
        return found and (day - datetime.date.fromisoformat(found[2])).days > (KEEP[found[1]] if found[1] else FULL)
    return sorted(filter(old, there))


def kept(parent, gone, rows):
    """The lines that are still needed when their day goes."""
    every = {name: sorted(read(name, parent) + rows.get(name, []), key=lambda r: r["at"]) for name in ("runs", "numbers")}
    leaving = {name: lines(parent, [p for p in paths(parent) if p == f"kept/{name}.jsonl" or p in gone and p.endswith(f"/{name}.jsonl")]) for name in every}
    trying = {p.parent.name for p in (HERE / "trials").glob("*/trial.toml")}
    tried = [r for r in every["runs"] if r.get("trial") in trying]
    need = {r["run"] for r in tried} | {r.get("again") for r in tried} | {r["run"] for r in {r["agent"]: r for r in every["runs"]}.values()}
    need |= {r["run"] for r in {r["agent"]: r for r in every["runs"] if looked(r)}.values()}
    commits = {(r["machine"], r["commit"]) for r in {r["machine"]: r for r in every["numbers"]}.values()}  # the newest numbers of each machine
    release = (releases() or [("", "")])[-1][1]
    first = {}
    for r in every["numbers"]:
        first.setdefault(r["machine"], r["commit"])
        if r["commit"] == release:
            commits.add((r["machine"], release))
    commits |= set() if release else set(first.items())
    passes = sorted(lines(parent, [p for p in paths(parent) if p == "kept/passed.jsonl" or p in gone and p.endswith("/passed.jsonl")]), key=lambda r: r["at"])
    passes = {(r.get("agent", ""), *r.get("is", [])): r for r in passes}  # the newest of each agent, and of each kind of machine released from
    return {"kept/passed.jsonl": list(passes.values()), "kept/runs.jsonl": [r for r in leaving["runs"] if r["run"] in need],
            "kept/numbers.jsonl": [r for r in leaving["numbers"] if (r["machine"], r["commit"]) in commits]}


# --- what the records say

def testers():
    """The agents that run all the tests. Without any, [""]: then only a release runs them."""
    return [name for name in agents() if agent_folder(name).name in TESTS] or [""]


def passed(commit, command, name):
    """Whether all the tests, run with this command, have passed on exactly this commit for this tests agent: run by it, or before a release,
    and either way on a kind of machine that it may run on. A pass of another agent says nothing about this one's machines."""
    on = agents().get(name, {}).get("on")
    # A record from before passes named their agent says that one of them ran it, not which. So it counts once: for the one that came with the potager, or the only one.
    old = name in TESTS or testers() == [name]
    return any(r["commit"] == commit and r["command"] == command and (r["agent"] in (name, "") if "agent" in r else old)
               and (not on or on in r.get("is", [])) for r in read("passed"))


def untested(commit, command):
    """The tests agents that all the tests haven't passed for on this commit."""
    return [name for name in testers() if not passed(commit, command, name)]


def note_pass(commit, command, agent=""):
    """`agent` is the tests agent that ran them. None did before a release."""
    add({"passed": [{"commit": commit, "command": command, "agent": agent, "machine": MACHINE, "is": machine().get("is", []),
                     "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}]})


def looked(r):
    return r.get("looked") and not r.get("trial") and r["outcome"] != "stuck"


def maker(r):
    """The agent whose work a run is about. What merges it is another one."""
    return r.get("by", r["agent"])


def last_look(name, every=None, order=()):
    """The commit an agent last looked at, or nothing. `every` and `order` are as `news` takes them."""
    seen = [r["looked"] for r in (runs() if every is None else every) if r["agent"] == name and looked(r)]
    return seen[-1] if seen and (seen[-1] in order or sha(seen[-1])) else ""


def news(name, every=None, order=()):
    """What landed since an agent last looked, leaving out its own work.

    Who asks about many agents gives all the runs as `every`, and the commits of the base branch, oldest first, as `order`: reading them for each takes long."""
    every = runs() if every is None else every
    since = last_look(name, every, order)
    own = {r.get("commit") for r in every if maker(r) == name}
    if since in order:
        landed = order[order.index(since) + 1:][::-1]
    else:
        landed = mirror("rev-list", "--first-parent", f"{since}..{BASE}" if since else BASE).split()
    return [c for c in landed if c not in own]


def releases():
    """The releases in the base branch, oldest first: (name, commit, when)."""
    # Potager creates v-prefixed tags. Some projects ship plain versions such as 3.0.6.
    found = mirror("for-each-ref", "--merged", BASE, "--sort=creatordate",
                   "--format=%(refname:strip=2) %(creatordate:iso-strict) %(*objectname) %(objectname)",
                   "refs/tags/v*", "refs/tags/[0-9]*")
    releases = []
    for line in found.splitlines():
        name, when, commit, *_ = line.split()  # peeled commit for annotated tags, otherwise the tag's target
        if name.startswith("v") or re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", name):
            releases.append((name, commit, when))
    return releases



def measured(rows=None):
    """The measured commits on each machine, in the order they landed: {machine: [(commit, {name: row})]}. `rows` are `numbers()`, for who has them."""
    found = {}
    for row in numbers() if rows is None else rows:
        found.setdefault(row["machine"], {}).setdefault(row["commit"], {})[row["name"]] = row
    order = {c: n for n, c in enumerate(mirror("rev-list", "--first-parent", "--reverse", BASE).split())}
    return {m: sorted(((c, rows) for c, rows in commits.items() if c in order), key=lambda x: order[x[0]]) for m, commits in found.items()}


def verdict(new, old):
    change = (new["value"] - old["value"]) * (1 if new.get("better", "lower") == "lower" else -1)
    if new.get("better") == "neither" or abs(change) <= max(new.get("noise", 0), old.get("noise", 0)):
        return "same"
    return "worse" if change > 0 else "better"


def compared(seen=None, released=None):
    """The newest numbers against the last release, on the same machine: [(new row, old row, verdict)]. `seen` and `released` are `measured()` and
    `releases()`, for who has them."""
    release = ((releases() if released is None else released) or [("", "")])[-1][1]
    found = []
    for commits in filter(None, (measured() if seen is None else seen).values()):
        known = dict(commits)
        old = known.get(release) or commits[0][1]  # before the first release, against the first time it was measured
        found += [(row, old[name], verdict(row, old[name])) for name, row in commits[-1][1].items() if name in old]
    return found
