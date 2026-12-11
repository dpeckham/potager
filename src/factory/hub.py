"""A project's repository on GitHub, as the factory reads and changes it.

GitHub is the factory's only record of state. What is work, what was reviewed
and how often, and what is waiting for a person are all read from issues, pull
requests, labels and reviews. Nothing about a project is remembered on the host.

The factory itself (never an agent) makes every call here, with the GitHub CLI
and a token minted for the purpose. It reads with the read-only "queue" token.
Everything it changes (labels, comments, reviews, merges) it changes as the
reviewer App with the "merge" token: labelling a pull request needs write
access to pull requests, which only that token has.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.parse
from dataclasses import dataclass

from . import FactoryError, github

QUERY = """
query($owner: String!, $name: String!, $ready: String!) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef { name }
    issues(first: 50, states: OPEN, labels: [$ready], orderBy: {field: CREATED_AT, direction: ASC}) {
      nodes {
        number title
        labels(first: 20) { nodes { name } }
        closedByPullRequestsReferences(first: 10, includeClosedPrs: false) { nodes { number state } }
        issueDependenciesSummary { blockedBy }
      }
    }
    pullRequests(first: 50, states: OPEN, orderBy: {field: CREATED_AT, direction: ASC}) {
      nodes {
        number title isDraft headRefName headRefOid mergeStateStatus
        author { login __typename }
        labels(first: 20) { nodes { name } }
        reviews(first: 100) { nodes { state author { login __typename } commit { oid } } }
        commits(last: 1) { nodes { commit { statusCheckRollup { state } } } }
      }
    }
  }
}
"""
# Reviews by the reviewer App that used up one of a pull request's review rounds.
ROUND_STATES = {"CHANGES_REQUESTED", "COMMENTED"}
FAILED_CHECKS = {"FAILURE", "ERROR"}
PENDING_CHECKS = {"PENDING", "EXPECTED"}
TOKEN_REUSE_SECONDS = 45 * 60
LABEL_COLORS = {"ready": "0e8a16", "rework": "d93f0b", "needs_human": "b60205"}
LABEL_DESCRIPTIONS = {
    "ready": "Work for the software factory",
    "rework": "Sent back by the factory's reviewer; the coder will pick it up",
    "needs_human": "The factory stopped here and needs a person",
}


@dataclass(frozen=True)
class Issue:
    number: int
    title: str


@dataclass(frozen=True)
class PullRequest:
    number: int
    title: str
    head_ref: str
    head_sha: str
    rounds: int
    conflicted: bool = False


@dataclass(frozen=True)
class Snapshot:
    """Everything the factory could act on in one repository, sorted by what it is."""
    default_branch: str
    issues: tuple = ()          # labelled as work, with no open pull request that closes them
    rework: tuple = ()          # the coder's pull requests that were sent back
    failed_checks: tuple = ()   # the coder's pull requests whose checks failed
    review: tuple = ()          # the coder's pull requests ready for review
    merge: tuple = ()           # approved at their current commit, not yet merged
    waiting: tuple = ()         # checks still running; nothing to do yet
    blocked: tuple = ()         # labelled as work, but blocked by an issue that is still open

    @property
    def coder_work(self):
        return bool(self.issues or self.rework)

    @property
    def actionable(self):
        return bool(self.coder_work or self.failed_checks or self.review or self.merge)

    def summary(self):
        counts = {name: len(getattr(self, name))
                  for name in ("issues", "rework", "failed_checks", "review", "merge", "waiting", "blocked")}
        return " ".join(f"{name}={count}" for name, count in counts.items())


def _names(connection):
    return {node["name"] for node in (connection or {}).get("nodes", [])}


def _by(review, login):
    author = review.get("author") or {}
    return author.get("__typename") == "Bot" and author.get("login") == login


def classify(repository, labels, coder, reviewer):
    """Sort a repository's open issues and pull requests into what the factory does next.

    Only pull requests opened by the coder App are considered. A pull request
    from anyone else is never reviewed, merged or sent back by the factory.

    An issue that GitHub records as blocked by an issue still open waits: the
    coder starts every branch from the default branch, so work that needs an
    unmerged change cannot be done yet. It becomes work once its blockers are
    closed, which merging their pull requests does.
    """
    if not repository or not repository.get("defaultBranchRef"):
        raise FactoryError("the repository is empty or not visible to the coder App")
    issues, blocked = [], []
    for node in repository["issues"]["nodes"]:
        if labels.needs_human in _names(node.get("labels")):
            continue
        if node["closedByPullRequestsReferences"]["nodes"]:
            continue
        item = Issue(int(node["number"]), str(node["title"]))
        if ((node.get("issueDependenciesSummary") or {}).get("blockedBy") or 0) > 0:
            blocked.append(item)
        else:
            issues.append(item)

    sorted_out = {"rework": [], "failed_checks": [], "review": [], "merge": [], "waiting": []}
    for node in repository["pullRequests"]["nodes"]:
        author = node.get("author") or {}
        if author.get("__typename") != "Bot" or author.get("login") != coder or node["isDraft"]:
            continue
        names = _names(node["labels"])
        if labels.needs_human in names:
            continue
        head = node["headRefOid"]
        reviews = [review for review in node["reviews"]["nodes"] if _by(review, reviewer)]
        pull = PullRequest(
            int(node["number"]), str(node["title"]), str(node["headRefName"]), str(head),
            rounds=sum(review["state"] in ROUND_STATES for review in reviews),
            conflicted=node.get("mergeStateStatus") == "DIRTY",
        )
        commits = node["commits"]["nodes"]
        rollup = (commits[0]["commit"].get("statusCheckRollup") or {}) if commits else {}
        checks = rollup.get("state")
        approved = any(review["state"] == "APPROVED" and (review.get("commit") or {}).get("oid") == head
                       for review in reviews)
        if labels.rework in names:
            sorted_out["rework"].append(pull)
        elif checks in FAILED_CHECKS:
            sorted_out["failed_checks"].append(pull)
        elif checks in PENDING_CHECKS:
            sorted_out["waiting"].append(pull)
        elif approved:
            sorted_out["merge"].append(pull)
        else:
            sorted_out["review"].append(pull)
    return Snapshot(
        str(repository["defaultBranchRef"]["name"]), tuple(issues),
        **{name: tuple(pulls) for name, pulls in sorted_out.items()},
        blocked=tuple(blocked),
    )


class Hub:
    """One project on GitHub. Mints its own tokens and keeps them out of arguments."""

    def __init__(self, config, project, *, mint=github.mint, run=subprocess.run, clock=time.monotonic,
                 app_client=github.AppClient):
        self.config = config
        self.project = project
        self.mint = mint
        self.run = run
        self.clock = clock
        self.app_client = app_client
        self._tokens = {}
        self._logins = {}

    def login(self, role):
        if role not in self._logins:
            self._logins[role] = self.app_client(self.config.app(role)).slug()
        return self._logins[role]

    def _token(self, purpose):
        cached = self._tokens.get(purpose)
        if not cached or self.clock() - cached[0] > TOKEN_REUSE_SECONDS:
            cached = (self.clock(), self.mint(self.config, purpose, self.project.repo).value)
            self._tokens[purpose] = cached
        return cached[1]

    def _api(self, purpose, method, path, body=None, *, what, allow=()):
        """Call the GitHub API through gh. Returns the parsed answer, or None for an allowed failure."""
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": os.environ.get("HOME", "/nonexistent"),
            "GH_TOKEN": self._token(purpose),
            "GH_PROMPT_DISABLED": "1", "NO_COLOR": "1", "GH_NO_UPDATE_NOTIFIER": "1",
        }
        arguments = ["gh", "api", "--method", method, path]
        if body is not None:
            arguments += ["--input", "-"]
        try:
            result = self.run(arguments, input=None if body is None else json.dumps(body),
                              capture_output=True, text=True, check=False, timeout=120, env=environment, cwd="/")
        except FileNotFoundError:
            raise FactoryError("the GitHub CLI (gh) is not installed") from None
        except subprocess.TimeoutExpired:
            raise FactoryError(f"{what}: GitHub did not answer in time") from None
        try:
            answer = json.loads(result.stdout) if result.stdout.strip() else {}
        except ValueError:
            answer = {}
        if result.returncode:
            status = str(answer.get("status", "")) if isinstance(answer, dict) else ""
            if status in {str(code) for code in allow}:
                return None
            message = (answer.get("message") if isinstance(answer, dict) else "") or result.stderr.strip()
            raise FactoryError(f"{what}: {str(message)[:300]}")
        return answer

    def snapshot(self):
        owner, name = self.project.repo.split("/", 1)
        labels = self.config.labels
        answer = self._api("queue", "POST", "graphql", {
            "query": QUERY, "variables": {"owner": owner, "name": name, "ready": labels.ready},
        }, what=f"reading {self.project.repo}")
        if answer.get("errors"):
            raise FactoryError(f"reading {self.project.repo}: {str(answer['errors'][0].get('message'))[:300]}")
        return classify(answer["data"]["repository"], labels, self.login("coder"), self.login("reviewer"))

    def ensure_labels(self):
        for key, color in LABEL_COLORS.items():
            self._api("merge", "POST", f"repos/{self.project.repo}/labels", {
                "name": getattr(self.config.labels, key), "color": color, "description": LABEL_DESCRIPTIONS[key],
            }, what="creating a label", allow=(422,))

    def add_label(self, number, label):
        self._api("merge", "POST", f"repos/{self.project.repo}/issues/{int(number)}/labels",
                  {"labels": [label]}, what=f"labelling #{number}")

    def remove_label(self, number, label):
        quoted = urllib.parse.quote(label, safe="")
        self._api("merge", "DELETE", f"repos/{self.project.repo}/issues/{int(number)}/labels/{quoted}",
                  what=f"unlabelling #{number}", allow=(404,))

    def comment(self, number, body):
        self._api("merge", "POST", f"repos/{self.project.repo}/issues/{int(number)}/comments",
                  {"body": body}, what=f"commenting on #{number}")

    def review(self, number, event, body, sha):
        """Record a review as the reviewer App, tied to the commit that was reviewed."""
        self._api("merge", "POST", f"repos/{self.project.repo}/pulls/{int(number)}/reviews",
                  {"event": event, "body": body, "commit_id": sha}, what=f"reviewing #{number}")

    def merge(self, number, sha):
        """Squash-merge if the head is still the reviewed commit. False if GitHub will not merge it now."""
        answer = self._api("merge", "PUT", f"repos/{self.project.repo}/pulls/{int(number)}/merge",
                           {"merge_method": "squash", "sha": sha}, what=f"merging #{number}", allow=(405, 409))
        return bool(answer and answer.get("merged"))

    def delete_branch(self, ref):
        quoted = urllib.parse.quote(ref, safe="/")
        self._api("merge", "DELETE", f"repos/{self.project.repo}/git/refs/heads/{quoted}",
                  what=f"deleting branch {ref}", allow=(404, 422))

    def bot_identity(self, role):
        """Name and e-mail that make commits show up as the App on GitHub."""
        login = f"{self.login(role)}[bot]"
        answer = self._api("queue", "GET", f"users/{urllib.parse.quote(login, safe='')}", what="looking up the App's user")
        return login, f"{int(answer['id'])}+{login}@users.noreply.github.com"
