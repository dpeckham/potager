"""Making the factory's GitHub Apps, with a fake GitHub and the test as the person's browser."""
import contextlib
from concurrent.futures import ThreadPoolExecutor
import html
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time
import tomllib
import unittest
from unittest import mock
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import Case, hang_up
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
        self.addCleanup(github_app.TROUBLE.clear)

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
        path = self.local / "machine.toml"
        found = tomllib.loads(path.read_text()).get("github", {}) if path.is_file() else {}
        return found.get("client_id", ""), found.get("approver", "")

    def test_both_are_made_and_then_the_factory_signs_in(self):
        before = self.config.read_text()
        self.start()
        told = {who: manifest for who, (_, manifest) in self.forms().items()}
        self.assertEqual({who: t["default_permissions"]["statuses"] for who, t in told.items()}, {"builder": "read", "approver": "write"})
        self.assertEqual({who: t["default_permissions"].get("actions") for who, t in told.items()}, {"builder": "read", "approver": None})
        for t in told.values():
            self.assertRegex(t["name"], "^factory-(builder|approver)-dana$")
            self.assertEqual((t["public"], t["redirect_url"]), (True, self.address + "made"))
            self.assertNotIn("remote", json.dumps(t))  # everybody can see what a public app says, and the project can be private
            self.assertEqual(t["url"], f"file://{self.at}/dana")
            self.assertNotIn("hook_attributes", t)
            self.assertNotIn("workflows", t["default_permissions"])
        self.press("builder")
        self.press("approver")
        self.assertIn("They are yours", self.ends())
        self.assertEqual(self.named(), (github_app.CLIENT, github_app.APPROVER))
        self.assertEqual(self.config.read_text(), before)  # which is everybody's
        for key in self.keys.values():
            self.assertEqual((key.stat().st_mode & 0o777, key.read_text()), (0o600, github_app.KEY.read_text()))
        self.assertEqual({p.name for p in self.local.iterdir() if "PRIVATE KEY" in (p.read_text() if p.is_file() else "")}, {k.name for k in self.keys.values()})  # and no other copy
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
            self.assertEqual(json.loads(self.get("far")), [[True, True, False, ""], [True, True, False, ""]])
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

    def test_they_are_the_persons_whoever_has_the_repository(self):
        with mock.patch.object(github_app, "ORGANIZATIONS", {"dana"}), mock.patch.object(github_app, "INSTALLED", ()):
            self.start()
            self.assertEqual(re.findall(r'<form method=post action="([^"?]+)', self.get()), [f"file://{self.at}/settings/apps/new"] * 2)
            page = self.press("builder", owner={"login": "erin"})
            self.assertIn(f"If you don't manage what <b>dana</b> has on GitHub, send this to who does: <code>file://{self.at}/apps/demo-factory/installations/new", page)
            self.running.send_signal(signal.SIGINT)
            self.assertIn("dana installs demo-factory on dana/remote at file://", self.ends(1))
        self.assertEqual(self.named(), (github_app.CLIENT, ""))
        with mock.patch.object(github_app, "INSTALLED", ()):
            self.assertRegex(self.run_("check", code=1), r"demo-factory isn't installed on dana/remote\. dana installs it at file://\S+/apps/demo-factory/installations/new")

    def test_the_apps_of_another_project_are_used_here_too(self):
        there = self.at / "other"
        (there / ".factory/local").mkdir(parents=True)
        (there / ".factory/local/machine.toml").write_text(f'[github]\nclient_id = "{github_app.CLIENT}"\napprover = "{github_app.APPROVER}"\nprivate_key = "{self.at}/kept.pem"\n')
        (self.at / "kept.pem").write_text(github_app.KEY.read_text())
        (there / ".factory/local/github-approver.pem").write_text(github_app.KEY.read_text())
        (self.local / "machine.toml").write_text('name = "mini"  # mine\n')
        self.assertIn("Both apps are made and installed", self.run_("apps", "--quiet", "--from", there))
        self.assertEqual(self.named(), (github_app.CLIENT, github_app.APPROVER))
        self.assertIn('name = "mini"  # mine\n', (self.local / "machine.toml").read_text())
        self.assertEqual({(p.stat().st_mode & 0o777) for p in (*self.keys.values(), self.local / "machine.toml")}, {0o600})
        (self.at / "kept.pem").unlink()
        self.assertIn("the private key of the builder there isn't at", self.run_("apps", "--quiet", "--from", there, code=1))
        self.assertIn("doesn't name an app of yours", self.run_("apps", "--quiet", "--from", self.at, code=1))

    def test_an_app_that_everybody_has_the_name_of_is_only_theirs_who_have_its_key(self):
        self.config.write_text(self.config.read_text().replace('client_id = ""', f'client_id = "{github_app.CLIENT}"'))
        self.start()
        self.assertEqual({*self.forms()}, {"builder", "approver"})

    def test_a_key_is_never_written_over(self):
        self.keys["approver"].write_text("mine")
        self.assertIn("is there already", self.run_("apps", "--quiet", code=1))
        self.assertEqual(self.keys["approver"].read_text(), "mine")

    def test_an_app_without_its_key_is_not_made_again(self):
        (self.local / "machine.toml").write_text(f'[github]\nclient_id = "{github_app.CLIENT}"\n')
        self.assertIn("Generate one", self.run_("apps", "--quiet", code=1))

    def test_a_new_app_is_not_lost_when_it_cannot_be_put_in_place(self):
        machine = self.local / "machine.toml"
        machine.write_text('[github]\nprivate_key = "/dev/null/key.pem"\n')
        self.start()
        page = self.press("builder")
        self.assertIn("Nothing is lost", page)
        self.assertEqual([*self.forms()], ["approver"])  # no button that would make a second one
        self.assertEqual((self.local / "new-builder.json").stat().st_mode & 0o777, 0o600)
        machine.unlink()  # repaired while it runs
        for _ in range(40):
            if self.named()[0]:
                break
            time.sleep(0.25)
        self.assertEqual(self.named(), (github_app.CLIENT, ""))
        self.assertEqual(self.keys["builder"].read_text(), github_app.KEY.read_text())
        time.sleep(0.5)
        self.assertFalse((self.local / "new-builder.json").exists())

    def test_what_was_cut_short_between_the_key_and_the_name_is_finished(self):
        (self.local / "new-builder.json").write_text(json.dumps({"client_id": github_app.CLIENT, "slug": "demo-factory", "pem": github_app.KEY.read_text()}))
        self.keys["builder"].write_text(github_app.KEY.read_text())
        self.start()
        self.assertEqual(self.named(), (github_app.CLIENT, ""))

    def test_both_at_the_same_moment_are_both_kept(self):
        with mock.patch.object(github_app, "INSTALLED", ()):
            self.start()
            states = {who: state for who, (state, _) in self.forms().items()}
            github_app.CODES.update({f"code-{who}": MADE[who] for who in MADE})
            with ThreadPoolExecutor() as pool:
                list(pool.map(lambda who: self.get(f"made?code=code-{who}&state={states[who]}"), MADE))
        self.assertEqual(self.named(), (github_app.CLIENT, github_app.APPROVER))

    def test_a_key_that_github_did_not_give_at_once_is_asked_for_again(self):
        self.start()
        github_app.TROUBLE.append("502")
        page = self.press("builder")
        self.assertIn("GitHub answered 502", page)
        self.assertEqual([*self.forms()], ["approver"])
        for _ in range(40):
            if self.named()[0]:
                break
            time.sleep(0.25)
        self.assertEqual(self.named(), (github_app.CLIENT, ""))

    def test_a_key_that_is_on_its_way_is_saved_when_it_is_stopped(self):
        self.start()
        github_app.TROUBLE.append(2)
        pressed = threading.Thread(target=self.quietly, args=("builder",))
        pressed.start()
        time.sleep(1)
        self.running.send_signal(signal.SIGINT)
        self.assertIn("What was made is saved", self.ends(1))
        pressed.join()
        self.assertEqual(self.named(), (github_app.CLIENT, ""))
        self.assertTrue(self.keys["builder"].exists())

    def test_a_browser_that_leaves_prints_nothing(self):
        self.start()
        github_app.TROUBLE.append(1)
        github_app.CODES["code-builder"] = MADE["builder"]
        port = int(re.search(r":(\d+)/", self.address)[1])
        hang_up(port, f"GET /made?code=code-builder&state={self.forms()['builder'][0]}", after=0.5)
        for _ in range(40):
            if self.named()[0]:
                break
            time.sleep(0.25)
        self.assertEqual([*self.forms()], ["approver"])
        self.running.kill()
        self.assertEqual(self.running.stdout.read(), "")

    def quietly(self, who):
        with contextlib.suppress(OSError):  # it is stopped before it answers
            self.press(who)

    def test_only_one_runs_at_a_time(self):
        self.start()
        self.assertIn("runs already", self.run_("apps", "--quiet", code=1))

    def test_it_says_what_an_app_lacks(self):
        for key in self.keys.values():
            key.write_text(github_app.KEY.read_text())
        self.config.write_text(self.config.read_text().replace('client_id = ""', f'client_id = "{github_app.CLIENT}"').replace('approver  = ""', f'approver  = "{github_app.APPROVER}"'))
        self.start("--workflows")
        page = self.get()
        self.assertIn("It lacks permissions: workflows (write)", page)
        self.assertIn("/settings/apps/demo-factory/permissions", page)
        with mock.patch.dict(github_app.MAY, workflows="write"):
            self.assertIn("Both apps are made and installed", self.ends())

    def test_agents_may_change_workflows_only_when_asked(self):
        self.start("--workflows")
        self.assertEqual({t["default_permissions"]["workflows"] for _, t in self.forms().values()}, {"write"})


if __name__ == "__main__":
    unittest.main()
