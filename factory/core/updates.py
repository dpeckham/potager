"""A newer factory for this project: whether there is one, and what the project's own copy becomes with it.

The copy is the project's to change, so three versions are merged: the one it started from, the project's own, and the new one. An issue that the factory
files asks for exactly one version, and whoever builds issues brings it in. So it is checked, reviewed and asked about like all other work."""
import os
import re
import tempfile
import textwrap
import tomllib

from . import flow
from .basics import BASE, SAFE, Stuck, app, as_app, last, mirror, out, settings, with_setting

ASKS = re.compile(r"<!-- factory: update ([0-9a-f]{40,64}) -->")  # on the issue that asks for an update: the commit to bring in
CONFIG = ".factory/factory.toml"
OURS_TOO = {".factory": "factory", ".agents/skills": "skills"}  # what a project gets: where it is there, and where in the repository of the factory


def look():
    """(what to say, the newer version or None): the newest release, or with follow = "latest" the newest commit, if it changed what a project gets."""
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
            return f'There is no release of the factory yet. {has} To hear of every change instead, put follow = "latest" under [upstream] in .factory/factory.toml.', None
        target = f"refs/tags/v{releases[-1]}" if follow == "stable" else "refs/heads/latest"
        known = bool(commit) and true("rev-parse", "-q", "--verify", f"{commit}^{{commit}}")
        if follow == "latest" and not known:
            raise Stuck(f"can't tell what is new: `commit` under [upstream] in factory.toml has to be the commit of {source} that this copy came from")
        newest = git("rev-parse", f"{target}^{{commit}}")
        newer = not (known and true("merge-base", "--is-ancestor", target, commit))
        if follow == "stable":
            name, newer = releases[-1], newer and order(releases[-1]) > order(version)
        else:
            name = next((v for v in reversed(releases) if git("rev-parse", f"refs/tags/v{v}^{{commit}}") == newest), f"commit {newest[:12]}, which is not a release")
            newer = newer and not true("diff-tree", "--quiet", "-r", commit, target, "--", "factory", "skills")
        if not newer:
            return f"There is no newer {'release' if follow == 'stable' else 'version'} of the factory. {has}", None
        news = git("log", "--no-merges", "--format=%s", f"{commit}..{target}", "--", "factory", "skills").splitlines() if known else []
        between = [v for v in releases if order(v) > order(version) and true("merge-base", "--is-ancestor", f"refs/tags/v{v}", target) and not (known and true("merge-base", "--is-ancestor", f"refs/tags/v{v}", commit))]
        notes = [(v, git("for-each-ref", "--format=%(if:equals=tag)%(objecttype)%(then)%(contents:body)%(end)", f"refs/tags/v{v}")) for v in between]
    new = {"name": name, "commit": newest, "news": news, "notes": [(v, text) for v, text in notes if text]}
    return "\n\n".join([f"There is a newer factory: {name}. {has}", *told(new)]), new


def told(new, most=20):
    """What is new, and what the releases say about it, in paragraphs."""
    parts = ["\n".join(["What is new:", *(f"- {line}" for line in new["news"][:most]), *([f"- and {len(new['news']) - most} more"] if len(new["news"]) > most else [])])] if new["news"] else []
    return parts + [f"The notes of {version}:\n{text}" for version, text in new["notes"]]


# --- the issue that asks for one

def asked_for(issue):
    """The commit that an issue asks to bring in, or nothing. Only the factory can ask: this mark is taken out of what a person writes."""
    found = ASKS.search(issue.body)
    return found[1] if found else ""


def open_one():
    """The issue that asks for an update now, or nothing."""
    return next((issue for issue in map(flow.Item, flow.listed("issue", "open", flow.FIELDS, "--limit", "1000")) if asked_for(issue)), None)


def ask(new):
    """Files the issue. It is for whoever runs this factory: they said yes to it."""
    if not settings()["upstream"].get("commit"):
        raise Stuck("can't tell what this project changed: `commit` under [upstream] in .factory/factory.toml has to be the commit that this copy came from. \"Updating\" in INSTALL.md says how to find it")
    as_app()  # signing in tells whose it is
    owner = app().owner
    # Indented, so that GitHub doesn't take a number or a name in it for one of this project's
    text = textwrap.indent("\n\n".join(told(new)), "    ")
    return flow.ask(f"Bring in factory {new['name']}", f"Bring the factory in `.factory` up to {new['name']}, which is commit {new['commit']} of {settings()['upstream']['source']}, "
                    f"and keep what this project changed in it.\n\n{text}\n\n<!-- factory: update {new['commit']} -->", (flow.WORK,), owner.get("login", "") if owner.get("type") == "User" else "")


# --- bringing it in

def has(base, new):
    """Does this commit of the project have that version of the factory?"""
    return tomllib.loads(mirror("show", f"{base}:{CONFIG}"))["upstream"].get("commit") == new


def merged(base, new):
    """(a tree, the files that conflict) for this commit of the project with that version of the factory. git does it alone, in the mirror.

    What the project took out stays out. In the files that conflict both sides are there, between git's marks."""
    ours = mirror("show", f"{base}:{CONFIG}")
    up = tomllib.loads(ours)["upstream"]
    old = up.get("commit", "")
    where = mirror("rev-parse", "--absolute-git-dir")
    # As the person whose machine it is, and not as the app, which can reach nothing but this project
    got = out(["git", *SAFE, "fetch", "-q", "--no-tags", "--no-write-fetch-head", up["source"], old, new], where, {**os.environ, "GIT_TERMINAL_PROMPT": "0"}, check=False)
    if got.returncode:
        raise Stuck(f"The newer factory couldn't be fetched. This machine has to be able to read {up['source']}, and commit {old or '(none)'}, which `commit` under [upstream] in {CONFIG} names, has to be in it.\n\n{last(got.stderr, 800)}")
    with tempfile.TemporaryDirectory() as at:
        # An index beside the mirror, which has none. git changes one only where there is a work tree, so it gets a folder that stays empty
        apart = {"GIT_INDEX_FILE": f"{at}/index", "GIT_DIR": where, "GIT_WORK_TREE": at}
        git = lambda *args, **how: mirror(*args, env=apart, **how)
        commit = lambda tree, *parents: git("commit-tree", tree, *(a for p in parents for a in ("-p", p)), "-m", "For a merge")
        without = lambda paths: git("update-index", "-z", "--index-info", feed="".join(f"0 {'0' * 40}\t{path}\0" for path in paths))

        def with_factory(version, config):
            git("read-tree", base)
            without(path for path in git("ls-tree", "-r", "-z", "--name-only", base, "--", *OURS_TOO).split("\0") if path)
            for there, here in OURS_TOO.items():
                git("read-tree", f"--prefix={there}/", f"{version}:{here}")
            git("update-index", "--cacheinfo", f"100644,{git('hash-object', '-w', '--stdin', feed=config)},{CONFIG}")
            return git("write-tree")

        theirs = {version: mirror("show", f"{version}:factory/factory.toml") for version in (old, new)}
        before = as_here(theirs[old], ours)
        after = as_here(theirs[new], ours)
        for key, value in (("version", tomllib.loads(theirs[new])["upstream"]["version"]), ("commit", new)):
            after = with_setting(after, "upstream", key, value)
        start = commit(with_factory(old, before))
        done = git("-c", "merge.conflictStyle=diff3", "merge-tree", "--write-tree", "-z", "--no-messages", commit(f"{base}^{{tree}}", start), commit(with_factory(new, after), start), check=False)
        if done.returncode not in (0, 1):
            raise Stuck(f"git couldn't merge the newer factory: {last(done.stderr or done.stdout, 800)}")
        tree, *rows = [row for row in done.stdout.split("\0") if row]
        sides = {}
        for row in rows:
            about, path = row.split("\t", 1)
            sides.setdefault(path, set()).add(about.split()[2])
        gone = [path for path, stages in sides.items() if "2" not in stages and "1" in stages]
        if gone:
            git("read-tree", tree)
            without(gone)
            tree = git("write-tree")
    return tree, [path for path in sides if path not in gone]


def as_here(text, ours):
    """The settings that come with a version of the factory, as they would be here: the agents that are on in `ours` are on, and [upstream] is this project's.

    Otherwise each agent that somebody turned on would conflict, because it comes commented out."""
    on = "|".join(map(re.escape, tomllib.loads(ours).get("agents", {}))) or "(?!)"
    text = re.sub(rf"^# \[agents\.(?:{on})\].*?(?=^\s*$|\Z)", lambda block: re.sub("^# ", "", block[0], flags=re.M), text + "\n", flags=re.S | re.M)
    section = re.compile(r"^\[upstream\].*?(?=^\[|\Z)", re.S | re.M)
    mine = section.search(ours)
    return section.sub(lambda _: mine[0].rstrip("\n") + "\n", text).rstrip("\n") + "\n"
