"""What the launchers share. A launcher reads FACTORY_* and prompt.md, and leaves result.md, usage.json and trace.jsonl."""
import contextlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

RUN = Path(os.environ["FACTORY_RUN_DIR"])
WORKDIR = os.environ["FACTORY_WORKDIR"]
HOME = os.environ["FACTORY_TOOL_HOME"]
MODEL, EFFORT = os.environ.get("FACTORY_MODEL", ""), os.environ.get("FACTORY_EFFORT", "")
LATER = 75
BUSY = re.compile(r"usage limit|rate.?limit|limit reached|hit your .*limit|overloaded|too many requests|resource.?exhausted|quota|\b(429|529|503)\b", re.I)


def prompt():
    return (RUN / "prompt.md").read_text()


def reach():
    """What the project adds to what an agent can reach."""
    return json.loads(os.environ.get("FACTORY_REACH", "{}"))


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
    """Starts the AI tool where it can reach only its checkout, its own login and what this run gave it to read."""
    if shield:
        command = [os.environ["FACTORY_SHIELD"], "--read", str(RUN), "--write", WORKDIR, "--write", login,
                   "--", *command]
    watch, lines, errors = Watch(read), [], []
    child = subprocess.Popen(command, env={**os.environ, **env}, cwd=WORKDIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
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
