"""A newer factory for this project: whether there is one, and what the project's own copy becomes with it.

The copy is the project's to change, so three versions are merged: the one it started from, the project's own, and the new one. An issue that the factory
files asks for exactly one version, and whoever builds issues brings it in. So it is checked, reviewed and asked about like all other work."""
import re
import tempfile
import textwrap
import threading
import time
import tomllib

from . import flow, outdated
from .basics import BASE, SAFE, Stuck, app, as_app, as_person, last, lock, mirror, out, refresh, settings, with_setting

CONFIG = ".factory/factory.toml"
KEPT, AGAIN = 3600, 600  # seconds until the dashboard looks for a newer version again, and until it does when that didn't work
PATIENCE = 120  # seconds that the source has to answer when nobody is there to see that it doesn't
GETS = {".factory": "factory", ".agents/skills": "skills"}  # what a project gets: where it is there, and where in the repository of the factory


def look(agent="", patience=None):
    """(what to say, the newer version or None): the newest release, or with follow = "latest" the newest commit, if it changed what a project gets.

    An `agent` has a `follow` of its own, which doesn't depend on the one under [upstream]. Without `patience`, in seconds, it waits for the source."""
    up, table = settings().get("upstream", {}), f"agents.{agent}" if agent else "upstream"
    if not all(up.get(key) and isinstance(up[key], str) for key in ("source", "version")) or not isinstance(up.get("commit", ""), str):
        raise Stuck("`source` and `version` under [upstream] in factory.toml have to say where this copy came from, and they and `commit` are written between quotes")
    source, version, commit = up["source"], up["version"], up.get("commit", "")
    follow = (settings()["agents"][agent] if agent else up).get("follow", "stable")
    if follow not in ("stable", "latest"):
        raise Stuck(f"`follow` under [{table}] in factory.toml is stable or latest")
    if not re.fullmatch(r"\d+(\.\d+)*", version):
        raise Stuck("`version` under [upstream] in factory.toml is numbers, such as 0.4.0")
    has = f"This project has {version}{', from commit ' + commit[:12] if commit else ''}."
    with tempfile.TemporaryDirectory() as at:
        # Without maintenance, which goes on in the background after a fetch and writes in the folder while it is deleted.
        git = lambda *args, **how: out(["git", "-c", "maintenance.auto=false", "--git-dir", at, *args], **how)
        true = lambda *args: git(*args, check=False).returncode == 0
        git("init", "-q", "--bare")
        git("fetch", "-q", "--filter=blob:none", source, "+HEAD:refs/heads/latest", "+refs/tags/v*:refs/tags/v*", env=as_person(), patience=patience)
        order = lambda v: [int(n) for n in v.split(".")]
        tags = git("for-each-ref", "--format=%(refname:lstrip=2)", "refs/tags").splitlines()
        releases = sorted((tag[1:] for tag in tags if re.fullmatch(r"v\d+(\.\d+)*", tag)), key=order)
        if follow == "stable" and not releases:
            return f'There is no release of the factory yet. {has} To hear of every change instead, put follow = "latest" under [{table}] in .factory/factory.toml.', None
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
        notes = [(v, git("for-each-ref", "--format=%(if:equals=tag)%(objecttype)%(then)%(contents)%00%(contents:signature)%(end)", f"refs/tags/v{v}")) for v in between]
    new = {"name": name, "commit": newest, "news": news, "notes": [(v, text) for v, text in ((v, message(said)) for v, said in notes) if text]}
    return "\n\n".join([f"There is a newer factory: {name}. {has}", *told(new)]), new


def message(tag):
    """What a tag says below its first line, without a signature. `tag` is all of it, and then the signature again."""
    text, _, signature = tag.partition("\0")
    return text.rstrip().removesuffix(signature.rstrip()).partition("\n")[2].strip()


def told(new, most=20):
    """What is new, and what the releases say about it, in paragraphs."""
    parts = ["\n".join(["What is new:", *(f"- {line}" for line in new["news"][:most]), *([f"- and {len(new['news']) - most} more"] if len(new["news"]) > most else [])])] if new["news"] else []
    return parts + [f"The notes of {version}:\n{text}" for version, text in new["notes"]]


class Watch:
    """The newer version that the dashboard offers. It is looked up beside everything else and kept for a while, because that fetches from the source."""

    def __init__(self):
        self.at, self.about, self.new, self.wrong, self.thread = 0.0, None, None, "", None
        self.offered = {}  # {commit: version}. A click is for the one that its page showed, also when there is a newer one by now

    def look(self):
        about, new, wrong = self.about, None, ""
        try:
            about = settings().get("upstream")
            if about != self.about:
                self.offered.clear()  # they can be from another source
            new = look(patience=PATIENCE)[1]
        except Stuck as stuck:
            wrong = str(stuck)
        except Exception as error:  # nobody sees what ends a thread, so the page says it
            wrong = f"{type(error).__name__}: {error}"
        if new:
            self.offered[new["commit"]] = new
        self.new, self.wrong, self.about, self.at = new, wrong, about, time.time()

    def now(self):
        """(the newer version or None, why that isn't known), as far as it is known now."""
        about = settings().get("upstream")
        if not about:  # a project can go its own way
            return None, ""
        same = about == self.about
        if (not same or time.time() - self.at > (AGAIN if self.wrong else KEPT)) and not (self.thread and self.thread.is_alive()):
            self.thread = threading.Thread(target=self.look, daemon=True)
            self.thread.start()
        return (self.new, self.wrong) if same else (None, "")


def upstream_in(text):
    """[upstream] in a factory.toml that was committed, or nothing if that can't be read. Whoever committed it needn't have tried it."""
    try:
        return tomllib.loads(text).get("upstream", {})
    except tomllib.TOMLDecodeError:
        return {}


def on_base():
    """The commit of the factory's repository that the base branch has, or nothing."""
    return upstream_in(mirror("show", f"{BASE}:{CONFIG}", check=False).stdout).get("commit", "")


def running(state):
    """The [upstream] of the factory that runs here. Until it reloads that can be an older one than the checkout has. `state` is what it says about itself."""
    commit = (state or {}).get("commit")
    text = outdated.compared("show", f"{commit}:{CONFIG}", check=False).stdout if commit else ""
    return upstream_in(text) if text else settings().get("upstream", {})


# --- the issue that asks for one

def asked_for(issue):
    """The commit that an issue asks to bring in, or nothing. Only the factory can ask: its mark is taken out of what a person writes, and of what an agent does."""
    found = flow.UPDATE.search(issue.body)
    return found[1] if found else ""


def open_one(issues=None):
    """The issue that asks for an update now, or nothing. `issues` are those that are open, if somebody has them already."""
    return next((issue for issue in (map(flow.Item, flow.listed("issue", "open", flow.FIELDS, "--limit", "1000")) if issues is None else issues) if asked_for(issue)), None)


def cannot():
    """Why no newer version can be brought in, and what to do about it, or nothing."""
    if not flow.of_kind("issue"):
        return "no agent that builds is on, and that is who brings it in. Turn on build-feature in .factory/factory.toml, commit and push that, and try again"
    if not re.fullmatch("[0-9a-f]{40,64}", settings().get("upstream", {}).get("commit", "")):
        return ("can't tell what this project changed: `commit` under [upstream] in .factory/factory.toml has to be the full hash of the commit that this copy came from. "
                '"Updating" in INSTALL.md says how to find it')
    return ""


def by_hand():
    """What is left to a person when everything goes well, or nothing."""
    if not flow.reviewers():
        return "No agent that reviews is on, so the change waits for you to look at it and merge it."
    return "" if flow.of_kind("ready") else "No agent that merges is on, so you merge it."


def start(new):
    """The one way an update begins, whoever said yes to it: (its number, the issue if there was one already)."""
    wrong = cannot() or flow.signs_in()
    if wrong:
        raise Stuck(wrong)
    refresh()
    flow.announce()
    with lock("update"):  # two clicks, or a click and an agent, ask only once on this machine. Of two machines, the second issue finds that the project has it already
        issue = open_one()
        if issue and asked_for(issue) != new["commit"]:
            raise Stuck(f"another version is being brought in already: {issue.url}. Wait until that has landed, or close it and its pull request, and try again")
        return (issue.number, issue) if issue else (flow.number_in(ask(new)), None)


def title(new):
    return f"Bring in factory {new['name']}"


def ask(new):
    """Files the issue. It is for whoever runs this factory: they said yes to it."""
    as_app()  # signing in tells whose it is
    owner = app().owner
    # Indented, so that GitHub doesn't take a number or a name in it for one of this project's
    text = textwrap.indent("\n\n".join(told(new)), "    ")
    return flow.ask(title(new), f"Bring the factory in `.factory` up to {new['name']}, which is commit {new['commit']} of {settings()['upstream']['source']}, "
                    f"and keep what this project changed in it.\n\n{text}", (flow.WORK,), owner.get("login", "") if owner.get("type") == "User" else "", update=new["commit"])


# --- bringing it in

def has(base, new):
    """Does this commit of the project have that version of the factory already, or a later one? It fetches both versions, which `merged` needs."""
    up = tomllib.loads(mirror("show", f"{base}:{CONFIG}"))["upstream"]
    old, where = up.get("commit", ""), mirror("rev-parse", "--absolute-git-dir")
    # As the person whose machine it is, and not as the app, which can reach nothing but this project
    got = out(["git", *SAFE, "fetch", "-q", "--no-tags", "--no-write-fetch-head", up["source"], old, new], where, as_person(), check=False)
    if got.returncode:
        raise Stuck(f"The newer factory couldn't be fetched. This machine has to be able to read {up['source']}, and commit {old or '(none)'}, which `commit` under [upstream] in {CONFIG} names, has to be in it.\n\n{last(got.stderr, 800)}")
    return not mirror("merge-base", "--is-ancestor", new, old, check=False).returncode


def merged(base, new):
    """(a tree, {file: why git can't settle it}) for this commit of the project with that version of the factory. git does it alone, in the mirror.

    What the project took out stays out. Where both sides changed the same lines, both are there, between git's marks."""
    ours = mirror("show", f"{base}:{CONFIG}")
    old, where = tomllib.loads(ours)["upstream"]["commit"], mirror("rev-parse", "--absolute-git-dir")
    with tempfile.TemporaryDirectory() as at:
        # An index beside the mirror, which has none. git changes one only where there is a work tree, so it gets a folder that stays empty
        apart = {"GIT_INDEX_FILE": f"{at}/index", "GIT_DIR": where, "GIT_WORK_TREE": at}
        git = lambda *args, **how: mirror(*args, env=apart, **how)
        commit = lambda tree, *parents: git("commit-tree", tree, *(a for p in parents for a in ("-p", p)), "-m", "For a merge")
        without = lambda paths: git("update-index", "-z", "--index-info", feed="".join(f"0 {'0' * 40}\t{path}\0" for path in paths))

        def with_factory(version, config):
            git("read-tree", base)
            without(path for path in git("ls-tree", "-r", "-z", "--name-only", base, "--", *GETS).split("\0") if path)
            for there, here in GETS.items():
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
    why = {path: "the newer version took it out or moved it, and the project had changed it. There are no marks in it" if stages == {"1", "2"} else
           "both changed the same lines" if {"2", "3"} <= stages else "one side moved it, so look at where it belongs now" for path, stages in sides.items() if path not in gone}
    # Without a conflict, an agent that is on would be off afterwards, and nobody would know
    lost = turned_on(ours) & turned_on(before) - turned_on(after)
    if lost:
        why[CONFIG] = "; ".join([*filter(None, [why.get(CONFIG)]), f"the newer version has no agent called {' or '.join(sorted(lost))}, and that is on here. If it has another name now, turn that one on with the project's "
                                 "settings. If not, a person has to say whether the project can do without it"])
    return tree, why


def turned_on(config):
    return {*tomllib.loads(config).get("agents", {})}


def as_here(text, ours):
    """The settings that come with a version of the factory, as they would be here: the agents that are on in `ours` are on, and [upstream] is this project's.

    Otherwise each agent that somebody turned on would conflict, because it comes commented out."""
    on = "|".join(map(re.escape, turned_on(ours))) or "(?!)"
    text = re.sub(rf"^# \[agents\.(?:{on})\].*?(?=^\s*$|\Z)", lambda block: re.sub("^# ", "", block[0], flags=re.M), text + "\n", flags=re.S | re.M)
    section = re.compile(r"^\[upstream\].*?(?=^\[|\Z)", re.S | re.M)
    mine = section.search(ours)
    return section.sub(lambda _: mine[0].rstrip("\n") + "\n", text).rstrip("\n") + "\n"
