"""Launcher tests with a temporary mise installation and no model calls."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch


class Launcher(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, POTAGER_RUN_DIR=str(self.root),
                                     POTAGER_WORKDIR=str(self.root), POTAGER_TOOL_HOME=str(self.root),
                                     POTAGER_TOOL_VERSION="latest"))
        self.tool = runpy.run_path(str(Path(__file__).resolve().parents[2] / "potager" / "tools/_tool.py"))

    def test_launcher_uses_versioned_directory_after_latest_disappears(self):
        version = self.root / "1.0"
        version.mkdir()
        binary = version / "claude"
        binary.touch()
        latest = self.root / "latest"
        latest.symlink_to(version)
        result = subprocess.CompletedProcess([], 0, str(latest / "claude") + "\n")
        with patch("shutil.which", return_value="/bin/mise"), patch("subprocess.run", return_value=result):
            resolved = self.tool["program"]("claude")
        latest.unlink()
        self.assertEqual(Path(resolved), binary)

    def test_policy_hook_allows_and_refuses_commands(self):
        (self.root / "policy.json").write_text(json.dumps([{"run": "git push *", "why": "No pushes"}]))
        self.tool["may_i"]()
        for command, expected in [("pwd", 0), ("git push origin main", 2)]:
            step = {"tool_name": "Bash", "tool_input": {"command": command}}
            result = subprocess.run([self.root / "may-i"], input=json.dumps(step), text=True, capture_output=True)
            self.assertEqual(result.returncode, expected, result.stderr)
            if expected:
                self.assertIn("No pushes", result.stderr)
