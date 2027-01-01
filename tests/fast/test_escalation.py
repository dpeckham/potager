"""Offline checks for builder and repair questions."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "potager"))
from core import flow, run


class Escalation(unittest.TestCase):
    def setUp(self):
        self.gh = self.enterContext(patch.object(flow, "gh"))
        self.enterContext(patch.object(flow, "app", return_value=SimpleNamespace(repository="org/repo")))
        self.enterContext(patch.object(run, "tell"))
        self.issue = SimpleNamespace(number=10, title="Feature", url="issue", labels=set(), asker="requester")
        self.pull = SimpleNamespace(number=11, title="Change", url="pull", labels=set(), asker="other")
        self.job = Mock(again=None, item=self.issue, pull=self.pull, setup={"when": "failed"})
        self.job.pictures.return_value = ""

    def test_repair_mentions_requester_on_pull(self):
        run.Run.stuck(self.job, run.Asks("Still failing", "Test output", []))
        comment = self.gh.call_args_list[0].args
        self.assertEqual(comment[:3], ("pr", "comment", "11"))
        for text in ("@requester", flow.WAITING, "Test output"):
            self.assertIn(text, comment[4])
        self.gh.assert_any_call("api", "-X", "POST", "repos/org/repo/issues/11/assignees",
                                "-f", "assignees[]=requester", check=False)
        self.assertEqual(self.gh.call_args.args[-1], "labels[]=potager:needs-human")

    def test_unassigned_builder_still_labels_issue(self):
        self.issue.asker = ""
        self.job.setup = {"when": "issue"}
        self.job.pull = None
        run.Run.stuck(self.job, run.Stuck("Missing example"))
        comment = self.gh.call_args_list[0].args
        self.assertEqual(comment[:3], ("issue", "comment", "10"))
        self.assertNotIn("@", comment[4])
        self.assertNotIn("assignees", str(self.gh.call_args_list))
        self.assertIn("repos/org/repo/issues/10/labels", self.gh.call_args.args)

    def test_resume_then_escalate_again_preserves_hold(self):
        self.pull.labels = {flow.HOLD, flow.NEEDS_HUMAN}
        flow.flag_question(self.pull, False)
        self.gh.assert_called_once_with("api", "-X", "DELETE",
                                        "repos/org/repo/issues/11/labels/potager:needs-human", check=False)
        flow.flag_question(self.pull, True)
        self.assertEqual(self.gh.call_args.args[-1], "labels[]=potager:needs-human")
        self.assertNotIn(flow.HOLD, str(self.gh.call_args_list))
