"""Exercise a scheduler pass without starting subprocesses or talking to GitHub."""
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "potager"))
from core import basics, flow, loop


class Concurrency(unittest.TestCase):
    def schedule(self, capacity, queue, running=(), last="", manual=False):
        scheduler = Mock(checked_reminder=True, last_agent=last, running=dict.fromkeys(running), reload=False, started={}, tried={}, id="test")
        scheduler.start.side_effect = lambda *job: scheduler.running.update({job: None})
        agents = {"build": {"when": "issue", "at_once": 2},
                  "review": {"when": "merged", "at_once": 1, "lock": "read"},
                  "merge": {"when": "ready"},
                  "ai-check": {"when": "pull", "tool": "codex", "lock": "read"},
                  "check": {"when": "pull", "lock": "read"}}
        clicks = []
        if manual:
            agents["daily"] = {"when": "1d"}
            path = Mock()
            path.name = "daily"
            clicks.append(path)
        state = Mock(unread="", claims=flow.Claims())
        with patch.multiple(basics, settings=Mock(return_value={"agents": agents}), machine=Mock(return_value={"at_once": capacity})), \
             patch.multiple(loop, refresh=Mock(), sha=Mock(return_value="head"), asked=Mock(return_value=clicks), ASKED=MagicMock(),
                            machine=Mock(return_value={"at_once": capacity}), not_here=Mock(return_value=set())), \
             patch.multiple(flow, announce=Mock(), report=Mock(), now=Mock(return_value=state),
                            jobs=Mock(return_value=[(job, None) for job in queue]), unreviewed=Mock(return_value=[])):
            loop.Loop.look(scheduler)
        self.last = scheduler.last_agent
        return list(scheduler.running)

    def test_full_agent_leaves_space_for_another(self):
        queue = [("build", "1"), ("build", "2"), ("build", "3"), ("review", "4"), ("review", "5")]
        self.assertEqual(self.schedule(4, queue), [queue[0], queue[3], queue[1]])

    def test_counts_jobs_from_previous_pass(self):
        running = [("build", "1")]
        queue = [("build", "2"), ("build", "3"), ("check", "4")]
        self.assertEqual(self.schedule(3, queue, running), running + [queue[0], queue[2]])

    def test_checks_and_merges_count_in_both_start_orders(self):
        for name in ("check", "merge"):
            queue = [("build", "1"), (name, "2")]
            self.assertEqual(self.schedule(1, queue), queue[:1])
            self.assertEqual(self.schedule(1, queue, last="build"), queue[1:])

    def test_two_builders_and_check_need_three_slots(self):
        queue = [("build", "1"), ("check", "3"), ("build", "2"), ("build", "4")]
        for capacity in (1, 2, 3):
            self.assertEqual(self.schedule(capacity, queue), queue[:capacity])

    def test_pr_locks_apply_even_with_capacity(self):
        running = [("review", "1")]
        self.assertEqual(self.schedule(2, [("merge", "1")], running), running)

    def test_omitted_agent_limit_uses_machine_capacity(self):
        queue = [("ai-check", str(n)) for n in range(3)]
        self.assertEqual(self.schedule(2, queue), queue[:2])

    def test_continuous_backlogs_rotate_across_passes(self):
        queue = [("check", "3"), ("review", "2"), ("build", "7"), ("build", "1")]
        last = ""
        for expected in [queue[2], queue[1], queue[0]] * 2:
            self.assertEqual(self.schedule(1, queue, last=last), [expected])
            last = self.last

    def test_blocked_job_does_not_cost_an_agent_its_turn(self):
        running = [("review", "1")]
        queue = [("merge", "1"), ("merge", "2"), ("check", "3")]
        self.assertEqual(self.schedule(2, queue, running), running + [queue[1]])

    def test_manual_request_precedes_rotation_without_resetting_it(self):
        queue = [("build", "1"), ("review", "2")]
        self.assertEqual(self.schedule(1, queue, last="build", manual=True), [("daily",)])
        self.assertEqual(self.last, "build")
        self.assertEqual(self.schedule(1, queue, last=self.last), [queue[1]])

    def test_zero_keeps_one_check_or_merge_slot(self):
        queue = [("build", "1"), ("check", "2"), ("merge", "3")]
        self.assertEqual(self.schedule(0, queue), [queue[2]])
        self.assertEqual(self.schedule(0, queue, running=[queue[1]]), [queue[1]])

    def test_invalid_limits(self):
        for value in (0, -1, True, 1.5, "2"):
            with self.subTest(value=value), self.assertRaisesRegex(basics.Stuck, "positive integer"):
                basics.check_limit({"at_once": value}, "test")
