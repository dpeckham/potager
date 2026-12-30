"""The page that says what needs a person, what is being worked on and what is done, with the numbers behind it. It keeps nothing: everything is worked out
from GitHub, git and the records, again and again while somebody looks.

A person can do two things on it: press Run now, which leaves a request for the factory that runs here, and Update, which asks for a newer factory."""
import contextlib
import datetime
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import re
import threading
import time
import urllib.parse
import webbrowser

from . import asking, flow, loop, outdated, phases, records, trials, updates
from .basics import BASE, HERE, MACHINE, mirror_path, OURS, PROJECT, Stuck, TooOld, agents, base, machine, mirror, not_here, off, refresh, settings, sha, targeting, targets, web
from .server import Server

# Read when the factory starts, so that they fit this code also after a newer one landed. The second is the page as it was before, for who prefers it.
PAGES = {"/": (HERE / "core/dashboard.html").read_text(), "/old": (HERE / "core/dashboard-old.html").read_text()}
VERSION = hashlib.sha256(PAGES["/"].encode()).hexdigest()[:12]  # a page that is open loads itself again when this changes
DONE = 7  # days that finished work is listed
KEPT, ASKED_FOR = 15, 2  # seconds that an answer is given again: every look costs some of GitHub's quota. The second is for a person who wants it now
RECENT = 60  # seconds that the page still opens with the last answer. What needs a person may be settled since an older one, so then it opens with nothing and says that it is looking


WHEN = {"issue": ("when asked", "On new issue"), "pull": ("every pull request", "On pull request"), "failed": ("when one is sent back", "On sent back"),
        "ready": ("when every check passed", "On checks passed"), "merged": ("after merge", "After merge"), "main": ("when something lands", "On land")}
newest = updates.Watch()


def gather(github=True, fetched=True):
    """`month` in a graph is every value of the last 30 days as it was seen. `day` and `week` are averages.

    Without `github` it is only what this machine knows already, and nothing waits for the network. Then there is no board.
    `fetched` says whether the mirror has what is on GitHub now."""
    month = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(records.FULL)).strftime("%Y-%m-%dT%H:%M:%SZ")
    wanted = {p.name for p in loop.asked()}  # before what runs: one that starts in between is in the second
    state = loop.live()
    every, numbers, releases, weights = records.runs(), records.numbers(), records.releases(), settings().get("numbers", {})
    measured = records.measured(numbers)
    runs = [r for r in every if r["at"] >= month]
    by_commit = {r["commit"]: r for r in runs if r.get("commit")}
    now = shown = None
    if github:
        try:
            found = flow.now(together=True)
            now, shown = found, board(found)
        except TooOld:  # not GitHub's doing, so the page says what it is
            raise
        except Stuck:  # GitHub is away: the numbers are still worth showing
            pass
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
    for r in numbers:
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
    for new, old, verdict in records.compared(measured, releases):
        graph({**new, "of": "number", "agent": ""}).update(verdict=verdict, was=old["value"])
    worse = [g for g in graphs.values() if g.get("verdict") == "worse"]
    full, head = settings()["project"].get("full_check"), sha(BASE)
    untested = head[:9] if full and records.untested(head, full) else ""
    idle = turned_off()
    return {"version": VERSION, "project": PROJECT.name, "board": shown, "unread": now.unread if now else "", "before": None, "repairs": repairs(runs, undone),
            "may_fix": any(s.get("may_fix") == "trivial" for s in agents().values()), "web": web(), "lacking": (state or {}).get("lacking", []), "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "releases": [{"name": n, "commit": c, "at": at} for n, c, at in releases],
            "measured": [c for c in order if c in seen], "changes": changes[::-1], "graphs": list(graphs.values()), "advice": advise(worse, changes, seen, untested, unheard=not now and bool(flow.reviewers())),
            "live": bool(state), "outdated": outdated.notice(state) if github and fetched else None, "factory": factory(state), "update": update(now) if now and fetched else None, "machine": MACHINE, "others": sorted(name for name, m in flow.hosts().items() if name != MACHINE and m["old"] < flow.AWAY),
            "at_once": machine().get("at_once", 2), "merges": bool(flow.of_kind("ready")), "base": base(), "off": off(), "done": done(every, undone), "agents": [{**about(name, setup, runs, undone, every, order), "idle": idle.get(name, ""), **schedule(name, setup, every, state, wanted, now, idle.get(name, ""))} for name, setup in agents().items()],
            "delivered": sum(r["outcome"] == "landed" and bool(r.get("asked")) and not r.get("trial") for r in runs),
            "trials": trials.running(), "finished": trials.finished(), "phases": phases.PHASES,
            "runs": [{**{k: r.get(k) for k in ("at", "agent", "folder", "title", "url", "outcome", "seconds", "cost_usd", "said", "trial", "commit", "phases", "checks", "pull", "tidied", "found")},
                      "turns": [{k: t.get(k) for k in ("seconds", "phases", "tokens_in", "tokens_cached", "tokens_out", "cost_usd")} for t in r.get("turns", [])]}
                     for r in runs[::-1]]}


def factory(state):
    """Which version runs here, and why it isn't known whether there is a newer one."""
    up = updates.running(state)
    return {"version": up.get("version", ""), "commit": up.get("commit", ""), "unknown": newest.wrong}


def update(now):
    """The newer factory that a person can bring in, and the one that is on its way."""
    issue, (new, _) = updates.open_one(now.issues.values()), newest.now()
    if updates.on_base() != settings().get("upstream", {}).get("commit", ""):  # one just landed, or somebody works on it here, so what is offered isn't about what the project has
        new = None
    if not new and not issue:
        return None
    return {"new": new and {"name": new["name"], "commit": new["commit"], "news": new["news"], "notes": [{"version": v, "text": text} for v, text in new["notes"]]},
            "coming": issue and {"number": issue.number, "title": issue.title, "url": issue.url, "commit": updates.asked_for(issue)},
            "cannot": updates.cannot(), "by_hand": updates.by_hand()}


def advise(worse, changes, seen, untested="", unheard=False):
    """A suggestion with its reason. It never blocks a release. `untested` is the latest commit, if `full_check` hasn't passed on it.
    `unheard` is when GitHub hasn't said what was reviewed."""
    advice = judged(worse, changes, seen)
    if unheard and advice["say"] == "Thumbs up":
        advice = {"say": "Can't tell yet", "why": "Nothing that counts got worse, but GitHub hasn't said which changes were reviewed."}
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


def done(runs, undone):
    """What was merged lately, newest first, with all the work on it."""
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(DONE)).timestamp()
    found = [{"number": r["number"], "title": r["title"], "url": r["url"], "at": r["landed"], "seconds": r["total"]["seconds"], "cost": r["total"].get("cost_usd", 0), "undone": r.get("commit") in undone}
            for r in runs[::-1] if r["outcome"] == "landed" and "total" in r and not r.get("trial") and datetime.datetime.fromisoformat(r["landed"]).timestamp() >= since]
    # What a person merged has no run of its own, so it is found in the history by its pull request. A number alone could be an issue's.
    pulls = {int(n) for n in mirror("for-each-ref", "--format=%(refname:lstrip=2)", "refs/pull/").splitlines()}
    landed, made = {r.get("pull") for r in runs if r["outcome"] == "landed"}, {r["pull"]: r for r in runs if r["outcome"] == "proposed" and r.get("pull") and not r.get("trial")}
    for line in mirror("log", "--first-parent", f"--since={int(since)}", "--format=%x01%H%x00%ct%x00%s%x00%b", BASE).split("\1")[1:]:
        commit, at, title, text = line.split("\0")
        number = next((int(n) for pair in re.findall(r"^Merge pull request #(\d+)|\(#(\d+)\)$", title) for n in pair if n), None)
        if number in pulls | {*made} and number not in landed:
            title = next(iter(text.strip().splitlines()), title) if title.startswith("Merge pull request") else title.removesuffix(f" (#{number})")
            one, work = made.get(number, {}), [r for r in runs if r.get("pull") == number and not r.get("trial")]
            found.append({"number": one.get("number", number), "title": one.get("title") or title, "url": one.get("url") or f"{web()}/pull/{number}",
                          "at": datetime.datetime.fromtimestamp(int(at), datetime.timezone.utc).isoformat(timespec="seconds"),
                          "seconds": sum(r["seconds"] for r in work), "cost": sum(r.get("cost_usd", 0) for r in work), "undone": commit in undone})
    return sorted(found, key=lambda d: datetime.datetime.fromisoformat(d["at"]), reverse=True)


def steps(group, pull=None, stage=None, busy=()):
    """The way to the base branch, as [{name, state}]. A state is done, now, next, bad, or what holds it up: you or stuck. `busy` are the agents at work on it."""
    need = flow.gates(pull) if pull else {name: name for name in [*flow.of_kind("pull"), *(n for n, setup in flow.reviewers().items() if setup.get("before_merge"))]}
    kinds = {"Check": [n for n, agent in need.items() if not agents()[agent].get("tool")], "Review": [n for n, agent in need.items() if agents()[agent].get("tool")]}

    def state(names):
        results = {pull.result(name) for name in names} if pull else {""}
        return "bad" if "failure" in results else "done" if results == {"success"} else "now" if any(need[name] in busy for name in names) else "next"
    gates = [{"name": kind, "state": state(names)} for kind, names in kinds.items() if names]
    found = [{"name": "Build", "state": "done" if pull else "now" if busy else "next"}] if not pull or pull.issue else []
    if stage and set(stage.jobs) & set(flow.of_kind("failed")):  # what it changes goes through every gate again
        landing = [{"name": "Merge", "state": "bad"}] if any(pull.result(name) == "failure" for name in flow.of_kind("ready")) else []
        wrong = landing or any(gate["state"] == "bad" for gate in gates)
        found += [gate for gate in gates if gate["state"] in ("done", "bad")] + landing + [{"name": "Repair" if wrong else "Change", "state": "now" if busy else "next"}]
        gates = [{**gate, "state": "next"} for gate in gates]
    found += [*gates, {"name": "Merge", "state": "now" if set(busy) & set(flow.of_kind("ready")) else "next"}]
    if group in ("you", "stuck"):
        over = ("done", "bad") if group == "stuck" else ("done",)  # a gate that said no isn't what is stuck: the repair is
        next(step for step in found if step["state"] not in over)["state"] = group
    return found


def opened_by(pull):
    """Who made a pull request that no issue asked for."""
    return "" if pull.issue else pull.agent or ("the factory" if pull.branch.startswith("factory/") else "a person")


def board(now):
    """What a person wants to know about everything that is on its way, in the order they want to know it."""
    groups = {"you": [], "moving": [], "waiting": []}
    machines, need, claimed = flow.hosts(), lambda name: agents()[name].get("on"), flow.branches()
    hidden = flow.branches(flow.CLAIMS)
    claimed.update(hidden)
    if all(m["old"] >= flow.AWAY for m in machines.values()):  # before any runs, it says how it would be with this one
        machines[MACHINE] = {**flow.this_one(), "old": 0}

    def release(name):
        if name in hidden:
            return f"Run git push origin --delete {flow.CLAIMS}{name} to let another machine start again."
        return f"Delete the branch factory/{name} to let another machine start again."

    gone = lambda by: by != MACHINE and by in machines and machines[by]["old"] >= flow.AWAY  # a claim of this machine counts only while its run is alive

    def add(group, item, say, by="", stuck=False, pending=False, held=False, busy=(), stage=None, blocked=False, draft=False):
        pull = item if isinstance(item, flow.Pull) else None
        since = [claimed[name][1] for name in (flow.lock((agent, str(item.number))) for agent in busy) if name in claimed]
        groups[group].append({"number": item.number, "title": item.title, "url": item.url, "say": say, "machine": by,
                              "issue": pull.issue if pull else item.number, "opened_by": opened_by(pull) if pull else "", "urgent": flow.URGENT in item.labels,
                              "lane": "pending" if pending else "working", "stuck": stuck, "held": held, "blocked": blocked, "draft": draft, "agents": list(busy), "seconds": round(max(since)) if since else None,
                              "steps": steps("stuck" if stuck else group, pull, stage, busy), "decisions": asking.choices(item.last) if group == "you" and OURS in item.last and (stage.say if stage else say) == flow.question(item.last) else []})

    stages = {pull.number: flow.stage(pull, now.issues) for pull in now.pulls if not pull.draft}
    ready = {*flow.of_kind("ready")}
    several = sum(bool(ready & {*stage.jobs}) for stage in stages.values()) > 1  # one is merged at a time, and its claim doesn't say which

    for pull in now.pulls:
        if pull.draft:
            continue
        stage = stages[pull.number]
        keys = {name: flow.lock((name, str(pull.number))) for name in stage.jobs}
        for name in stage.jobs:
            if name in ready and name in now.claims:  # old factories claimed the merger without a number
                keys[name] = name
        at = {name: now.claims.get(key) for name, key in keys.items()}
        held = [name for name, by in at.items() if by]
        working = [name for name in held if not (several and keys[name] == name)]
        silent = [name for name in held if gone(at[name])]
        busy = ", ".join(sorted({at[name] for name in at if at[name]}))
        asked = lambda name: (now.issues.get(pull.issue) or pull) if agents()[name]["when"] == "failed" else None  # the rest is done for everybody
        reasons = [f"{name} needs {missing}" if (missing := away(need(name), machines)) else nobody_for(asked(name), machines, {need(name)} - {None}, name) for name in stage.jobs if not at[name]]
        absent = [reason for reason in reasons if reason]
        if len(absent) < len(reasons) and agents()[stage.jobs[0]]["when"] in ("failed", "ready"):  # every gate is needed, but only one of these
            absent = []
        if silent and silent == held:
            by, branch = at[silent[0]], keys[silent[0]]
            add("waiting", pull, f"{silent[0]} was at work on {'it' if silent[0] in working else 'one of these'} on {by}, last seen {ago(machines[by]['old'])}. {release(branch)}", by, stuck=True, stage=stage)
        elif absent and not busy:
            add("waiting", pull, f"{'; '.join(absent)}.", stuck=True, stage=stage)
        else:
            add(stage.group, pull, f"{stage.say}{', on ' + busy if busy else ''}.", busy, busy=working, stage=stage)
    proposed = {p.issue for p in now.pulls}
    # One that is under way will be closed, and that breaks a circle
    at_work = {job.resource for job in now.claims.locks.values()} | {*now.claims} | {name.removeprefix("factory/") for name in now.unknown}
    circles = flow.circles({n: item for n, item in now.issues.items() if n not in proposed and flow.for_issue(n) not in at_work})
    for item in sorted(now.issues.values(), key=lambda i: (flow.URGENT not in i.labels, i.number)):  # as they are started
        if item.number in proposed:
            continue
        resource = flow.for_issue(item.number)
        active = [key for key, job in now.claims.locks.items() if job.resource == resource]
        if not active and now.claims.get(resource):
            active = [resource]  # an older machine
        if active:
            owners = sorted({now.claims[key] for key in active})
            silent = all(map(gone, owners))
            by = owners[0] if silent else ", ".join(owners)
            busy = [name for name in flow.builders(item) if flow.lock((name, str(item.number))) in active]
            key = next(key for key in active if now.claims[key] == owners[0])
            add("waiting" if silent else "moving", item, f"It was being built on {by}, last seen {ago(machines[by]['old'])}. {release(key)}"
                if silent else f"Being built on {by}.", by, stuck=silent, busy=() if silent else busy[:len(active)])
        elif f"factory/{resource}" in now.unknown:
            add("waiting", item, f"There is a pull request for it by somebody the factory doesn't know: {now.unknown[f'factory/{resource}']}. `.factory/factory check` says which apps those are.", stuck=True)
        elif item.number in circles:
            add("you", item, f"{flow.listing([f'#{n}' for n in circles[item.number]])} block each other in a circle, so none of them can ever start. Remove one of these “blocked by” links on GitHub.")
        elif item.held:
            add("waiting", item, f"On hold. Take the label {flow.HOLD} off to go on with it.", pending=True, held=True)
        elif item.altered:
            add("you", item, f"{item.altered}.")
        elif not item.wanted:
            add("you", item, "Its pull request was closed. Say what you would like instead, or close this too." if flow.BUILT in item.last else flow.question(item.last))
        elif item.number in now.drafts:
            add("waiting", item, "A draft. Give it another status on GitHub to have it built.", pending=True, draft=True)
        elif item.blockers:
            names = [name for name, _ in item.blockers]
            unseen = " Remove the link to what the factory can't see once that is done." if flow.UNSEEN in names else ""
            add("waiting", item, f"Waiting for {flow.listing(names)}, which {'is' if len(names) == 1 else 'are'} still open.{unseen}", pending=True, blocked=True)
        elif now.unread:
            add("waiting", item, "Not started, because GitHub didn't say whether it is a draft.", stuck=True, pending=True)
        elif not flow.of_kind("issue"):
            add("waiting", item, "No agent that builds is turned on.", stuck=True, pending=True)
        else:
            kinds = {b: {*item.needs, *({need(b)} - {None})} for b in flow.builders(item)}  # one of these is enough
            absent = [a for a in (away(kind, machines) for kind in sorted(set().union(*kinds.values()))) if a]
            nobody = not absent and min((nobody_for(item, machines, each, name) for name, each in kinds.items()), key=len)
            say = f"Building it needs {', and '.join(absent)}." if absent else f"{nobody}." if nobody else "Next to be built."
            add("waiting" if nobody or absent else "moving", item, say, stuck=bool(nobody or absent), pending=True)
    names = {"you": "Needs you", "moving": "Moving", "waiting": "Waiting"}
    return [{"key": key, "name": names[key], "items": items} for key, items in groups.items()]


def ago(seconds):
    hours = seconds / 3600
    return f"{hours / 24:.0f} days ago" if hours >= 48 else f"{hours:.0f} hours ago" if hours >= 2 else f"{hours * 60:.0f} minutes ago"


def nobody_for(item, machines, kinds, name):
    """Why no machine that is there takes this, when none is all of these kinds, builds for who asked and has the agent on. Without an `item` it is done for everybody.
    An older factory doesn't say for whom it builds or what is off, and does it all for everybody."""
    there = [m for m in machines.values() if m["old"] < flow.AWAY]
    ours = [m for m in there if not item or flow.for_us(item, m.get("for", ""))]
    able = [m for m in ours if kinds <= {*m["is"]}]
    if any(name not in m.get("off", []) for m in able):
        return ""
    if able:
        return f"{name} is turned off on every machine that could do it. To have one do it, turn it on under [agents] in the .factory/local/machine.toml there"
    if ours:
        return f"It needs one machine that is {' and '.join(f'“{kind}”' for kind in sorted(kinds))}" + (f" and builds for {item.requested_by}" if item.requested_by else "") + ", and none is there"
    return (f"{item.requested_by} asked for it, and each factory that runs builds only for the person who runs it. It starts when {item.requested_by}'s runs, or when another one has "
            'builds_for = "anyone" at the top of its .factory/local/machine.toml')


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


def about(name, setup, runs, undone, every=None, order=()):
    mine = [r for r in runs if r["agent"] == name and not r.get("trial")]
    count = lambda what: sum(r["outcome"] == what for r in mine)
    own = {r["commit"] for r in runs if r["outcome"] == "landed" and records.maker(r) == name and r.get("commit")}
    behind = len(records.news(name, every, order)) if setup.get("tool") and setup["when"] not in ("issue", "pull", "failed", "merged") else None
    timed = [r["phases"] for r in mine if r.get("phases") is not None]  # not the runs from before this was kept
    return {"name": name, "about": setup["about"], "when": setup["when"], "label": setup.get("label", ""), "early": setup.get("before_merge", []), "tool": setup.get("tool", ""), "model": setup.get("model", ""), "runs": len(mine),
            "landed": len(own), "nothing": count("nothing"), "stuck": count("stuck"), "undone": len(own & undone),
            "seconds": sum(r["seconds"] for r in mine), "cost": sum(r.get("cost_usd", 0) for r in mine), "behind": behind,
            "timed": len(timed), "phases": {kind: round(sum(p.get(kind, 0) for p in timed), 1) for kind in phases.PHASES} if timed else None}


def turned_off():
    """{agent: where it doesn't start by itself}: "here", or "everywhere" if that is so on each machine that is there and that it can run on. Without any, it is about this one."""
    idle = not_here()
    there = [m for m in flow.hosts().values() if m["old"] < flow.AWAY] or [{"is": machine().get("is", []), "off": idle}]
    found = dict.fromkeys(idle, "here")
    for name, setup in agents().items():
        fit = [name in m.get("off", []) for m in there if flow.runs_on(setup, {*m["is"]})]
        if fit and all(fit):
            found[name] = "everywhere"
    return found


def schedule(name, setup, every, state, wanted, now, idle=""):
    """When an agent runs, and for one that runs by the clock, when next. `state` is what the factory here says, if one runs."""
    when, started = setup["when"], (state or {}).get("started", {})
    words, trigger = WHEN.get(when, (f"every {when}", ""))
    found = {"schedule": words, "scheduled": loop.scheduled(when), "alone": bool(setup.get("alone")), "on": setup.get("on", ""),
             "here": flow.runs_on(setup, {*machine().get("is", [])}), "next": {"state": "event", "say": trigger}}
    if setup.get("repo"):
        found["repo"] = setup["repo"]
        repos = targets(name, setup)
        times = []
        for repo in repos:
            with targeting(repo):
                history = every if not repo else records.runs() if mirror_path().is_dir() else []
            previous = started.get(loop.schedule_key(name, repo), ("", 0))
            times.append(loop.last_start(name, history, previous))
        # Show the latest run, but schedule the first repository due.
        found["last"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(max(times))) if max(times) else ""
        every, started = [], {name: ("", min(times))}
        if "" not in repos:
            now = None
    else:
        last = max([r["at"] for r in every if r["agent"] == name and not r.get("trial")], default="")
        if name in started and when != "main":  # a run that found nothing to do leaves no record, but it did run
            last = max(last, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started[name][1])))
        found["last"] = last
    if found["scheduled"]:
        # A pull request it opened keeps its claim, with no machine: it isn't at work, but it can't start again yet.
        claim = flow.lock((name,))
        found["held"] = bool(now) and any(p.branch == f"factory/{claim}" for p in now.pulls)
        before, due = loop.due_at(name, when, every, started)
        if name in (state or {}).get("running", []) or now and now.claims.get(claim):
            found["next"] = {"state": "running"}
        elif state and name in wanted:
            found["next"] = {"state": "queued"}
        elif idle == "everywhere":
            found["next"] = {"state": "off"}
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


def from_here(command, there, here, headers, own):
    """Was this asked by somebody at this machine? A new factory is code that runs here, so not everybody who can look may bring one in.

    `there` and `here` are the addresses of who asks and who answers, and `own` is what this machine calls itself. Behind a proxy every address is this
    machine's, and it can give any name for this one. So where the browser says that the page is from counts too."""
    if there != here or any(headers.get(name) for name in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Real-IP", "Via")):
        return False
    page = headers.get("Origin") or headers.get("Referer")
    if page is None and command == "POST":  # a browser gives it with every one
        return False
    places = [headers.get("Host", ""), *([urllib.parse.urlsplit(page).netloc] if page else [])]
    return all(place.rsplit(":", 1)[0] in own for place in places)


def bring_in(commit):
    """Asks for the version that a page showed. Returns why not, or nothing."""
    new = newest.offered.get(commit)
    if not new:
        return 409, "the dashboard started again, or its settings changed, since this page showed that version. Look at what it shows now, and try again"
    if not loop.live():
        return 409, f"no factory runs on {MACHINE}, so nobody would bring it in"
    try:
        updates.start(new)
    except Stuck as stuck:
        return 409, str(stuck)
    return 202, "asked for"


def page(data, path="/"):
    # "<" is written another way, so that nothing in the records can end the script it sits in
    return PAGES[path].replace("/*VERSION*/", VERSION).replace("/*DATA*/null", json.dumps(data).replace("<", "\\u003c"))


def answer(path, data):
    """What an address gives: (kind, text), or nothing. /api is everything the page shows, and /api/<part> is one part of it."""
    if path in PAGES:
        return "text/html", page(data, path)
    parts = path.strip("/").split("/")
    if parts[0] != "api" or len(parts) > 2 or parts[1:] and parts[1] not in data:
        return None
    return "application/json", json.dumps(data[parts[1]] if parts[1:] else data, ensure_ascii=False)


def serve(*args):
    if args[:1] == ("--file",):
        refresh()
        newest.look()
        path = Path(args[1] if len(args) > 1 else "factory-dashboard.html").resolve()
        path.write_text(page({**gather(), "live": False}))  # a file can't ask for anything
        print(path)
        return 0
    mine = machine().get("dashboard", {})  # `host` is the address others reach this machine at. Without it, only this machine can look
    host, port = mine.get("host", "127.0.0.1"), mine.get("port", 8700)
    names = {"localhost", "127.0.0.1", host, *mine.get("names", [])}
    own = {"localhost", "127.0.0.1", host} - {*mine.get("names", [])}  # what this machine calls itself. A name under `names` can be a proxy's, which passes on what others ask
    kept, one = {"at": 0.0, "data": None, "clicks": 0, "before": None}, threading.Lock()  # `before` is the last board there was, for when GitHub is away

    def latest(oldest):
        """What the page shows, worked out once for all who look at about the same time."""
        with one:
            if time.time() - kept["at"] > oldest:
                fetched = True
                try:
                    refresh()
                except Stuck:  # GitHub is away: what is known here is still worth showing
                    if not sha(BASE):  # nothing is, and this says why
                        raise
                    fetched = False
                clicks, data = kept["clicks"], gather(fetched=fetched)
                if data["board"] is None:
                    data["before"] = kept["before"]
                else:
                    kept["before"] = {"board": data["board"], "at": data["at"]}
                kept.update(data=data, at=time.time())
                if clicks != kept["clicks"]:  # somebody asked for a run meanwhile, and this may not know
                    kept["at"] = 0.0
            return kept["data"]

    def known_here():
        """What can be shown before GitHub answers."""
        if not mirror_path().is_dir():
            raise Stuck("Nothing was fetched from GitHub yet")
        return gather(github=False)

    class Page(BaseHTTPRequestHandler):
        def known(self):
            if self.headers.get("Host", "").rsplit(":", 1)[0] in names:  # so that a page somewhere else can't read it through your browser
                return True
            self.send_error(403, "add this name to `names` under [dashboard] in .factory/local/machine.toml")

        def may_update(self):
            with contextlib.suppress(Stuck):  # settings that are half written allow nothing. They are read each time, so that a change counts at once
                if machine().get("dashboard", {}).get("others_may_update") is True:
                    return True
            return from_here(self.command, self.client_address[0], self.connection.getsockname()[0], self.headers, own)

        def do_POST(self):
            if not self.known():
                return
            # Only this page sends this header: a browser asks first before another site may, and the answer to that is no.
            if self.headers.get("X-Factory") != "run":
                return self.send_error(403)
            parts = self.path.strip("/").split("/")
            what = parts[1] if len(parts) == 3 and parts[0] == "api" else ""
            if what == "update":
                code, why = bring_in(parts[2]) if self.may_update() else (403, f"only somebody at {MACHINE} itself can do this")
                if code != 202:
                    return self.give(code, "text/plain", why)  # it can be long, which has no place in the first line of an answer
            else:
                code, why = run_now(urllib.parse.unquote(parts[2])) if what == "run" else (404, "nothing is there")
                if code != 202:
                    return self.send_error(code, why)
            kept["clicks"] += 1
            kept["at"] = 0.0  # so that the next look has it
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            if not self.known():
                return
            path, _, query = self.path.partition("?")
            if path == "/":  # it never waits: it asks for the rest itself
                data = kept["data"] if time.time() - kept["at"] < RECENT else None
            else:
                try:
                    data = known_here() if query == "local" else latest(ASKED_FOR if query == "now" else KEPT)
                except Stuck as stuck:
                    if path in PAGES:
                        return self.give(503, "text/plain", f"What needs you isn't known. Load this page again to try once more. {stuck}")
                    return self.give(503, "application/json", json.dumps({"stuck": str(stuck)}))
            found = answer(path, data and {**data, "may_update": self.may_update()})  # about who looks, so it isn't kept with the rest
            if not found:
                return self.send_error(404)
            self.give(200, *found)

        def give(self, code, kind, text):
            body = text.encode()
            # A month of runs is a lot of text, which matters where this is looked at from another machine
            small = len(body) > 1400 and "gzip" in self.headers.get("Accept-Encoding", "")
            if small:
                body = gzip.compress(body, 5)
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            if small:
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    address = f"http://{'localhost' if host == '127.0.0.1' else host}:{port}/"
    try:
        server = Server((host, port), Page)
    except OSError as error:
        raise Stuck(f"the dashboard can't use {address}: {error.strerror}. If the factory runs here, it is already showing it")
    print(f"the dashboard is at {address}, and its data at {address}api", flush=True)
    if args != ("--quiet",):
        webbrowser.open(address)
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()
    return 0
