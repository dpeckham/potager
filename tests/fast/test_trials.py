"""Which finished builds a trial does again. Run: python3 -m unittest discover tests/fast"""
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "factory"))
from core import records, trials
from core.basics import MACHINE, another_way
from core.run import Run


class AnotherWay(unittest.TestCase):
    def test_what_was_for_one_tool_does_not_go_to_another(self):
        setup = {"when": "merged", "tool": "codex", "model": "large", "effort": "high", "recheck": {"model": "small"}}
        self.assertEqual(another_way(setup, {"tool": "claude"}), {"when": "merged", "tool": "claude"})
        self.assertEqual(another_way(setup, {"tool": "claude", "model": "other"}), {"when": "merged", "tool": "claude", "model": "other"})
        self.assertEqual(another_way(setup, {"tool": "codex", "effort": "low"}), {**setup, "effort": "low"})
        self.assertEqual(another_way({**setup, "recheck": {"tool": "pi"}}, {"tool": "claude"})["recheck"], {"tool": "pi"})

    def test_a_recheck_keeps_what_is_not_changed(self):
        setup = {"tool": "codex", "recheck": {"tool": "claude", "model": "large"}}
        self.assertEqual(another_way(setup, {"recheck": {"effort": "low"}})["recheck"], {"tool": "claude", "model": "large", "effort": "low"})
        self.assertEqual(another_way(setup, {"recheck": {"tool": "pi"}})["recheck"], {"tool": "pi"})


class Proof(unittest.TestCase):
    def proof(self, wins, losses):
        runs = [{"run": f"a{n}", "cost_usd": 2} for n in range(wins + losses)]
        runs += [{"run": f"b{n}", "again": f"a{n}", "trial": "t", "outcome": "compared", "cost_usd": 1 if n < wins else 3} for n in range(wins + losses)]
        with mock.patch.object(records, "runs", return_value=runs):
            return trials.look(Path("t"))["proof"]

    def test_a_trial_ends_when_it_is_clear_or_when_it_took_too_many_jobs(self):
        self.assertEqual([self.proof(7, 0), self.proof(8, 0), self.proof(0, 8), self.proof(10, 9), self.proof(10, 10)],
                         ["not yet", "PROVEN", "WORSE", "not yet", "NO DIFFERENCE"])


class NextJob(unittest.TestCase):
    def picked(self, touched_factory=False, **fields):
        record = {"run": "a", "agent": "build-feature", "outcome": "landed", "turns": [{}], "setup": "now", "machine": MACHINE, "commit": "c", **fields}
        with mock.patch.object(trials, "running", return_value=[{"name": "t", "agent": "build-feature", "proof": "not yet"}]), \
                mock.patch.object(trials, "changed_factory", return_value=touched_factory), \
                mock.patch.object(Run, "told", return_value=({}, "", "now")), \
                mock.patch.object(records, "runs", return_value=[record]), mock.patch.object(records, "text", return_value="asked"):
            return trials.next_job() is not None

    def test_the_factory_version_in_a_record_does_not_make_it_a_factory_change(self):
        self.assertTrue(self.picked(factory="3dcc7cb"))
        self.assertFalse(self.picked(factory="3dcc7cb", touched_factory=True))

    def test_a_builder_that_is_off_on_this_machine_does_nothing_again(self):
        with mock.patch.object(trials, "not_here", return_value={"build-feature"}):
            self.assertFalse(self.picked())

    def test_a_builder_with_another_tool_on_this_machine_does_nothing_again(self):
        with mock.patch.object(trials, "changed_here", return_value={"build-feature": {"tool": "pi"}}):
            self.assertFalse(self.picked())

    def test_records_with_true_or_false_for_a_version_are_judged_by_their_files(self):
        self.assertTrue(self.picked(factory=False))
        self.assertFalse(self.picked(factory=True, touched_factory=True))

    def test_a_record_that_says_it_changed_the_factory_is_skipped(self):
        self.assertFalse(self.picked(factory="3dcc7cb", changed_factory=True))
        self.assertTrue(self.picked(factory="3dcc7cb", changed_factory=False))
