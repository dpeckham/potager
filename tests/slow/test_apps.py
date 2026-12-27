"""Making the factory's GitHub Apps, with a fake GitHub and the test as the person's browser."""
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib
import unittest
from unittest import mock
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import Case
import github_app

MADE = {"builder": {"client_id": github_app.CLIENT, "slug": "demo-factory", "owner": {"login": "Dana"}},
        "approver": {"client_id": github_app.APPROVER, "slug": "demo-approver", "owner": {"login": "Dana"}}}


class Apps(Case):
    def setUp(self):
        super().setUp()
        self.config, self.local = self.project / ".factory/factory.toml", self.project / ".factory/local"
        self.keys = {"builder": self.local / "github-app.pem", "approver": self.local / "github-approver.pem"}
        for key in self.keys.values():
            key.unlink()
        self.config.write_text(self.config.read_text().replace(github_app.CLIENT, "").replace(github_app.APPROVER, ""))
        self.addCleanup(github_app.CODES.clear)

    def start(self, *args):
        self.running = subprocess.Popen([str(self.project / ".factory/factory"), "apps", "--quiet", *args], cwd=self.project, env=self.env,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(self.running.stdout.close)
        self.addCleanup(self.running.wait)
        self.addCleanup(self.running.kill)
        self.address = re.search(r"http://localhost:\d+/", self.running.stdout.readline())[0]

    def get(self, path="", **headers):
        with urllib.request.urlopen(urllib.request.Request(self.address + path, headers=headers), timeout=10) as answer:
            return answer.read().decode()

    def forms(self):
        """{who: (its state, what GitHub is told)} for each app that can be made now."""
        found = re.findall(r'new\?state=([\w-]+)"><input type=hidden name=manifest value="([^"]+)"', self.get())
        told = [(state, json.loads(html.unescape(manifest))) for state, manifest in found]
        return {"approver" if "-approver" in t["name"] else "builder": (state, t) for state, t in told}

    def press(self, who, **other):
        github_app.CODES[f"code-{who}"] = {**MADE[who], **other}
        return self.get(f"made?code=code-{who}&state={self.forms()[who][0]}")

    def ends(self, code=0):
        said = self.running.communicate(timeout=15)[0]
        self.assertEqual(self.running.returncode, code, said)
        return said

    def named(self):
        found = tomllib.loads(self.config.read_text())["github"]
        return found["client_id"], found["approver"]

    def test_both_are_made_and_then_the_factory_signs_in(self):
        before = self.config.read_text()
        self.start()
        told = {who: manifest for who, (_, manifest) in self.forms().items()}
        self.assertEqual({who: t["default_permissions"]["statuses"] for who, t in told.items()}, {"builder": "read", "approver": "write"})
        for t in told.values():
            self.assertRegex(t["name"], "^factory-(builder|approver)-dana$")
            self.assertEqual((t["public"], t["redirect_url"]), (False, self.address + "made"))
            self.assertNotIn("hook_attributes", t)
            self.assertNotIn("workflows", t["default_permissions"])
        self.press("builder")
        self.press("approver")
        self.assertIn("Commit .factory/factory.toml", self.ends())
        self.assertEqual(self.named(), (github_app.CLIENT, github_app.APPROVER))
        self.assertEqual(len(self.config.read_text().splitlines()), len(before.splitlines()))
        for key in self.keys.values():
            self.assertEqual((key.stat().st_mode & 0o777, key.read_text()), (0o600, github_app.KEY.read_text()))
        self.run_("check")
        self.assertIn("Both apps are made and installed", self.run_("apps", "--quiet"))

    def test_what_was_cut_short_goes_on(self):
        with mock.patch.object(github_app, "INSTALLED", ()):
            self.start()
            self.assertIn("/apps/demo-factory/installations/new", self.press("builder"))
            self.running.kill()
            self.running.wait()
            self.start()
            self.assertIn("/apps/demo-factory/installations/new", self.get())
            self.assertEqual([*self.forms()], ["approver"])
            self.press("approver")
            self.assertEqual(json.loads(self.get("far")), [[True, False], [True, False]])
        self.ends()

    def test_what_did_not_come_from_its_page_is_refused(self):
        self.start()
        github_app.CODES["code"] = MADE["builder"]
        for path, headers in (("made?code=code&state=x", {}), ("made?code=code", {}), ("", {"Host": "evil.example"})):
            with self.assertRaises(urllib.error.HTTPError) as refused:
                self.get(path, **headers)
            self.assertEqual(refused.exception.code, 403)
            refused.exception.close()
        self.assertEqual(self.named(), ("", ""))

    def test_an_app_of_somebody_else_is_not_kept(self):
        self.start()
        self.assertIn("the app belongs to other", self.press("builder", owner={"login": "other"}))
        self.assertFalse(self.keys["builder"].exists())
        self.assertEqual(self.named(), ("", ""))
        self.assertIn("demo-factory", self.press("builder"))  # the button still works

    def test_a_key_is_never_written_over(self):
        self.keys["approver"].write_text("mine")
        self.assertIn("is there already", self.run_("apps", "--quiet", code=1))
        self.assertEqual(self.keys["approver"].read_text(), "mine")

    def test_an_app_without_its_key_is_not_made_again(self):
        self.config.write_text(self.config.read_text().replace('client_id = ""', f'client_id = "{github_app.CLIENT}"'))
        self.assertIn("Generate one", self.run_("apps", "--quiet", code=1))

    def test_agents_may_change_workflows_only_when_asked(self):
        self.start("--workflows")
        self.assertEqual({t["default_permissions"]["workflows"] for _, t in self.forms().values()}, {"write"})


if __name__ == "__main__":
    unittest.main()
