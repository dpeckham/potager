"""The commands people type."""
import re
import subprocess
import sys
import tempfile

from . import apps, dashboard, flow, phases, records, trials
from .basics import BASE, HERE, LOCAL, PROJECT, Stuck, agents, alive, app, as_app, folder, machine, mirror, needs, off, out, refresh, settings, sha
from .github import Missing, Refused, ask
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


def status():
    for path in sorted((LOCAL / "runs").glob("*/pid")):
        if alive(path.read_text()):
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
    alone = app("approver") is app()
    for who in ("builder",) if alone else ("builder", "approver"):
        as_app(who)
        missing = app(who).lacks(needs(who, alone))
        if missing:
            return f"{app(who).name}, the {who}, lacks permissions on GitHub: {', '.join(missing)}. Whoever owns the app adds them, and then accepts them where it is installed"
    flow.builds_for()  # stops if the setting is wrong
    if not alone and app().name == app("approver").name:
        return "`client_id` and `approver` under [github] are the same app, and GitHub lets none approve its own work"
    return ""


def between_factories():
    """What keeps the factories of several people from knowing each other's work. None of it stops this one."""
    for name in flow.unrecognised():
        yield (f"{name}[bot] works as a factory here too, and isn't listened to: its owner can't write to the repository, or it is a private app, of which GitHub doesn't say whose it is. "
               f"Its owner makes it public. If it shouldn't work here any more, whoever has the repository uninstalls it, and then runs git push origin --delete {flow.ANNOUNCED}{name}")
    for who in ("builder", "approver") if len(flow.people()) > 1 else ():
        name = app(who).name.removesuffix("[bot]")
        try:
            ask(f"/apps/{name}")  # as nobody, who sees only what is public
        except Missing:
            yield f"{name}[bot] is a private app, so the factories of others here can't know that it is yours. Make it public in its settings on GitHub, under Advanced"
        except Refused:  # GitHub doesn't say now
            pass


def check():
    work = Work("check")
    try:
        wrong = signs_in()
        if wrong:
            work.say(wrong)
            return 1
        if not flow.people():
            work.say("GitHub names nobody who can write to the repository, so nobody can ask for work. INSTALL.md says who counts")
            return 1
        refresh()
        for note in between_factories():
            work.say(note)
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


def updates():
    """What the project could bring in: the newest release, or with follow = "latest" the newest commit, if it changed what a project gets."""
    up = settings()["upstream"]
    source, version, commit, follow = up["source"], up["version"], up.get("commit", ""), up.get("follow", "stable")
    if follow not in ("stable", "latest"):
        raise Stuck("`follow` under [upstream] in factory.toml is stable or latest")
    if not re.fullmatch(r"\d+(\.\d+)*", version):
        raise Stuck("`version` under [upstream] in factory.toml is numbers, such as 0.4.0")
    has = f"This project has {version}{', from commit ' + commit[:12] if commit else ''}."
    with tempfile.TemporaryDirectory() as at:
        # Without maintenance, which goes on in the background after a fetch and writes in the folder while it is deleted.
        git = lambda *args, **how: out(["git", "-c", "maintenance.auto=false", "--git-dir", at, *args], **how)
        true = lambda *args: git(*args, check=False).returncode == 0
        git("init", "-q", "--bare")
        git("fetch", "-q", "--filter=blob:none", source, "+HEAD:refs/heads/latest", "+refs/tags/v*:refs/tags/v*")
        order = lambda v: [int(n) for n in v.split(".")]
        tags = git("for-each-ref", "--format=%(refname:lstrip=2)", "refs/tags").splitlines()
        releases = sorted((tag[1:] for tag in tags if re.fullmatch(r"v\d+(\.\d+)*", tag)), key=order)
        if follow == "stable" and not releases:
            print(f'There is no release of the factory yet. {has} To hear of every change instead, put follow = "latest" under [upstream] in .factory/factory.toml.')
            return
        target = f"refs/tags/v{releases[-1]}" if follow == "stable" else "refs/heads/latest"
        known = bool(commit) and true("rev-parse", "-q", "--verify", f"{commit}^{{commit}}")
        if follow == "latest" and not known:
            raise Stuck(f"can't tell what is new: `commit` under [upstream] in factory.toml has to be the commit of {source} that this copy came from")
        newer = not (known and true("merge-base", "--is-ancestor", target, commit))
        if follow == "stable":
            name, newer = releases[-1], newer and order(releases[-1]) > order(version)
        else:
            newest = git("rev-parse", target)
            name = next((v for v in reversed(releases) if git("rev-parse", f"refs/tags/v{v}^{{commit}}") == newest), f"commit {newest[:12]}, which is not a release")
            newer = newer and not true("diff-tree", "--quiet", "-r", commit, target, "--", "factory", "skills")
        news = git("log", "--no-merges", "--format=%s", f"{commit}..{target}", "--", "factory", "skills").splitlines() if known else []
    if not newer:
        print(f"There is no newer {'release' if follow == 'stable' else 'version'} of the factory. {has}")
        return
    print(f"There is a newer factory: {name}. {has}")
    if news:
        print("\nWhat is new:", *(f"- {line}" for line in news[:20]), *([f"- and {len(news) - 20} more"] if len(news) > 20 else []), sep="\n")
    print(f'\nTo bring it in, ask an agent in this project to follow "Updating" in INSTALL.md at {source}.')


COMMANDS = {"agents": show_agents, "status": status, "check": check, "try": try_it, "release": release, "trials": show_trials,
            "updates": updates, "apps": apps.make_apps, "dashboard": dashboard.serve}
