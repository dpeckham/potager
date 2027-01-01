"""Check status comparisons without contacting either service."""
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "potager"))
audit = runpy.run_path(str(Path(__file__).resolve().parents[2] / "potager" / "agents/sync-sentry/run"))
audit["configure"]("example/app", "example", "app")


class SyncSentry(unittest.TestCase):
    def setUp(self):
        link = "https://example.sentry.io/issues/12345/"
        self.issue = dict(number=42, state="closed", state_reason="not_planned", body=f"[APP-1]({link}) {link}")
        self.group = dict(id="12345", project={"slug": "app"}, shortId="APP-1", status="resolved",
                          statusDetails={"inNextRelease": True},
                          annotations=[{"url": "https://github.com/example/app/issues/42"}])

    def test_no_repro_reported_once(self):
        lookup = Mock(return_value=self.group)
        report = audit["report"]([self.issue], lookup)
        lookup.assert_called_once_with("12345")
        self.assertIn("#42 / APP-1", report)
        self.assertIn("Expected unresolved", report)

    def test_closed_and_reopened(self):
        for state, reason, expected in [("closed", "completed", "resolved"), ("closed", "not_planned", "unresolved"),
                                        ("open", "reopened", "unresolved")]:
            with self.subTest(reason=reason):
                issue = dict(self.issue, state=state, state_reason=reason)
                self.assertIsNone(audit["compare"](issue, dict(self.group, status=expected)))
                wrong = "resolved" if expected == "unresolved" else "unresolved"
                self.assertIn("Expected " + expected, audit["compare"](issue, dict(self.group, status=wrong)))

    def test_other_project_or_missing_backlink(self):
        for group in (dict(self.group, project={"slug": "other"}), dict(self.group, annotations=[])):
            self.assertEqual(audit["compare"](self.issue, group), "unverified")

    def test_duplicate_needs_review(self):
        self.assertIn("manual review", audit["compare"](dict(self.issue, state_reason="duplicate"), self.group))

    def test_pagination_excludes_pull_requests(self):
        pages = [[dict(self.issue, pull_request={})], [self.issue]]
        with patch.dict(audit["issues"].__globals__, request=Mock(return_value=pages)):
            self.assertEqual(list(audit["issues"]("2026-12-01T00:00:00Z")), [self.issue])

    def test_correct_once_and_verify(self):
        for state, reason, before, target, after in [
            ("closed", "completed", "unresolved", "resolvedInNextRelease", "resolved"),
            ("closed", "not_planned", "resolved", "unresolved", "unresolved"),
            ("open", "reopened", "resolved", "unresolved", "unresolved"),
        ]:
            with self.subTest(reason=reason):
                issue = dict(self.issue, state=state, state_reason=reason, closed_at="2026-12-31T22:32:48Z")
                group = dict(self.group, status=before, lastSeen="2026-12-31T11:28:06Z")
                updated = dict(group, status=after)
                api = Mock(side_effect=[issue, {"status": 200, "body": {}}, {"status": 200, "body": updated}])
                with patch.dict(audit["report"].__globals__, request=api):
                    report = audit["report"]([issue], lambda _: group, True)
                    self.assertIn("1 corrected", report)
                    self.assertIn("0 corrected", audit["report"]([issue], lambda _: updated, True))
                self.assertEqual(api.call_count, 3)
                self.assertEqual(api.call_args_list[1].args[-4:], ("-X", "PUT", "-f", f"status={target}"))

    def test_no_write_for_regression_ambiguous_link_or_archive(self):
        issue = dict(self.issue, state_reason="completed", closed_at="2026-12-31T10:00:00Z")
        group = dict(self.group, status="unresolved", lastSeen="2026-12-30T10:00:00Z")
        with patch.dict(audit["report"].__globals__, request=Mock(side_effect=AssertionError)):
            for change in [dict(substatus="regressed"), dict(lastSeen="2026-12-31T10:01:00Z"),
                           dict(annotations=self.group["annotations"] + [{"url": "other"}]),
                           dict(status="ignored"), dict(annotations=[])]:
                result = audit["report"]([issue], lambda _: dict(group, **change), True)
                self.assertIn("0 corrected", result)

    def test_issue_changed_since_listing(self):
        api = Mock(return_value=dict(self.issue, state_reason="completed"))
        with patch.dict(audit["report"].__globals__, request=api):
            report = audit["report"]([self.issue], lambda _: self.group, True)
        self.assertIn("0 corrected", report)
        self.assertEqual(api.call_count, 1)


class IncrementalSync(unittest.TestCase):
    def test_last_success_survives_failure_and_downtime(self):
        from datetime import datetime
        runs = [
            dict(agent="sync-sentry", outcome="done", at="2026-12-01T00:00:00Z"),
            dict(agent="sync-sentry", outcome="done", at="2026-12-02T12:00:00Z"),
            dict(agent="sync-sentry", outcome="stuck", at="2026-12-03T00:00:00Z"),
            dict(agent="other", outcome="done", at="2026-12-04T00:00:00Z"),
        ]
        for now in ("2026-12-02T12:10:00Z", "2027-02-01T00:00:00Z"):
            since = audit["since_last_success"](runs, datetime.fromisoformat(now))
            self.assertEqual(since, datetime.fromisoformat("2026-12-02T11:59:59Z"))

    def test_first_run_only_uses_initial_window(self):
        from datetime import datetime
        now = datetime.fromisoformat("2027-01-01T00:00:00Z")
        self.assertEqual(audit["since_last_success"]([], now), datetime.fromisoformat("2026-12-02T00:00:00Z"))

    def test_empty_increment_does_not_query_sentry(self):
        api = Mock(return_value=[[]])
        with patch.dict(audit["issues"].__globals__, request=api):
            result = audit["report"](audit["issues"]("2027-01-01T00:00:00Z"), audit["sentry"], True)
        self.assertEqual(api.call_count, 1)
        self.assertIn("since=2027-01-01T00:00:00Z", api.call_args.args[-1])
        self.assertIn("Checked 0 links", result)
