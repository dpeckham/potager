"""Just enough of the whole path to know that nothing is badly broken. The rest is in tests/slow. Run: python3 -m unittest discover tests/fast"""
from pathlib import Path
import re
import shutil
import sys
import tomllib
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import ROOT, Case, github_app


class Smoke(Case):
    def test_the_command_starts(self):
        self.assertIn("potager release", self.run_("help"))

    def test_every_agent_is_in_the_settings(self):
        said = self.run_("agents", "--names")
        self.assertIn("find-security-holes", said)
        self.assertTrue(said.endswith("turns them on: keep-it-on-brand, sync-sentry, update-potager"), said)
        config = self.project / ".potager/potager.toml"
        config.write_text(config.read_text() + '\n[agents.stray]\nabout = "x"\nwhen = "1d"\n')
        self.assertIn("missing for: stray", self.run_("agents", "--names", code=1))

    def test_nothing_runs_until_it_is_turned_on(self):
        shutil.copy(ROOT / "potager/potager.toml", self.project / ".potager/potager.toml")
        said = self.run_(code=1)
        self.assertIn("nothing enabled", said)
        self.assertIn(".potager/potager.toml", said)
        self.assertFalse((self.project / ".potager/local/loop.lock").exists())
        said = self.run_("agents", "--names")
        for name in ("build-feature", "check-pr", "merge-pr", "update-docs", "keep-it-on-brand"):
            self.assertRegex(said, rf"^Off.*\b{name}\b")
        self.assertIn("Add two: No agent that builds is turned on.", self.run_("status"))
        self.assertIn("update-docs is off", self.run_("run", "update-docs", code=1))
        self.assertIn("None is on", self.run_("run", "nonsense", code=1))

    def test_a_mistake_in_pickup_settings_is_caught_before_starting(self):
        path = self.project / ".potager/potager.toml"
        original = path.read_text()
        for section, said in (("issues", 'required_label = "go"'), ("issues", 'hold_label = ""'), ("pull_requests", "require_label = true"),
                              ("pull_requests", 'require_label = "Go"\nhold_label = "go"')):
            with self.subTest(said):
                path.write_text(original + f"\n[{section}]\n{said}\n")
                self.assertIn(f"[{section}] in potager.toml", self.run_("agents", "--names", code=1))

    def test_each_agent_can_be_turned_on_alone(self):
        config, shipped = self.project / ".potager/potager.toml", (ROOT / "potager/potager.toml").read_text()
        names = re.findall(r"^# \[agents\.([\w-]+)\]", shipped, re.M)
        self.assertEqual(len(names), 20)
        for name in names:
            config.write_text(shipped)
            self.turn_on(name)
            self.assertEqual(list(tomllib.loads(config.read_text())["agents"]), [name])
            self.assertRegex(self.run_("agents", "--names"), rf"^{name} ")

    def test_no_caretaker_may_change_the_potager(self):
        shipped = (ROOT / "potager/potager.toml").read_text()
        caretakers = shipped[shipped.index("# --- Caretakers"):shipped.index("# --- Potager improvers")]
        agents = tomllib.loads(re.sub("^# (?!---)(?=\\[agents|[a-z_]+ +=)", "", caretakers, flags=re.M))["agents"]
        self.assertEqual(len(agents), 10)
        for name, agent in agents.items():
            if "tool" in agent:
                with self.subTest(name):
                    self.assertEqual([rule["edit"] for rule in agent["deny"]], [".potager/*"])
                    self.assertFalse(re.match(agent["changes"], ".potager/potager.toml"))
                    self.assertTrue(all(re.match(agent["changes"], path) for path in ("app", "docs/x.md", ".github/workflows/x.yml")))

    def test_a_project_with_the_old_names_still_works(self):
        old = {"build-feature": "build", "check-pr": "gate", "merge-pr": "merge", "run-all-tests": "tests"}
        self.only(*old)
        config = self.project / ".potager/potager.toml"
        for new, name in old.items():
            config.write_text(config.read_text().replace(f"[agents.{new}]", f"[agents.{name}]"))
            if (self.project / ".potager/agents" / new).is_dir():
                (self.project / ".potager/agents" / new).rename(self.project / ".potager/agents" / name)
        config.write_text(config.read_text().replace('full_check = ""', 'full_check = "sh check"'))
        self.commit("the old names")
        self.assertNotIn("Off", self.run_("agents", "--names"))
        self.agent("echo two >> app; keep two")
        self.run_("run", "build", "7")
        self.assertEqual(self.go_on()[0], ["merge"])
        self.assertEqual(self.records()[-1]["by"], "build")
        self.run_("run", "tests")
        self.assertEqual([r["agent"] for r in self.records("passed")], ["tests"])

    def test_an_issue_lands_and_is_recorded(self):
        self.agent('echo two >> app; keep two; say "Two is there."; echo \'{"cost_usd": 0.5}\' > "$POTAGER_RUN_DIR/usage.json"')
        self.land()
        self.assertEqual(self.main("app"), "one\ntwo")
        self.assertEqual(self.github()["issue"]["7"]["state"], "CLOSED")
        self.assertEqual(self.github()["pr"]["8"]["headRefName"], "potager/issue-7")
        self.assertIn("Two is there.", self.github()["issue"]["7"]["comments"][0]["body"])
        self.assertIn("Landed on `main`", self.said())
        built, landed = self.records()
        self.assertEqual((built["outcome"], built["cost_usd"], landed["outcome"], landed["by"]), ("proposed", 0.5, "landed", "build-feature"))
        self.assertEqual((landed["total"]["cost_usd"], landed["total"]["first_try"]), (0.5, True))
        self.assertEqual(self.branches(), ["main", "potager-records"])
        self.assertIn("landed", self.sh(self.project / ".potager/potager", "status"))
        self.sh("git", "pull", "-q", "origin", "main")
        self.sh("git", "revert", "-m", "1", "--no-edit", "HEAD")  # one change comes out in one go
        self.assertEqual((self.project / "app").read_text(), "one\n")

    def test_what_a_gate_refuses_is_repaired_and_then_lands(self):
        self.idea("one\nbad\n")
        self.agent('grep -q "fast check" "$POTAGER_RUN_DIR/prompt.md"; grep -q "An idea" "$POTAGER_RUN_DIR/prompt.md"; echo good > app; keep good; say "Made it good."')
        self.assertEqual(self.go_on(but=("review-changes",))[0], ["check-pr", "revise-pr", "merge-pr"])
        self.assertEqual(self.main("app"), "good")
        landed = self.records()[-1]
        self.assertEqual((landed["repaired"], landed["total"]["first_try"], landed["by"]), (["fixed"], False, ""))


if __name__ == "__main__":
    unittest.main()
