"""What a command may reach, and how the OS is asked to hold it, and everything it starts, to that.

The system's own programs stay readable. People's folders, temporary folders, other disks and the sockets of running services
don't, and nothing outside the folders it may write in can be changed. The project adds folders with [reach] read and write.
"""
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shutil


class Missing(Exception):
    """There is nothing here to make a sandbox with."""


def own_mise(place, env):
    """The environment with which mise installs what a project's mise.toml asks for in the checkout, where git doesn't see it, and still finds what the
    person has. Without it, a change that adds a tool would fail every check until somebody installed that tool by hand."""
    if "MISE_DATA_DIR" in env or not (Path(place) / ".git").is_dir():  # the project gave it a folder under [env]
        return {}
    mine, home = Path(place) / ".git/mise", env.get("HOME") or pwd.getpwuid(os.getuid()).pw_dir
    return {"MISE_DATA_DIR": str(mine), "MISE_CACHE_DIR": str(mine / "cache"), "MISE_STATE_DIR": str(mine / "state"),
            "MISE_SHARED_INSTALL_DIRS": f"{home}/.local/share/mise/installs"}


def confined(command, read, write, env, cwd):
    """The command that runs this one where it can reach only these folders, and the environment for it. `env` is what it would have been given, with
    what the project adds in POTAGER_REACH. If it is a checkout, the first folder it may write in is where mise installs things."""
    env = dict(env)
    reach = json.loads(env.pop("POTAGER_REACH", "{}"))
    if not reach.get("confine", True):
        return command, env
    person = pwd.getpwuid(os.getuid()).pw_dir  # not $HOME, which a tool may have been given its own of
    real = lambda p: os.path.realpath(os.path.join(cwd, re.sub(r"^~(?=/|$)", lambda _: person, p)))
    write = [real(p) for p in [*write, *reach.get("write", [])]]
    read = [real(p) for p in [*read, *reach.get("read", [])]]
    home, mac = real("~"), platform.system() == "Darwin"
    path = env.get("PATH", "")
    # Programs a person installed for themselves: mise's, and the one being started.
    read.append(real(env.get("MISE_DATA_DIR", "~/.local/share/mise")))
    read += [real(p) for p in path.split(":") if p and real(p).startswith(home + "/")]
    if write:
        env.update(own_mise(write[0], env))
    program = shutil.which(command[0], path=path or None)
    if program:
        read.append(os.path.dirname(real(program)))
    personal = [home, "/Users", "/Volumes", "/private/tmp", "/private/var/folders"] if mac else \
        [home, "/home", "/root", "/tmp", "/var/tmp", "/mnt", "/media", "/srv", "/run"]
    personal += [real(p) for p in reach.get("cover", [])]
    personal = [p for p in dict.fromkeys(real(p) for p in personal) if os.path.isdir(p)]
    read, write = ([p for p in dict.fromkeys(paths) if os.path.exists(p) and p not in ("/", home)] for paths in (read, write))
    # Shortest first, so a folder inside another one keeps its own rule: the potager's logins stay hidden when .potager can be read.
    plan = sorted([*((p, "hide") for p in personal if p not in read + write), *((p, "read") for p in read if p not in write),
                   *((p, "write") for p in write)], key=lambda x: len(x[0]))
    if mac:
        line = ["sandbox-exec", "-p", _rules(plan, [*read, *write]), *command]
        temporary = [p for p in write if p.endswith("/tmp")]
        if temporary:
            env["TMPDIR"] = temporary[0]
    else:
        line = [*_bwrap(plan), "--chdir", str(cwd), "--", *command]
        env["TMPDIR"] = "/tmp"
    if not shutil.which(line[0], path=path or None):
        raise Missing(f"keeping an agent in its own folder needs {line[0]}, which isn't installed. (`confine = false` under [reach] goes without.)")
    return line, env


def _rules(plan, given):
    """For a Mac's sandbox-exec. Later rules win."""
    rules = '(version 1)(allow default)(deny file-write* (subpath "/"))(allow file-write* (subpath "/dev"))'
    for path, how in plan:
        rules += {"hide": "(deny file-read* file-write* {0})", "read": "(allow file-read* {0})(deny file-write* {0})",
                  "write": "(allow file-read* file-write* {0})"}[how].format(f"(subpath {json.dumps(path)})")
    # The folders on the way to one it was given can be passed through, not looked into.
    above = dict.fromkeys(str(a) for p in given for a in Path(p).parents)
    return rules + (f"(allow file-read-metadata {' '.join(f'(literal {json.dumps(a)})' for a in above)})" if above else "")


def _bwrap(plan):
    line = ["bwrap", "--die-with-parent", "--unshare-pid", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
            "--dev-bind-try", "/dev/dri", "/dev/dri"]
    for path, how in plan:
        line += ["--tmpfs", path] if how == "hide" else ["--ro-bind" if how == "read" else "--bind", path, path]
        if path == "/run":  # names of other computers, and NixOS's programs
            for part in ("/run/systemd/resolve", "/run/current-system"):
                line += ["--ro-bind-try", part, part]
    return line
