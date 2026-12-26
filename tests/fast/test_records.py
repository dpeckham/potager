import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[2] / "factory"))
from core import basics, records


class Passes(unittest.TestCase):
    def untested(self, record, *names):
        setup = {name: {"folder": "tests"} for name in names}
        with mock.patch.object(records, "agents", return_value=setup), mock.patch.object(basics, "agents", return_value=setup), \
                mock.patch.object(records, "read", return_value=[record]):
            return records.untested("abc", "sh full")

    def test_a_pass_that_names_no_agent_from_before_counts_for_only_one_of_them(self):
        old = {"commit": "abc", "command": "sh full"}
        self.assertEqual(self.untested(old, "tests"), [])
        self.assertEqual(self.untested(old, "slow"), [])
        self.assertEqual(self.untested(old), [])
        self.assertEqual(self.untested(old, "tests", "tests-other"), ["tests-other"])
        self.assertEqual(self.untested(old, "one", "two"), ["one", "two"])

    def test_a_pass_from_before_a_release_counts_for_all_of_them(self):
        self.assertEqual(self.untested({"commit": "abc", "command": "sh full", "agent": ""}, "tests", "tests-other"), [])
