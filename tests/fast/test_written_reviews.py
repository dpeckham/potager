"""Exercise the pre-merge path without a model or GitHub."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "potager"))
from core import flow, run


class WrittenReview(unittest.TestCase):
    def setUp(self):
        self.api = self.enterContext(patch.object(flow, "gh"))
        self.enterContext(patch.object(flow, "app", return_value=SimpleNamespace(repository="org/repo")))
        self.mark = self.enterContext(patch.object(flow, "mark"))
        self.pull = Mock(number=42, sha="abc123")
        self.pull.touched.return_value = ["updates.rs"]
        self.job = Mock(setup={}, pull=self.pull, texts={}, prompt="Review", base="main")
        self.job.git.return_value.returncode = 0
        self.job.unchanged.return_value = True
        self.job.verdict.side_effect = lambda *a, **kw: run.Run.verdict(self.job, *a, **kw)
        self.job.send_back.side_effect = lambda *a: run.Run.send_back(self.job, *a)
        self.report = dict(problems=[], examined="updates.rs", verified="Traced skip on restart.",
                           tests="Inspected skip_test. No tests run.", gaps="No live update.")

    def review(self):
        self.job.answer = json.dumps(self.report)
        run.Run.review_first(self.job, "review-changes-first")
        args, kwargs = self.api.call_args_list[0]
        self.assertEqual(args[:2], ("api", "repos/org/repo/pulls/42/reviews"))
        self.assertEqual(kwargs["who"], "approver")
        self.assertIn("event=COMMENT", args)
        self.assertIn("commit_id=abc123", args)
        return args[-1]

    def test_clean_review(self):
        body = self.review()
        for field in ("examined", "verified", "tests", "gaps"):
            self.assertIn(self.report[field], body)
            self.assertIn(f'"{field}"', self.job.agent.call_args.args[1])
        self.assertIn("Recommendation — Merge", body)
        self.mark.assert_called_once_with("abc123", "review-changes-first", "success", "Nothing wrong")

    def test_blocked_review_keeps_repair_instructions(self):
        self.report["problems"] = [dict(title="Lost choice", what="Restart resets skip.")]
        body = self.review()
        self.assertIn("Request changes", body)
        self.assertIn("Restart resets skip.", body)
        self.assertIn(run.sent_back("review-changes-first", "abc123"), self.api.call_args.args[-1])
        self.assertEqual(self.mark.call_args.args[2], "failure")

    def test_empty_report_cannot_pass(self):
        self.report = {"problems": []}
        with self.assertRaises(run.Stuck):
            self.review()
        self.mark.assert_not_called()
        self.api.assert_not_called()

    def test_after_merge_still_accepts_problems_only(self):
        self.job.answer = '{"problems":[]}'
        self.assertEqual(run.Run.verdict(self.job, {}, "Already merged"), [])
        self.api.assert_not_called()
