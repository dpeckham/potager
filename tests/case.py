"""What the tests of the whole path share: a project of its own, with a fake GitHub and a fake agent, so it costs nothing."""
import json
import os
from pathlib import Path
import random
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/fake"))
import github_app
from once import once


def _can_confine():
    """Inside a sandbox, such as the one that the potager runs these tests in, there may be no other one."""
    command = (["sandbox-exec", "-p", "(version 1)(allow default)"] if sys.platform == "darwin" else
               ["bwrap", "--die-with-parent", "--unshare-pid", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--"])
    return bool(shutil.which(command[0]) and subprocess.run([*command, "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0)


CAN_CONFINE = _can_confine()
if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:  # a shell has what it runs in the background ignore this, and so would every program that a test starts
    signal.signal(signal.SIGINT, signal.default_int_handler)


def takes_long(test):
    """Marks one of the longest tests, which `run.py` starts first, so that none of them is still going by itself at the end."""
    test.takes_long = True
    return test


def free_port():
    """A port for a program that is told which one to use. It isn't one of those that the system hands out, so nothing else is given it in the meantime."""
    for port in random.sample(range(20000, 30000), 100):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise OSError("no port is free")


def hang_up(port, asked, after=0):
    """Asks this machine for something, as `GET /path`, and drops the connection after so many seconds, without waiting for the answer."""
    with socket.create_connection(("127.0.0.1", port)) as browser:
        browser.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))  # closing it resets it
        browser.sendall(f"{asked} HTTP/1.1\r\nHost: localhost:{port}\r\n\r\n".encode())
        time.sleep(after)


class Case(unittest.TestCase):
    def setUp(self):
        at = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, at)
        shutil.copytree(once("project", self.make_project), at, symlinks=True, dirs_exist_ok=True)
        self.live_in(at)
        self.sh("git", "remote", "set-url", "origin", self.remote)

    def live_in(self, at):
        self.at, self.remote, self.project = at, at / "dana/remote.git", at / "demo"  # dana's repository
        self.env = dict(os.environ, FAKE_GH=str(self.at / "gh.json"), PATH=f"{ROOT}/tests/fake:{os.environ['PATH']}", GH_TOKEN="write-token",
                        GIT_CONFIG_GLOBAL=str(self.at / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", GITHUB_API_URL=github_app.URL, GITHUB_SERVER_URL=f"file://{self.at}", PYTHONDONTWRITEBYTECODE="1",
                        GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"url.file://{at}/no-source.insteadOf", GIT_CONFIG_VALUE_0="https://github.com/dpeckham/potager")  # no test asks the real one what is new
        if sys.platform == "darwin" and not CAN_CONFINE:
            self.env["PATH"] = f"{ROOT}/tests/fake/sandboxed:{self.env['PATH']}"

    def make_project(self, at):
        """What every test starts with. It is made once and then copied, so nothing in it may be about this one test."""
        self.live_in(at)
        (self.at / "gitconfig").write_text("[user]\nname=P\nemail=p@x\n[init]\ndefaultBranch=main\n")
        self.sh("git", "init", "-q", "--bare", "-b", "main", self.remote, cwd=self.at)
        self.sh("git", "clone", "-q", self.remote, self.project, cwd=self.at)
        shutil.copytree(ROOT / "potager", self.project / ".potager")
        (self.project / ".potager/local").mkdir()
        for key in ("github-app.pem", "github-approver.pem"):
            shutil.copy(github_app.KEY, self.project / ".potager/local" / key)
        config = self.project / ".potager/potager.toml"
        self.this_machine()
        config.write_text(re.sub('"(claude|codex)"', '"fake"', config.read_text().replace('check      = ""', 'check      = "sh check"')))
        self.turn_on()
        if not CAN_CONFINE:
            config.write_text(config.read_text().replace("[reach]", "[reach]\nconfine = false", 1))
        (self.project / "check").write_text("! grep -q bad app\n")
        (self.project / "app").write_text("one\n")
        self.commit("start")
        self.github(issue={"7": {"title": "Add two"}}, protected=True)

    def this_machine(self, settings="", where=None, approver=True):
        """Writes machine.toml: these settings, and the apps."""
        ((where or self.project) / ".potager/local/machine.toml").write_text(f'{settings}\n[github]\nclient_id = "{github_app.CLIENT}"\n' + f'approver = "{github_app.APPROVER}"\n' * approver)

    def turn_on(self, *names):
        """Takes the comment marks off these agents, or off all but `keep-it-on-brand` and `update-potager`. They come switched off."""
        config = self.project / ".potager/potager.toml"
        wanted = "|".join(names) or r"(?!(?:keep-it-on-brand|update-potager)\])[\w-]+"
        config.write_text(re.sub(rf"^# \[agents\.(?:{wanted})\].*?(?=^$)", lambda block: re.sub("^# ", "", block[0], flags=re.M), config.read_text(), flags=re.S | re.M))

    def sh(self, *args, cwd=None, code=0):
        done = subprocess.run([str(a) for a in args], cwd=cwd or self.project, env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return (done.stdout + done.stderr).strip()

    def commit(self, message, branch="main"):
        self.sh("git", "add", "-A")
        self.sh("git", "commit", "-qm", message)
        self.sh("git", "push", "-q", "origin", f"HEAD:{branch}")

    def github(self, **new):
        path = self.at / "gh.json"
        if new:
            path.write_text(json.dumps(new))
        return json.loads(path.read_text())

    def person_says(self, text, number="7", kind="issue", who="dana"):
        data = self.github()
        said = data[kind][number].setdefault("comments", [])
        said.append({"author": {"login": who}, "body": text, "createdAt": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + f".{time.time_ns() // 1000 % 1000000:06d}Z"})
        self.github(**data)

    def agent(self, script, reviewer="""say '{"problems": []}'"""):
        """The fake agent: a script run in the checkout. TURN says how often it has been called. When it is asked to review, it is `reviewer` instead."""
        # The scripted reviewer supplies findings. Give its sample verdict the accompanying review notes.
        notes = dict(examined="app", verified="Read the change to app.", tests="No tests run.", gaps="Runtime behavior untested.")
        reviewer = reviewer.replace('"problems":', json.dumps(notes)[1:-1] + ', "problems":')
        path = self.project / ".potager/tools/fake"
        path.write_text(f'#!/bin/bash\nset -eu\ncd "$POTAGER_WORKDIR"\nTURN=${{POTAGER_RUN_DIR##*-}}\nsay() {{ echo "$*" > "$POTAGER_RUN_DIR/result.md"; }}\n'
                        f'keep() {{ git add -A; git commit -qm "$1"; }}\nsay done\n'
                        f'if grep -q "`take_out` is for" "$POTAGER_RUN_DIR/prompt.md"; then\n{reviewer}\nexit 0; fi\n{script}\n'.replace("`", "\\`"))
        path.chmod(0o755)

    def only(self, *names):
        """Takes out every agent but these."""
        config = self.project / ".potager/potager.toml"
        config.write_text(re.sub(rf"^\[agents\.(?!({'|'.join(names)})\]).*?(?=^\[)", "", config.read_text(), flags=re.S | re.M))
        for folder in (self.project / ".potager/agents").iterdir():
            if folder.name not in (*names, "_shared"):
                shutil.rmtree(folder)

    def build(self, number=7, code=0):
        return self.sh(self.project / ".potager/potager", "run", "build-feature", number, code=code)

    def jobs(self, where=None):
        """What a machine would do now about issues and pull requests, and then about what was merged."""
        script = ("import json, sys; sys.path.insert(0, '.potager'); from core import basics, flow; basics.refresh(); n = flow.now(); am = {*basics.machine().get('is', [])}\n"
                  "print(json.dumps([[*w] for w, _ in flow.jobs(n, am) + flow.unreviewed(n, am)]))")
        return json.loads(self.sh("python3", "-c", script, cwd=where).splitlines()[-1])

    def go_on(self, where=None, but=()):
        """Does all of it, one after another, until there is nothing left. Returns what was done, and all that was said."""
        did, said = [], ""
        for _ in range(40):
            job = next((j for j in self.jobs(where) if j[0] not in but), None)
            if not job:
                return did, said
            done = subprocess.run([str((where or self.project) / ".potager/potager"), "run", *job], cwd=where or self.project, env=self.env, capture_output=True, text=True)
            did.append(job[0])
            said += done.stdout + done.stderr
        self.fail(f"it never ends: {did}\n{said}")

    def land(self, number=7):
        """From an issue to the base branch, without the review after it."""
        said = self.build(number)
        return said + self.go_on(but=("review-changes", "build-feature"))[1]

    def run_(self, *args, code=0):
        return self.sh(self.project / ".potager/potager", *args, code=code)

    def records(self, name="runs"):
        git = lambda *a: self.sh("git", "--git-dir", self.remote, *a).splitlines()
        return [json.loads(line) for p in git("ls-tree", "-r", "--name-only", "potager-records") if p.startswith("days/") and p.endswith(f"/{name}.jsonl")
                for line in git("show", f"potager-records:{p}")]

    def main(self, file):
        return self.sh("git", "--git-dir", self.remote, "show", f"main:{file}")

    def said(self, number="7", kind="issue"):
        return self.github()[kind][number]["comments"][-1]["body"]

    def branches(self):
        return self.sh("git", "--git-dir", self.remote, "branch", "--format=%(refname:short)").split()

    def idea(self, text="one\nidea\n", file="app", title="An idea", also=(), **more):
        """A pull request that a person made while exploring."""
        self.sh("git", "checkout", "-qB", "idea", "origin/main")
        if text is None:  # it takes the file away
            self.sh("git", "rm", "-q", file)
        else:
            (self.project / file).parent.mkdir(exist_ok=True)
            for name in (file, *also):
                (self.project / name).write_text(text)
                self.sh("git", "add", name)
        self.sh("git", "commit", "-qm", "idea")
        self.sh("git", "push", "-qf", "origin", "HEAD:idea")
        self.sh("git", "checkout", "-q", "main")
        self.github(protected=True, pr={"9": {"title": title, "headRefName": "idea", "author": "dana", **more}})
