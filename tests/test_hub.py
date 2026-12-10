"""What counts as work, and how the factory talks to GitHub. No request leaves the test."""

import json
from types import SimpleNamespace

import pytest

from factory import FactoryError, config, hub

LABELS = config.Labels()
CODER, REVIEWER = "example-coder", "example-reviewer"
HEAD = "a" * 40


def bot(login):
    return {"login": login, "__typename": "Bot"}


def person(login):
    return {"login": login, "__typename": "User"}


def issue(number, *, labels=("factory",), closed_by=(), blocked_by=0):
    return {"number": number, "title": f"Issue {number}",
            "labels": {"nodes": [{"name": name} for name in labels]},
            "closedByPullRequestsReferences": {"nodes": [{"number": n, "state": "OPEN"} for n in closed_by]},
            "issueDependenciesSummary": {"blockedBy": blocked_by}}


def pull(number, *, author=None, labels=(), reviews=(), checks=None, draft=False, merge_state="CLEAN", head=HEAD):
    return {
        "number": number, "title": f"Pull {number}", "isDraft": draft, "headRefName": f"factory/pr-{number}",
        "headRefOid": head, "mergeStateStatus": merge_state, "author": author or bot(CODER),
        "labels": {"nodes": [{"name": name} for name in labels]},
        "reviews": {"nodes": [{"state": state, "author": who, "commit": {"oid": sha}} for state, who, sha in reviews]},
        "commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": checks} if checks else None}}]},
    }


def classify(issues=(), pulls=()):
    repository = {"defaultBranchRef": {"name": "main"}, "issues": {"nodes": list(issues)},
                  "pullRequests": {"nodes": list(pulls)}}
    return hub.classify(repository, LABELS, CODER, REVIEWER)


def numbers(items):
    return [item.number for item in items]


def test_issues_are_work_until_a_pull_request_closes_them_or_a_person_takes_them():
    snapshot = classify(issues=[
        issue(1),
        issue(2, closed_by=[9]),
        issue(3, labels=("factory", "factory:needs-human")),
    ])
    assert numbers(snapshot.issues) == [1]
    assert snapshot.coder_work and snapshot.actionable


def test_an_issue_blocked_by_an_open_issue_waits_until_its_blockers_close():
    """The coder branches from the default branch, so work that needs an unmerged change must wait."""
    snapshot = classify(issues=[
        issue(1),
        issue(2, blocked_by=1),
        issue(3, blocked_by=2),
        issue(4, blocked_by=1, labels=("factory", "factory:needs-human")),
        {key: value for key, value in issue(5).items() if key != "issueDependenciesSummary"},
    ])
    assert numbers(snapshot.issues) == [1, 5]
    assert numbers(snapshot.blocked) == [2, 3]
    assert snapshot.summary().endswith("blocked=2")


def test_blocked_issues_alone_are_not_work():
    snapshot = classify(issues=[issue(1, blocked_by=1)])
    assert not snapshot.coder_work and not snapshot.actionable


def test_pull_requests_are_sorted_by_what_happens_next():
    approved_here = [("APPROVED", bot(REVIEWER), HEAD)]
    snapshot = classify(pulls=[
        pull(10),
        pull(11, labels=("factory:rework",)),
        pull(12, checks="FAILURE"),
        pull(13, checks="PENDING"),
        pull(14, reviews=approved_here),
        pull(15, labels=("factory:needs-human",)),
        pull(16, draft=True),
        pull(17, checks="SUCCESS"),
    ])
    assert numbers(snapshot.review) == [10, 17]
    assert numbers(snapshot.rework) == [11]
    assert numbers(snapshot.failed_checks) == [12]
    assert numbers(snapshot.waiting) == [13]
    assert numbers(snapshot.merge) == [14]
    assert snapshot.summary() == "issues=0 rework=1 failed_checks=1 review=2 merge=1 waiting=1 blocked=0"


def test_only_the_coder_apps_pull_requests_are_ever_touched():
    """On a public repository anyone can open a pull request. The factory must ignore them."""
    snapshot = classify(pulls=[
        pull(20, author=person("stranger")),
        pull(21, author=bot("some-other-app")),
        pull(22, author=person(CODER)),          # a user who took the App's name is not the App
        pull(23, author=None, labels=("factory:rework",)),
    ])
    assert numbers(snapshot.rework) == [23]
    assert not (snapshot.review or snapshot.merge or snapshot.failed_checks or snapshot.waiting)


def test_an_approval_counts_only_from_the_reviewer_app_and_only_for_the_current_commit():
    stale = [("APPROVED", bot(REVIEWER), "b" * 40)]
    outsider = [("APPROVED", person("someone"), HEAD)]
    impostor = [("APPROVED", person(REVIEWER), HEAD)]
    snapshot = classify(pulls=[pull(30, reviews=stale), pull(31, reviews=outsider), pull(32, reviews=impostor)])
    assert numbers(snapshot.review) == [30, 31, 32] and not snapshot.merge


def test_review_rounds_count_the_reviewers_send_backs_and_failed_attempts():
    reviews = [
        ("CHANGES_REQUESTED", bot(REVIEWER), "b" * 40),
        ("COMMENTED", bot(REVIEWER), "c" * 40),
        ("COMMENTED", person("someone"), HEAD),
        ("APPROVED", bot(REVIEWER), "b" * 40),
    ]
    snapshot = classify(pulls=[pull(40, reviews=reviews, merge_state="DIRTY")])
    assert snapshot.review[0].rounds == 2
    assert snapshot.review[0].conflicted is True


def test_waiting_pull_requests_alone_are_not_work():
    snapshot = classify(pulls=[pull(50, checks="PENDING")])
    assert not snapshot.actionable


def test_an_invisible_repository_is_an_error():
    with pytest.raises(FactoryError, match="empty or not visible"):
        hub.classify(None, LABELS, CODER, REVIEWER)


# ---- the Hub: tokens stay out of arguments, failures become one line -------------------------

def make_hub(answers, *, clock=lambda: 0.0):
    calls = []

    def run(arguments, **options):
        calls.append(SimpleNamespace(argv=arguments, body=options.get("input"), env=options["env"]))
        return answers(arguments, options)

    minted = []

    def mint(loaded, purpose, repo):
        minted.append(purpose)
        return SimpleNamespace(value=f"token-for-{purpose}")

    loaded = config.parse({
        "apps": {"coder": {"client_id": "c", "private_key": "/k1"}, "reviewer": {"client_id": "r", "private_key": "/k2"}},
        "project": [{"repo": "example/widgets"}],
    })
    slugs = {"c": CODER, "r": REVIEWER}
    client = lambda app: SimpleNamespace(slug=lambda: slugs[app.client_id])
    instance = hub.Hub(loaded, loaded.project("example/widgets"), mint=mint, run=run, clock=clock, app_client=client)
    return instance, calls, minted


def ok(document):
    return SimpleNamespace(returncode=0, stdout=json.dumps(document), stderr="")


def failed(status, message):
    return SimpleNamespace(returncode=1, stdout=json.dumps({"message": message, "status": str(status)}),
                           stderr=f"gh: {message} (HTTP {status})")


def test_calls_carry_the_token_in_the_environment_and_the_body_on_stdin():
    instance, calls, minted = make_hub(lambda argv, options: ok({}))
    instance.comment(7, "hello")
    call = calls[0]
    assert call.argv == ["gh", "api", "--method", "POST", "repos/example/widgets/issues/7/comments", "--input", "-"]
    assert json.loads(call.body) == {"body": "hello"}
    assert call.env["GH_TOKEN"] == "token-for-merge"
    assert all("token-for" not in argument for argument in call.argv)
    assert minted == ["merge"]


def test_tokens_are_reused_within_their_life_and_renewed_after():
    now = [0.0]
    instance, calls, minted = make_hub(lambda argv, options: ok({}), clock=lambda: now[0])
    instance.comment(1, "a")
    instance.comment(1, "b")
    assert minted == ["merge"]
    now[0] = hub.TOKEN_REUSE_SECONDS + 1
    instance.comment(1, "c")
    assert minted == ["merge", "merge"]


def test_the_factory_reads_with_the_read_only_token_and_writes_with_the_write_token():
    """Labelling a pull request needs pull-request write access. A live run failed on exactly this."""
    repository = {"defaultBranchRef": {"name": "main"}, "issues": {"nodes": []}, "pullRequests": {"nodes": []}}
    instance, calls, minted = make_hub(
        lambda argv, options: ok({"data": {"repository": repository}, "id": 1, "merged": True}))
    instance.snapshot()
    instance.bot_identity("coder")
    assert set(minted) == {"queue"}
    minted.clear()
    instance.ensure_labels()
    instance.add_label(8, "factory:rework")
    instance.remove_label(8, "factory:rework")
    instance.comment(8, "x")
    instance.review(8, "COMMENT", "x", HEAD)
    instance.merge(8, HEAD)
    instance.delete_branch("factory/x")
    assert set(minted) == {"merge"}


def test_reviewing_and_merging_use_the_merge_token_and_pin_the_commit():
    instance, calls, minted = make_hub(lambda argv, options: ok({"merged": True}))
    instance.review(5, "APPROVE", "fine", HEAD)
    assert instance.merge(5, HEAD) is True
    assert minted == ["merge"]
    assert json.loads(calls[0].body) == {"event": "APPROVE", "body": "fine", "commit_id": HEAD}
    assert calls[1].argv[2:5] == ["--method", "PUT", "repos/example/widgets/pulls/5/merge"]
    assert json.loads(calls[1].body) == {"merge_method": "squash", "sha": HEAD}


def test_a_refused_merge_is_false_not_an_error():
    instance, calls, minted = make_hub(lambda argv, options: failed(405, "Pull Request is not mergeable"))
    assert instance.merge(5, HEAD) is False


def test_other_failures_are_one_line_errors_without_the_token():
    instance, calls, minted = make_hub(lambda argv, options: failed(403, "Resource not accessible by integration"))
    with pytest.raises(FactoryError, match="commenting on #3: Resource not accessible") as failure:
        instance.comment(3, "x")
    assert "token-for" not in str(failure.value)


def test_existing_labels_are_not_an_error():
    instance, calls, minted = make_hub(lambda argv, options: failed(422, "Validation Failed"))
    instance.ensure_labels()
    names = [json.loads(call.body)["name"] for call in calls]
    assert names == ["factory", "factory:rework", "factory:needs-human"]


def test_label_names_are_escaped_in_the_path():
    instance, calls, minted = make_hub(lambda argv, options: ok({}))
    instance.remove_label(4, "factory:needs human/x")
    assert calls[0].argv[4] == "repos/example/widgets/issues/4/labels/factory%3Aneeds%20human%2Fx"


def test_snapshot_asks_github_once_and_classifies_the_answer():
    repository = {"defaultBranchRef": {"name": "main"}, "issues": {"nodes": [issue(1)]},
                  "pullRequests": {"nodes": [pull(2)]}}
    instance, calls, minted = make_hub(lambda argv, options: ok({"data": {"repository": repository}}))
    snapshot = instance.snapshot()
    assert numbers(snapshot.issues) == [1] and numbers(snapshot.review) == [2]
    body = json.loads(calls[0].body)
    assert body["variables"] == {"owner": "example", "name": "widgets", "ready": "factory"}
    assert calls[0].argv[:5] == ["gh", "api", "--method", "POST", "graphql"]


def test_bot_identity_links_commits_to_the_app():
    instance, calls, minted = make_hub(lambda argv, options: ok({"id": 12345}))
    assert instance.bot_identity("coder") == (
        "example-coder[bot]", "12345+example-coder[bot]@users.noreply.github.com")
    assert calls[0].argv[4] == "users/example-coder%5Bbot%5D"
