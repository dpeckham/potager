"""What INSTALL.md tells a person to give an app that they make by hand is what the factory asks for."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
from core.basics import needs

CALLED = {"Commit statuses": "statuses"}  # where GitHub's page and its API have different names
LEVEL = {"read": "read", "read and write": "write"}


class Permissions(unittest.TestCase):
    def test_the_table_is_what_an_app_needs(self):
        told = {"builder": {}, "approver": {}}
        for names, builder, approver in re.findall(r"^ +\| (\*.+?) \| (.+?) \| (.+?) \|$", (ROOT / "INSTALL.md").read_text(), re.M):
            if ", only if" in names:
                continue
            for name in re.findall(r"\*(.+?)\*", names):
                for who, level in (("builder", builder), ("approver", approver)):
                    if level != "no access":
                        told[who][CALLED.get(name, name.lower().replace(" ", "_"))] = LEVEL[level]
        self.assertEqual(told, {who: needs(who) for who in told})


if __name__ == "__main__":
    unittest.main()
