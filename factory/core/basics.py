"""What everything here shares: this project, its settings, git and GitHub."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tomllib

HERE = Path(__file__).resolve().parent.parent
PROJECT, LOCAL = HERE.parent, HERE / "local"
MIRROR = LOCAL / "mirror.git"
MACHINE = os.environ.get("FACTORY_MACHINE") or socket.gethostname()
SAFE = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "commit.gpgSign=false",
        "-c", "user.name=factory", "-c", "user.email=factory@localhost"]
SECRET = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{40,}|\bsk-[\w-]{30,}|\bAKIA[A-Z0-9]{16}\b|"
                    r"\bxox[abprs]-[\w-]{20,}|\bsk\.eyJ[\w.-]{30,}")
OURS = "<!-- by the factory -->"  # on everything it writes on GitHub, so it knows its own words from a person's
NOTHING = 10  # what a script exits with when there is nothing to do


class Stuck(Exception):
    """The work can't go on. The message is for the person who asked."""


def out(command, cwd=None, env=None, check=True, feed=None):
    done = subprocess.run([str(c) for c in command], cwd=cwd, env=env, text=True, capture_output=True, input=feed)
    if check and done.returncode:
        raise Stuck(f"`{' '.join(str(c) for c in command[:5])}` failed: {(done.stderr or done.stdout).strip()[-1500:]}")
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


def agents():
    """Every agent: its name and its agent.toml."""
    return {p.parent.name: read_toml(p) for p in sorted((HERE / "agents").glob("*/agent.toml"))}


def base():
    return settings()["project"]["base"]


BASE = "refs/remotes/origin/" + settings()["project"]["base"]


@contextlib.contextmanager
def lock(name):
    LOCAL.mkdir(exist_ok=True)
    with open(LOCAL / f"{name}.lock", "w") as f:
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


def mirror(*args, check=True, feed=None, env=None):
    """git with the person's login. It never runs inside a checkout, where an agent could have changed git's setup."""
    return out(["git", *SAFE, *args], MIRROR, env={**os.environ, **env} if env else None, check=check, feed=feed)


def refresh():
    with lock("mirror"):
        if not MIRROR.is_dir():
            address = out(["git", "remote", "get-url", "origin"], PROJECT)
            out(["git", "init", "-q", "--bare", MIRROR])
            mirror("remote", "add", "origin", address)
        mirror("fetch", "-q", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*", "+refs/pull/*/head:refs/pull/*", "+refs/tags/*:refs/tags/*")
    if mirror("rev-parse", "-q", "--verify", BASE, check=False).returncode:
        raise Stuck(f"there is no branch `{base()}` on GitHub; `base` in factory.toml should name the one work lands in")


def sha(ref):
    done = mirror("rev-parse", "-q", "--verify", f"{ref}^{{commit}}", check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def gh(*args, check=True):
    """GitHub, on the repository `origin` names. In a fork, gh can choose the one it was forked from by itself."""
    found = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", out(["git", "remote", "get-url", "origin"], PROJECT))
    return out(["gh", *args], PROJECT, env={**os.environ, "GH_REPO": found[1]} if found else None, check=check)


def web():
    """The project's address on GitHub, for links. Empty if it isn't there."""
    found = re.search(r"github\.com[:/](.+?)(?:\.git)?$", mirror("remote", "get-url", "origin"))
    return f"https://github.com/{found[1]}" if found else ""


def tell(text):
    """Reaches people, with the script that `notify` names. Not being able to is no reason to stop."""
    name = settings()["project"].get("notify")
    if name:
        done = subprocess.run([str(HERE / "tools" / name)], input=text, text=True, capture_output=True,
                              env={**os.environ, **{k: str(v) for k, v in machine().get(name, {}).items()}})
        if done.returncode:
            print(f"couldn't reach anybody with {name}: {done.stderr.strip()}")


def hidden(text):
    return SECRET.sub("(hidden)", text)


def dumps(value):
    return json.dumps(value, ensure_ascii=False)
