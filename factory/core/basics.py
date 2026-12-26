"""What everything here shares: this project, its settings, git and GitHub."""
import contextlib
import errno
import fcntl
import functools
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import tomllib

from .github import ALONE, SERVER, App, Refused

HERE = Path(__file__).resolve().parent.parent
PROJECT, LOCAL = HERE.parent, HERE / "local"
MIRROR = LOCAL / "mirror.git"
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


def out(command, cwd=None, env=None, check=True, feed=None):
    done = subprocess.run([str(c) for c in command], cwd=cwd, env=env, text=True, capture_output=True, input=feed)
    if check and done.returncode:
        raise Stuck(f"`{' '.join(str(c) for c in command[:5])}` failed: {last(done.stderr or done.stdout, 1500)}")
    return done.stdout.strip() if check else done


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


def agents():
    """Every agent: its name and its settings."""
    return settings().get("agents", {})


def folder(name):
    """Where an agent's prompt and scripts are. Two agents can share one, such as the same job on two kinds of machine."""
    return HERE / "agents" / agents()[name].get("folder", name)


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


@functools.cache
def app(who="builder"):
    """The builder writes: branches, pull requests, comments. The approver judges: results of checks, approvals, merges.

    They are two because GitHub lets nobody approve their own pull request. Without an approver the builder does both, and approves nothing."""
    found = re.search(r"([^/:]+/[^/:]+?)(?:\.git)?/?$", origin())
    if not found:
        raise Stuck(f"the remote `origin` isn't on GitHub: {origin()}")
    names, keys = settings().get("github", {}), machine().get("github", {})
    if who == "approver":
        return App(names["approver"], keys.get("approver_key") or LOCAL / "github-approver.pem", found[1]) if names.get("approver") else app()
    return App(names.get("client_id", ""), keys.get("private_key") or LOCAL / "github-app.pem", found[1])


def as_app(who="builder"):
    """The environment for whatever the factory does on GitHub."""
    try:
        return app(who).env()
    except Refused as refused:
        raise Stuck(str(refused))


@contextlib.contextmanager
def lock(name):
    LOCAL.mkdir(exist_ok=True)
    with own_file(LOCAL / f"{name}.lock") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def own_file(path):
    """Opens a file of the factory's own to write in, and makes it if needed. Never through a link, or a second name of another file, because
    what is written would replace what may be somebody's only copy of something."""
    flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW
    try:
        f = os.fdopen(os.open(path, flags, 0o666), "a+", errors="replace")
    except OSError as error:
        if error.errno != errno.ELOOP:
            raise
        raise Stuck(f"{path} is a link. Take it away")
    if os.fstat(f.fileno()).st_nlink > 1:
        f.close()
        raise Stuck(f"{path} is also another file. Take it away")
    return f


def hold(path, wait=False):
    """A file that only one run at a time can hold, or nothing if another one has it. It is let go when it is closed, and also when the run dies."""
    f = own_file(path)
    try:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    except BlockingIOError:
        f.close()
        return None
    return f


def alive(pid):
    try:
        os.kill(int(pid), 0)
    except PermissionError:
        return True
    except (OSError, ValueError, OverflowError):
        return False
    return True


def working(pid):
    """Is this process a run of the factory? After a restart its number can be another program's."""
    return alive(pid) and "factory" in out(["ps", "-p", str(pid), "-o", "command="], check=False).stdout


def mirror(*args, check=True, feed=None, env=None):
    """git as the factory's app. It never runs inside a checkout, where an agent could have changed git's setup."""
    own = as_app() if args[0] in ("push", "fetch", "commit-tree", "tag") else {**os.environ, **ALONE}
    return out([*in_mirror(), *args], MIRROR, env={**own, **(env or {})}, check=check, feed=feed)


def in_mirror():
    """git in the factory's copy of GitHub. It is told where the repository is: left to look for one, it goes upwards, and finds the project's."""
    if os.path.lexists(MIRROR) and not own_mirror():
        raise Stuck(f"{MIRROR} isn't the factory's own copy of GitHub: it is a link, or damaged. Take it away, and it is made again")
    return ["git", *SAFE, f"--git-dir={MIRROR}"]


def own_mirror():
    """Whether the copy of GitHub is there as a bare repository with all of its own, so that nothing done to it reaches another one, such as the project's,
    or any other file. A checkout can keep its repository anywhere, also here, so git has to say that this one is bare."""
    objects = MIRROR / "objects"
    if MIRROR.is_symlink() or objects.is_symlink() or os.path.lexists(MIRROR / "commondir"):
        return False
    if not (MIRROR / "HEAD").is_file() or not all((MIRROR / name).is_dir() for name in ("objects", "refs")):
        return False
    if any(p.is_symlink() for p in objects.iterdir()):
        return False
    for at, folders, files in os.walk(MIRROR):
        if at == str(MIRROR):  # git never writes into an object that is there, and is told to run no hooks
            folders[:] = [name for name in folders if name not in ("objects", "hooks")]
        for name in folders + files:
            try:
                found = os.lstat(os.path.join(at, name))
            except FileNotFoundError:  # git took it away meanwhile
                continue
            # what is written into a second name of a file replaces what is under the first
            if name != "hooks" and (stat.S_ISLNK(found.st_mode) or stat.S_ISREG(found.st_mode) and found.st_nlink > 1):
                return False
    return out(["git", "config", "--file", MIRROR / "config", "--type=bool", "core.bare"], check=False).stdout.strip() == "true"


def refresh():
    with lock("mirror"):
        if not os.path.lexists(MIRROR):
            out(["git", "init", "-q", "--bare", MIRROR])
        mirror("config", "remote.origin.url", f"{SERVER}/{app().repository}.git")
        mirror("fetch", "-q", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*", "+refs/pull/*/head:refs/pull/*", "+refs/tags/*:refs/tags/*",
               "+refs/factory-hosts/*:refs/factory-hosts/*")
    if mirror("rev-parse", "-q", "--verify", BASE, check=False).returncode:
        raise Stuck(f"there is no branch `{base()}` on GitHub; `base` in factory.toml should name the one work lands in")


def sha(ref):
    done = mirror("rev-parse", "-q", "--verify", f"{ref}^{{commit}}", check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def gh(*args, check=True, who="builder"):
    return out(["gh", *args], PROJECT, as_app(who), check)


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


def dumps(value):
    return json.dumps(value, ensure_ascii=False)
