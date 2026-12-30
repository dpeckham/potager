"""The commands people type."""
import re
import subprocess
import sys

from . import apps, dashboard, flow, phases, records, trials, updates
from .basics import BASE, HERE, LOCAL, NOTHING, PROJECT, TAKEN, Stuck, agents, alive, app, as_app, builder, changed_here, folder, machine, mirror, not_here, off, out, refresh, repositories, settings, sha, targeting, targets
from .github import SERVER
from .loop import Loop
from .run import Run, summary
from .work import Work


def main(args, usage):
    command, rest = (args[0], args[1:]) if args else ("", [])
    if not command:
        if not agents():
            print(NOTHING_ON, file=sys.stderr)
            return 1
        LOCAL.mkdir(exist_ok=True)
        return Loop().serve()
    if command == "run" and rest:
        repos = targets(rest[0], agents().get(rest[0], {}))
        if rest[1:2] == ["--repo"]:
            if len(rest) != 3 or rest[2] not in repos:
                raise Stuck(f"that repository isn't configured for {rest[0]}")
            with targeting(rest[2]):
                return Run(rest[0]).execute()
        if repos != [""]:
            results = [subprocess.run([sys.executable, HERE / "factory", "run", rest[0], "--repo", repo]).returncode for repo in repos]
            return next((code for code in results if code not in (0, TAKEN, NOTHING)), min(results))
        number = int(rest[1].lstrip("#")) if len(rest) == 2 and rest[1].lstrip("#").isdigit() else None
        return Run(rest[0], number).execute()
    if command in COMMANDS:
        return COMMANDS[command](*rest)
    print(usage.strip())
    return 0 if command in ("help", "--help", "-h") else 2


NOTHING_ON = """The factory has nothing enabled, so there is nothing for it to do.

Every agent is off until you turn it on. They are in .factory/factory.toml, each with a line that says what it does:
take the "# " away from each line of the ones you want, commit and push that, and start the factory again.
`.factory/factory agents` lists what is on and what is off."""


def show_agents(names=""):
    """With --names it only reads the settings, which is how a changed factory is checked."""
    phases.own(settings())
    if settings()["project"].get("merge", "merge") not in ("merge", "squash"):
        raise Stuck("`merge` under [project] in factory.toml is merge or squash")
    runs = [] if names else (refresh(), records.runs())[1]
    told = {p.name for p in (HERE / "agents").iterdir() if p.is_dir() and not p.name.startswith("_")}
    alone = {name for name, setup in agents().items() if setup.get("when") in ("pull", "ready") and not setup.get("tool") and not folder(name).is_dir()}  # nothing to be told, and no script
    used = {folder(name).name for name in set(agents()) - alone}
    if used - told:
        raise Stuck(f"every agent in factory.toml needs a folder agents/NAME. It is missing for: {', '.join(sorted(used - told))}")
    wide = max(map(len, agents()), default=0)
    for name, setup in agents().items():
        for key in ("about", "when"):
            if key not in setup:
                raise Stuck(f"[agents.{name}] in factory.toml has no `{key}`")
        if not re.fullmatch(r"issue|pull|failed|ready|merged|main|\d+(\.\d+)?[mhdw]", setup["when"]):
            raise Stuck(f"[agents.{name}] in factory.toml: `when` is issue, pull, failed, ready, merged, main, or a time such as 1d")
        repositories(name, setup)
        flow.job((name, "1"))  # validate both lock settings
        if "label" in setup and (setup["when"] != "issue" or not isinstance(setup["label"], str)):
            raise Stuck(f"[agents.{name}] in factory.toml: `label` is the name of one label, for an agent that starts when = \"issue\"")
        if setup.get("may_fix", "never") not in ("never", "trivial"):
            raise Stuck(f"[agents.{name}] in factory.toml: `may_fix` is never or trivial")
        if re.fullmatch(r"issue(-\d+)?", name) or name.endswith(flow.FIRST):
            raise Stuck(f"[agents.{name}] in factory.toml: an agent can't be called `issue` or `issue-1`, which is how claims on issues are named, or end in {flow.FIRST}")
        last = next((r for r in reversed(runs) if r["agent"] == name), None)
        print(f"{name:<{wide}} {setup['when']:<6} {setup.get('tool') or 'script':<7} {setup['about']}" + (f"\n{'':<{wide}} last: {last['at']} {last['outcome']}" if last else ""))
    if off():
        print(f"Off, until .factory/factory.toml turns them on: {', '.join(off())}")
    if not names and not_here():  # with --names a mistake in machine.toml would count as one of the new factory
        print(f"Off on this machine only, in .factory/local/machine.toml: {', '.join(sorted(not_here()))}")
    changed = sorted({*changed_here()} & {*agents()}) if not names else []
    if changed:
        print(f"With another tool, model or effort on this machine only, in .factory/local/machine.toml: {', '.join(changed)}")


def status():
    not_here()  # with a mistake there nothing starts, so what comes next wouldn't be true
    for path in sorted((LOCAL / "runs").glob("*/pid")):
        if alive(path.read_text()):
            print("running", path.parent.name)
    refresh()
    found = flow.now()
    if found.unread:
        print(f"\n{found.unread}")
    for group in dashboard.board(found):
        print(f"\n{group['name']}" + ("" if group["items"] else ": nothing"))
        for item in group["items"]:
            print(f"  {item['title']}: {item['say']}")
    print("\nThe last runs")
    for r in records.runs()[-20:]:
        print(f"{r['at']}  {r['outcome']:<8} {summary(r)}  {r.get('title') or r.get('said', '').split(chr(10))[0][:80]}")


def check():
    work = Work("check")
    try:
        wrong = flow.signs_in() or flow.lacking_as_text(flow.lacking())
        if wrong:
            work.say(wrong)
            return 1
        if not flow.people():
            work.say("GitHub names nobody who can write to the repository, so nobody can ask for work. INSTALL.md says who counts")
            return 1
        refresh()
        for name in flow.unrecognised():
            work.say(f"{name}[bot] works as a factory here too, and isn't listened to, because its owner can't write to the repository. If it shouldn't work here any more, whoever has the "
                     f"repository uninstalls it, and then runs git push origin --delete {flow.ANNOUNCED}{name}")
        for name in sorted({*machine().get("agents", {})} - {"*", *agents()}):
            work.say(f"{name} is under [agents] in .factory/local/machine.toml, and that does nothing: the project doesn't have that agent on. .factory/factory.toml says that for everybody. If it has another name now, use that")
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
        raise Stuck("no version has been measured yet; `factory run measure-it` does that")
    tag = "v" + version.lstrip("v")
    test_first(ready)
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


def test_first(commit):
    """Nothing is released that `full_check` hasn't passed on, on every kind of machine that a tests agent is for."""
    command = settings()["project"].get("full_check")
    if not command:
        return
    here, elsewhere = split_testers(records.untested(commit, command))
    if here:
        work = Work("release")
        try:
            work.checkout(commit)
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


def find_updates(how=""):
    """With --apply, typing it is a person's yes to the version it shows."""
    if how not in ("", "--apply"):
        raise Stuck(f"`factory updates` takes only --apply, and not {how}")
    said, new = updates.look()
    print(said)
    if new and not how:
        print("\nTo bring it in, run `.factory/factory updates --apply`. It opens a pull request, which is checked and reviewed like any change to the factory.")
    return bring_in(new) if new and how else 0


def bring_in(new):
    """From the issue to the pull request, here and now. The gates do the rest, on whichever machine."""
    number, issue = updates.start(new)
    address = f"{SERVER}/{app().repository}/pull/"
    where = f"{SERVER}/{app().repository}/issues/{number}"
    under_way = flow.proposed(flow.everybodys("pr", "open", "number,headRefName,isCrossRepository", "--head", f"factory/issue-{number}")).get(f"factory/issue-{number}")
    if under_way:
        print(f"\nIt is in a pull request already: {address}{under_way['number']}")
        return 0
    if issue and not issue.wanted:
        print(f"\nIt waits for a person, and {where} says why. Answer there in a comment, also when you repaired what was wrong, and it goes on.")
        return 1
    print(f"\nIt is asked for in {where}", flush=True)
    run = Run(builder(), number)
    try:
        code = run.execute()
    except SystemExit as done:
        if done.code != TAKEN:
            raise
        print("\nA factory that runs has begun with it already. The issue says how it goes on.")
        return 0
    print(f"\nThe pull request: {address}{run.record['pull']}" if "pull" in run.record else f"\nIt wasn't brought in. {where} says why, and what to do.")
    return code


COMMANDS = {"agents": show_agents, "status": status, "check": check, "try": try_it, "release": release, "trials": show_trials,
            "updates": find_updates, "apps": apps.make_apps, "dashboard": dashboard.serve}
