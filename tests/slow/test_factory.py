"""The longer ways along the whole path, and what can go wrong on them. Run: python3 -m unittest discover tests/slow"""
from concurrent.futures import ThreadPoolExecutor
import fcntl
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import CAN_CONFINE, ROOT, Case, free_port, github_app, hang_up, takes_long


class Path_(Case):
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
        self.assertIn("## Needs a human", self.said())
        self.assertIn("Which bank account?", self.said())

    def test_a_person_can_choose_to_leave_it_as_it_is(self):
        self.agent('say "Go on."')
        self.build(code=1)  # nobody chose that
        self.assertEqual(self.github()["issue"]["7"].get("state", "OPEN"), "OPEN")
        self.person_says("1B")
        self.build()
        self.assertEqual((self.github()["issue"]["7"]["state"], self.records()[-1]["outcome"]), ("CLOSED", "nothing"))
        self.assertIn("It stays as it is", self.said())
        self.assertEqual(self.branches(), ["factory-records", "main"])

    def test_work_that_also_asks_something_shows_no_json(self):
        self.agent("""echo two >> app; keep two; say 'Added two. {"decisions": [{"name": "Colour", "problem": "It is red now."}]}'""")
        self.build()
        for text in (self.said(), self.github()["pr"]["8"]["body"]):
            self.assertIn("Added two.\n\n1. Colour: It is red now.", text)
            self.assertNotIn("decisions", text)

    def test_uncommitted_work_is_not_lost(self):
        self.agent('[ $TURN = 1 ] && echo two >> app || keep two')
        self.land()
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_a_product_change_cannot_change_the_factory(self):
        self.agent('if [ $TURN = 1 ]; then echo "# x" >> .factory/factory.toml; echo two >> app; else git checkout -q origin/main -- .factory; fi; keep x')
        self.land()
        self.assertNotIn("# x", self.main(".factory/factory.toml"))
        self.assertEqual(self.main("app"), "one\ntwo")

    def shown(self, text):
        """The pictures in what the factory said: their names, and what is in them. Each has to be where it points."""
        found = re.findall(r"!\[([^\]]*)\]\(file://\S+?/dana/remote/raw/factory-records/(\S+)\)", text)
        return [(name, subprocess.run(["git", "--git-dir", self.remote, "show", f"factory-records:{path}"], capture_output=True, check=True).stdout) for name, path in found]

    def test_pictures_are_shown_wherever_a_person_is_told_something(self):
        draw = "mkdir -p .git/show; printf '\\211PNG\\0\\377' > .git/show/new-button.PNG; "
        picture = [("new button", b"\x89PNG\0\xff")]
        self.agent(draw + "echo x > .git/show/notes.txt; echo two >> app; keep two")
        self.build()
        self.assertEqual(self.shown(self.said()), picture)
        self.assertEqual(self.shown(self.github()["pr"]["8"]["body"]), picture)
        self.go_on(but=("review-changes",))
        self.agent(draw + "say $'Looked.\\nNeeds a person: which button?'")
        self.run_("run", "find-security-holes")
        self.assertEqual(self.shown(self.github()["issue"]["9"]["body"]), picture)

    def test_a_question_comes_with_its_pictures(self):
        self.agent("mkdir -p .git/show; echo a > .git/show/one.png; echo b > .git/show/two.png; say 'Which one?'")
        self.build(code=1)
        self.assertEqual(self.shown(self.said()), [("one", b"a\n"), ("two", b"b\n")])

    def test_what_is_sent_back_says_again_what_the_job_is(self):
        self.agent('grep -q "Tidy the one place" "$FACTORY_RUN_DIR/prompt.md"; if [ $TURN = 1 ]; then echo bad > app; else echo good > app; fi; keep x')
        self.run_("run", "tidy-up")
        self.assertEqual((self.records()[-1]["outcome"], len(self.records()[-1]["turns"])), ("proposed", 2))

    def test_a_caretaker_cannot_change_the_factory_even_from_a_shell(self):
        self.agent('if [ $TURN = 1 ]; then echo two > .factory/note; else grep -q "may only change some files" "$FACTORY_RUN_DIR/prompt.md"; '
                   'git rm -q .factory/note; echo two >> app; fi; keep x')
        self.run_("run", "tidy-up")
        self.assertEqual(self.records()[-1]["outcome"], "proposed")
        self.go_on(but=("review-changes",))
        self.assertEqual(self.main("app"), "one\ntwo")
        self.assertNotIn("note", self.sh("git", "--git-dir", self.remote, "ls-tree", "--name-only", "main:.factory"))

    def test_a_run_that_changed_the_factory_is_not_tried_again(self):
        self.agent("echo two > .factory/note; keep x")
        self.build()
        self.go_on()
        self.assertEqual(self.main(".factory/note"), "two")
        trial = self.project / ".factory/trials/cheap"
        trial.mkdir(parents=True)
        (trial / "trial.toml").write_text('hunch = "Cheaper"\nchange = { model = "cheap" }\n')
        self.run_("run", "run-factory-trial", code=10)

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
        (self.at / "says").write_text(f"-----BEGIN {label}-----\n{body}\n-----END {label}-----\nafter\n")
        (place / "mise").write_text(f"#!/bin/sh\ncat '{self.at}/says' >&2\nexit 1\n")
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
        self.assertEqual(self.go_on(but=("review-changes",))[0], ["revise-pr"])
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
        self.assertEqual(self.go_on(but=("review-changes",))[0], ["check-pr", "merge-pr"])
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
        self.run_("run", "find-security-holes")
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
import re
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

    def test_an_approver_without_its_key_is_not_left_out(self):
        (self.project / ".factory/local/github-approver.pem").unlink()
        self.assertIn("github-approver.pem", self.run_("check", code=1))

    def test_a_start_that_needs_a_person_ends_and_says_what_to_do(self):
        machine = self.project / ".factory/local/machine.toml"
        for text, lines in {"": ["client_id", "approver"], f'[github]\nclient_id = "{github_app.CLIENT}"\n': ["approver"]}.items():  # as after an update, and one forgotten
            machine.write_text(text)
            for command in ((), ("check",), ("run", "build-feature", "7")):
                with self.subTest(lines=lines, command=command):
                    said = self.run_(*command, code=1)
                    self.assertEqual(re.findall(r'^  (\w+) = "\.\.\."', said, re.M), lines)
                    self.assertIn(f"under [github] in {machine}", said)
        for key in self.project.glob(".factory/local/*.pem"):
            key.unlink()
        machine.unlink()
        self.assertIn("`.factory/factory apps` makes it", self.run_(code=1))
        self.assertFalse((self.project / ".factory/local/mirror.git").exists())

    def test_a_start_ends_when_an_app_is_not_installed_or_may_too_little(self):
        with mock.patch.object(github_app, "INSTALLED", ()):
            self.assertIn("dana installs it at", self.run_(code=1))
        with mock.patch.dict(github_app.MAY, issues="read"):
            self.assertIn("lacks permissions on GitHub: issues (write)", self.run_(code=1))

    def test_a_start_goes_on_when_github_is_away(self):
        self.env["GITHUB_API_URL"] = "http://127.0.0.1:9"  # nothing answers there
        self.this_machine(f"[dashboard]\nport = {free_port()}\n")
        loop = subprocess.Popen([str(self.project / ".factory/factory")], cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(loop.stdout.close)
        self.addCleanup(loop.wait)
        self.addCleanup(loop.terminate)
        self.assertIn("Ctrl-C stops it", loop.stdout.readline())
        self.assertIn("couldn't reach GitHub", loop.stdout.readline())
        self.assertIsNone(loop.poll())

    def test_a_sign_in_that_broke_off_is_done_again(self):
        script = """import sys; sys.path.insert(0, '.factory')
from core import github
from core.basics import app
real, broken = github.ask, [1]
def ask(path, *more):
    if path.startswith('/users/') and broken:
        broken.pop()
        raise github.Refused('away')
    return real(path, *more)
github.ask = ask
try:
    app().sign_in()
except github.Refused:
    app().sign_in()
print(app().name)"""
        self.assertEqual(self.sh("python3", "-c", script), "demo-factory[bot]")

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
        self.assertIn("can't alter both the factory and the product", self.build(code=1))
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
        self.agent('grep -q "look for the next thing to make faster" "$FACTORY_RUN_DIR/prompt.md"; say "Nothing worth it"')
        self.run_("run", "measure-it")
        self.run_("run", "measure-it", code=10)
        self.run_("release", "1")
        self.run_("run", "speed-it-up")  # nothing got worse, so it looks for something to gain
        (self.project / "other").write_text("x\n")
        self.commit("something else")
        self.assertIn("less than a week ago", self.run_("run", "speed-it-up", code=10))
        before = self.project / ".factory/agents/speed-it-up/before"
        script = before.read_text()
        before.write_text(script.replace("7 * 86400", "0"))  # a week later
        self.run_("run", "speed-it-up")
        before.write_text(script)
        self.agent('grep -q "size: 4 bytes" "$FACTORY_RUN_DIR/prompt.md"; echo one > app; keep small; say "Made it small again"')
        self.grow("one two three\n")
        self.run_("run", "measure-it")
        self.assertIn("Needs more thought: Worse than the last release: size", self.run_("release"))
        self.run_("run", "speed-it-up")
        self.go_on(but=("review-changes",))
        self.assertEqual(self.main("app"), "one")
        self.assertIn("speed-it-up: Made it small again", self.sh("git", "--git-dir", self.remote, "log", "-1", "--format=%s", "main"))
        self.run_("run", "measure-it")
        self.assertIn("1 change hasn't been reviewed", self.run_("release"))
        self.assertEqual(self.go_on()[0], ["review-changes"])
        self.assertIn("Thumbs up", self.run_("release"))
        self.assertEqual([r["value"] for r in self.records("numbers")], [4, 4, 14, 4])
        page = self.at / "page.html"
        self.run_("dashboard", "--file", page)
        self.assertIn("Made it small again", page.read_text())

    def full_check(self, script="! grep -q broken app"):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('full_check = ""', 'full_check = "sh full"'))
        (self.project / "full").write_text(f"{script}\n")
        self.commit("long tests")

    def test_long_tests_that_pass_wake_no_agent(self):
        self.full_check("echo left > behind; ! grep -q broken app")
        self.agent("exit 1")
        self.run_("run", "run-all-tests")
        run, = self.records()
        self.assertEqual((run["outcome"], run["turns"], run["tool"]), ("passed", [], ""))
        head = self.sh("git", "rev-parse", "HEAD")
        self.assertEqual([r["commit"] for r in self.records("passed")], [head])
        self.assertIn("nothing new", self.run_("run", "run-all-tests", code=10))

    def test_long_tests_that_fail_wake_an_agent_to_repair_them(self):
        self.full_check()
        self.grow("broken\n")
        self.agent('grep -q "`full_check`, `sh full`, failed" "$FACTORY_RUN_DIR/prompt.md"; echo mended > app; keep mend; say "Mended"')
        self.run_("run", "run-all-tests")
        self.assertEqual(self.records()[-1]["outcome"], "proposed")
        self.assertEqual(self.records("passed"), [])
        self.go_on(but=("review-changes",))
        self.assertEqual(self.main("app"), "mended")
        self.run_("run", "run-all-tests")  # its own repair is run too, and costs nothing
        self.assertEqual(self.records()[-1]["outcome"], "passed")

    def test_nothing_is_released_that_the_long_tests_have_not_passed_on(self):
        self.probe("""echo '{"name":"size","value":1}'""")
        self.full_check()
        self.grow("broken\n")
        self.run_("run", "measure-it")
        said = self.run_("release")
        self.assertIn("hasn't passed on the latest commit", said)
        self.assertIn("so it is run first", said)
        self.assertIn("nothing was released", self.run_("release", "1", code=1))
        self.assertEqual(self.sh("git", "--git-dir", self.remote, "tag"), "")
        self.grow("fine\n")
        self.run_("run", "measure-it")
        self.assertIn("released v1", self.run_("release", "1"))
        self.assertNotIn("full_check", self.run_("release"))

    def test_a_commit_that_passed_is_not_tested_again_for_a_release(self):
        self.probe("""echo '{"name":"size","value":1}'""")
        self.full_check()
        self.run_("run", "measure-it")
        self.run_("run", "run-all-tests")
        self.assertNotIn("sh full", self.run_("release", "1"))

    def two_kinds(self, folder="run-all-tests"):
        """A tests agent for each of two kinds of machine, and what says which of them this one is."""
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text() + "".join(f'\n[agents.run-all-tests-{k}]\nabout = "long tests"\nwhen = "1d"\ntool = "fake"\nfolder = "{folder}"\non = "{k}"\n'
                                                       for k in ("intel", "arm")))
        config.write_text(re.sub(r"^\[agents\.run-all-tests\]\n.*?\n\n", "", config.read_text(), flags=re.S | re.M))
        self.full_check()
        return lambda kind: self.this_machine(f'name = "{kind}"\nis = ["{kind}"]\n')

    def test_a_pass_on_one_kind_of_machine_does_not_count_for_another(self):
        self.probe("""echo '{"name":"size","value":1}'""")
        am = self.two_kinds("run-all-tests/")  # the same folder as "run-all-tests"
        self.run_("run", "measure-it")
        am("intel")
        self.run_("run", "run-all-tests-intel")
        self.assertIn("nothing new", self.run_("run", "run-all-tests-intel", code=10))
        self.assertIn("one that is `arm`", self.run_("release"))
        self.assertIn("nothing was released", self.run_("release", "1", code=1))
        self.assertEqual(self.sh("git", "--git-dir", self.remote, "tag"), "")
        am("arm")
        self.run_("run", "run-all-tests-arm")
        self.assertEqual([r["agent"] for r in self.records("passed")], ["run-all-tests-intel", "run-all-tests-arm"])
        self.assertIn("released v1", self.run_("release", "1"))

    def test_a_release_runs_the_tests_on_each_kind_of_machine_it_is_asked_on(self):
        self.probe("""echo '{"name":"size","value":1}'""")
        am = self.two_kinds()
        self.run_("run", "measure-it")
        am("intel")
        self.assertIn("one that is `arm`", self.run_("release", "1", code=1))
        am("arm")
        self.assertIn("released v1", self.run_("release", "1"))

    def test_a_second_tests_agent_runs_after_the_first_passed(self):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text() + '\n[agents.run-all-tests-other]\nabout = "long tests"\nwhen = "1d"\ntool = "fake"\nfolder = "run-all-tests"\n')
        self.full_check()
        self.run_("run", "run-all-tests")
        self.run_("run", "run-all-tests-other")
        self.assertEqual([r["agent"] for r in self.records("passed")], ["run-all-tests", "run-all-tests-other"])

    def test_an_agent_with_nothing_new_to_look_at_does_not_start(self):
        self.agent('say "All fine"')
        self.run_("run", "find-security-holes")
        self.assertEqual(self.records()[0]["outcome"], "nothing")
        self.run_("run", "find-security-holes", code=10)
        self.grow("two\n")
        self.run_("run", "find-security-holes")

    def test_a_known_vulnerability_wakes_the_security_agent_once(self):
        prompt = lambda: max((self.project / ".factory/local/runs").glob("*-find-security-holes-*/turn-1/prompt.md"), key=lambda p: p.stat().st_mtime).read_text()
        (self.project / "deps.lock").write_text("")
        self.commit("a lock file")
        self.agent('say "All fine"')
        self.run_("run", "find-security-holes")
        self.assertIn("found no known vulnerability", prompt())
        self.assertIn("no new vulnerability", self.run_("run", "find-security-holes", code=10))
        # the same code, but now something is known about it
        scanner = self.at / "bin/osv-scanner"
        scanner.parent.mkdir()
        says = lambda line: scanner.write_text(f"#!/bin/sh\nfor a; do case $a in */found.json) out=$a;; esac; done\n{line}\n") and scanner.chmod(0o755)
        self.env["PATH"] = f"{scanner.parent}:{self.env['PATH']}"
        found = '{"results": [{"source": {"path": "\'"$PWD"\'/deps.lock"}, "packages": [{"package": {"name": "time", "version": "0.1"}, "groups": [{"ids": ["RUSTSEC-1"]}]}]}]}'
        says(f"echo '{found}' > $out; exit 1")
        self.run_("run", "find-security-holes")
        self.assertIn("- time 0.1 in deps.lock: RUSTSEC-1\n", prompt() + "\n")
        self.run_("run", "find-security-holes", code=10)  # it was told
        says("echo no network; exit 127")
        for _ in range(2):
            self.assertIn("couldn't be checked for known vulnerabilities", self.run_("run", "find-security-holes", code=1))
        issues = self.github()["issue"]
        self.assertEqual({n: i["title"] for n, i in issues.items() if n != "7"}, {"8": "find-security-holes couldn't do its job"})  # once
        self.assertEqual(issues["8"]["assignees"], ["dana"])
        self.assertIn("no network", issues["8"]["body"])
        self.assertEqual(self.jobs(), [["build-feature", "7"]])  # it is for a person, not for the builder
        says(f"echo '{found}' > $out; exit 1")
        self.run_("run", "find-security-holes", code=10)
        self.assertEqual(self.github()["issue"]["8"]["state"], "CLOSED")
        says("echo no network; exit 127")
        self.grow("two\n")
        self.run_("run", "find-security-holes")  # there is something else to look at, and it is told what wasn't checked
        self.assertIn("so do that yourself", prompt())

    def test_dependencies_are_updated_and_one_that_breaks_the_product_becomes_an_issue_for_the_owner(self):
        self.agent("exit 1")
        self.assertIn("depends on nothing", self.run_("run", "update-dependencies", code=10))
        (self.project / "Cargo.toml").write_text('serde = "1"\ntokio = "1"\n')
        self.commit("dependencies")
        self.agent("""sed -i.old 's/serde = "1"/serde = "2"/' Cargo.toml; rm Cargo.toml.old; git diff --quiet || keep serde
say $'Updated serde.\\n\\n## Couldn\\'t update tokio from 1.0 to 2.0\\n\\nIt does not start.\\n{"decisions": [{"name": "Newer tokio", "problem": "It does not start.", "options": [{"what": "Wait", "pros": "Safe", "cons": "Older"}]}]}\\n\\n## Couldn\\'t update a b from 1 to 3\\n\\nOther.'""")
        self.run_("run", "update-dependencies")
        issues = {i["title"]: i for i in self.github()["issue"].values()}
        self.assertEqual(sorted(issues), ["Add two", "Couldn't update a b from 1 to 3", "Couldn't update tokio from 1.0 to 2.0"])
        asked = issues["Couldn't update tokio from 1.0 to 2.0"]
        self.assertEqual((asked["assignees"], asked["labels"]), (["dana"], []))
        self.assertIn("It does not start.", asked["body"])
        self.assertIn("**A (recommended):** Wait", asked["body"])
        self.assertIn("To stay on 1.0, close this.", asked["body"])
        self.assertNotIn("Other.", asked["body"])
        self.assertEqual(self.jobs()[-1], ["build-feature", "7"])  # nobody builds it before the person answers
        self.go_on(but=("review-changes", "build-feature"))
        self.assertEqual(self.main("Cargo.toml"), 'serde = "2"\ntokio = "1"')
        self.run_("run", "update-dependencies")  # nothing landed, but new versions can be out. Nobody is asked twice
        self.assertEqual(len(self.github()["issue"]), 3)
        prompt = max((self.project / ".factory/local/runs").glob("*-update-dependencies-*/turn-1/prompt.md"), key=lambda p: p.stat().st_mtime).read_text()
        self.assertIn("leave them as they are:\n\n- Couldn't update", prompt)

    @unittest.skipUnless(CAN_CONFINE, "there is no sandbox here")
    def test_mise_installs_in_the_checkout_when_it_is_in_the_sandbox(self):
        shield = lambda place: self.sh("python3", ROOT / "factory/tools/shield", "--write", place, "--", "sh", "-c", 'echo "${MISE_DATA_DIR-none}"', cwd=place)
        self.env.pop("MISE_DATA_DIR", None)
        self.assertEqual(shield(self.project), f"{self.project}/.git/mise")
        (self.at / "plain").mkdir()
        self.assertEqual(shield(self.at / "plain"), "none")
        self.env["MISE_DATA_DIR"] = "/chosen"  # by the project, under [env]
        self.assertEqual(shield(self.project), "/chosen")

    def test_the_tests_agent_says_so_when_there_are_no_tests_to_run(self):
        self.assertIn("`full_check` under [project]", self.run_("run", "run-all-tests", code=1))
        self.assertEqual(self.github()["issue"]["8"]["title"], "run-all-tests couldn't do its job")

    def test_an_agent_can_reach_a_person(self):
        self.agent("say $'Looked around.\\nNeeds a person: renew the certificate'")
        self.run_("run", "find-security-holes")
        self.assertIn("renew the certificate", self.github()["issue"]["8"]["body"])
        self.assertEqual(self.github()["issue"]["8"]["assignees"], ["dana"])
        self.grow("two\n")
        self.run_("run", "find-security-holes")
        self.assertEqual(sorted(self.github()["issue"]), ["7", "8"])  # it isn't asked twice, and the agent knows
        prompt = max((self.project / ".factory/local/runs").glob("*-find-security-holes-*/turn-1/prompt.md"), key=lambda p: p.stat().st_mtime).read_text()
        self.assertIn("again, also not in other words:\n\n- renew the certificate", prompt)

    def test_what_an_agent_asks_a_person_is_laid_out_and_stays_out_of_its_pull_request(self):
        self.agent("""echo two >> app; keep two; say 'Added two.
Needs a person: the certificate ends on Friday.
{"decisions": [{"name": "Old certificate", "problem": "It ends on Friday.", "options": [{"what": "Renew it", "pros": "Nothing changes", "cons": "Costs money"}]}]}'""")
        self.run_("run", "find-security-holes")
        data = self.github()
        (issue,), (pull,) = [i for n, i in data["issue"].items() if n != "7"], data["pr"].values()
        for part in ("## Needs a human: 1 decision", "the certificate ends on Friday.", "### 1. Old certificate", "**A (recommended):** Renew it"):
            self.assertIn(part, issue["body"])
        self.assertIn("Added two.", pull["body"])
        self.assertNotIn("decisions", pull["body"])

    def test_a_private_key_in_a_request_for_a_person_is_hidden(self):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('notify     = ""', 'notify     = "capture"'))
        capture = self.project / ".factory/tools/capture"
        capture.write_text(f'#!/bin/sh\ncat > "{self.at}/notice"\n')
        capture.chmod(0o755)
        label = "RSA PRIVATE KEY"
        key = f"-----BEGIN {label}-----\nfirst-part\n-----END {label}-----"
        self.agent(f"say 'Looked around.\n**Needs a person:** {key}\nthen rotate it'")
        self.run_("run", "find-security-holes")
        issue = self.github()["issue"]["8"]
        for report in (issue["title"], issue["body"], (self.at / "notice").read_text()):
            self.assertIn("(hidden)", report)
            self.assertNotIn("first-part", report)
        self.assertIn("(hidden)\nthen rotate it", issue["body"])

    def try_out(self, cost):
        """Eight jobs, and a trial of a model that costs this much. The builder's costs 2. An issue about the trial has the builder put it away."""
        issues = {str(n): {"title": f"Add {n}"} for n in range(11, 19)}
        self.github(issue=issues)
        self.agent(f'''if grep -q "The trial cheap is over" "$FACTORY_RUN_DIR/prompt.md"; then
  if grep -q "Yes, please" "$FACTORY_RUN_DIR/prompt.md"; then perl -pi -e 's/^\\[agents.build-feature\\]/$&\\nmodel = "cheap"/' .factory/factory.toml; fi
  mkdir -p .factory/trials/done; git mv .factory/trials/cheap .factory/trials/done/cheap; echo "Decided." > .factory/trials/done/cheap/decision.md; keep decided; exit 0; fi
case "$FACTORY_MODEL" in cheap) COST={cost};; *) COST=2;; esac
date +%N >> new; keep x; echo "{{\\"cost_usd\\": $COST}}" > "$FACTORY_RUN_DIR/usage.json"''')
        for n in issues:
            self.land(n)
        self.sh("git", "pull", "-q", "origin", "main")
        trial = self.project / ".factory/trials/cheap"
        trial.mkdir()
        (trial / "trial.toml").write_text('hunch = "A cheap model is good enough"\nagent = "build-feature"\nbetter = "cost_usd"\nchange = { model = "cheap" }\n')
        self.commit("a trial")
        before = max(map(int, self.github()["issue"]))
        for _ in range(7):
            self.run_("run", "run-factory-trial")
        self.assertIn("not yet", self.run_("trials"))
        self.assertEqual(max(map(int, self.github()["issue"])), before)  # nobody hears of it before it is over
        self.run_("run", "run-factory-trial")
        self.run_("run", "run-factory-trial", code=10)
        found = [(n, i) for n, i in self.github()["issue"].items() if i["title"] == "The trial cheap is over"]
        self.assertEqual(len(found), 1)
        return found[0]

    @takes_long
    def test_a_better_builder_is_proven_and_a_person_decides(self):
        number, issue = self.try_out(1)
        self.assertIn("PROVEN", issue["body"])
        self.assertIn("**A (recommended):** Yes, work like this from now on | Better on 8 jobs", issue["body"])
        self.assertEqual((issue["labels"], issue["assignees"]), ([], ["dana"]))
        self.assertEqual(self.go_on(but=("review-changes",))[0], [])  # it waits for the person
        before = self.main(".factory/factory.toml")
        self.person_says("Yes, please", number)
        self.go_on()  # it changes the factory, so it is reviewed before it is merged
        self.assertEqual(set(self.main(".factory/factory.toml").splitlines()) - set(before.splitlines()), {'model = "cheap"'})
        self.assertIn("Decided", self.main(".factory/trials/done/cheap/decision.md"))

    @takes_long
    def test_a_worse_builder_is_put_away_without_asking(self):
        number, issue = self.try_out(3)
        self.assertIn("It proved worse", issue["body"])
        before = self.main(".factory/factory.toml")
        self.go_on()
        self.assertEqual(self.main(".factory/factory.toml"), before)
        self.assertIn("Decided", self.main(".factory/trials/done/cheap/decision.md"))

    def test_the_factory_looks_back_and_suggests_one_thing_at_a_time(self):
        self.agent("echo two >> app; keep two")
        self.land()
        self.agent("""if [ $TURN = 1 ]; then grep -q "| build-feature | 1 | 1 | 0 |" "$FACTORY_RUN_DIR/prompt.md"; echo x >> .factory/note; keep x; else git rm -q .factory/note; keep y; fi
say $'Looked back.\\nNeeds a person: Use a cheaper model\\n\\nIt would save half.'""")
        self.run_("run", "conduct-factory-retrospective")
        self.assertEqual((self.records()[-1]["outcome"], len(self.records()[-1]["turns"])), ("nothing", 2))  # it may change nothing at all
        found = [(n, i) for n, i in self.github()["issue"].items() if i["title"] == "conduct-factory-retrospective asks: Use a cheaper model"]
        self.assertEqual([(i["labels"], i["assignees"]) for _, i in found], [([], ["dana"])])
        self.assertIn("It would save half", found[0][1]["body"])
        self.sh("git", "pull", "-q", "origin", "main")
        self.grow("three\n")
        self.assertIn("still waiting for an answer", self.run_("run", "conduct-factory-retrospective", code=10))
        self.person_says("Do it", found[0][0])
        self.assertIn(["build-feature", found[0][0]], self.jobs())

    def test_the_loop_builds_what_is_asked_and_waits_when_it_asked(self):
        self.github(issue={"7": {"title": "Add two"}, "8": {"title": "Unclear"}})
        self.agent('grep -q Unclear "$FACTORY_RUN_DIR/prompt.md" && say "Which one?" || { echo two >> app; keep two; }')
        self.only("build-feature", "check-pr", "merge-pr")
        self.commit("only the builder")
        loop = subprocess.Popen([str(self.project / ".factory/factory")], cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(1500):
                time.sleep(0.2)
                if self.github()["issue"]["7"].get("state") == "CLOSED" and self.github()["issue"]["8"].get("comments"):
                    break
        finally:
            loop.terminate()
            said = loop.communicate()[0]
        self.assertEqual(self.main("app"), "one\ntwo", said)
        self.assertIn("Which one?", self.said("8"))


    def test_the_loop_reloads_itself_when_the_factory_changes(self):
        """What runs is finished first, and the process and its lock stay the same."""
        self.agent("sleep 8; echo two >> app; keep two")
        self.only("build-feature", "check-pr", "merge-pr")
        self.commit("only the builder")
        other, state, log = self.at / "other", self.project / ".factory/local/loop.json", self.at / "loop.log"
        own, queue = self.project / ".factory/local/asked", self.project / ".factory/local/loop/asked"  # a build may have had the first for itself
        (own / "folder").mkdir(parents=True)
        (own / "file").write_text("mine")
        self.sh("git", "clone", "-q", self.remote, other)
        with open(log, "w") as f:
            loop = subprocess.Popen([str(self.project / ".factory/factory")], cwd=self.project, env=self.env, stdout=f, stderr=f)

        def wait(text):
            for _ in range(3000):
                if text in log.read_text():
                    return
                time.sleep(0.1)
            self.fail(f"never said {text!r}:\n{log.read_text()}")

        def change(old, new, say, *more):
            path = other / ".factory/core/loop.py"
            for a, b in ((old, new), *more):
                path.write_text(path.read_text().replace(a, b))
            self.sh("git", "commit", "-qam", "change", cwd=other)
            self.sh("git", "pull", "-q", "--rebase", cwd=other)
            self.sh("git", "push", "-q", "origin", "main", cwd=other)
            queue.mkdir(parents=True, exist_ok=True)
            (queue / "nobody").touch()  # makes it look at once
            wait(say)
        try:
            wait("started build-feature 7")
            change("Ctrl-C stops it.", "Ctrl-C stops it. Changed.", "it reloads when what runs now is finished")
            self.assertNotIn("reloaded", log.read_text())
            wait("Changed.")
            said = log.read_text()
            self.assertLess(said.index("finished build-feature 7"), said.index("reloaded"), said)
            self.assertEqual(json.loads(state.read_text())["pid"], loop.pid)
            self.assertIn("build-feature", json.loads(state.read_text())["started"])
            self.assertIn("already running", self.run_(code=1))
            change("import uuid\n", "import uuid\nimport no_such_module\n", "the new one doesn't start")
            self.assertIsNone(loop.poll())
            # One that has its queue where a build may have a folder would empty that, so it is never started.
            change("import no_such_module\n", "", "would delete", ('"loop.json", LOCAL / "loop" / "asked"', '"loop.json", LOCAL / "asked"'))
            self.assertIsNone(loop.poll())
            # One from before the lock was handed on, as going back can bring: it locks for itself, and can still be stopped.
            change('"loop.json", LOCAL / "asked"', '"loop.json", LOCAL / "loop" / "asked"', "Older.", ('"FACTORY_LOCK"', '"UNKNOWN"'), ("Changed.", "Older."),
                   ("signal.pthread_sigmask(signal.SIG_UNBLOCK, STOPS)  # a reload", "pass  # a reload"))
            self.assertIsNone(loop.poll())
            self.assertIn("already running", self.run_(code=1))
        finally:
            loop.terminate()
            try:
                loop.wait(30)
            finally:
                loop.kill()
        self.assertEqual(log.read_text().count("reloaded"), 1)
        self.assertEqual(((own / "file").read_text(), sorted(p.name for p in own.iterdir())), ("mine", ["file", "folder"]))
        self.assertFalse(state.exists())

    def test_the_lock_cannot_be_bypassed_with_the_variable_of_a_reload(self):
        local = self.project / ".factory/local"
        local.mkdir(exist_ok=True)
        with open(local / "loop.lock", "w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            for value in ("1", "0", "99", "-1", "9" * 30, "x"):
                with open(self.at / "output", "w") as output:  # what the second one would lock instead
                    done = subprocess.run([str(self.project / ".factory/factory")], cwd=self.project, env={**self.env, "FACTORY_LOCK": value}, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, timeout=30)
                said = (self.at / "output").read_text()
                self.assertEqual(done.returncode, 1, said)
                self.assertIn("already running", said)
                self.assertFalse((local / "loop.json").exists())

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
    run = {'run': f'r{n}', 'agent': 'tidy-up' if n == 7 else 'build-feature', 'at': f'{day}T12:00:00Z', 'seconds': 60, 'outcome': 'nothing', 'folder': f'days/{day}/r{n}'}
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
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["[('build-feature', '7')]"] * 2 + ["[('build-feature', '7'), ('measure-it',)]"] * 2)

    def test_run_now_queues_a_scheduled_agent_for_the_next_free_slot(self):
        script = """
import json, os, sys; sys.path.insert(0, '.factory')
from core import basics, dashboard, loop
basics.refresh()
l = loop.Loop(); started = []
def start(*what): started.append(what); l.running[what] = None
l.start = start
agent = lambda name: next(a for a in dashboard.gather()['agents'] if a['name'] == name)
print(dashboard.run_now('update-docs')[0], agent('update-docs')['next']['state'], dashboard.gather()['live'])  # no factory runs here
loop.working = lambda pid: True
l.save()
print(dashboard.run_now('build-feature')[0], dashboard.run_now('nobody')[0])
print(agent('update-docs')['next']['state'], agent('update-docs')['last'] == '', agent('build-feature')['next']['say'], agent('measure-it')['schedule'])
l.started['update-docs'] = ('', __import__('time').time()); l.save()  # it just ran, so it isn't due
print(agent('update-docs')['next']['state'], dashboard.run_now('update-docs')[0], agent('update-docs')['next']['state'])
l.running = {('build-feature', '1'): None, ('build-feature', '2'): None}; l.look(); print(started, agent('update-docs')['next']['state'])  # no room
l.running = {}; l.look(); print(started[0], agent('update-docs')['next']['state'], loop.asked())
"""
        self.only("build-feature", "update-docs", "measure-it")
        self.commit("fewer agents")
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), [
            "409 due False", "404 404", "due True On new issue when something lands", "upcoming 202 queued", "[] queued", "('update-docs',) running []"])

    def test_an_agent_with_an_open_pull_request_is_not_running(self):
        script = """
import sys, types; sys.path.insert(0, '.factory')
from core import basics, dashboard
basics.refresh()
setup = basics.agents()['update-docs']
for by, branches in (('', ['factory/update-docs']), ('other', [])):
    now = types.SimpleNamespace(claims={'update-docs': by}, pulls=[types.SimpleNamespace(branch=b) for b in branches])
    for wanted in (set(), {'update-docs'}):
        found = dashboard.schedule('update-docs', setup, [], {'running': [], 'started': {}}, wanted, now)
        print(found['next']['state'], found['held'])
"""
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["due True", "queued True", "running False", "running False"])

    def dashboard(self, stderr=None, **settings):
        """Starts it, with some of its own numbers set otherwise. Returns its process and its port."""
        port = free_port()
        self.this_machine(f"[dashboard]\nport = {port}\n")
        script = f"import sys; sys.path.insert(0, '.factory'); from core import dashboard; vars(dashboard).update({settings}); dashboard.serve('--quiet')"
        command = [sys.executable, "-c", script] if settings else [str(self.project / ".factory/factory"), "dashboard", "--quiet"]
        server = subprocess.Popen(command, cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=stderr, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)  # also when it is paused
        self.assertIn("/api", server.stdout.readline())
        return server, port

    def test_a_browser_that_leaves_prints_nothing_and_another_error_does(self):
        errors = self.at / "errors"
        with open(errors, "w") as file:
            server, port = self.dashboard(file)
        for asked in ("GET /", "GET /api", "GET /api/nothing", "POST /api/run/update-docs"):
            server.send_signal(signal.SIGSTOP)  # so that the browser is gone before the answer, however quick that is
            hang_up(port, asked)
            server.send_signal(signal.SIGCONT)
            with urllib.request.urlopen(f"http://localhost:{port}/api/runs") as answer:
                self.assertEqual(json.load(answer), [])
        asked = self.project / ".factory/local/loop/asked"
        asked.mkdir(parents=True)
        (asked / "x").symlink_to("x")  # it can't be looked at
        time.sleep(2)  # until then the last answer is given again
        with self.assertRaises(OSError):
            urllib.request.urlopen(f"http://localhost:{port}/api?now")
        said = errors.read_text()
        self.assertEqual(re.findall(r"^\w+Error\b", said, re.M), ["OSError"], said)

    def test_the_dashboard_is_a_page_and_an_api(self):
        self.agent("echo two >> app; keep two")
        self.land()
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text() + '\n[agents."résumé"]\nabout = "Accented"\nwhen = "1d"\ntool = "fake"\n', encoding="utf-8")
        _, port = self.dashboard()

        def get(path, host=f"localhost:{port}"):
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"Host": host})) as answer:
                return answer.read().decode()
        self.assertIn("<!doctype html>", get("/"))
        with urllib.request.urlopen(urllib.request.Request(f"http://localhost:{port}/api", headers={"Accept-Encoding": "gzip, br"})) as answer:  # as a browser asks
            self.assertEqual(answer.headers["Content-Encoding"], "gzip")
            self.assertEqual(json.loads(gzip.decompress(answer.read()))["delivered"], 1)
        self.assertIn('href="/old"', get("/"))
        self.assertIn("New view", get("/old"))
        self.assertEqual(json.loads(get("/api"))["delivered"], 1)
        self.assertEqual([d["title"] for d in json.loads(get("/api?now"))["done"]], ["Add two"])
        self.assertEqual(json.loads(get("/api/runs"))[0]["title"], "Add two")
        self.assertEqual([g["items"] for g in json.loads(get("/api/board"))], [[], [], []])
        for path, host, code in (("/api/nothing", "localhost", 404), ("/api", "elsewhere.example", 403)):
            with self.assertRaises(urllib.error.HTTPError) as wrong:
                get(path, host)
            self.assertEqual(wrong.exception.code, code)
            wrong.exception.close()
        for headers, code in (({}, 403), ({"X-Factory": "run"}, 409), ({"X-Factory": "run", "Host": "elsewhere.example"}, 403)):  # no factory runs here
            with self.assertRaises(urllib.error.HTTPError) as wrong:
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/run/update-docs", method="POST", headers={"Host": f"localhost:{port}", **headers}))
            self.assertEqual(wrong.exception.code, code)
            wrong.exception.close()
        with self.assertRaises(urllib.error.HTTPError) as known:  # the name as the button sends it: found, though no factory runs here
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/run/r%C3%A9sum%C3%A9", method="POST", headers={"Host": f"localhost:{port}", "X-Factory": "run"}))
        self.assertEqual(known.exception.code, 409)
        known.exception.close()

    def test_the_dashboard_opens_before_github_answers(self):
        self.agent("echo two >> app; keep two")
        self.land()
        _, port = self.dashboard(RECENT=10)
        slow = self.at / "gh.json.slow"

        def get(path):
            with urllib.request.urlopen(f"http://localhost:{port}{path}", timeout=30) as answer:
                return answer.read().decode()
        given = lambda: json.loads(re.search(r"^let D=(.*);$", get("/"), re.M)[1])
        slow.touch()
        with ThreadPoolExecutor() as pool:
            whole = pool.submit(get, "/api")
            time.sleep(1)  # so that it is the one that waits
            self.assertIsNone(given())
            here = json.loads(get("/api?local"))
            self.assertEqual((here["board"], here["runs"][-1]["title"]), (None, "Add two"))
            self.assertFalse(whole.done())
            slow.unlink()
            whole = json.loads(whole.result())
        self.assertEqual([g["items"] for g in whole["board"]], [[], [], []])
        self.assertEqual(given(), whole)  # it is recent, so the page opens with it

        shutil.move(self.at / "gh.json", self.at / "away")  # GitHub doesn't answer any more
        time.sleep(2)  # until then the last answer is given again
        late = json.loads(get("/api?now"))
        self.assertEqual((late["board"], late["before"]), (None, {"board": whole["board"], "at": whole["at"]}))
        self.assertEqual(given(), late)
        time.sleep(10)
        self.assertIsNone(given())  # what needs a person may be settled by now

    def test_the_dashboard_opens_when_nothing_was_ever_fetched(self):
        _, port = self.dashboard()
        with urllib.request.urlopen(f"http://localhost:{port}/") as answer:
            self.assertIn("let D=null;", answer.read().decode())
        with self.assertRaises(urllib.error.HTTPError) as nothing:
            urllib.request.urlopen(f"http://localhost:{port}/api?local")
        self.assertEqual(nothing.exception.code, 503)
        nothing.exception.close()
        self.remote.rename(self.at / "away")
        with self.assertRaises(urllib.error.HTTPError) as why:
            urllib.request.urlopen(f"http://localhost:{port}/api")
        self.assertEqual(why.exception.code, 503)
        self.assertIn("does not appear to be a git repository", json.load(why.exception)["stuck"])
        why.exception.close()

    def test_no_thumbs_up_before_github_says_what_was_reviewed(self):
        self.probe('echo \'{"name":"size","value":1,"unit":"bytes"}\'')
        self.run_("run", "measure-it")
        script = ("import sys; sys.path.insert(0, '.factory'); from core import dashboard\n"
                  "for github in (True, False): print(dashboard.gather(github)['advice']['say'])")
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["Thumbs up", "Can't tell yet"])

    def test_a_number_that_lands_while_the_dashboard_reads_is_no_crash(self):
        self.probe('echo \'{"name":"size","value":1,"unit":"bytes"}\'')
        self.run_("run", "measure-it")
        script = """
import sys; sys.path.insert(0, '.factory')
from core import dashboard, records
found = records.compared()
records.compared = lambda *_: [({**new, 'name': 'new'}, old, verdict) for new, old, verdict in found]
print([g['name'] for g in dashboard.gather(False)['graphs'] if 'verdict' in g])
"""
        self.assertEqual(self.sh("python3", "-c", script), "['new']")

    def test_a_trial_cannot_change_what_an_agent_may_do(self):
        script = "import sys; sys.path.insert(0, '.factory'); from core.run import Run; Run.told('build-feature', 'free')"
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
        for bad in ("{local}", "{local}/", "{local}/logins/claude", "{local}/Logins", "{local}/loop/asked", "{local}/cache/../runs", "{local}/../..", "{local}/github-app.pem", "{local}/cache/link"):
            config.write_text(before.replace("write = []", f'write = ["{bad}"]'))
            self.assertIn("a folder of its own", self.sh(self.project / ".factory/factory", "check", code=1), bad)

    def test_a_run_says_where_its_time_went(self):
        """Half a second of reading, then a second of tests with a search beside them. The check fails once. A run from before this is there too."""
        (self.project / "check").write_text("sleep 1; ! grep -q bad app\n")
        self.commit("a slow check")
        hook = self.remote / "hooks/pre-receive"  # and a GitHub that takes a moment, because what takes no time isn't written down
        hook.write_text("#!/bin/sh\nsleep .2\n")
        hook.chmod(0o755)
        old = """
import sys
sys.path.insert(0, '.factory')
from core import basics, records
basics.refresh()
at = f'{records.today()}T00:00:00Z'
records.add({'runs': [{'run': 'old', 'agent': 'build-feature', 'at': at, 'asked': at, 'landed': at, 'seconds': 600, 'outcome': 'landed', 'folder': 'days/x/old',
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
        self.assertGreaterEqual(run["phases"]["landing"], .2)
        self.assertAlmostEqual(run["phases"]["reading"], 1, delta=.2)
        self.assertAlmostEqual(run["phases"]["testing"], 2, delta=.2)
        self.assertAlmostEqual(sum(run["phases"].values()), run["seconds"], delta=.5)
        for turn in run["turns"]:
            self.assertAlmostEqual(sum(turn["phases"].values()), turn["seconds"], delta=.7)
        page = "import json, sys; sys.path.insert(0, '.factory'); from core import basics, dashboard; basics.refresh(); print(json.dumps(dashboard.gather()))"
        data = json.loads(self.sh("python3", "-c", page))
        builder = next(a for a in data["agents"] if a["name"] == "build-feature")
        self.assertEqual((builder["runs"], builder["timed"], sum(builder["phases"].values())), (2, 1, sum(run["phases"].values())))
        self.assertEqual([r["phases"] for r in data["runs"]], [self.records()[-1]["phases"], run["phases"], None])
        for name in ("ai", "programs", "check"):  # one value, and an average of one: the old run isn't in it as nothing
            graph = next(g for g in data["graphs"] if (g["of"], g["name"]) == ("request", name))
            self.assertEqual([len(graph[size]) for size in ("month", "day", "week")], [1, 1, 1])
            self.assertGreater(graph["day"][0]["value"], 0)
        self.assertRegex(self.sh("env", "PYTHONPATH=.factory", "FACTORY_AGENT=conduct-factory-retrospective", ".factory/agents/conduct-factory-retrospective/before"), r"Time: AI [\d.]+m \(\d+%\), programs .*testing")

    def test_a_setting_for_phases_that_means_nothing_is_found_early(self):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace("testing  = []", 'tests = ["x"]'))
        self.assertIn("[phases]", self.run_("agents", "--names", code=1))

    def test_every_copy_carries_the_license(self):
        self.assertIn("MIT License", (self.project / ".factory/LICENSE").read_text())
        self.assertEqual((ROOT / "LICENSE").read_text(), (ROOT / "factory/LICENSE").read_text())

    @unittest.skipUnless(CAN_CONFINE, "nested sandbox unavailable")
    def test_a_trial_sees_the_pictures_that_the_build_saw(self):
        self.github(issue={"7": {"title": "Add two", "body": "![a sketch](https://github.com/user-attachments/assets/1-2)"}}, protected=True, picture="data:image/png;base64,dHdv")
        self.agent("""picture=$(grep -o '/[^ ()]*/pictures/1-2.png' "$FACTORY_RUN_DIR/prompt.md")
python3 "$FACTORY_SHIELD" --write "$PWD" -- cat "$picture" >> app
keep two""")
        self.land()
        self.sh("git", "pull", "-q", "origin", "main")
        trial = self.project / ".factory/trials/cheap"
        trial.mkdir(parents=True)
        (trial / "trial.toml").write_text('hunch = "Cheaper"\nagent = "build-feature"\nbetter = "cost_usd"\nchange = { model = "cheap" }\n')
        self.commit("a trial")
        self.run_("run", "run-factory-trial")
        self.assertEqual([r["outcome"] for r in self.records() if r.get("trial")], ["compared"])

    @unittest.skipUnless(CAN_CONFINE, "nested sandbox unavailable")
    def test_an_agent_can_open_the_pictures_on_its_issue_and_only_read_them(self):
        address = "https://github.com/user-attachments/assets/1-2"
        self.github(issue={"7": {"title": "Add two", "body": f"![a sketch]({address})"}}, protected=True, picture="data:image/png;base64,dHdv")  # "two"
        self.agent("""picture=$(grep -o '/[^ ()]*/pictures/1-2.png' "$FACTORY_RUN_DIR/prompt.md")
inside() { python3 "$FACTORY_SHIELD" --write "$PWD" -- "$@"; }
inside cat "$picture" >> app
if inside sh -c 'echo x >> "$1"' - "$picture"; then echo "wrote in a picture" >> app; fi
for hidden in "${picture%/pictures/*}/pid" "${picture%/runs/*}/github-app.pem"; do
    test -f "$hidden"
    if inside cat "$hidden"; then echo "read $hidden" >> app; fi
done
keep two""")
        self.land()
        self.assertEqual(self.main("app"), "one\ntwo")

    @unittest.skipUnless(CAN_CONFINE, "nested sandbox unavailable")
    def test_the_check_cannot_reach_the_project(self):
        (self.project / "private").write_text("mine")
        self.agent(f'echo "! cat {self.project}/private" >> check; keep x')
        self.land()


if __name__ == "__main__":
    unittest.main()
