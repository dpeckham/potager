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
        self.only("build", "gate", "merge")

    def enable(self, when="1w"):
        path = self.project / ".factory/factory.toml"
        path.write_text(path.read_text() + f'\n[agents.style]\nabout = "Style"\nwhen = "{when}"\ntool = "fake"\n')
        shutil.copytree(ROOT / "factory/agents/style", self.project / ".factory/agents/style", dirs_exist_ok=True)

    def guide(self):
        (self.project / GUIDE).parent.mkdir(parents=True)
        (self.project / GUIDE).write_text("# Guide\n")

    def prompt(self):
        return "".join(p.read_text() for p in sorted((self.project / ".factory/local/runs").glob("*-style-*/turn-1/prompt.md")))

    def test_the_factory_starts_with_it_off_or_on(self):
        self.only("build", "gate", "merge")
        shutil.copytree(ROOT / "factory/agents/style", self.project / ".factory/agents/style")
        self.run_("agents", "--names")
        self.enable()
        self.run_("agents", "--names")

    def test_without_a_guide_it_writes_one_and_builds_its_page(self):
        self.enable()
        (self.project / ".gitignore").write_text("dist/\n.factory/local/\n")
        self.commit("enable")
        self.agent(f'mkdir -p docs/style-guide/scripts; echo "# Guide" > {GUIDE}; printf "{BUILD}" > docs/style-guide/scripts/build_site.py; keep guide; say "Wrote the guide."')
        self.run_("run", "style")
        self.assertIn("This is BOOTSTRAP", self.prompt())
        pushed = self.sh("git", "--git-dir", self.remote, "show", "factory/style:docs/style-guide/dist/index.html")
        self.assertEqual(pushed, "<h1>Guide</h1>")

    def test_with_a_guide_it_reports_and_changes_nothing(self):
        self.enable()
        self.guide()
        self.commit("guide")
        self.agent('echo oops >> app; keep oops; say "The button shouts, against the guide."')
        self.run_("run", "style")
        self.assertIn("This is AUDIT", self.prompt())
        self.assertEqual(self.branches(), ["factory-records", "main"])
        self.assertEqual((self.records()[-1]["outcome"], self.main("app")), ("nothing", "one"))
        self.assertIn("The button shouts", self.records()[-1]["said"])
        self.assertIn("nothing new", self.run_("run", "style", code=10))

    def test_as_a_gate_without_a_guide_it_passes(self):
        self.enable("pull")
        self.commit("enable")
        self.agent("exit 1")
        self.idea()
        self.run_("run", "style", "9")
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
                self.run_("run", "style", "9")
                self.assertEqual(self.records()[-1]["outcome"], "sent back")
                self.assertIn("This is AUDIT", self.prompt())


if __name__ == "__main__":
    unittest.main()
