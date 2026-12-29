"""What a sandbox is told to hide and to give, for both systems. That the system holds to it is tested in tests/slow."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
from core import sandbox


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.at = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.at)
        for folder in ("project/local/tmp", "project/local/checkout/.git", "bin"):
            (self.at / folder).mkdir(parents=True)
        for name in ("bwrap", "sandbox-exec"):
            (self.at / "bin" / name).touch(0o755)
        self.checkout = self.at / "project/local/checkout"

    def confined(self, system, path=None, **reach):
        reach = {"write": [str(self.at / "project/local/tmp")], "cover": [str(self.at / "project")], **reach}
        with mock.patch.object(sandbox.platform, "system", return_value=system):
            return sandbox.confined(["true"], [], [str(self.checkout)], {"PATH": path or str(self.at / "bin"), "HOME": "/h", "FACTORY_REACH": json.dumps(reach)}, self.checkout)

    def test_the_project_is_hidden_and_the_checkout_in_it_is_not(self):
        line, env = self.confined("Linux")
        hidden, given = line.index(str(self.at / "project")), line.index(str(self.checkout))
        self.assertEqual((line[hidden - 1], line[given - 1]), ("--tmpfs", "--bind"))
        self.assertLess(hidden, given)  # what comes later counts
        self.assertEqual((line[-4:], env["TMPDIR"]), (["--chdir", str(self.checkout), "--", "true"], "/tmp"))
        (_, _, rules, *command), env = self.confined("Darwin")
        hidden, given = (rules.index(f'{how} file-read* file-write* (subpath "{folder}")') for how, folder in (("deny", self.at / "project"), ("allow", self.checkout)))
        self.assertLess(hidden, given)
        self.assertEqual((command, env["TMPDIR"]), (["true"], str(self.at / "project/local/tmp")))

    def test_mise_installs_in_the_checkout_and_nothing_is_told_of_the_rules(self):
        _, env = self.confined("Linux")
        self.assertEqual((env["MISE_DATA_DIR"], env["MISE_SHARED_INSTALL_DIRS"]), (f"{self.checkout}/.git/mise", "/h/.local/share/mise/installs"))
        self.assertNotIn("FACTORY_REACH", env)

    def test_without_a_sandbox_nothing_is_started(self):
        with self.assertRaisesRegex(sandbox.Missing, "needs bwrap, which isn't installed"):
            self.confined("Linux", path="/nowhere")
        self.assertEqual(self.confined("Linux", path="/nowhere", confine=False)[0], ["true"])
