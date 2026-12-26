"""The commands people type."""
import re
import subprocess

from . import dashboard, disk, flow, phases, records, trials
from .basics import BASE, HERE, LOCAL, PROJECT, Stuck, agents, app, as_app, folder, machine, mirror, out, refresh, settings, sha, working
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


OPTIONAL = {"style"}  # agents that come with the factory switched off, until a project adds them to factory.toml


def show_agents(names=""):
    """With --names it only reads the settings, which is how a changed factory is checked."""
    phases.own(settings())
    runs = [] if names else (refresh(), records.runs())[1]
    told = {p.name for p in (HERE / "agents").iterdir() if p.is_dir() and not p.name.startswith("_")}
    alone = {name for name, setup in agents().items() if setup.get("when") in ("pull", "ready") and not setup.get("tool") and not folder(name).is_dir()}  # nothing to be told, and no script
    used = {folder(name).name for name in set(agents()) - alone}
    wrong = told - used - OPTIONAL | used - told
    if wrong:
        raise Stuck(f"every agent needs [agents.NAME] in factory.toml and a folder agents/NAME. One is missing for: {', '.join(sorted(wrong))}")
    for name, setup in agents().items():
        for key in ("about", "when"):
            if key not in setup:
                raise Stuck(f"[agents.{name}] in factory.toml has no `{key}`")
        if not re.fullmatch(r"issue|pull|failed|ready|merged|main|\d+(\.\d+)?[mhdw]", setup["when"]):
            raise Stuck(f"[agents.{name}] in factory.toml: `when` is issue, pull, failed, ready, merged, main, or a time such as 1d")
        if setup.get("each") and (setup.get("tool") or not re.fullmatch(r"\d+(\.\d+)?[mhdw]", setup["when"])):
            raise Stuck(f"[agents.{name}] in factory.toml: `each` is for a script without a tool, that starts at a time such as 1h")
        if setup.get("may_fix", "never") not in ("never", "trivial"):
            raise Stuck(f"[agents.{name}] in factory.toml: `may_fix` is never or trivial")
        if re.fullmatch(r"issue(-\d+)?", name) or name.endswith(flow.FIRST):
            raise Stuck(f"[agents.{name}] in factory.toml: an agent can't be called `issue` or `issue-1`, which is how claims on issues are named, or end in {flow.FIRST}")
        last = next((r for r in reversed(runs) if r["agent"] == name), None)
        print(f"{name:<12} {setup['when']:<6} {setup.get('tool') or 'script':<7} {setup['about']}" + (f"\n{'':<12} last: {last['at']} {last['outcome']}" if last else ""))


def status():
    for path in sorted((LOCAL / "runs").glob("*/pid")):
        if working(path.read_text(errors="replace")):
            print("running", path.parent.name)
    refresh()
    for group in dashboard.board(flow.now()):
        print(f"\n{group['name']}" + ("" if group["items"] else ": nothing"))
        for item in group["items"]:
            print(f"  {item['title']}: {item['say']}")
    print("\nThe last runs")
    for r in records.runs()[-20:]:
        print(f"{r['at']}  {r['outcome']:<8} {summary(r)}  {r.get('title') or r.get('said', '').split(chr(10))[0][:80]}")


def signs_in():
    """What is wrong with the factory's apps on GitHub. Better known now than in the middle of a job."""
    both, alone = {"contents": "write", "issues": "write", "pull_requests": "write", "checks": "read"}, app("approver") is app()
    for who, needs in (("builder", {**both, "statuses": "write" if alone else "read"}), *([] if alone else [("approver", {**both, "statuses": "write"})])):
        as_app(who)
        missing = app(who).lacks(needs)
        if missing:
            return f"{app(who).name}, the {who}, lacks permissions on GitHub: {', '.join(missing)}. Whoever owns the app adds them, and then accepts them where it is installed"
    if not alone and app().name == app("approver").name:
        return "`client_id` and `approver` in factory.toml are the same app, and GitHub lets none approve its own work"
    return ""


def check():
    work = Work("check")
    try:
        wrong = signs_in()
        if wrong:
            work.say(wrong)
            return 1
        refresh()
        work.checkout(BASE)
        wrong = work.fast_check()
        work.say(wrong or "the check passes here")
        return 1 if wrong else 0
    finally:
        work.close()


def clean(*args):
    """Needs neither GitHub nor a login, so it also does where only people explore. Without them no worktree is removed, only what was built in it."""
    if set(args) - {"--dry-run"}:
        raise Stuck("`factory clean` clears what nobody uses any more, and `factory clean --dry-run` only says what that is")
    found = [f for f in disk.clean(dry="--dry-run" in args) if f["cause"] != "unknown"]  # that stays, and was told already
    print(f"{sum(f['gb'] for f in found):.2f} GB in all" if found else "there is nothing to clear")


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
            print(f"  {c['commit'][:9]} {c['title']}{'' if c['measured'] else '   (not measured yet)'}{'   (not reviewed yet)' if c['reviewed'] is False else ''}")
        print(f"\n`factory release VERSION` releases {ready[:9] or 'nothing: no version has been measured yet'}.")
        full = settings()["project"].get("full_check")
        missing = records.untested(ready, full) if full and ready else []
        here, elsewhere = split_testers(missing)
        if here:
            print(f"`full_check` hasn't passed on {ready[:9]}, so it is run first, and nothing is released if it fails.")
        if elsewhere:
            print(f"`full_check` hasn't passed on {ready[:9]} {elsewhere_needed(elsewhere)}")
        return 0
    if not ready:
        raise Stuck("no version has been measured yet; `factory run measure` does that")
    tag = "v" + version.lstrip("v")
    test_first(ready)
    command = settings()["project"].get("release")
    if command:
        work = Work("release")
        try:
            work.checkout(ready, fresh=True)  # nothing from the build of a later commit gets into what is released
            code = subprocess.call(command, shell=True, cwd=work.place, env={**as_app(), "VERSION": version.lstrip("v")})
        finally:
            work.close()
        if code:
            raise Stuck(f"`{command}` failed with {code}, so nothing was released")
    mirror("tag", "-a", tag, ready, "-m", f"Release {tag}")
    mirror("push", "-q", "origin", f"refs/tags/{tag}")
    print(f"released {tag} from {ready[:9]}")


def test_first(commit):
    """Nothing is released that `full_check` hasn't passed on, on every kind of machine that a tests agent is for."""
    command = settings()["project"].get("full_check")
    if not command:
        return
    here, elsewhere = split_testers(records.untested(commit, command))
    if here:
        work = Work("release")
        try:
            work.checkout(commit, fresh=True)  # the build of a later commit could make it pass
            wrong = work.full_check()
        finally:
            work.close()
        if wrong:
            raise Stuck(f"{wrong}\n\nSo nothing was released")
        records.note_pass(commit, command)
    if elsewhere:
        raise Stuck(f"nothing was released: `full_check` hasn't passed on {commit[:9]} {elsewhere_needed(elsewhere)}")


def split_testers(names):
    """(those whose tests this machine can run, those for another kind of machine)."""
    am = {*machine().get("is", [])}
    here = [name for name in names if flow.runs_on(agents().get(name, {}), am)]
    return here, [name for name in names if name not in here]


def elsewhere_needed(names):
    kinds = " and ".join(f"one that is `{kind}`" for kind in sorted({agents()[name]["on"] for name in names}))
    return f"on {kinds}. Run `factory release VERSION` on such a machine: it runs the tests there first."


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


COMMANDS = {"agents": show_agents, "status": status, "check": check, "clean": clean, "try": try_it, "release": release, "trials": show_trials,
            "updates": updates, "dashboard": dashboard.serve}
