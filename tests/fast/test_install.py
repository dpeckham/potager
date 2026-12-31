"""What INSTALL.md tells a person to give an app that they make by hand is what the potager asks for."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
TEXT = (ROOT / "INSTALL.md").read_text()
sys.path.insert(0, str(ROOT / "potager"))
from core.basics import needs

CALLED = {"Commit statuses": "statuses"}  # where GitHub's page and its API have different names
LEVEL = {"read": "read", "read and write": "write"}


class Permissions(unittest.TestCase):
    def test_the_table_is_what_an_app_needs(self):
        self.assertIn("| | Builder | Approver |", TEXT)
        told = {"builder": {}, "approver": {}}
        for names, builder, approver in re.findall(r"^ +\| (\*.+?) \| (.+?) \| (.+?) \|$", TEXT, re.M):
            if ", only if" in names:
                continue
            for name in re.findall(r"\*(.+?)\*", names):
                for who, level in (("builder", builder), ("approver", approver)):
                    if level != "no access":
                        told[who][CALLED.get(name, name.lower().replace(" ", "_"))] = LEVEL[level]
        self.assertEqual(told, {who: needs(who) for who in told})

    def test_a_builder_that_is_alone_needs_what_the_text_says(self):
        self.assertIn("only the builder, which then needs *Commit statuses* read and write.", TEXT)
        self.assertEqual(needs("builder", alone=True), {**needs("builder"), "statuses": "write"})


if __name__ == "__main__":
    unittest.main()
