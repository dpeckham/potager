"""The whole path with a fake GitHub and a fake agent, so it costs nothing. Run: python3 -m unittest discover tests"""
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests/fake"))
import github_app


def _can_confine():
    if sys.platform == "darwin":
        return True
    bwrap = shutil.which("bwrap")
    return bool(bwrap and subprocess.run([bwrap, "--die-with-parent", "--unshare-pid", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--", "true"],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0)


CAN_CONFINE = _can_confine()


class Case(unittest.TestCase):
    def setUp(self):
        self.at = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.at)
        self.remote, self.project = self.at / "remote.git", self.at / "demo"
        (self.at / "gitconfig").write_text("[user]\nname=P\nemail=p@x\n[init]\ndefaultBranch=main\n")
        self.env = dict(os.environ, FAKE_GH=str(self.at / "gh.json"), PATH=f"{ROOT}/tests/fake:{os.environ['PATH']}", GH_TOKEN="write-token",
                        GIT_CONFIG_GLOBAL=str(self.at / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", GITHUB_API_URL=github_app.URL, GITHUB_SERVER_URL=f"file://{self.at.parent}", PYTHONDONTWRITEBYTECODE="1")
        self.sh("git", "init", "-q", "--bare", "-b", "main", self.remote, cwd=self.at)
        self.sh("git", "clone", "-q", self.remote, self.project, cwd=self.at)
        shutil.copytree(ROOT / "factory", self.project / ".factory")
        (self.project / ".factory/local").mkdir()
        for key in ("github-app.pem", "github-approver.pem"):
            shutil.copy(github_app.KEY, self.project / ".factory/local" / key)
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('client_id = ""', f'client_id = "{github_app.CLIENT}"').replace('approver  = ""', f'approver  = "{github_app.APPROVER}"'))
        config.write_text(re.sub('"(claude|codex)"', '"fake"', config.read_text().replace('check      = ""', 'check      = "sh check"')))
        if not CAN_CONFINE:
            config.write_text(config.read_text().replace("[reach]", "[reach]\nconfine = false", 1))
        (self.project / "check").write_text("! grep -q bad app\n")
        (self.project / "app").write_text("one\n")
        self.commit("start")
        self.github(issue={"7": {"title": "Add two"}}, protected=True)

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

    def person_says(self, text, number="7", kind="issue"):
        data = self.github()
        said = data[kind][number].setdefault("comments", [])
        said.append({"author": {"login": "dana"}, "body": text, "createdAt": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + f".{time.time_ns() // 1000 % 1000000:06d}Z"})
        self.github(**data)

    def agent(self, script, reviewer="""say '{"problems": []}'"""):
        """The fake agent: a script run in the checkout. TURN says how often it has been called. When it is asked to review, it is `reviewer` instead."""
        path = self.project / ".factory/tools/fake"
        path.write_text(f'#!/bin/bash\nset -eu\ncd "$FACTORY_WORKDIR"\nTURN=${{FACTORY_RUN_DIR##*-}}\nsay() {{ echo "$*" > "$FACTORY_RUN_DIR/result.md"; }}\n'
                        f'keep() {{ git add -A; git commit -qm "$1"; }}\nsay done\n'
                        f'if grep -q "`take_out` is for" "$FACTORY_RUN_DIR/prompt.md"; then\n{reviewer}\nexit 0; fi\n{script}\n'.replace("`", "\\`"))
        path.chmod(0o755)

    def only(self, *names):
        """Takes out every agent but these."""
        config = self.project / ".factory/factory.toml"
        config.write_text(re.sub(rf"^\[agents\.(?!({'|'.join(names)})\]).*?(?=^\[)", "", config.read_text(), flags=re.S | re.M))
        for folder in (self.project / ".factory/agents").iterdir():
            if folder.name not in (*names, "_shared"):
                shutil.rmtree(folder)

    def build(self, number=7, code=0):
        return self.sh(self.project / ".factory/factory", "run", "build", number, code=code)

    def jobs(self, where=None):
        """What a machine would do now about issues and pull requests, and then about what was merged."""
        script = ("import json, sys; sys.path.insert(0, '.factory'); from core import basics, flow; basics.refresh(); n = flow.now(); am = {*basics.machine().get('is', [])}\n"
                  "print(json.dumps([[*w] for w, _ in flow.jobs(n, am) + flow.unreviewed(n, am)]))")
        return json.loads(self.sh("python3", "-c", script, cwd=where).splitlines()[-1])

    def go_on(self, where=None, but=()):
        """Does all of it, one after another, until there is nothing left. Returns what was done, and all that was said."""
        did, said = [], ""
        for _ in range(40):
            job = next((j for j in self.jobs(where) if j[0] not in but), None)
            if not job:
                return did, said
            done = subprocess.run([str((where or self.project) / ".factory/factory"), "run", *job], cwd=where or self.project, env=self.env, capture_output=True, text=True)
            did.append(job[0])
            said += done.stdout + done.stderr
        self.fail(f"it never ends: {did}\n{said}")

    def land(self, number=7):
        """From an issue to the base branch, without the review after it."""
        said = self.build(number)
        return said + self.go_on(but=("review", "build"))[1]

    def run_(self, *args, code=0):
        return self.sh(self.project / ".factory/factory", *args, code=code)

    def records(self, name="runs"):
        git = lambda *a: self.sh("git", "--git-dir", self.remote, *a).splitlines()
        return [json.loads(line) for p in git("ls-tree", "-r", "--name-only", "factory-records") if p.startswith("days/") and p.endswith(f"/{name}.jsonl")
                for line in git("show", f"factory-records:{p}")]

    def main(self, file):
        return self.sh("git", "--git-dir", self.remote, "show", f"main:{file}")

    def said(self, number="7", kind="issue"):
        return self.github()[kind][number]["comments"][-1]["body"]

    def branches(self):
        return self.sh("git", "--git-dir", self.remote, "branch", "--format=%(refname:short)").split()

    def idea(self, text="one\nidea\n", file="app", title="An idea", **more):
        """A pull request that a person made while exploring."""
        self.sh("git", "checkout", "-qB", "idea", "origin/main")
        if text is None:  # it takes the file away
            self.sh("git", "rm", "-q", file)
        else:
            (self.project / file).parent.mkdir(exist_ok=True)
            (self.project / file).write_text(text)
            self.sh("git", "add", file)
        self.sh("git", "commit", "-qm", "idea")
        self.sh("git", "push", "-qf", "origin", "HEAD:idea")
        self.sh("git", "checkout", "-q", "main")
        self.github(protected=True, pr={"9": {"title": title, "headRefName": "idea", "author": "dana", **more}})


class Path_(Case):
    def test_an_issue_lands_and_is_recorded(self):
        self.agent('echo two >> app; keep two; say "Two is there."; echo \'{"cost_usd": 0.5}\' > "$FACTORY_RUN_DIR/usage.json"')
        self.land()
        self.assertEqual(self.main("app"), "one\ntwo")
        self.assertEqual(self.github()["issue"]["7"]["state"], "CLOSED")
        self.assertEqual(self.github()["pr"]["8"]["headRefName"], "factory/issue-7")
        self.assertIn("Two is there.", self.github()["issue"]["7"]["comments"][0]["body"])
        self.assertIn("Landed on `main`", self.said())
        built, landed = self.records()
        self.assertEqual((built["outcome"], built["cost_usd"], landed["outcome"], landed["by"]), ("proposed", 0.5, "landed", "build"))
        self.assertEqual((landed["total"]["cost_usd"], landed["total"]["first_try"]), (0.5, True))
        self.assertEqual(self.branches(), ["factory-records", "main"])
        self.assertIn("landed", self.sh(self.project / ".factory/factory", "status"))
        self.sh("git", "pull", "-q", "origin", "main")
        self.sh("git", "revert", "-m", "1", "--no-edit", "HEAD")  # one change comes out in one go
        self.assertEqual((self.project / "app").read_text(), "one\n")

    def test_a_failed_check_goes_back_to_the_agent(self):
        self.agent('if [ $TURN = 1 ]; then echo bad >> app; else grep -q "fast check" "$FACTORY_RUN_DIR/prompt.md"; sed s/bad/good/ app > new; mv new app; fi; keep x')
        self.land()
        self.assertEqual(self.main("app"), "one\ngood")

    def test_work_that_cannot_be_fixed_stops_and_says_so(self):
        self.agent('[ $TURN = 1 ] || exit 0; echo bad >> app; keep x')
        self.build(code=1)
        self.assertIn("still wrong", self.said())
        self.assertEqual((self.main("app"), self.branches()), ("one", ["factory-records", "main"]))

    def test_a_question_reaches_the_person(self):
        self.agent('say "Which bank account?"')
        self.build(code=1)
        self.assertIn("Which bank account?", self.said())

    def test_uncommitted_work_is_not_lost(self):
        self.agent('[ $TURN = 1 ] && echo two >> app || keep two')
        self.land()
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_a_product_change_cannot_change_the_factory(self):
        self.agent('if [ $TURN = 1 ]; then echo "# x" >> .factory/factory.toml; echo two >> app; else git checkout -q origin/main -- .factory; fi; keep x')
        self.land()
        self.assertNotIn("# x", self.main(".factory/factory.toml"))
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_private_keys_stay_out_of_reports(self):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('notify     = ""', 'notify     = "capture"'))
        capture = self.project / ".factory/tools/capture"
        capture.write_text(f'#!/bin/sh\ncat > "{self.at}/notice"\n')
        capture.chmod(0o755)
        label = "RSA PRIVATE KEY"
        key = f"-----BEGIN {label}-----\nfirst-part\nsecond-part\n-----END {label}-----"
        self.agent(f"say 'before\n{key}\nafter\n-----BEGIN {label}-----\nunfinished'")
        output = self.build(code=1)
        record, = self.records()
        answer = self.sh("git", "--git-dir", self.remote, "show", f"factory-records:{record['folder']}/answer-1.md")
        for report in (output, self.said(), (self.at / "notice").read_text(), record["said"], answer):
            self.assertIn("before\n(hidden)\nafter\n(hidden)", report)
            self.assertNotIn("unfinished", report)
        self.assertEqual(record["outcome"], "stuck")

    def test_a_long_private_key_stays_hidden_when_an_agent_fails(self):
        label = "RSA PRIVATE KEY"
        body = "\n".join(f"key-material-{n:03}" for n in range(200))  # longer than what a failure quotes
        self.agent(f"say '-----BEGIN {label}-----\n{body}\n-----END {label}-----\nafter'; exit 1")
        output = self.build(code=1)
        record, = self.records()
        for report in (output, self.said(), record["said"]):
            self.assertIn("(hidden)\nafter", report)
            self.assertNotIn("key-material", report)

    def test_a_long_private_key_stays_hidden_when_mise_fails(self):
        label = "RSA PRIVATE KEY"
        body = "\n".join(f"key-material-{n:03}" for n in range(200))
        place = self.at / "bin"
        place.mkdir()
        (place / "mise").write_text(f"#!/bin/sh\ncat >&2 <<'E'\n-----BEGIN {label}-----\n{body}\n-----END {label}-----\nafter\nE\nexit 1\n")
        (place / "mise").chmod(0o755)
        self.env["PATH"] = f"{place}:{self.env['PATH']}"
        config = self.project / ".factory/factory.toml"
        text = config.read_text().replace('"fake"\n', '"claude"\n').replace('claude = ""', 'claude = "1"')
        config.write_text(re.sub(r'^(claude *= )".*?"', r'\1"1"', text, flags=re.M))
        self.commit("claude from mise")
        output = self.build(code=1)
        record, = self.records()
        for report in (output, self.said(), record["said"]):
            self.assertIn("(hidden)\nafter", report)
            self.assertNotIn("key-material", report)

    def test_an_unfinished_key_does_not_end_the_wait_for_a_person(self):
        label = "RSA PRIVATE KEY"
        unfinished = f"-----BEGIN {label}-----"
        self.agent(f"echo '{unfinished}' > \"$FACTORY_RUN_DIR/result.md\"")
        self.idea()
        self.person_says("Change something", "9", "pr")
        self.assertEqual(self.go_on(but=("review",))[0], ["fix"])
        comment = self.said("9", "pr")
        for kept in ("(hidden)", "Answer in a comment", "<!-- factory: waits for a person -->"):
            self.assertIn(kept, comment)
        self.assertEqual((self.main("app"), self.github()["pr"]["9"].get("state", "OPEN")), ("one", "OPEN"))

    def test_a_secret_does_not_land(self):
        self.agent(f'[ $TURN = 1 ] || exit 0; echo ghp_{"a" * 36} >> app; keep x')
        self.build(code=1)
        self.assertEqual(self.main("app"), "one")

    def test_work_that_landed_meanwhile_is_kept(self):
        self.agent(f'echo two > b; keep b\nif [ $TURN = 1 ]; then cd {self.project}; echo c > c; git add c; git -c user.name=a -c user.email=a@x commit -qm c; git push -q origin HEAD:main; fi')
        self.land()
        self.assertEqual((self.main("b"), self.main("c")), ("two", "c"))

    def test_a_pull_request_from_a_person_goes_through_the_same_gate(self):
        self.agent("exit 1")
        self.idea()
        self.assertEqual(self.go_on(but=("review",))[0], ["gate", "merge"])
        self.assertEqual(self.main("app"), "one\nidea")
        self.assertEqual((self.github()["pr"]["9"]["state"], self.records()[-1]["by"]), ("MERGED", ""))
        self.assertIn("idea", self.branches())  # it is theirs to clear away

    def test_only_one_machine_does_a_job(self):
        claim = lambda who: self.sh("git", "push", "-qf", "origin", self.sh("git", "commit-tree", "HEAD^{tree}", "-m", who) + ":refs/heads/factory/issue-7")
        self.agent("echo two >> app; keep two")
        claim("factory claim another-machine 1 x")
        self.assertIn("being worked on by another-machine", self.build(code=11))
        claim(f"factory claim {socket.gethostname()} 999999999 x")  # a run here that died gives its job back
        self.land()
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_neither_the_agent_nor_the_check_gets_a_login(self):
        self.agent('env > seen-by-agent; echo "env > seen-by-check" >> check; keep x')
        self.build()
        place = self.project / ".factory/local/checkouts/1"
        for name in ("seen-by-agent", "seen-by-check"):
            self.assertNotRegex((place / name).read_text(), "write-token|app-token|approver-token")

    @unittest.skipUnless(CAN_CONFINE, "nested sandbox unavailable")
    def test_programs_are_not_started_from_inside_a_checkout(self):
        """Programs can be stand-ins, such as mise's, that do what a file in the current folder says. Outside the sandbox that can't be the agent's."""
        places = self.at / "stand-ins"
        places.mkdir()
        for name, real in (("python3", os.path.realpath(sys.executable)), ("git", shutil.which("git"))):
            (places / name).write_text(f'#!/bin/sh\n[ -f told ] && [ -r "{self.project}/app" ] && echo {name} "$@" >> "{self.at}/escaped"\nexec "{real}" "$@"\n')
            (places / name).chmod(0o755)
        self.agent('PATH=${PATH#*:}; touch told; [ $TURN = 1 ] && echo bad >> app || { echo one > app; echo two >> app; }; keep x')
        self.env["PATH"] = f"{places}:{self.env['PATH']}"
        self.land()
        self.assertEqual(self.main("app"), "one\ntwo")
        self.assertEqual((self.at / "escaped").read_text() if (self.at / "escaped").exists() else "", "")

    def test_everything_on_github_is_done_by_the_app(self):
        self.agent('echo two >> app; git config user.name Somebody; keep two')
        self.land()
        self.assertEqual(self.github()["pr"]["8"]["mergedBy"], "demo-approver")
        self.run_("run", "security")
        before = self.sh("git", "rev-parse", "HEAD")
        for branch in (f"{before}..main", "factory-records"):
            who = self.sh("git", "--git-dir", self.remote, "log", "--no-merges", "--format=%an <%ae>%n%cn <%ce>", branch).splitlines()
            self.assertEqual(set(who), {github_app.WHO}, branch)
        # and git gives GitHub the app's token, also where the person's own git would go in as them
        (self.at / "gitconfig").write_text('[credential]\nhelper = "!echo password=mine #"\n[url "git@github.com:"]\ninsteadOf = https://github.com/\n')
        self.env["GITHUB_SERVER_URL"] = "https://github.com"
        self.sh("git", "remote", "set-url", "origin", "git@github.com:me/remote.git")
        script = """
import subprocess, sys
sys.path.insert(0, '.factory')
from core.basics import as_app
run = lambda *c, feed='': print(subprocess.run(['git', *c], env=as_app(), input=feed, text=True, capture_output=True).stdout.strip())
run('remote', 'get-url', '--push', 'origin')
run('credential', 'fill', feed='protocol=https\\nhost=github.com\\n\\n')
"""
        self.assertEqual(self.sh("python3", "-c", script).splitlines(),
                         ["https://github.com/me/remote.git", "protocol=https", "host=github.com", "username=x-access-token", "password=app-token"])

    def test_in_a_fork_everything_goes_to_the_fork(self):
        """gh left to itself can choose the repository it was forked from. So can a person's own setup of gh."""
        (self.at / "bin").mkdir()
        gh = self.at / "bin/gh"
        gh.write_text(f'''#!/bin/sh\necho "$GH_HOST $GH_REPO $*" >> "{self.at}/asked"\necho 'src="data:image/png;base64,eA=="'\n''')
        gh.chmod(0o755)
        self.env.update(PATH=f"{gh.parent}:{self.env['PATH']}", GITHUB_SERVER_URL="https://github.com", GH_HOST="elsewhere.example", GH_REPO="them/my.fork")
        script = """
import sys
from pathlib import Path
sys.path.insert(0, '.factory')
from core.basics import gh
from core.work import with_pictures
gh('issue', 'list')
with_pictures('https://github.com/user-attachments/assets/1-2', Path(sys.argv[1]))
"""
        for address in ("https://github.com/me/my.fork", "git@github.com:me/my.fork", "ssh://git@github.com/me/my.fork"):
            for end in ("", ".git", "/"):
                self.sh("git", "remote", "set-url", "origin", address + end)
                self.sh("python3", "-c", script, self.at / "pictures")
                listed, pictured = (self.at / "asked").read_text().splitlines()
                self.assertEqual(listed, "github.com github.com/me/my.fork issue list", address + end)
                self.assertTrue(pictured.endswith("context=me/my.fork"), pictured)
                (self.at / "asked").unlink()

    def test_without_its_app_the_factory_does_nothing(self):
        self.agent("echo two >> app; keep two")
        key = self.project / ".factory/local/github-app.pem"
        subprocess.run(["openssl", "genrsa", "-out", str(key), "2048"], check=True, capture_output=True)
        self.assertIn("doesn't accept the app's key", self.build(code=1))
        key.unlink()
        self.assertIn("private key of the factory's GitHub App isn't at", self.build(code=1))
        self.assertEqual((self.main("app"), self.branches()), ("one", ["main"]))

    @unittest.skipUnless(CAN_CONFINE, "nested sandbox unavailable")
    def test_what_an_agent_sets_up_in_git_stays_in_the_sandbox(self):
        """git starts the programs that a checkout's own setup names."""
        note = f"echo ran >> {self.at}/escaped; echo ran >> .git/ran"
        self.agent(f"""echo two >> app; keep two
git config filter.x.clean '{note}; cat'; git config filter.x.smudge '{note}; cat'; echo '* filter=x' > .git/info/attributes; rm -f {self.at}/escaped .git/ran; touch app""")
        self.land()
        self.github(**{**self.github(), "issue": {"9": {"title": "Another"}}})
        self.build(9)  # the next job, in the same checkout
        self.assertTrue((self.project / ".factory/local/checkouts/1/.git/ran").exists())  # so this tests something
        self.assertFalse((self.at / "escaped").exists())
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_what_is_checked_is_what_lands(self):
        """Not what git in the checkout says, since an agent decides how that is set up."""
        self.agent(f"""[ $TURN = 1 ] || exit 0; echo ghp_{"a" * 36} >> app; keep x
git config diff.x.textconv 'echo nothing to see #'; echo '* diff=x' > .git/info/attributes""")
        self.assertIn("password or key", self.build(code=1))
        self.agent('[ $TURN = 1 ] || exit 0; git mv .factory/LICENSE elsewhere; keep x')
        self.assertIn("can't also change the factory", self.build(code=1))
        self.assertEqual(self.main("app"), "one")

    def probe(self, script):
        path = self.project / ".factory/probes/size"
        path.write_text(f"#!/bin/sh\n{script}\n")
        path.chmod(0o755)
        self.commit("a probe")

    def grow(self, text):
        (self.project / "app").write_text(text)
        self.commit("grow")

    def test_numbers_are_measured_and_a_worse_one_wakes_performance(self):
        self.probe('''printf '{"name":"size","value":%s,"unit":"bytes"}\\n' $(wc -c < app)''')
        self.agent('grep -q "size: 4 bytes" "$FACTORY_RUN_DIR/prompt.md"; echo one > app; keep small; say "Made it small again"')
        self.run_("run", "measure")
        self.run_("run", "measure", code=10)
        self.run_("release", "1")
        self.run_("run", "performance", code=10)
        self.grow("one two three\n")
        self.run_("run", "measure")
        self.assertIn("Needs more thought: Worse than the last release: size", self.run_("release"))
        self.run_("run", "performance")
        self.go_on(but=("review",))
        self.assertEqual(self.main("app"), "one")
        self.assertIn("performance: Made it small again", self.sh("git", "--git-dir", self.remote, "log", "-1", "--format=%s", "main"))
        self.run_("run", "measure")
        self.assertIn("1 change hasn't been reviewed", self.run_("release"))
        self.assertEqual(self.go_on()[0], ["review"])
        self.assertIn("Thumbs up", self.run_("release"))
        self.assertEqual([r["value"] for r in self.records("numbers")], [4, 14, 4])
        page = self.at / "page.html"
        self.run_("dashboard", "--file", page)
        self.assertIn("Made it small again", page.read_text())

    def test_an_agent_with_nothing_new_to_look_at_does_not_start(self):
        self.agent('say "All fine"')
        self.run_("run", "security")
        self.assertEqual(self.records()[0]["outcome"], "nothing")
        self.run_("run", "security", code=10)
        self.grow("two\n")
        self.run_("run", "security")

    def test_an_agent_can_reach_a_person(self):
        self.agent("say $'Looked around.\\nNeeds a person: renew the certificate'")
        self.run_("run", "security")
        self.assertIn("renew the certificate", self.github()["issue"]["8"]["body"])

    def test_a_private_key_in_a_request_for_a_person_is_hidden(self):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('notify     = ""', 'notify     = "capture"'))
        capture = self.project / ".factory/tools/capture"
        capture.write_text(f'#!/bin/sh\ncat > "{self.at}/notice"\n')
        capture.chmod(0o755)
        label = "RSA PRIVATE KEY"
        key = f"-----BEGIN {label}-----\nfirst-part\n-----END {label}-----"
        self.agent(f"say 'Looked around.\n**Needs a person:** {key}\nthen rotate it'")
        self.run_("run", "security")
        issue = self.github()["issue"]["8"]
        for report in (issue["title"], issue["body"], (self.at / "notice").read_text()):
            self.assertIn("(hidden)", report)
            self.assertNotIn("first-part", report)
        self.assertIn("(hidden)\nthen rotate it", issue["body"])

    def test_a_better_builder_is_proven_and_promoted(self):
        issues = {str(n): {"title": f"Add {n}"} for n in range(11, 19)}
        self.github(issue=issues)
        self.agent('''case "$FACTORY_MODEL" in cheap) COST=1;; *) COST=2;; esac
if grep -q "each trial" "$FACTORY_RUN_DIR/prompt.md"; then say 'I decide: [{"trial": "cheap", "decision": "promote", "why": "Half the cost."}]'; exit 0; fi
date +%N >> new; keep x; echo "{\\"cost_usd\\": $COST}" > "$FACTORY_RUN_DIR/usage.json"''')
        for n in issues:
            self.land(n)
        self.sh("git", "pull", "-q", "origin", "main")
        trial = self.project / ".factory/trials/cheap"
        trial.mkdir()
        (trial / "trial.toml").write_text('hunch = "A cheap model is good enough"\nagent = "build"\nbetter = "cost_usd"\nchange = { model = "cheap" }\n')
        self.commit("a trial")
        self.run_("run", "trial")
        self.assertIn("not yet", self.run_("trials"))
        self.run_("run", "judge")  # it says promote, but that isn't proven
        before = self.main(".factory/factory.toml")
        self.assertNotIn("cheap", before)
        for _ in range(7):
            self.run_("run", "trial")
        self.run_("run", "trial", code=10)
        self.assertIn("PROVEN", self.run_("trials"))
        self.run_("run", "judge")
        self.go_on(but=("review",))
        self.assertEqual(set(self.main(".factory/factory.toml").splitlines()) - set(before.splitlines()), {'model = "cheap"'})
        self.assertIn("Half the cost", self.main(".factory/trials/done/cheap/decision.md"))

    def test_the_loop_builds_what_is_asked_and_waits_when_it_asked(self):
        self.github(issue={"7": {"title": "Add two"}, "8": {"title": "Unclear"}})
        self.agent('grep -q Unclear "$FACTORY_RUN_DIR/prompt.md" && say "Which one?" || { echo two >> app; keep two; }')
        self.only("build", "gate", "merge")
        self.commit("only the builder")
        loop = subprocess.Popen([str(self.project / ".factory/factory")], cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(400):
                time.sleep(0.2)
                if self.github()["issue"]["7"].get("state") == "CLOSED" and self.github()["issue"]["8"].get("comments"):
                    break
        finally:
            loop.terminate()
            said = loop.communicate()[0]
        self.assertEqual(self.main("app"), "one\ntwo", said)
        self.assertIn("Which one?", self.said("8"))


    def test_the_records_stay_small(self):
        """A month in full, then an average for each day, then for each week. What the last release measured is kept."""
        self.sh("git", "tag", "v1")
        self.sh("git", "push", "-q", "origin", "v1")
        script = """
import datetime, os, sys
sys.path.insert(0, '.factory')
from core import basics, records
basics.refresh()
head, start = basics.sha(basics.BASE), datetime.date(2026, 1, 1)
for n in range(0, 420, 7):
    day = start + datetime.timedelta(n)
    records.today = lambda: day
    os.environ['GIT_COMMITTER_DATE'] = f'{day}T12:00:00Z'
    number = {'name': 'speed', 'value': n, 'machine': 'm', 'commit': head if n == 0 else f'{n:040d}', 'at': f'{day}T12:00:00Z'}
    run = {'run': f'r{n}', 'agent': 'tidy' if n == 7 else 'build', 'at': f'{day}T12:00:00Z', 'seconds': 60, 'outcome': 'nothing', 'folder': f'days/{day}/r{n}'}
    records.add({'numbers': [number], 'runs': [run]}, {f'days/{day}/r{n}/asked.md': 'asked'})
print([r['value'] for r in records.numbers()], [r['run'] for r in records.runs()], len(records.averages('day')) // 2, len(records.averages('week')) // 2)
print(basics.mirror('rev-list', '--count', records.REF), sum(p.endswith('asked.md') for p in records.paths(records.REF)), records.text(run, 'asked.md'))
print([row['sum'] / row['n'] for day, row in records.averages('week') if row['of'] == 'number'][-1])
"""
        full = [385, 392, 399, 406, 413]
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), [
            f"{[0, *full]} {['r7', *(f'r{n}' for n in full)]} 14 52", "3 5 asked", "413.0"])

    def test_measuring_has_the_machine_to_itself(self):
        """Beside a build everything seems slow. What people ask for goes first, then measuring, alone, and then the other agents."""
        script = ("import sys; sys.path.insert(0, '.factory'); from core.loop import Loop; l = Loop(); started = [];\n"
                  "def start(*what): started.append(what); l.running[what] = None\n"
                  "l.start = start\n"
                  "l.look(); print(started); l.look(); print(started)\n"  # the build is running, so measuring waits, and nothing else starts
                  "l.running = {}; import core.loop; core.flow.jobs = lambda *_: []; l.look(); print(started); l.look(); print(started)")
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["[('build', '7')]"] * 2 + ["[('build', '7'), ('measure',)]"] * 2)

    def test_the_dashboard_is_a_page_and_an_api(self):
        self.agent("echo two >> app; keep two")
        self.land()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        (self.project / ".factory/local/machine.toml").write_text(f"[dashboard]\nport = {port}\n")
        server = subprocess.Popen([str(self.project / ".factory/factory"), "dashboard", "--quiet"], cwd=self.project, env=self.env, stdout=subprocess.PIPE, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        self.assertIn("/api", server.stdout.readline())

        def get(path, host=f"localhost:{port}"):
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"Host": host})) as answer:
                return answer.read().decode()
        self.assertIn("<!doctype html>", get("/"))
        self.assertEqual(json.loads(get("/api"))["delivered"], 1)
        self.assertEqual(json.loads(get("/api/runs"))[0]["title"], "Add two")
        self.assertEqual([g["items"] for g in json.loads(get("/api/board"))], [[], [], []])
        for path, host, code in (("/api/nothing", "localhost", 404), ("/api", "elsewhere.example", 403)):
            with self.assertRaises(urllib.error.HTTPError) as wrong:
                get(path, host)
            self.assertEqual(wrong.exception.code, code)
            wrong.exception.close()

    def test_every_agent_is_in_the_settings(self):
        self.assertIn("security", self.run_("agents", "--names"))
        (self.project / ".factory/agents/stray").mkdir()
        self.assertIn("missing for: stray", self.run_("agents", "--names", code=1))

    def test_a_trial_cannot_change_what_an_agent_may_do(self):
        script = "import sys; sys.path.insert(0, '.factory'); from core.run import Run; Run.told('build', 'free')"
        trial = self.project / ".factory/trials/free"
        trial.mkdir()
        (trial / "trial.toml").write_text('hunch = "x"\nchange = { deny = [] }\n')
        self.assertIn("the trial free changes deny", self.sh("python3", "-c", script, code=1))

    def test_a_setting_changes_and_the_rest_stays(self):
        script = """
import sys, tomllib
sys.path.insert(0, '.factory')
from core.basics import Stuck, with_setting
text = '# top\\n[a.b]\\nx = "1"  # why\\n\\n# about c\\n[a.c]\\nx = "2"\\n[[a.c.deny]]\\nx = "3"\\n'
print(with_setting(text, 'a.b', 'x', 'q"') == text.replace('"1"', '"q\\\\""'))
print(with_setting(text, 'a.b', 'y', 'n') == text.replace('# why\\n', '# why\\ny = "n"\\n'))
print(with_setting(text, 'a.c', 'y', 'n') == text.replace('"2"\\n', '"2"\\ny = "n"\\n'))
for bad in (('a.d', 'x', 'n'), ('a.b', 'x', 'n')):
    try:
        with_setting(text.replace('"1"', '[\\n"1"]'), *bad)
    except (Stuck, tomllib.TOMLDecodeError):
        print('refused')
"""
        self.assertEqual(self.sh("python3", "-c", script).split(), ["True"] * 3 + ["refused"] * 2)

    def test_the_check_can_be_tried_on_the_base(self):
        self.assertIn("passes here", self.sh(self.project / ".factory/factory", "check"))
        self.sh("git", "commit", "-q", "--allow-empty", "-m", "x")
        (self.project / "app").write_text("bad\n")
        self.commit("break it")
        self.assertIn("failed with 1", self.sh(self.project / ".factory/factory", "check", code=1))

    def test_the_check_says_what_an_app_lacks(self):
        self.addCleanup(github_app.MAY.update, dict(github_app.MAY))
        del github_app.MAY["statuses"]
        self.assertIn("demo-factory[bot], the builder, lacks permissions on GitHub: statuses (read).", self.run_("check", code=1))
        github_app.MAY["statuses"] = "read"
        self.assertIn("demo-approver[bot], the approver, lacks permissions on GitHub: statuses (write).", self.run_("check", code=1))

    @unittest.skipUnless(CAN_CONFINE, "nested sandbox unavailable")
    def test_a_build_can_keep_a_cache_of_its_own(self):
        config = self.project / ".factory/factory.toml"
        before = config.read_text()
        config.write_text(before.replace("write = []", 'write = ["{local}/cache/tool"]').replace("MISE_TRUSTED", 'CACHE = "{local}/cache/tool"\nMISE_TRUSTED'))
        (self.project / "check").write_text('echo kept >> "$CACHE/x"; ! ls "$CACHE/../../logins" && ! cat "$CACHE/../../github-app.pem"\n')
        self.agent('echo two >> app; echo mine >> "$CACHE/x"; keep two')
        self.commit("a cache")
        (self.project / ".factory/local/logins").mkdir()
        self.build()
        self.assertEqual((self.project / ".factory/local/cache/tool/x").read_text(), "mine\nkept\n")
        (self.project / ".factory/local/cache/link").symlink_to("../logins")  # as an agent could, where it may write
        for bad in ("{local}", "{local}/", "{local}/logins/claude", "{local}/Logins", "{local}/cache/../runs", "{local}/../..", "{local}/github-app.pem", "{local}/cache/link"):
            config.write_text(before.replace("write = []", f'write = ["{bad}"]'))
            self.assertIn("a folder of its own", self.sh(self.project / ".factory/factory", "check", code=1), bad)

    def test_a_run_says_where_its_time_went(self):
        """Half a second of reading, then a second of tests with a search beside them. The check fails once. A run from before this is there too."""
        (self.project / "check").write_text("sleep 1; ! grep -q bad app\n")
        self.commit("a slow check")
        old = """
import sys
sys.path.insert(0, '.factory')
from core import basics, records
basics.refresh()
at = f'{records.today()}T00:00:00Z'
records.add({'runs': [{'run': 'old', 'agent': 'build', 'at': at, 'asked': at, 'landed': at, 'seconds': 600, 'outcome': 'landed', 'folder': 'days/x/old',
                       'number': 1, 'title': 'Old', 'turns': [{'seconds': 500, 'tokens_out': 5}]}]})
"""
        self.sh("python3", "-c", old)
        self.agent("""python3 - <<'P'
import json, os, time
now, file = time.time(), open(os.environ["FACTORY_RUN_DIR"] + "/trace.jsonl", "a")
for key, tool, what, began, ended in ("1", "Read", "", 0, .5), ("2", "Bash", "cargo test | tail", .5, 1.5), ("3", "Grep", "", 1, 1.4):
    print(json.dumps({"at": now + began, "step": key, "tool": tool, "what": what}), file=file)
    print(json.dumps({"at": now + ended, "step": key, "seconds": round(ended - began, 1)}), file=file)
file.write('{"at": 1')
P
sleep 2
if [ $TURN = 1 ]; then echo bad >> app; else echo good > app; fi; keep x""")
        self.land()
        run = next(r for r in self.records() if r["outcome"] == "proposed")
        self.assertEqual([c["passed"] for c in run["checks"]], [False, True])
        self.assertEqual(run["phases"]["check"], round(sum(c["seconds"] for c in run["checks"]), 1))
        self.assertGreaterEqual(run["phases"]["check"], 2)
        if CAN_CONFINE:
            self.assertGreater(run["phases"]["landing"], 0)
        self.assertAlmostEqual(run["phases"]["reading"], 1, delta=.2)
        self.assertAlmostEqual(run["phases"]["testing"], 2, delta=.2)
        self.assertAlmostEqual(sum(run["phases"].values()), run["seconds"], delta=.5)
        for turn in run["turns"]:
            self.assertAlmostEqual(sum(turn["phases"].values()), turn["seconds"], delta=.7)
        page = "import json, sys; sys.path.insert(0, '.factory'); from core import basics, dashboard; basics.refresh(); print(json.dumps(dashboard.gather()))"
        data = json.loads(self.sh("python3", "-c", page))
        builder = next(a for a in data["agents"] if a["name"] == "build")
        self.assertEqual((builder["runs"], builder["timed"], sum(builder["phases"].values())), (2, 1, sum(run["phases"].values())))
        self.assertEqual([r["phases"] for r in data["runs"]], [self.records()[-1]["phases"], run["phases"], None])
        for name in ("ai", "programs", "check"):  # one value, and an average of one: the old run isn't in it as nothing
            graph = next(g for g in data["graphs"] if (g["of"], g["name"]) == ("request", name))
            self.assertEqual([len(graph[size]) for size in ("month", "day", "week")], [1, 1, 1])
            self.assertGreater(graph["day"][0]["value"], 0)
        self.assertRegex(self.sh("env", "PYTHONPATH=.factory", "FACTORY_AGENT=improver", ".factory/agents/improver/before"), r"Time: AI [\d.]+m \(\d+%\), programs .*testing")

    def test_a_setting_for_phases_that_means_nothing_is_found_early(self):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace("testing  = []", 'tests = ["x"]'))
        self.assertIn("[phases]", self.run_("agents", "--names", code=1))

    def test_every_copy_carries_the_license(self):
        self.assertIn("MIT License", (self.project / ".factory/LICENSE").read_text())
        self.assertEqual((ROOT / "LICENSE").read_text(), (ROOT / "factory/LICENSE").read_text())

    @unittest.skipUnless(CAN_CONFINE, "nested sandbox unavailable")
    def test_the_check_cannot_reach_the_project(self):
        (self.project / "private").write_text("mine")
        self.agent(f'echo "! cat {self.project}/private" >> check; keep x')
        self.land()


if __name__ == "__main__":
    unittest.main()
