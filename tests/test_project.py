"""A project's run, with GitHub and the sandboxes replaced by recorders."""

import json
from pathlib import Path

import pytest

from factory import FactoryError, config, project
from factory.hub import Issue, PullRequest, Snapshot
from factory.sandbox import SandboxTimeout

HEAD = "a" * 40
LOADED = config.parse({"project": [{"repo": "example/widgets", "kits": ["./mise-kit"]}]})
PROJECT = LOADED.project("example/widgets")


def pr(number, *, rounds=0, conflicted=False):
    return PullRequest(number, f"Pull {number}", f"factory/pr-{number}", HEAD, rounds, conflicted)


def snapshot(**parts):
    return Snapshot("main", **{name: tuple(items) for name, items in parts.items()})


def verdict(kind="approve", sha=HEAD, summary="Looks right."):
    return json.dumps({"verdict": kind, "summary": summary, "head_sha": sha})


class FakeHub:
    def __init__(self, snapshots, *, merges=True):
        self.snapshots = list(snapshots)
        self.merges = merges
        self.actions = []

    def snapshot(self):
        return self.snapshots.pop(0) if len(self.snapshots) > 1 else self.snapshots[0]

    def ensure_labels(self):
        self.actions.append(("ensure_labels",))

    def bot_identity(self, role):
        return f"example-{role}[bot]", f"1+example-{role}[bot]@users.noreply.github.com"

    def merge(self, number, sha):
        self.actions.append(("merge", number, sha))
        return self.merges

    def __getattr__(self, name):
        if name in {"add_label", "remove_label", "comment", "review", "delete_branch"}:
            return lambda *arguments: self.actions.append((name, *arguments))
        raise AttributeError(name)

    def did(self, name):
        return [action[1:] for action in self.actions if action[0] == name]


class FakeSandboxes:
    def __init__(self, *, status=0, verdict_text=None, timeout=False):
        self.status, self.verdict_text, self.timeout = status, verdict_text, timeout
        self.created, self.removed, self.prompts, self.git_config = [], [], [], []

    def create(self, name, agent, workspace, *, token_command, kits=()):
        self.created.append((name, agent, str(workspace), token_command, tuple(kits)))

    def remove(self, name):
        self.removed.append(name)

    def execute(self, name, argv, **options):
        self.git_config.append(argv)
        return type("Result", (), {"returncode": 0})()

    def run_agent(self, name, agent, prompt, *, timeout):
        self.prompts.append((name, agent, prompt))
        if self.timeout:
            raise SandboxTimeout("still running")
        return self.status

    def read_file(self, name, path, **options):
        assert path == project.VERDICT_PATH
        return self.verdict_text


class FakeCheckout:
    def __init__(self):
        self.refreshed = []

    def refresh(self, default_branch):
        self.refreshed.append(default_branch)
        return Path("/state/repos/example/widgets")


def make(hub, sandboxes):
    lines = []
    run = project.ProjectRun(LOADED, PROJECT, hub, sandboxes, FakeCheckout(), Path("/opt/factory/bin/factory"),
                             log=lines.append)
    return run, lines


# ---- verdicts ------------------------------------------------------------------------------

def test_a_well_formed_verdict_is_accepted():
    assert project.parse_verdict(verdict("request_changes", summary="  Fix it.  "), HEAD) == (
        "request_changes", "Fix it.")


@pytest.mark.parametrize("text, message", [
    (None, "wrote no verdict"),
    ("", "wrote no verdict"),
    ("approve", "not JSON"),
    ('["approve"]', "exactly verdict"),
    (json.dumps({"verdict": "approve", "summary": "ok"}), "exactly verdict"),
    (json.dumps({"verdict": "approve", "summary": "ok", "head_sha": HEAD, "merge": True}), "exactly verdict"),
    (verdict("lgtm"), "neither approve"),
    (verdict(summary=""), "empty or too long"),
    (verdict(summary="x" * (project.SUMMARY_LIMIT + 1)), "empty or too long"),
    (json.dumps({"verdict": "approve", "summary": 5, "head_sha": HEAD}), "empty or too long"),
    (verdict(sha="b" * 40), "different commit"),
])
def test_anything_else_is_not_a_verdict(text, message):
    with pytest.raises(FactoryError, match=message):
        project.parse_verdict(text, HEAD)


# ---- the loop ------------------------------------------------------------------------------

def test_an_empty_queue_starts_no_sandbox():
    hub, sandboxes = FakeHub([snapshot()]), FakeSandboxes()
    run, lines = make(hub, sandboxes)
    run.run()
    assert sandboxes.created == [] and hub.did("merge") == []
    assert "nothing left to do" in lines


def test_issue_is_coded_then_reviewed_then_merged_by_the_factory():
    hub = FakeHub([
        snapshot(issues=[Issue(1, "Add a thing")]),   # the pass begins
        snapshot(),                                   # after coding: the issue has a pull request...
        snapshot(review=[pr(2)]),                     # ...which is now up for review
        snapshot(),                                   # next pass: nothing left
    ])
    sandboxes = FakeSandboxes(verdict_text=verdict())
    run, lines = make(hub, sandboxes)
    run.run()

    coder, reviewer = sandboxes.created
    assert coder[:2] == ("example--widgets-coder", "claude")
    assert coder[3] == "/opt/factory/bin/factory token coder example/widgets"
    assert coder[4] == ("./mise-kit",)
    assert reviewer[:2] == ("example--widgets-reviewer", "codex")
    # The reviewing agent's sandbox is given the read-only token.
    assert reviewer[3] == "/opt/factory/bin/factory token reviewer example/widgets"
    assert sandboxes.removed == ["example--widgets-coder", "example--widgets-reviewer"]

    coder_prompt, reviewer_prompt = sandboxes.prompts[0][2], sandboxes.prompts[1][2]
    assert "Issues to implement: #1" in coder_prompt and "sent back: none" in coder_prompt
    assert "pull request #2" in reviewer_prompt.replace("\n", " ") and project.VERDICT_PATH in reviewer_prompt
    assert "$" not in coder_prompt.replace("$(", "") and "$" not in reviewer_prompt

    assert hub.did("review") == [(2, "APPROVE", "Looks right.", HEAD)]
    assert hub.did("merge") == [(2, HEAD)]
    assert hub.did("delete_branch") == [("factory/pr-2",)]
    assert ["git", "config", "--global", "user.name", "example-coder[bot]"] in sandboxes.git_config


def test_changes_requested_sends_it_back_with_the_rework_label():
    hub = FakeHub([snapshot(review=[pr(2)]), snapshot()])
    run, lines = make(hub, FakeSandboxes(verdict_text=verdict("request_changes", summary="Fix the test.")))
    run.run()
    assert hub.did("review") == [(2, "REQUEST_CHANGES", "Fix the test.", HEAD)]
    assert hub.did("add_label") == [(2, "factory:rework")]
    assert hub.did("merge") == []


def test_the_last_allowed_round_hands_it_to_a_person_instead():
    hub = FakeHub([snapshot(review=[pr(2, rounds=project.MAX_REVIEW_ROUNDS - 1)]), snapshot()])
    run, lines = make(hub, FakeSandboxes(verdict_text=verdict("request_changes")))
    run.run()
    assert hub.did("add_label") == [(2, "factory:needs-human")]
    assert hub.did("remove_label") == [(2, "factory:rework")]


def test_a_pull_request_out_of_rounds_is_not_reviewed_again():
    hub = FakeHub([snapshot(review=[pr(2, rounds=project.MAX_REVIEW_ROUNDS)]), snapshot()])
    sandboxes = FakeSandboxes(verdict_text=verdict())
    run, lines = make(hub, sandboxes)
    run.run()
    assert sandboxes.created == []
    assert hub.did("add_label") == [(2, "factory:needs-human")]


@pytest.mark.parametrize("text", [None, "not json", verdict(sha="b" * 40)])
def test_no_usable_verdict_never_approves_and_is_recorded_as_a_round(text):
    hub = FakeHub([snapshot(review=[pr(2)]), snapshot()])
    run, lines = make(hub, FakeSandboxes(verdict_text=text))
    run.run()
    (number, event, body, sha), = hub.did("review")
    assert (number, event, sha) == (2, "COMMENT", HEAD) and "did not produce a verdict" in body
    assert hub.did("merge") == [] and hub.did("add_label") == []


def test_a_reviewer_that_fails_leaves_the_pull_request_alone_and_fails_the_run():
    hub = FakeHub([snapshot(review=[pr(2)])])
    sandboxes = FakeSandboxes(status=1, verdict_text=verdict())
    run, lines = make(hub, sandboxes)
    with pytest.raises(FactoryError, match="reviewing agent exited with status 1"):
        run.run()
    assert hub.did("review") == [] and hub.did("merge") == []
    assert sandboxes.removed == ["example--widgets-reviewer"]


def test_work_the_coder_left_untouched_goes_to_a_person_so_it_cannot_loop():
    before = snapshot(issues=[Issue(1, "Done"), Issue(3, "Ignored")], rework=[pr(7), pr(8)])
    after = snapshot(issues=[Issue(3, "Ignored")], rework=[pr(8)])
    hub = FakeHub([before, after, snapshot()])
    run, lines = make(hub, FakeSandboxes())
    run.run()
    assert hub.did("add_label") == [(3, "factory:needs-human"), (8, "factory:needs-human")]
    assert hub.did("remove_label") == [(3, "factory"), (8, "factory:rework")]
    assert len(hub.did("comment")) == 2


def test_a_coder_that_fails_leaves_the_queue_unchanged_for_the_next_run():
    hub = FakeHub([snapshot(issues=[Issue(1, "x")])])
    sandboxes = FakeSandboxes(status=2)
    run, lines = make(hub, sandboxes)
    with pytest.raises(FactoryError, match="coding agent exited with status 2"):
        run.run()
    assert hub.did("add_label") == [] and hub.did("comment") == []
    assert sandboxes.removed == ["example--widgets-coder"]


def test_a_coder_that_runs_out_of_time_does_not_get_the_same_work_again():
    before = snapshot(issues=[Issue(1, "x")])
    hub = FakeHub([before, before, snapshot()])
    run, lines = make(hub, FakeSandboxes(timeout=True))
    run.run()
    assert hub.did("add_label") == [(1, "factory:needs-human")]
    assert "ran out of time" in hub.did("comment")[0][1]


def test_failed_checks_go_back_to_the_coder_without_spending_a_review():
    hub = FakeHub([snapshot(failed_checks=[pr(4)]), snapshot()])
    sandboxes = FakeSandboxes()
    run, lines = make(hub, sandboxes)
    run.run()
    assert sandboxes.created == []
    assert hub.did("add_label") == [(4, "factory:rework")]
    assert hub.did("review")[0][1] == "COMMENT"


def test_an_approved_pull_request_is_merged_without_another_review():
    hub = FakeHub([snapshot(merge=[pr(5)]), snapshot()])
    sandboxes = FakeSandboxes()
    run, lines = make(hub, sandboxes)
    run.run()
    assert sandboxes.created == [] and hub.did("merge") == [(5, HEAD)]


def test_a_conflicted_pull_request_goes_back_and_an_unmergeable_one_waits():
    hub = FakeHub([snapshot(merge=[pr(5, conflicted=True), pr(6)]), snapshot()], merges=False)
    run, lines = make(hub, FakeSandboxes())
    run.run()
    assert hub.did("add_label") == [(5, "factory:rework")]
    assert hub.did("delete_branch") == []
    assert any("#6: approved but GitHub will not merge it yet" in line for line in lines)


def test_the_run_stops_after_a_fixed_number_of_passes():
    stuck = snapshot(merge=[pr(5)])
    hub = FakeHub([stuck], merges=False)
    run, lines = make(hub, FakeSandboxes())
    run.run()
    assert len(hub.did("merge")) == project.MAX_PASSES
    assert any("stopping after" in line for line in lines)


def test_the_sandbox_is_removed_even_when_setting_it_up_fails():
    class Broken(FakeSandboxes):
        def execute(self, name, argv, **options):
            return type("Result", (), {"returncode": 1})()

    hub = FakeHub([snapshot(issues=[Issue(1, "x")])])
    sandboxes = Broken()
    run, lines = make(hub, sandboxes)
    with pytest.raises(FactoryError, match="could not set user.name"):
        run.run()
    assert sandboxes.removed == ["example--widgets-coder"]
