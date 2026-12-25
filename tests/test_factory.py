"""The whole path with a fake GitHub and a fake agent, so it costs nothing. Run: python3 -m unittest discover tests"""
import json
import os
from pathlib import Path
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


class Case(unittest.TestCase):
    def setUp(self):
        self.at = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.at)
        self.remote, self.project = self.at / "remote.git", self.at / "demo"
        (self.at / "gitconfig").write_text("[user]\nname=P\nemail=p@x\n[init]\ndefaultBranch=main\n")
        self.env = dict(os.environ, FAKE_GH=str(self.at / "gh.json"), PATH=f"{ROOT}/tests/fake:{os.environ['PATH']}", GH_TOKEN="write-token",
                        GIT_CONFIG_GLOBAL=str(self.at / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
        self.sh("git", "init", "-q", "--bare", "-b", "main", self.remote, cwd=self.at)
        self.sh("git", "clone", "-q", self.remote, self.project, cwd=self.at)
        shutil.copytree(ROOT / "factory", self.project / ".factory")
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('check      = ""', 'check      = "sh check"'))
        for file in (self.project / ".factory/agents").glob("*/agent.toml"):
            file.write_text(file.read_text().replace('"claude"', '"fake"').replace('"codex"', '"fake"'))
        (self.project / "check").write_text("! grep -q bad app\n")
        (self.project / "app").write_text("one\n")
        self.commit("start")
        self.github(issue={"7": {"title": "Add two"}})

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

    def agent(self, script):
        """The fake agent: a script run in the checkout. TURN says how often it has been called."""
        path = self.project / ".factory/tools/fake"
        path.write_text(f'#!/bin/bash\nset -eu\nTURN=${{FACTORY_RUN_DIR##*-}}\nsay() {{ echo "$*" > "$FACTORY_RUN_DIR/result.md"; }}\n'
                        f'keep() {{ git add -A; git commit -qm "$1"; }}\nsay done\n{script}\n')
        path.chmod(0o755)

    def build(self, number=7, code=0):
        return self.sh(self.project / ".factory/factory", "run", "build", number, code=code)

    def run_(self, *args, code=0):
        return self.sh(self.project / ".factory/factory", *args, code=code)

    def records(self, name="runs"):
        git = lambda *a: self.sh("git", "--git-dir", self.remote, *a).splitlines()
        return [json.loads(line) for p in git("ls-tree", "-r", "--name-only", "factory-records") if p.startswith("days/") and p.endswith(f"/{name}.jsonl")
                for line in git("show", f"factory-records:{p}")]

    def averages(self, size):
        git = lambda *a: self.sh("git", "--git-dir", self.remote, *a).splitlines()
        return [json.loads(line) for p in git("ls-tree", "-r", "--name-only", "factory-records", f"averages/{size}/") for line in git("show", f"factory-records:{p}")]

    def main(self, file):
        return self.sh("git", "--git-dir", self.remote, "show", f"main:{file}")

    def said(self, number="7", kind="issue"):
        return self.github()[kind][number]["comments"][-1]["body"]

    def branches(self):
        return self.sh("git", "--git-dir", self.remote, "branch", "--format=%(refname:short)").split()


class Path_(Case):
    def test_an_issue_lands_and_is_recorded(self):
        self.agent('echo two >> app; keep two; say "Two is there."; echo \'{"cost_usd": 0.5}\' > "$FACTORY_RUN_DIR/usage.json"')
        self.build()
        self.assertEqual(self.main("app"), "one\ntwo")
        self.assertEqual(self.github()["issue"]["7"]["state"], "CLOSED")
        self.assertIn("Two is there.", self.said())
        self.assertEqual(self.records()[0]["cost_usd"], 0.5)
        self.assertEqual(self.branches(), ["factory-records", "main"])
        self.assertIn("landed", self.sh(self.project / ".factory/factory", "status"))
        self.sh("git", "pull", "-q", "origin", "main")
        self.sh("git", "revert", "-m", "1", "--no-edit", "HEAD")  # one change comes out in one go
        self.assertEqual((self.project / "app").read_text(), "one\n")

    def test_a_failed_check_goes_back_to_the_agent(self):
        self.agent('if [ $TURN = 1 ]; then echo bad >> app; else grep -q "fast check" "$FACTORY_RUN_DIR/prompt.md"; sed -i.old s/bad/good/ app; rm app.old; fi; keep x')
        self.build()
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
        self.build()
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_a_product_change_cannot_change_the_factory(self):
        self.agent('if [ $TURN = 1 ]; then echo "# x" >> .factory/factory.toml; echo two >> app; else git checkout -q origin/main -- .factory; fi; keep x')
        self.build()
        self.assertNotIn("# x", self.main(".factory/factory.toml"))
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_a_secret_does_not_land(self):
        self.agent(f'[ $TURN = 1 ] || exit 0; echo ghp_{"a" * 36} >> app; keep x')
        self.build(code=1)
        self.assertEqual(self.main("app"), "one")

    def test_work_that_landed_meanwhile_is_kept(self):
        self.agent(f'echo two > b; keep b\nif [ $TURN = 1 ]; then cd {self.project}; echo c > c; git add c; git -c user.name=a -c user.email=a@x commit -qm c; git push -q origin HEAD:main; fi')
        self.build()
        self.assertEqual((self.main("b"), self.main("c")), ("two", "c"))

    def test_a_pull_request_is_checked_and_landed_without_an_agent(self):
        self.sh("git", "checkout", "-qb", "idea")
        (self.project / "app").write_text("one\nidea\n")
        self.commit("idea", "idea")
        self.sh("git", "push", "-q", "origin", "HEAD:refs/pull/9/head")
        self.sh("git", "checkout", "-q", "main")
        self.agent("exit 1")
        self.github(pr={"9": {"title": "An idea"}})
        self.build(9)
        self.assertEqual(self.main("app"), "one\nidea")
        self.assertIn("Landed", self.said("9", "pr"))

    def test_only_one_machine_does_a_job(self):
        claim = lambda who: self.sh("git", "push", "-qf", "origin", self.sh("git", "commit-tree", "HEAD^{tree}", "-m", who) + ":refs/heads/factory/7")
        self.agent("echo two >> app; keep two")
        claim("factory claim another-machine 1 x")
        self.assertIn("being worked on by another-machine", self.build(code=1))
        claim(f"factory claim {socket.gethostname()} 999999999 x")  # a run here that died gives its job back
        self.build()
        self.assertEqual(self.main("app"), "one\ntwo")

    def test_neither_the_agent_nor_the_check_gets_a_login(self):
        self.agent('env > seen-by-agent; echo "env > seen-by-check" >> check; keep x')
        self.build()
        place = self.project / ".factory/local/checkouts/1"
        for name in ("seen-by-agent", "seen-by-check"):
            self.assertNotIn("write-token", (place / name).read_text())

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
        self.assertEqual(self.main("app"), "one")
        self.assertIn("performance: Made it small again", self.sh("git", "--git-dir", self.remote, "log", "-1", "--format=%s", "main"))
        self.run_("run", "measure")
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

    def test_a_better_builder_is_proven_and_promoted(self):
        issues = {str(n): {"title": f"Add {n}"} for n in range(11, 19)}
        self.github(issue=issues)
        self.agent('''case "$FACTORY_MODEL" in cheap) COST=1;; *) COST=2;; esac
if grep -q "each trial" "$FACTORY_RUN_DIR/prompt.md"; then say 'I decide: [{"trial": "cheap", "decision": "promote", "why": "Half the cost."}]'; exit 0; fi
date +%N >> new; keep x; echo "{\\"cost_usd\\": $COST}" > "$FACTORY_RUN_DIR/usage.json"''')
        for n in issues:
            self.build(n)
        self.sh("git", "pull", "-q", "origin", "main")
        trial = self.project / ".factory/trials/cheap"
        trial.mkdir()
        (trial / "trial.toml").write_text('hunch = "A cheap model is good enough"\nagent = "build"\nbetter = "cost_usd"\n')
        (trial / "agent.toml").write_text((self.project / ".factory/agents/build/agent.toml").read_text().replace('model  = ""', 'model  = "cheap"'))
        self.commit("a trial")
        self.run_("run", "trial")
        self.assertIn("not yet", self.run_("trials"))
        self.run_("run", "judge")  # it says promote, but that isn't proven
        self.assertNotIn("cheap", self.main(".factory/agents/build/agent.toml"))
        for _ in range(7):
            self.run_("run", "trial")
        self.run_("run", "trial", code=10)
        self.assertIn("PROVEN", self.run_("trials"))
        self.run_("run", "judge")
        self.assertIn("cheap", self.main(".factory/agents/build/agent.toml"))
        self.assertIn("Half the cost", self.main(".factory/trials/done/cheap/decision.md"))

    def test_the_loop_builds_what_is_asked_and_waits_when_it_asked(self):
        self.github(issue={"7": {"title": "Add two"}, "8": {"title": "Unclear"}})
        self.agent('grep -q Unclear "$FACTORY_RUN_DIR/prompt.md" && say "Which one?" || { echo two >> app; keep two; }')
        for file in (self.project / ".factory/agents").glob("*/agent.toml"):
            if file.parent.name != "build":
                shutil.rmtree(file.parent)
        self.commit("only the builder")
        loop = subprocess.Popen([str(self.project / ".factory/factory")], cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(200):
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
                  "l.running = {}; import core.loop; core.loop.asked = lambda: []; l.look(); print(started); l.look(); print(started)")
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["[('build', '7')]"] * 2 + ["[('build', '7'), ('measure',)]"] * 2)

    def test_the_dashboard_is_a_page_and_an_api(self):
        self.agent("echo two >> app; keep two")
        self.build()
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
        for path, host, code in (("/api/nothing", "localhost", 404), ("/api", "elsewhere.example", 403)):
            with self.assertRaises(urllib.error.HTTPError) as wrong:
                get(path, host)
            self.assertEqual(wrong.exception.code, code)
            wrong.exception.close()

    def test_the_check_can_be_tried_on_the_base(self):
        self.assertIn("passes here", self.sh(self.project / ".factory/factory", "check"))
        self.sh("git", "commit", "-q", "--allow-empty", "-m", "x")
        (self.project / "app").write_text("bad\n")
        self.commit("break it")
        self.assertIn("failed with 1", self.sh(self.project / ".factory/factory", "check", code=1))

    def test_a_run_says_where_its_time_went(self):
        """Half a second of reading, then a second of tests with a search beside them, and a check that fails once."""
        (self.project / "check").write_text("sleep 1; ! grep -q bad app\n")
        self.commit("a slow check")
        self.agent("""python3 - <<'P'
import json, os, time
now, file = time.time(), open(os.environ["FACTORY_RUN_DIR"] + "/trace.jsonl", "a")
for key, tool, what, began, ended in ("1", "Read", "", 0, .5), ("2", "Bash", "cargo test | tail", .5, 1.5), ("3", "Grep", "", 1, 1.4):
    print(json.dumps({"at": now + began, "step": key, "tool": tool, "what": what}), file=file)
    print(json.dumps({"at": now + ended, "step": key, "seconds": ended - began}), file=file)
file.write('{"at": 1')  # stopped while it wrote
P
sleep 2.5
if [ $TURN = 1 ]; then echo bad >> app; else echo good > app; fi; keep x""")
        self.build()
        run = self.records()[0]
        self.assertEqual([c["passed"] for c in run["checks"]], [False, True])
        self.assertAlmostEqual(run["phases"]["reading"], 1, delta=.1)
        self.assertAlmostEqual(run["phases"]["testing"], 2, delta=.1)
        self.assertGreaterEqual(run["phases"]["checking"], 2)
        self.assertGreater(run["phases"]["model"], 1)
        self.assertAlmostEqual(sum(run["phases"].values()), run["seconds"], delta=1)
        names = {row["name"] for row in self.averages("day") if row["of"] == "request"}
        self.assertLessEqual({"model", "programs", "checking"}, names)

    def test_what_a_command_is_for(self):
        ask = "import json, sys; from core.phases import of_command; print(json.dumps([of_command(c, {'testing': 'scripts/smoke'}) for c in json.load(sys.stdin)]))"
        want = {"cargo test -p a | tail -5": "testing", "cargo test --no-run": "building", "cd /x && A=1 mise exec -- cargo build 2>&1 | tail": "building",
                "grep -rn 'cargo test' .": "reading", "cat > a <<'E'\ncargo test; it's\nE": "editing", "cat > a <<E && cargo test\nx\nE": "testing",
                "bash -lc 'npm run test'": "testing", "for c in a b; do timeout 60 pytest $c; done": "testing", "# don't run cargo test\nls": "reading",
                "sed -n 1,5p a": "reading", "sed -i s/a/b/ a": "editing", "ls 2>/dev/null": "reading", "cargo build > log 2>&1": "building",
                "/x/scripts/smoke --all": "testing", "cat scripts/smoke": "reading", "git commit -m 'cargo test; now'": "other", "echo 'unclosed": "other", "": "other"}
        done = subprocess.run([sys.executable, "-c", ask], cwd=self.project / ".factory", env=self.env, input=json.dumps(list(want)), capture_output=True, text=True, check=True)
        self.assertEqual(dict(zip(want, json.loads(done.stdout))), want)

    def test_in_a_fork_github_is_the_repository_of_origin(self):
        (self.at / "bin").mkdir()
        gh = self.at / "bin/gh"
        gh.write_text('#!/bin/sh\necho "$GH_REPO"\n')
        gh.chmod(0o755)
        self.env["PATH"] = f"{self.at}/bin:{self.env['PATH']}"
        for address in ("https://github.com/me/my.fork", "https://github.com/me/my.fork.git", "git@github.com:me/my.fork.git"):
            self.sh("git", "remote", "set-url", "origin", address)
            self.assertEqual(self.sh(sys.executable, "-c", "from core.basics import gh; print(gh('issue', 'list'))", cwd=self.project / ".factory"), "me/my.fork")

    def test_a_build_can_keep_a_cache_of_its_own(self):
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace("write = []", 'write = ["{local}/cache"]').replace("[env] ", '[env]\nCACHE = "{local}/cache"\n# '))
        (self.project / "check").write_text('echo kept > "$CACHE/x"\n')
        self.commit("a cache")
        self.run_("check")
        self.assertEqual((self.project / ".factory/local/cache/x").read_text(), "kept\n")

    def test_every_copy_carries_the_license(self):
        self.assertIn("MIT License", (self.project / ".factory/LICENSE").read_text())
        self.assertEqual((ROOT / "LICENSE").read_text(), (ROOT / "factory/LICENSE").read_text())

    def test_the_check_cannot_reach_the_project(self):
        (self.project / "private").write_text("mine")
        self.agent(f'echo "! cat {self.project}/private" >> check; keep x')
        self.build()


if __name__ == "__main__":
    unittest.main()
