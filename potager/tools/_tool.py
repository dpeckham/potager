"""What the launchers share. A launcher reads POTAGER_* and prompt.md, and leaves result.md, usage.json and trace.jsonl."""
import contextlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.basics import last

RUN = Path(os.environ["POTAGER_RUN_DIR"])
WORKDIR = os.environ["POTAGER_WORKDIR"]
HOME = os.environ["POTAGER_TOOL_HOME"]
MODEL, EFFORT = os.environ.get("POTAGER_MODEL", ""), os.environ.get("POTAGER_EFFORT", "")
LATER = 75
BUSY = re.compile(r"usage limit|rate.?limit|limit reached|hit your .*limit|overloaded|too many requests|resource.?exhausted|quota|\b(429|529|503)\b", re.I)


def prompt():
    return (RUN / "prompt.md").read_text()


def reach():
    """What the project adds to what an agent can reach."""
    return json.loads(os.environ.get("POTAGER_REACH", "{}"))


def program(name):
    """Where a tool is. mise gets and finds it, in the version that potager.toml asks for.

    This isn't in the sandbox yet, and mise runs what a mise.toml tells it to. So it never looks from the checkout, where an agent could have written one."""
    version = os.environ.get("POTAGER_TOOL_VERSION", "latest")
    if not version:
        found = shutil.which(name)
        if not found:
            finish(1, "", error=f"{name} isn't on the PATH. With a version under [tools] in potager.toml, mise gets it")
        return os.path.realpath(found)
    if not shutil.which("mise"):
        finish(1, "", error=f'mise isn\'t installed, and it is what gets {name}. (`{name} = ""` under [tools] in potager.toml uses the one on the PATH)')
    # Build caches are writable by PRs. Use the host's mise to locate the agent that receives the login.
    host = {k: v for k, v in os.environ.items() if k not in ("MISE_DATA_DIR", "MISE_CACHE_DIR", "MISE_STATE_DIR", "CARGO_HOME", "RUSTUP_HOME")}
    done = subprocess.run(["mise", "exec", f"{name}@{version}", "--", "sh", "-c", 'command -v "$0"', name], cwd="/", text=True, capture_output=True,
                          env={**host, "MISE_ACTIVATE_AGGRESSIVE": "1"})  # or another one that is earlier on the PATH is found
    if done.returncode or not done.stdout.strip():
        finish(1, "", error=f"mise couldn't get {name} {version}: {last(done.stderr, 1500)}")
    # The sandbox exposes the resolved install directory, not mise's "latest" symlink.
    return os.path.realpath(done.stdout.strip())


def temporary():
    """For what a tool keeps meanwhile: in the checkout, where git doesn't see it, not in the folder everyone shares."""
    folder = Path(WORKDIR) / ".git/tmp"
    folder.mkdir(exist_ok=True)
    return str(folder)


def may_i():
    """The command that a tool asks before each step, as one line of shell. All it needs is in this run's folder, which an agent can't change."""
    shutil.copy(Path(__file__).resolve().parent / "_policy.py", RUN / "policy.py")
    ask = RUN / "may-i"
    # On Linux the host mise Python's standard library can be hidden by bwrap.
    # The policy only needs the standard library available in the system image.
    python = "/usr/bin/python3" if sys.platform == "linux" and os.access("/usr/bin/python3", os.X_OK) else os.path.realpath(sys.executable)
    ask.write_text("#!/bin/sh\n" + shlex.join([python, "-I", str(RUN / "policy.py"), str(RUN / "policy.json"), WORKDIR]) + " || exit 2\n")
    ask.chmod(0o755)
    return shlex.quote(str(ask))


def nothing_in_login(*names):
    """A login folder is kept between runs. What would steer every agent after this one doesn't belong in it."""
    found = [str(Path(HOME) / name) for name in names if (Path(HOME) / name).exists()]
    if found:
        finish(1, "", error=f"The potager's agents are only told what is in the potager, but this would be read too: {', '.join(found)}. Take it out.")


class Watch:
    """Keeps what the agent did and how long each thing took: every step in trace.jsonl, and a summary in spent.json."""

    def __init__(self, read):
        self.read, self.open, self.done, self.began = read, {}, [], time.time()
        self.file = open(RUN / "trace.jsonl", "a")

    def write(self, **entry):
        self.file.write(json.dumps(entry) + "\n")
        self.file.flush()

    def line(self, line):
        """`read` turns one of the tool's events into ("start", id, name, command) or ("end", id, [seconds])."""
        try:
            event = json.loads(line)
            steps = list(self.read(event)) if isinstance(event, dict) else []
        except (ValueError, KeyError, TypeError, AttributeError):
            return  # a tool changed what it prints; the work matters more than the record of it
        now = time.time()
        for kind, key, *rest in steps:
            if kind == "start":
                self.open[key] = (now, rest[0], rest[1] or "")
                self.write(at=now, step=key, tool=rest[0], what=rest[1] or "")
            elif key in self.open:
                at, tool, what = self.open.pop(key)
                at = now - rest[0] if rest and rest[0] is not None else at
                self.done.append((at, now, tool, what))
                self.write(at=now, step=key, seconds=round(now - at, 1))

    def close(self):
        now = time.time()
        self.done += [(at, now, tool, what) for at, tool, what in self.open.values()]
        busy, until, groups = 0, 0, {}
        for at, end, tool, what in sorted(self.done):  # steps can run side by side, so time is not simply added up
            busy, until = busy + max(0, end - max(at, until)), max(until, end)
            group = groups.setdefault(same(what) or tool, [0, 0])
            group[0], group[1] = group[0] + 1, group[1] + end - at
        longest = sorted(groups.items(), key=lambda g: -g[1][1])
        (RUN / "spent.json").write_text(json.dumps({
            "thinking": round(now - self.began - busy), "working": round(busy), "steps": len(self.done),
            "on": [{"what": w, "times": n, "seconds": round(t)} for w, (n, t) in longest]}))
        self.file.close()


def same(command):
    """A command without the parts that vary from run to run, so `cargo test | tail -20` and `cargo test` count together."""
    line = re.sub(r"^\S*/?(?:ba|z)?sh -l?c (['\"])(.*)\1$", r"\2", command.strip(), flags=re.S).split("\n")[0]
    line = re.sub(r"^cd [^;&]+(?:&&|;)\s*", "", line)
    return re.split(r"\s*(?:\d?>|\||;)", line)[0].strip()


def launch(command, text, env, shield=True, login=HOME, read=lambda event: ()):
    """Starts the AI tool where it can reach only its checkout, its own login and what this run gave it to read.

    One that brings its own sandbox isn't in one yet when it starts, so it starts outside the checkout and has to be told where that is."""
    if shield:
        command = [sys.executable, os.environ["POTAGER_SHIELD"], "--read", str(RUN), "--write", WORKDIR, "--write", login,
                   "--", *command]
    watch, lines, errors = Watch(read), [], []
    child = subprocess.Popen(command, env={**os.environ, **env}, cwd=WORKDIR if shield else RUN, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)

    def feed():
        with contextlib.suppress(OSError):
            child.stdin.write(text)
            child.stdin.close()

    sides = [threading.Thread(target=feed), threading.Thread(target=lambda: errors.append(child.stderr.read()))]
    for side in sides:
        side.start()
    for line in child.stdout:
        lines.append(line)
        watch.line(line)
    code = child.wait()
    for side in sides:
        side.join()
    watch.close()
    sys.stderr.write(errors[0])
    return subprocess.CompletedProcess(command, code, "".join(lines), errors[0])


def finish(code, result, usage=None, error=""):
    (RUN / "result.md").write_text((result or error or "").strip() + "\n")
    if usage:
        (RUN / "usage.json").write_text(json.dumps(usage))
    if code and BUSY.search(f"{error} {result}"):
        code = LATER
    print(result)
    if error:
        print(error, file=sys.stderr)
    sys.exit(code)
