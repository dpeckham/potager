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

    def test_with_a_guide_it_reports_literals_and_changes_nothing(self):
        self.enable()
        self.guide()
        (self.project / "ui.css").write_text("#add { margin: 0 }\na { color: #ff0000 }\nb { color: #00ff00 } /* look-and-feel: allow */\n"
                                             "c { font-family: Arial; background: rgb(1, 2, 3); }\nd { color: var(--ink) }\n")
        (self.project / "docs/style-guide/tokens").mkdir()
        (self.project / "docs/style-guide/tokens/tokens.css").write_text(":root { --ink: #123456 }\n")
        self.commit("ui")
        self.agent('echo oops >> app; keep oops; say "One raw red in ui.css line 2."')
        self.run_("run", "style")
        said = self.prompt()
        for value in ('"line": 2, "value": "#ff0000"', '"value": "font-family: Arial"', '"value": "rgb(1, 2, 3)"'):
            self.assertIn(value, said)
        for value in ('"value": "#00ff00"', '"value": "#add"', '"value": "#123456"'):
            self.assertNotIn(value, said)
        self.assertEqual(self.branches(), ["factory-records", "main"])
        self.assertEqual((self.records()[-1]["outcome"], self.main("app")), ("nothing", "one"))
        self.assertIn("One raw red", self.records()[-1]["said"])
        self.assertIn("nothing new", self.run_("run", "style", code=10))

    def test_it_finds_css_however_it_is_written(self):
        self.enable()
        self.guide()
        (self.project / "ui.css").write_text(".a { background: linear-gradient(\n  #000 0%,\n  #111\n); }\n"
                                             "a { color: RGB(100, 20, 20); font: 16px Arial; }\n"
                                             "b { FONT: italic bold 1.2rem/1.5 system-ui }\n"
                                             "c { font: 16px var(--face); }\nd { font: inherit }\n/* see #456 */\n"
                                             "e { font: 16px/calc(1em + 4px) Arial; }\nf { font: 16px/CLAMP(1em, calc(2px * (3 + 1)), 3em) Verdana; }\n"
                                             "g { font: 16px/calc(1em + 4px) var(--face); }\n")
        (self.project / "ui.tsx").write_text("  #222 50%,\n// fixed in #789\nlog('issue #987')\n")
        self.commit("ui")
        self.agent('say "Some."')
        self.run_("run", "style")
        said = self.prompt()
        for value in ("#000", "#111", "#222", "RGB(100, 20, 20)", "font: 16px Arial", "FONT: italic bold 1.2rem/1.5 system-ui",
                      "font: 16px/calc(1em + 4px) Arial", "font: 16px/CLAMP(1em, calc(2px * (3 + 1)), 3em) Verdana"):
            self.assertIn(f'"value": "{value}"', said)
        self.assertIn('"total": 8', said)

    def test_it_finds_numeric_colors_in_css_inside_other_files(self):
        self.enable()
        self.guide()
        gradient = ".a { background: linear-gradient(\n  red,\n  #000\n); }\n"
        (self.project / "ui.vue").write_text(f"<style scoped>\n{gradient}</style>\n<p>\n  #456\n</p>\n")
        (self.project / "ui.svelte").write_text("<style>\n.b { box-shadow: 0 0 1px\n  #111\n}\n/* see #457 */\n</style>\n")
        (self.project / "ui.html").write_text('<div style="background: linear-gradient(red,\n  #222\n)"></div>\n<p>\n  #458\n</p>\n')
        (self.project / "ui.tsx").write_text("const a = `linear-gradient(rgb(1, 2, 3),\n  #333\n)`\n  #459\n")
        self.commit("ui")
        self.agent('say "Some."')
        self.run_("run", "style")
        said = self.prompt()
        for value in ("#000", "#111", "#222", "#333", "rgb(1, 2, 3)"):
            self.assertIn(f'"value": "{value}"', said)
        self.assertIn('"total": 5', said)

    def test_as_a_gate_it_passes_what_has_no_ui_and_judges_what_has(self):
        self.enable("pull")
        self.guide()
        self.commit("enable")
        self.agent("exit 1", reviewer="""say '{"problems": [{"title": "Raw colour", "what": "ui.css writes it out"}]}'""")
        self.idea()
        self.run_("run", "style", "9")
        self.assertEqual(self.records()[-1]["outcome"], "passed")
        self.assertEqual(self.prompt(), "")
        self.idea("a { color: #abcdef }\n", file="ui.css")
        self.run_("run", "style", "9")
        self.assertEqual(self.records()[-1]["outcome"], "sent back")
        self.assertIn('"value": "#abcdef"', self.prompt())

    def test_as_a_gate_it_judges_what_only_deletes(self):
        self.enable("pull")
        self.guide()
        (self.project / "theme.css").write_text("a { color: var(--ink) }\n")
        self.commit("enable")
        self.agent("exit 1", reviewer="""say '{"problems": [{"title": "Removed", "what": "it is still needed"}]}'""")
        for path in (GUIDE, "theme.css"):
            with self.subTest(path):
                self.idea(None, file=path)
                self.run_("run", "style", "9")
                self.assertEqual(self.records()[-1]["outcome"], "sent back")
                self.assertIn(f'"deleted": ["{path}"]', self.prompt())


if __name__ == "__main__":
    unittest.main()
