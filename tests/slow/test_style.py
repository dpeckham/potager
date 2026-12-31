"""The style agent, on the whole path with a fake GitHub and a fake agent."""
from pathlib import Path
import shutil
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import ROOT, Case

GUIDE = "docs/style-guide/BRAND_AND_STYLE_GUIDE.md"
BUILD = ("from pathlib import Path\\nhere = Path(__file__).resolve().parent.parent\\n(here / 'dist').mkdir(exist_ok=True)\\n"
         "(here / 'dist/index.html').write_text('<h1>Guide</h1>')\\n")


class Style(Case):
    def setUp(self):
        super().setUp()
        self.only("build-feature", "check-pr", "merge-pr")

    def enable(self, when="1w"):
        path = self.project / ".potager/potager.toml"
        path.write_text(path.read_text() + f'\n[agents.keep-it-on-brand]\nabout = "Style"\nwhen = "{when}"\ntool = "fake"\n')
        shutil.copytree(ROOT / "potager/agents/keep-it-on-brand", self.project / ".potager/agents/keep-it-on-brand", dirs_exist_ok=True)

    def guide(self):
        (self.project / GUIDE).parent.mkdir(parents=True)
        (self.project / GUIDE).write_text("# Guide\n")

    def prompt(self):
        return "".join(p.read_text() for p in sorted((self.project / ".potager/local/runs").glob("*-keep-it-on-brand-*/turn-1/prompt.md")))

    def test_the_potager_starts_with_it_off_or_on(self):
        self.only("build-feature", "check-pr", "merge-pr")
        shutil.copytree(ROOT / "potager/agents/keep-it-on-brand", self.project / ".potager/agents/keep-it-on-brand")
        self.run_("agents", "--names")
        self.enable()
        self.run_("agents", "--names")

    def test_without_a_guide_it_writes_one_and_builds_its_page(self):
        self.enable()
        (self.project / ".gitignore").write_text("dist/\n.potager/local/\n")
        self.commit("enable")
        self.agent(f'mkdir -p docs/style-guide/scripts; echo "# Guide" > {GUIDE}; printf "{BUILD}" > docs/style-guide/scripts/build_site.py; keep guide; say "Wrote the guide."')
        self.run_("run", "keep-it-on-brand")
        self.assertIn("This is BOOTSTRAP", self.prompt())
        pushed = self.sh("git", "--git-dir", self.remote, "show", "potager/keep-it-on-brand:docs/style-guide/dist/index.html")
        self.assertEqual(pushed, "<h1>Guide</h1>")

    def test_with_a_guide_it_reports_and_changes_nothing(self):
        self.enable()
        self.guide()
        self.commit("guide")
        self.agent('echo oops >> app; keep oops; say "The button shouts, against the guide."')
        self.run_("run", "keep-it-on-brand")
        self.assertIn("This is AUDIT", self.prompt())
        self.assertEqual(self.branches(), ["main", "potager-records"])
        self.assertEqual((self.records()[-1]["outcome"], self.main("app")), ("nothing", "one"))
        self.assertIn("The button shouts", self.records()[-1]["said"])
        self.assertIn("nothing new", self.run_("run", "keep-it-on-brand", code=10))

    def test_a_guide_that_was_found_elsewhere_is_remembered(self):
        self.enable()
        (self.project / "BRAND.md").write_text("# Ours\n")
        self.commit("the project's own guide")
        self.agent('mkdir -p docs/style-guide; echo "The guide: [BRAND.md](../../BRAND.md)" > docs/style-guide/STYLE_RULES.md; keep guide; say "Found BRAND.md."')
        self.run_("run", "keep-it-on-brand")
        self.assertIn("This is BOOTSTRAP", self.prompt())
        self.go_on(but=("build-feature",))
        (self.project / "other").write_text("x")
        self.sh("git", "pull", "-q", "origin", "main")
        self.commit("more")
        self.agent('say "All as it should be."')
        self.run_("run", "keep-it-on-brand")
        self.assertIn("This is AUDIT", self.prompt())

    def test_what_an_audit_finds_becomes_one_issue_that_is_built(self):
        self.enable()
        self.guide()
        self.commit("guide")
        self.agent("say $'The button shouts.\\n\\n## To repair: Buttons in capitals\\n\\n- app, line 1: use sentence case'")
        self.run_("run", "keep-it-on-brand")
        issue = self.github()["issue"]["8"]
        self.assertEqual((issue["title"], issue["labels"]), ("keep-it-on-brand: Buttons in capitals", [{"name": "potager:work"}]))
        self.assertIn("use sentence case", issue["body"])
        self.assertNotIn("The button shouts", issue["body"])
        self.assertIn(["build-feature", "8"], self.jobs())
        (self.project / "app").write_text("two\n")
        self.commit("more")
        self.assertIn("isn't repaired yet", self.run_("run", "keep-it-on-brand", code=10))
        self.github(**{**self.github(), "issue": {**self.github()["issue"], "8": {**issue, "state": "CLOSED"}}})
        self.run_("run", "keep-it-on-brand")
        self.assertIn("Don't file the same again:\n\n- keep-it-on-brand: Buttons in capitals", self.prompt())

    def test_as_a_gate_without_a_guide_it_passes(self):
        self.enable("pull")
        self.commit("enable")
        self.agent("exit 1")
        self.idea()
        self.run_("run", "keep-it-on-brand", "9")
        self.assertEqual(self.records()[-1]["outcome"], "passed")
        self.assertEqual(self.prompt(), "")

    def test_as_a_gate_it_judges_every_change_and_the_removal_of_the_guide(self):
        self.enable("pull")
        self.guide()
        self.commit("enable")
        self.agent("exit 1", reviewer="""say '{"problems": [{"title": "Off the guide", "what": "it breaks a rule"}]}'""")
        for text, path in (("one\nidea\n", "app"), (None, GUIDE)):
            with self.subTest(path):
                self.idea(text, file=path)
                self.run_("run", "keep-it-on-brand", "9")
                self.assertEqual(self.records()[-1]["outcome"], "sent back")
                self.assertIn("This is AUDIT", self.prompt())


if __name__ == "__main__":
    unittest.main()
