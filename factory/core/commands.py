"""The commands people type."""
import re
import subprocess

from . import dashboard, phases, records, trials
from .basics import BASE, HERE, LOCAL, PROJECT, Stuck, agents, alive, as_app, base, mirror, out, refresh, settings, sha
from .loop import Loop
from .run import Run, summary
from .work import Work


def main(args, usage):
    command, rest = (args[0], args[1:]) if args else ("", [])
    if not command:
        LOCAL.mkdir(exist_ok=True)
        return Loop().serve()
    if command == "run" and rest:
        number = int(rest[1].lstrip("#")) if len(rest) == 2 and rest[1].lstrip("#").isdigit() else None
        return Run(rest[0], number).execute()
    if command in COMMANDS:
        return COMMANDS[command](*rest)
    print(usage.strip())
    return 0 if command in ("help", "--help", "-h") else 2


def show_agents(names=""):
    """With --names it only reads the settings, which is how a changed factory is checked."""
    phases.own(settings())
    runs = [] if names else (refresh(), records.runs())[1]
    told = {p.name for p in (HERE / "agents").iterdir() if p.is_dir() and not p.name.startswith("_")}
    if told ^ set(agents()):
        raise Stuck(f"every agent needs [agents.NAME] in factory.toml and a folder agents/NAME. One is missing for: {', '.join(sorted(told ^ set(agents())))}")
    for name, setup in agents().items():
        for key in ("about", "when"):
            if key not in setup:
                raise Stuck(f"[agents.{name}] in factory.toml has no `{key}`")
        if not re.fullmatch(r"issue|main|\d+(\.\d+)?[mhdw]", setup["when"]):
            raise Stuck(f"[agents.{name}] in factory.toml: `when` is issue, main, or a time such as 1d")
        last = next((r for r in reversed(runs) if r["agent"] == name), None)
        print(f"{name:<12} {setup['when']:<6} {setup.get('tool') or 'script':<7} {setup['about']}" + (f"\n{'':<12} last: {last['at']} {last['outcome']}" if last else ""))


def status():
    for path in sorted((LOCAL / "runs").glob("*/pid")):
        if alive(path.read_text()):
            print("running", path.parent.name)
    refresh()
    for r in records.runs()[-20:]:
        print(f"{r['at']}  {r['outcome']:<8} {summary(r)}  {r.get('title') or r.get('said', '').split(chr(10))[0][:80]}")


def check():
    work = Work("check")
    try:
        refresh()
        work.checkout(BASE)
        wrong = work.fast_check()
        work.say(wrong or "the check passes here")
        return 1 if wrong else 0
    finally:
        work.close()


def try_it():
    project = settings()["project"]
    out(["git", "pull", "--ff-only", "-q", "origin", project["base"]], PROJECT, as_app())
    return subprocess.call(project["try"], shell=True, cwd=PROJECT)


def release(version=""):
    """Releases the newest version that has been measured, not whatever is newest."""
    refresh()
    data = dashboard.gather()
    ready = next((c for c in data["measured"][::-1] if sha(c)), "")
    if not version:
        print(f"{data['advice']['say']}: {data['advice']['why']}\n")
        for c in data["changes"]:
            print(f"  {c['commit'][:9]} {c['title']}{'' if c['measured'] else '   (not measured yet)'}")
        print(f"\n`factory release VERSION` releases {ready[:9] or 'nothing: no version has been measured yet'}.")
        return 0
    if not ready:
        raise Stuck("no version has been measured yet; `factory run measure` does that")
    tag = "v" + version.lstrip("v")
    command = settings()["project"].get("release")
    if command:
        work = Work("release")
        try:
            work.checkout(ready)
            code = subprocess.call(command, shell=True, cwd=work.place, env={**as_app(), "VERSION": version.lstrip("v")})
        finally:
            work.close()
        if code:
            raise Stuck(f"`{command}` failed with {code}, so nothing was released")
    mirror("tag", "-a", tag, ready, "-m", f"Release {tag}")
    mirror("push", "-q", "origin", f"refs/tags/{tag}")
    print(f"released {tag} from {ready[:9]}")


def show_trials():
    refresh()
    for t in trials.running():
        print(trials.describe(t))
    for t in trials.finished():
        print(f"{t['name']}: {t['hunch']}\n  {t['decision']}")


def updates():
    up = settings()["upstream"]
    tags = re.findall(r"refs/tags/v(\d+(?:\.\d+)*)$", out(["git", "ls-remote", "--tags", "--refs", up["source"]]), re.M)
    order = lambda v: [int(n) for n in v.split(".")]
    newest = max(tags, key=order, default=up["version"])
    print(f"There is a newer factory: {newest}. This project has {up['version']}." if order(newest) > order(up["version"])
          else f"This is the newest factory: {up['version']}.")


COMMANDS = {"agents": show_agents, "status": status, "check": check, "try": try_it, "release": release, "trials": show_trials,
            "updates": updates, "dashboard": dashboard.serve}
