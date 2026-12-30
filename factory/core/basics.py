"""What everything here shares: this project, its settings, git and GitHub."""
import contextlib
import contextvars
import fcntl
import functools
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import tomllib

from .github import ALONE, SERVER, App, Refused

HERE = Path(__file__).resolve().parent.parent
PROJECT, LOCAL = HERE.parent, HERE / "local"
TARGET = contextvars.ContextVar("target", default=os.environ.get("FACTORY_TARGET", ""))
SAFE = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "commit.gpgSign=false",
        "-c", "user.name=factory", "-c", "user.email=factory@localhost"]
SECRET = re.compile(r"-----BEGIN ([A-Z ]*PRIVATE KEY)(?:-----[\s\S]*?(?:-----END \1-----|\Z))?|"
                    r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{40,}|\bsk-[\w-]{30,}|\bAKIA[A-Z0-9]{16}\b|"
                    r"\bxox[abprs]-[\w-]{20,}|\bsk\.eyJ[\w.-]{30,}")
OURS = "<!-- by the factory -->"  # on everything it writes on GitHub, so it knows its own words from a person's
NOTHING = 10  # what a script exits with when there is nothing to do
REFUSED = 3  # what a script that checks a pull request exits with when the work isn't good enough. What it printed says why
TAKEN = 11  # what a run exits with when another one has the job


class Stuck(Exception):
    """The work can't go on. The message is for the person who asked."""


def out(command, cwd=None, env=None, check=True, feed=None, patience=None):
    """What a command prints. With `patience` it gets that many seconds, and no terminal on which it could ask for something."""
    done = (hurried(command, cwd, env, feed, patience) if patience else
            subprocess.run([str(c) for c in command], cwd=cwd, env=env, text=True, capture_output=True, input=feed))
    if check and done.returncode:
        raise Stuck(f"`{' '.join(str(c) for c in command[:5])}` failed: {last(done.stderr or done.stdout, 1500)}")
    return done.stdout.strip() if check else done


def hurried(command, cwd, env, feed, patience):
    child = subprocess.Popen([str(c) for c in command], cwd=cwd, env=env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        said, wrong = child.communicate(feed, patience)
        return subprocess.CompletedProcess(command, child.returncode, said, wrong)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)  # with what it started, such as ssh, which would keep it waiting
        child.communicate()
        raise Stuck(f"`{' '.join(str(c) for c in command[:5])}` gave no answer in {patience} seconds")


def read_toml(path):
    try:
        return tomllib.loads(path.read_text()) if path.is_file() else {}
    except tomllib.TOMLDecodeError as error:
        raise Stuck(f"{path}: {error}")


def settings():
    return read_toml(HERE / "factory.toml")


def machine():
    """What is only true of this machine: its logins, what it is, and how much it does at once. Never committed."""
    return read_toml(LOCAL / "machine.toml")


# What this machine is called. No two may have the same name: it says whose a claim is, and which numbers can be compared.
MACHINE = re.sub(r"[^\w.-]+", "-", os.environ.get("FACTORY_MACHINE") or machine().get("name") or socket.gethostname())


WAYS = {"tool", "model", "effort"}  # how an agent's work is done, and not what it is or when it is good enough


def another_way(setup, said):
    """An agent's settings with some of them different. A model and an effort belong to a tool, so another tool doesn't get those that were for the first."""
    if said.get("tool", setup.get("tool")) != setup.get("tool"):
        lost = {"model", "effort"} | ({"recheck"} if "tool" not in setup.get("recheck", {}) else set())
        setup = {key: value for key, value in setup.items() if key not in lost}
    if isinstance(said.get("recheck"), dict):  # `check_way` says so when it is something else
        said = {**said, "recheck": another_way(setup.get("recheck", {}), said["recheck"])}
    return {**setup, **said}


def changed_here():
    """What machine.toml has different about agents: {name: settings}."""
    said = machine().get("agents", {})
    return {name: how for name, how in said.items() if isinstance(how, dict) and how} if isinstance(said, dict) else {}


def agents():
    """Every agent: its name and its settings, with what machine.toml has different. `not_here` says whether that can be used."""
    said = changed_here()
    return {name: another_way(setup, said.get(name, {})) if setup.get("tool") else setup for name, setup in settings().get("agents", {}).items()}


TESTS = {"run-all-tests", "tests"}  # the folder of the agent that runs all the tests. The second is what it was called before


def storage():
    """Mirrors and reusable checkouts must never mix code from different repositories."""
    return LOCAL / "repos" / TARGET.get().lower() if TARGET.get() else LOCAL


def mirror_path():
    return storage() / "mirror.git"


@contextlib.contextmanager
def targeting(repo):
    token = TARGET.set(repo)
    try:
        yield
    finally:
        TARGET.reset(token)


def repositories(name, setup):
    repos = setup.get("repo", [])
    if not isinstance(repos, list) or any(not isinstance(r, str) or not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", r)
                                          or r.split("/")[1] in (".", "..") for r in repos):
        raise Stuck(f"[agents.{name}] repo must be a list of OWNER/NAME repositories")
    if repos and setup.get("when") in ("issue", "pull", "failed", "ready", "merged"):
        raise Stuck(f"[agents.{name}] repo is only for caretakers")
    return repos


def targets(name, setup):
    """An empty name stands for this project, including when it was listed explicitly."""
    repos = repositories(name, setup)
    if not repos:
        return [""]
    here = repository().lower()
    return list(dict.fromkeys("" if r.lower() == here else r.lower() for r in repos))


def builder():
    """The agent that builds what issues ask for. With several, it is the first that isn't only for a label."""
    found = [(bool(setup.get("label")), name) for name, setup in agents().items() if setup.get("when") == "issue"]
    return min(found, key=lambda f: f[0])[1] if found else "build-feature"


def folder(name):
    """Where an agent's prompt and scripts are. Two agents can share one, such as the same job on two kinds of machine."""
    return HERE / "agents" / agents()[name].get("folder", name)


def off():
    """The agents that came with the factory, or that have a folder, and that factory.toml doesn't turn on."""
    known = {p.name for p in (HERE / "agents").iterdir() if p.is_dir() and not p.name.startswith("_")}
    scripts = {setup.get("when") for setup in agents().values() if not setup.get("tool")}
    known |= {name for name, when in (("check-pr", "pull"), ("merge-pr", "ready")) if when not in scripts}  # these need no folder
    return sorted(known - {folder(name).name for name in agents()})


def not_here():
    """The agents that this machine doesn't start by itself, because [agents] in machine.toml says so. "*" is for each that isn't named there.

    The project has them all the same: a gate that is off here still has to say yes, on another machine. And a person can run any of them here by hand.
    This also stops on whatever is wrong in that table."""
    said = machine().get("agents", {})
    if not isinstance(said, dict) or not all(isinstance(how, bool) or isinstance(how, dict) and name != "*" for name, how in said.items()):
        raise Stuck('[agents] in .factory/local/machine.toml is a table, in which each agent is true or false, or has settings of its own, such as { tool = "claude" }. "*" is true or false')
    known = {"*", *agents(), *off(), *re.findall(r"^[ \t]*#[ \t]*\[agents\.([\w-]+)\]", (HERE / "factory.toml").read_text(), re.M)}  # also those that the project has off
    unknown = sorted(name for name, how in said.items() if how is not True and name not in known and not was_agent(name))
    if unknown:  # with a slip in its name, or a new one, an agent would run that was meant to be off, or to use another tool
        raise Stuck(f"{', '.join(f'{name} is ' + ('off' if said[name] is False else 'changed') for name in unknown)} under [agents] in .factory/local/machine.toml, and there is no such agent. Give its right name, or take it out. Until then nothing starts here")
    for name, how in said.items():
        if isinstance(how, dict):
            check_way(name, how)
    return {name for name in agents() if said.get(name, said.get("*", True)) is False}


def check_way(name, how):
    """Stops if machine.toml changes something about this agent that it can't."""
    where, project = f"{name} under [agents] in .factory/local/machine.toml", settings().get("agents", {}).get(name)
    if project and not project.get("tool"):
        raise Stuck(f"{where} is a script, with no tool to change. It can only be true or false")
    again = how.get("recheck", {})
    for some, can in ((how, WAYS | {"recheck"}), (again, WAYS)):
        if not isinstance(some, dict) or not set(some) <= can or not all(isinstance(some[key], str) for key in WAYS & set(some)):
            raise Stuck(f"{where} can only change {', '.join(sorted(WAYS))}, which are texts, and `recheck`, a table of the same. The rest is the project's, in .factory/factory.toml")
        if "tool" in some and some["tool"] not in {p.name for p in (HERE / "tools").iterdir() if p.is_file()}:
            raise Stuck(f"{where} names the tool \"{some['tool']}\", and there is no such launcher in .factory/tools")


@functools.cache
def was_agent(name):
    """Did the project have an agent of this name once? Then a person didn't misspell it."""
    return mirror_path().is_dir() and bool(mirror("log", "-1", "--format=%h", "-S", f"[agents.{name}]", BASE, "--", ".factory/factory.toml", check=False).stdout.strip())


def with_setting(text, table, key, value):
    """The text of a TOML file with one setting changed, and everything a person wrote around it kept."""
    lines = text.splitlines()
    header = lambda line: re.match(r"\s*\[+\s*([^\]]+?)\s*\]", line)
    start = next((i for i, line in enumerate(lines) if header(line) and header(line)[1] == table), None)
    if start is None:
        raise Stuck(f"there is no [{table}]")
    end = next((i for i in range(start + 1, len(lines)) if header(lines[i])), len(lines))
    setting = re.compile(rf"""(\s*{re.escape(key)}\s*=\s*)("(?:[^"\\]|\\.)*"|'[^']*'|[^\s#]+)(.*)""")
    at = next((i for i in range(start + 1, end) if setting.fullmatch(lines[i])), None)
    if at is not None:
        before, _, after = setting.fullmatch(lines[at]).groups()
        lines[at] = before + dumps(value) + after
    else:
        last = max(i for i in range(start, end) if lines[i].strip() and not lines[i].lstrip().startswith("#"))
        lines.insert(last + 1, f"{key} = {dumps(value)}")
    new, meant = "\n".join(lines) + "\n", tomllib.loads(text)
    inner = meant
    for part in table.split("."):
        inner = inner[part]
    inner[key] = value
    if tomllib.loads(new) != meant:  # it is written in a way this doesn't know
        raise Stuck(f"couldn't change `{key}` in [{table}] without changing something else")
    return new


def base():
    return settings()["project"]["base"]


BASE = "refs/remotes/origin/" + settings()["project"]["base"]


def origin():
    """Where the project is, as this folder was told, without what the person's git makes of it."""
    return out(["git", "config", "--get", "remote.origin.url"], PROJECT)


APPS = {"builder": "client_id", "approver": "approver"}  # the factory's two apps, and the setting under [github] in machine.toml that names each


def repository():
    """The project on GitHub, as OWNER/NAME."""
    if TARGET.get():
        return TARGET.get()
    found = re.search(r"([^/:]+/[^/:]+?)(?:\.git)?/?$", origin())
    if not found:
        raise Stuck(f"the remote `origin` isn't on GitHub: {origin()}")
    return found[1]


def key_of(who, here=HERE):
    """Where the private key of an app is on this machine. `here` is the .factory that uses it."""
    setting, name = {"builder": ("private_key", "github-app.pem"), "approver": ("approver_key", "github-approver.pem")}[who]
    return Path(read_toml(here / "local/machine.toml").get("github", {}).get(setting) or here / "local" / name).expanduser()


def client_id(who, here=HERE):
    """The app of whoever runs the factory here."""
    return read_toml(here / "local/machine.toml").get("github", {}).get(APPS[who], "")


def nameless():
    """What a person has to do about keys that are here without the name of their app, or nothing."""
    found = [who for who in APPS if key_of(who).is_file() and not client_id(who)]
    if not found:
        return ""
    lines = "".join(f'\n  {APPS[who]} = "..."   # the {who}, whose key is {key_of(who)}' for who in found)
    return (f"nothing says which GitHub App these keys belong to. Put this under [github] in {LOCAL / 'machine.toml'}, with the client ID that the app's page on GitHub shows:"
            f"{lines}\nOlder factories had them under [github] in .factory/factory.toml, which isn't read for this any more. To work without an approver, move its key away.")


def needs(who, alone=False):
    """The permissions an app needs. A builder that is alone does the approver's work too."""
    return {"contents": "write", "issues": "write", "pull_requests": "write", "checks": "read", "statuses": "write" if alone or who == "approver" else "read",
            **({"actions": "read"} if who == "builder" else {})}  # it lists pull requests, and GitHub refuses that where a check came from a workflow it can't read


def app(who="builder"):
    return the_app(who, TARGET.get())


@functools.cache
def the_app(who, target):
    """The builder writes: branches, pull requests, comments. The approver judges: results of checks, approvals, merges.

    They are two because GitHub lets nobody approve their own pull request. Without an approver the builder does both, and approves nothing."""
    if nameless():  # an approver that is left out without a word would mean that nothing is approved
        raise Stuck(nameless())
    if who == "approver" and not client_id(who):
        return the_app("builder", target)
    if not client_id(who):
        raise Stuck("the factory works as a GitHub App of its own, and `client_id` under [github] in .factory/local/machine.toml doesn't name one yet. `.factory/factory apps` makes it")
    return App(client_id(who), key_of(who), target or repository())


def as_app(who="builder"):
    """The environment for whatever the factory does on GitHub."""
    try:
        env = app(who).env()
        if TARGET.get():  # scripts that import core work on the same repository
            env["FACTORY_TARGET"] = TARGET.get()
        return env
    except Refused as refused:
        raise Stuck(str(refused)) from refused


PERSONS = "FACTORY_PERSON"  # how an agent's script, which works as the app, still finds the git setup of whoever runs the factory


def persons_git():
    """Where that setup is, to hand on. Only that, and no token: a script has the app's, which reaches nothing but this project."""
    return dumps({k: os.environ[k] for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_SSH", "GIT_SSH_COMMAND") if k in os.environ})


def as_person():
    """The environment for reading what isn't this project's, where the factory's app has no business. It never waits for a password."""
    env = dict(os.environ)
    if PERSONS in env:
        env = {**{k: v for k, v in env.items() if not k.startswith(("GIT_", "GH_", "GITHUB_"))}, **json.loads(env[PERSONS])}
    return {**env, "GIT_TERMINAL_PROMPT": "0"}


@contextlib.contextmanager
def lock(name):
    home = storage() if name == "mirror" else LOCAL
    home.mkdir(parents=True, exist_ok=True)
    with open(home / f"{name}.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def alive(pid):
    try:
        os.kill(int(pid), 0)
    except PermissionError:
        return True
    except (OSError, ValueError):
        return False
    return True


def working(pid):
    """Is this process a run of the factory? After a restart its number can be another program's."""
    return alive(pid) and "factory" in out(["ps", "-p", str(pid), "-o", "command="], check=False).stdout


def mirror(*args, check=True, feed=None, env=None):
    """git as the factory's app. It never runs inside a checkout, where an agent could have changed git's setup."""
    own = as_app() if args[0] in ("push", "fetch", "commit-tree", "tag") else {**os.environ, **ALONE}
    return out(["git", *SAFE, *args], mirror_path(), env={**own, **(env or {})}, check=check, feed=feed)


def refresh():
    with lock("mirror"):
        if not mirror_path().is_dir():
            out(["git", "init", "-q", "--bare", mirror_path()])
        mirror("config", "remote.origin.url", f"{SERVER}/{app().repository}.git")
        mirror("fetch", "-q", "--atomic", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*", "+refs/pull/*/head:refs/pull/*", "+refs/tags/*:refs/tags/*",
               "+refs/factory-hosts/*:refs/factory-hosts/*", "+refs/factory-claims/*:refs/factory-claims/*",
               "+refs/factory-locks/*:refs/factory-locks/*", "+refs/factory-apps/*:refs/factory-apps/*")
    if mirror("rev-parse", "-q", "--verify", BASE, check=False).returncode:
        raise Stuck(f"there is no branch `{base()}` on GitHub; `base` in factory.toml should name the one work lands in")


def sha(ref):
    done = mirror("rev-parse", "-q", "--verify", f"{ref}^{{commit}}", check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


class TooOld(Stuck):
    """This machine's gh can't tell which issues block which. Building as if nothing were blocked would be worse than stopping."""


def gh(*args, check=True, who="builder"):
    done = out(["gh", *args], PROJECT, as_app(who), check=False)
    if done.returncode and 'Unknown JSON field: "blockedBy"' in done.stderr:
        raise TooOld("`gh` on this machine is too old to tell which issues block which, so the factory stops here. Install version 2.94 or newer, such as with `mise install`, and start it again")
    if check and done.returncode:
        raise Stuck(f"`{' '.join(['gh', *map(str, args[:4])])}` failed: {last(done.stderr or done.stdout, 1500)}")
    return done.stdout.strip() if check else done


def web():
    """The project's address on GitHub, for links. Empty if it isn't there."""
    found = re.search(r"github\.com[:/](.+?)(?:\.git)?$", mirror("remote", "get-url", "origin"))
    return f"https://github.com/{found[1]}" if found else ""


def tell(text):
    """Reaches people, with the script that `notify` names. Not being able to is no reason to stop."""
    name = settings()["project"].get("notify")
    if name:
        done = subprocess.run([str(HERE / "tools" / name)], input=hidden(text), text=True, capture_output=True,
                              env={**os.environ, **{k: str(v) for k, v in machine().get(name, {}).items()}})
        if done.returncode:
            print(f"couldn't reach anybody with {name}: {done.stderr.strip()}")


def hidden(text):
    return SECRET.sub("(hidden)", text)


def last(text, limit):
    """The end of a long text. Secrets are hidden first: a cut can take off the start that gives one away."""
    return hidden(text.strip())[-limit:]


def objects(text):
    """Every JSON object in a text, with where it starts and ends. What is inside one doesn't count by itself."""
    reader, at = json.JSONDecoder(), text.find("{")
    while at >= 0:
        try:
            value, end = reader.raw_decode(text, at)
        except ValueError:
            at = text.find("{", at + 1)
            continue
        yield value, at, end
        at = text.find("{", end)


def dumps(value):
    return json.dumps(value, ensure_ascii=False)
