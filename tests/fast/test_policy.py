"""What no agent may do, and how that is recognised."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "potager/tools"))
import _policy


class Policy(unittest.TestCase):
    def refused(self, given, tool="bash", rules=({"run": "git push *", "why": "y"}, {"edit": "src/*", "why": "y"}), at="/w"):
        return bool(_policy.refused(rules, {"tool_name": tool, "tool_input": given}, at))

    def test_commands(self):
        for line in ("git push", "git push origin main", "cd x && git push", "A=1 git push", "true\ngit push", "(git push)", "echo $(git push)",
                     "/usr/bin/git push", "bash -lc 'cd x; git push -f'", "if true; then git push; fi", "git \\\n push", "echo 'open; git push",
                     "cat <<E && git push\ntext\nE"):
            self.assertTrue(self.refused({"command": line}), line)
        for line in ("git pushy", "git status", "git commit -m 'then git push; done'", "cat > README <<'E'\ngit push origin main\nE\n", "grep 'git push' x", ""):
            self.assertFalse(self.refused({"command": line}), line)

    def test_files(self):
        patch = lambda line: {"command": f"*** Begin Patch\n{line}\n+x\n*** End Patch"}
        for tool, given in (("write", {"path": "src/a"}), ("Edit", {"file_path": "/w/src/deep/a"}), ("edit", {"path": "docs/../src/a"}),
                            ("apply_patch", patch("*** Add File: src/a")), ("apply_patch", patch("*** Update File: a\n*** Move to: src/a"))):
            self.assertTrue(self.refused(given, tool), given)
        for tool, given in (("write", {"path": "docs/src/a"}), ("read", {"path": "src/a"}), ("apply_patch", patch("*** Add File: a\n+git push"))):
            self.assertFalse(self.refused(given, tool), given)
        with self.assertRaises(ValueError):  # which the tools are told is a no
            self.refused({}, "write")


if __name__ == "__main__":
    unittest.main()
