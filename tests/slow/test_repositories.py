"""A caretaker can work on repositories that have no factory of their own."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import Case


class Repositories(Case):
    def setUp(self):
        super().setUp()
        self.only("update-docs")
        self.config = self.project / ".factory/factory.toml"
        self.other = self.remote.with_name("my.fork.git")
        self.sh("git", "init", "-q", "--bare", "-b", "main", self.other)
        tree = self.sh("git", "hash-object", "-w", "-t", "tree", "/dev/null")
        start = self.sh("git", "commit-tree", tree, "-m", "other project")
        self.sh("git", "push", self.other, f"{start}:refs/heads/main")
        (self.at / "gh.json.fork").write_text('{"issue": {}, "pr": {}}')

    def configure(self, repos):
        self.config.write_text(self.config.read_text().replace("sh check", "test ! -f app").replace("[agents.update-docs]", f"[agents.update-docs]\nrepo = {repos}"))
        self.commit("where to update docs")

    def test_only_the_target_gets_the_change(self):
        self.configure('["dana/my.fork"]')
        self.agent("test ! -e app; echo hello > README; keep docs")
        self.run_("run", "update-docs")
        self.assertEqual(self.sh("git", "--git-dir", self.other, "show", "factory/update-docs:README"), "hello")
        self.assertIn("update-docs", (self.at / "gh.json.fork").read_text())
        self.assertEqual(self.branches(), ["main"])

    def test_each_target_has_its_own_schedule(self):
        self.configure('["dana/remote", "dana/my.fork", "DANA/MY.FORK"]')
        script = """
import sys
sys.path.insert(0, '.factory')
from core.loop import Loop
from core import dashboard, basics
loop = Loop()
def start(*what):
    print(what)
    loop.running[what] = None
loop.start = start
loop.look()
loop.running.clear()
loop.look()
setup = basics.agents()["update-docs"]
assert dashboard.schedule("update-docs", setup, [], loop.state(), [], None)["next"]["state"] == "upcoming"
"""
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["('update-docs', '--repo', '')", "('update-docs', '--repo', 'dana/my.fork')"])

    def test_rejects_invalid_repositories(self):
        self.configure('["dana/.."]')
        self.assertIn("OWNER/NAME", self.run_("agents", "--names", code=1))

    def test_a_missing_installation_does_not_stop_the_other_target(self):
        self.configure('["dana/missing", "dana/my.fork"]')
        self.agent("echo hello > README; keep docs")
        self.assertIn("dana/missing", self.run_("run", "update-docs", code=1))
        self.assertEqual(self.sh("git", "--git-dir", self.other, "show", "factory/update-docs:README"), "hello")

    def test_when_main_tracks_the_target_branch(self):
        self.configure('["dana/my.fork"]')
        self.config.write_text(self.config.read_text().replace('when    = "1d"', 'when    = "main"'))
        self.commit("watch main")
        script = """
import sys
sys.path.insert(0, '.factory')
from core.loop import Loop
from core.basics import out
loop = Loop()
loop.start = lambda *what: print(what)
loop.look()
loop.look()
git = lambda *args: out(["git", "--git-dir", "../dana/my.fork.git", *args])
commit = git("commit-tree", "main^{tree}", "-p", "main", "-m", "new on target")
git("update-ref", "refs/heads/main", commit)
loop.look()
"""
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["('update-docs', '--repo', 'dana/my.fork')"] * 2)

    def test_empty_list_keeps_work_here(self):
        self.configure("[]")
        self.agent("test -e app")
        self.run_("run", "update-docs")
        self.assertEqual(self.records()[-1]["agent"], "update-docs")
        self.assertFalse((self.project / ".factory/local/repos").exists())
