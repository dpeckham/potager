"""Just enough of the whole path to know that nothing is badly broken. The rest is in tests/slow. Run: python3 -m unittest discover tests/fast"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import Case


class Smoke(Case):
    def test_the_command_starts(self):
        self.assertIn("factory release", self.run_("help"))

    def test_every_agent_is_in_the_settings(self):
        self.assertIn("security", self.run_("agents", "--names"))
        (self.project / ".factory/agents/stray").mkdir()
        self.assertIn("missing for: stray", self.run_("agents", "--names", code=1))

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

    def test_what_a_gate_refuses_is_repaired_and_then_lands(self):
        self.idea("one\nbad\n")
        self.agent('grep -q "fast check" "$FACTORY_RUN_DIR/prompt.md"; grep -q "An idea" "$FACTORY_RUN_DIR/prompt.md"; echo good > app; keep good; say "Made it good."')
        self.assertEqual(self.go_on(but=("review",))[0], ["gate", "fix", "merge"])
        self.assertEqual(self.main("app"), "good")
        landed = self.records()[-1]
        self.assertEqual((landed["repaired"], landed["total"]["first_try"], landed["by"]), (["fixed"], False, ""))


if __name__ == "__main__":
    unittest.main()
