"""Trials: the builder as it is, and the same builder with one difference, on the same jobs from the same commits."""
from math import comb

from . import records
from .basics import HERE, MACHINE, Stuck, builder, mirror, not_here, read_toml

FOLDER = HERE / "trials"
MOST = 20  # jobs in one trial. What can't be seen after so many isn't worth paying twice for
HOW = """A trial is a folder `.factory/trials/<short-name>` with a `trial.toml` in it. Every job is done and paid for twice, until the difference can't be luck.

    hunch  = "What should get better, and why"
    agent  = "build-feature"  # or another agent that builds from issues. Only those can be tried
    better = "cost_usd"       # the number that should fall: cost_usd, seconds or tokens_out
    change = { model = "..." }  # `tool`, `model` or `effort`. To try another prompt, leave this out and put the whole `prompt.md` beside it

It changes one thing only. `run-factory-trial` has to be on. It does the jobs, and says when the trial is over."""
CAN_CHANGE = {"tool", "model", "effort"}  # and the prompt. Not what an agent may do, or when its work is good enough


def change(name):
    """The settings that a trial has different."""
    found = read_toml(FOLDER / name / "trial.toml").get("change", {})
    if not set(found) <= CAN_CHANGE:
        raise Stuck(f"the trial {name} changes {', '.join(sorted(set(found) - CAN_CHANGE))}, and a trial can only change {', '.join(sorted(CAN_CHANGE))} and the prompt")
    return found


def finished():
    done = [p for p in sorted((FOLDER / "done").glob("*")) if (p / "trial.toml").is_file()]
    return [{"name": p.name, **read_toml(p / "trial.toml"), "decision": (p / "decision.md").read_text().split("\n")[0] if (p / "decision.md").is_file() else ""}
            for p in done]


def running():
    return [look(p) for p in sorted(FOLDER.glob("*")) if (p / "trial.toml").is_file()]


def look(folder):
    """A trial with its evidence so far."""
    trial = {"name": folder.name, "agent": builder(), "better": "cost_usd", **read_toml(folder / "trial.toml")}
    every = records.runs()
    known = {r["run"]: r for r in every}
    pairs = []
    for b in every:
        a = known.get(b.get("again"))
        if a and b.get("trial") == folder.name:
            key = trial["better"]
            failed = b["outcome"] != "compared"
            won = None if not failed and (key not in a or key not in b or a[key] == b[key]) else not failed and b[key] < a[key]
            pairs.append({"number": a.get("number"), "title": a.get("title"), "a": a.get(key), "b": b.get(key), "failed": failed, "won": won,
                          "first_a": a.get("first_try"), "first_b": b.get("first_try")})
    wins, losses = sum(p["won"] is True for p in pairs), sum(p["won"] is False for p in pairs)
    odds = evidence(wins, losses)
    proof = ("PROVEN" if wins > losses else "WORSE") if odds >= 20 else "NO DIFFERENCE" if len(pairs) >= MOST else "not yet"
    return {**trial, "pairs": pairs, "wins": wins, "losses": losses, "odds": round(odds, 2), "proof": proof}


def evidence(wins, losses):
    """How many times better "one side is better" explains this than a coin does. It stays honest however often it is looked at:
    if there is no difference, it reaches 20 less than one time in twenty, ever. Eight wins and no losses reach it."""
    n = wins + losses
    return 2 ** n / ((n + 1) * comb(n, wins))


def changed_factory(commit):
    """Whether what landed as this commit changed the factory."""
    return bool(mirror("diff", "--name-only", f"{commit}^1", commit, "--", ".factory", check=False).stdout.strip())


def next_job():
    """A finished build that a trial hasn't done yet: one by this machine and by the builder as it is now."""
    from .run import Run
    for trial in running():
        if trial["proof"] != "not yet" or trial["agent"] in not_here():
            continue
        now = Run.told(trial["agent"])[2]
        done = {r.get("again") for r in records.runs() if r.get("trial") == trial["name"]}
        landed = {r["pull"]: r.get("commit") for r in records.runs() if r["outcome"] == "landed" and r.get("pull")}
        for r in records.runs():
            if (r["agent"] == trial["agent"] and (r["outcome"] == "landed" or r["outcome"] == "proposed" and r.get("pull") in landed) and r.get("turns") and r["setup"] == now and r["machine"] == MACHINE
                    and r["run"] not in done and not r.get("changed_factory") and not changed_factory(r.get("commit") or landed[r["pull"]])):
                asked = records.text(r, "asked.md")
                if asked:
                    return trial["name"], {**r, "asked_text": asked}
    return None


def describe(t):
    show = lambda v: "nothing recorded" if v is None else f"{v:g}"
    lines = [f"## {t['name']}\n", t["hunch"], f"\nIt should lower `{t['better']}` of the agent `{t['agent']}`. Better on {t['wins']} jobs, worse on {t['losses']}. "
             f"Evidence: {t['proof']} ({t['odds']:g}; 20 is needed).\n", f"| Job | {t['better']} now | {t['better']} in the trial | Right first time, now and in the trial |", "|---|---|---|---|"]
    word = {True: "yes", False: "no", None: "?"}
    for p in t["pairs"]:
        lines.append(f"| #{p['number']} {p['title']} | {show(p['a'])} | {'failed' if p['failed'] else show(p['b'])} | {word[p['first_a']]}, {word[p['first_b']]} |")
    return "\n".join(lines) + "\n"
