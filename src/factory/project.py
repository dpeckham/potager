"""One project's run: work through its queue until nothing is left to do.

The coding agent and the reviewing agent each get their own disposable sandbox.
The coder may push branches and open pull requests. The reviewer may only read,
and its sole product is a verdict file. This module, running on the host as
plain code, turns that verdict into an approval and a merge, or sends the pull
request back. No agent holds a credential that can approve or merge.

Every item leaves the queue after one attempt: it becomes a pull request, gets
merged, goes back to the coder, or is handed to a person. That is what keeps
two agents from passing the same work back and forth indefinitely.
"""

from __future__ import annotations

import json
import shlex
from contextlib import contextmanager
from pathlib import Path
from string import Template

from . import FactoryError
from .sandbox import SandboxTimeout

MAX_PASSES = 6
MAX_REVIEW_ROUNDS = 3
CODER_TIMEOUT = 2 * 60 * 60
REVIEWER_TIMEOUT = 45 * 60
VERDICT_PATH = "/tmp/factory-verdict.json"
VERDICTS = ("approve", "request_changes")
SUMMARY_LIMIT = 60_000
PROMPTS = Path(__file__).resolve().parent / "prompts"


def prompt(name, **values):
    return Template((PROMPTS / f"{name}.md").read_text()).substitute(values)


def numbers(items):
    return ", ".join(f"#{item.number}" for item in items) or "none"


def parse_verdict(text, expected_sha):
    """The reviewer's verdict, or a FactoryError saying why it cannot be used."""
    if not text:
        raise FactoryError("the reviewer wrote no verdict")
    try:
        verdict = json.loads(text)
    except ValueError:
        raise FactoryError("the reviewer's verdict is not JSON") from None
    if not isinstance(verdict, dict) or set(verdict) != {"verdict", "summary", "head_sha"}:
        raise FactoryError("the reviewer's verdict does not have exactly verdict, summary and head_sha")
    if verdict["verdict"] not in VERDICTS:
        raise FactoryError("the reviewer's verdict is neither approve nor request_changes")
    summary = verdict["summary"]
    if not isinstance(summary, str) or not summary.strip() or len(summary) > SUMMARY_LIMIT:
        raise FactoryError("the reviewer's summary is empty or too long")
    if verdict["head_sha"] != expected_sha:
        raise FactoryError("the reviewer looked at a different commit than the pull request's head")
    return verdict["verdict"], summary.strip()


class ProjectRun:
    def __init__(self, config, project, hub, sandboxes, checkout, factory_bin, *, log=print):
        self.config = config
        self.project = project
        self.hub = hub
        self.sandboxes = sandboxes
        self.checkout = checkout
        self.factory_bin = factory_bin
        self.log = log
        self.labels = config.labels

    # ---- the loop ---------------------------------------------------------------------------

    def run(self):
        self.hub.ensure_labels()
        for number in range(1, MAX_PASSES + 1):
            snapshot = self.hub.snapshot()
            self.log(f"pass {number}: {snapshot.summary()}")
            if not snapshot.actionable:
                self.log("nothing left to do")
                return
            self.one_pass(snapshot)
        self.log(f"stopping after {MAX_PASSES} passes; the next run continues")

    def one_pass(self, snapshot):
        for pull in snapshot.failed_checks:
            self.send_back(pull, "Its checks failed. Fix them before it is reviewed.")
        for pull in snapshot.merge:
            self.merge(pull)
        if snapshot.coder_work:
            self.code(snapshot)
            snapshot = self.hub.snapshot()
        for pull in snapshot.review:
            self.review(pull, snapshot.default_branch)

    # ---- sandboxes --------------------------------------------------------------------------

    @contextmanager
    def sandbox(self, role, agent, purpose, default_branch):
        """A fresh sandbox for one agent run, removed afterwards whatever happens."""
        name = self.project.sandbox(role)
        workspace = self.checkout.refresh(default_branch)
        token_command = f"{shlex.quote(str(self.factory_bin))} token {purpose} {shlex.quote(self.project.repo)}"
        self.sandboxes.create(name, agent, workspace, token_command=token_command, kits=self.project.kits)
        try:
            yield name
        finally:
            try:
                self.sandboxes.remove(name)
            except FactoryError as error:
                self.log(f"could not remove sandbox {name}: {error}")

    def set_identity(self, name, role):
        """Make the agent's commits show up on GitHub as the App."""
        user, email = self.hub.bot_identity(role)
        for key, value in (("user.name", user), ("user.email", email)):
            result = self.sandboxes.execute(name, ["git", "config", "--global", key, value], timeout=60,
                                            capture=True, what=f"setting {key} in {name}")
            if result.returncode:
                raise FactoryError(f"could not set {key} in sandbox {name}")

    # ---- coding -----------------------------------------------------------------------------

    def code(self, before):
        self.log(f"coding: issues {numbers(before.issues)}; sent back {numbers(before.rework)}")
        text = prompt(
            "coder", repo=self.project.repo, default_branch=before.default_branch,
            issues=numbers(before.issues), rework=numbers(before.rework),
            ready_label=self.labels.ready, rework_label=self.labels.rework,
            needs_human_label=self.labels.needs_human,
        )
        timed_out = False
        with self.sandbox("coder", self.project.coder, "coder", before.default_branch) as name:
            self.set_identity(name, "coder")
            try:
                status = self.sandboxes.run_agent(name, self.project.coder, text, timeout=CODER_TIMEOUT)
            except SandboxTimeout:
                timed_out, status = True, None
        if status not in (0, None):
            # Often a usage limit or an outage. Leave the queue as it is and let the next run retry.
            raise FactoryError(f"the coding agent exited with status {status}; the queue is unchanged")
        after = self.hub.snapshot()
        reason = ("The coding agent ran out of time on this." if timed_out else
                  "The coding agent finished without opening a pull request for this or saying why.")
        still_issues = {issue.number for issue in after.issues}
        for issue in before.issues:
            if issue.number in still_issues:
                self.park(issue.number, self.labels.ready, reason)
        still_rework = {pull.number for pull in after.rework}
        for pull in before.rework:
            if pull.number in still_rework:
                self.park(pull.number, self.labels.rework,
                          reason.replace("opening a pull request for this", "resubmitting this"))

    # ---- reviewing --------------------------------------------------------------------------

    def review(self, pull, default_branch):
        if pull.rounds >= MAX_REVIEW_ROUNDS:
            return self.park(pull.number, self.labels.rework,
                             f"It has been reviewed {pull.rounds} times without being approved.")
        self.log(f"reviewing #{pull.number} at {pull.head_sha[:12]} (round {pull.rounds + 1})")
        text = prompt("reviewer", repo=self.project.repo, number=pull.number,
                      default_branch=default_branch, verdict_path=VERDICT_PATH)
        raw = None
        with self.sandbox("reviewer", self.project.reviewer, "reviewer", default_branch) as name:
            try:
                status = self.sandboxes.run_agent(name, self.project.reviewer, text, timeout=REVIEWER_TIMEOUT)
            except SandboxTimeout:
                status = None
            if status == 0:
                raw = self.sandboxes.read_file(name, VERDICT_PATH)
        if status not in (0, None):
            raise FactoryError(f"the reviewing agent exited with status {status}; #{pull.number} is unchanged")
        try:
            verdict, summary = parse_verdict(raw, pull.head_sha)
        except FactoryError as error:
            problem = "the reviewer ran out of time" if status is None else str(error)
            self.log(f"#{pull.number}: no usable verdict: {problem}")
            # Recorded as a review so that it counts as a round and cannot repeat without end.
            self.hub.review(pull.number, "COMMENT",
                            f"The factory's review did not produce a verdict ({problem}). It will be tried again.",
                            pull.head_sha)
            return
        if verdict == "approve":
            self.hub.review(pull.number, "APPROVE", summary, pull.head_sha)
            self.log(f"#{pull.number}: approved")
            return self.merge(pull)
        self.hub.review(pull.number, "REQUEST_CHANGES", summary, pull.head_sha)
        if pull.rounds + 1 >= MAX_REVIEW_ROUNDS:
            return self.park(pull.number, self.labels.rework,
                             f"The reviewer sent it back {pull.rounds + 1} times.")
        self.hub.add_label(pull.number, self.labels.rework)
        self.log(f"#{pull.number}: sent back to the coder")

    # ---- outcomes ---------------------------------------------------------------------------

    def merge(self, pull):
        if self.hub.merge(pull.number, pull.head_sha):
            self.hub.delete_branch(pull.head_ref)
            self.log(f"#{pull.number}: merged")
        elif pull.conflicted:
            self.send_back(pull, "It conflicts with the default branch. Rebase it and resolve the conflicts.")
        else:
            self.log(f"#{pull.number}: approved but GitHub will not merge it yet; the next run tries again")

    def send_back(self, pull, why):
        if pull.rounds >= MAX_REVIEW_ROUNDS:
            return self.park(pull.number, self.labels.rework, why)
        # The comment is posted as a review by the reviewer App so that it counts as a round.
        self.hub.review(pull.number, "COMMENT", f"Sent back by the factory. {why}", pull.head_sha)
        self.hub.add_label(pull.number, self.labels.rework)
        self.log(f"#{pull.number}: sent back to the coder: {why}")

    def park(self, number, queue_label, why):
        """Take an item out of the factory's queue and hand it to a person."""
        self.hub.comment(number, f"The factory stopped working on this and needs a person. {why}")
        self.hub.add_label(number, self.labels.needs_human)
        self.hub.remove_label(number, queue_label)
        self.log(f"#{number}: handed to a person: {why}")
