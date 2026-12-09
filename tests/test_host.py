"""The factory's dealings with the host: sbx, git, systemd units. Nothing real is run."""

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from factory import FactoryError, checkout, cli, config, sandbox
from factory.hub import Snapshot

ROOT = Path(__file__).resolve().parents[1]
PROJECT = config.Project("example/widgets")


def done(stdout="", code=0, stderr=""):
    return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


class Recorder:
    def __init__(self, answer=lambda argv, options: done()):
        self.calls, self.answer = [], answer

    def __call__(self, argv, **options):
        self.calls.append(SimpleNamespace(argv=argv, options=options))
        return self.answer(argv, options)

    @property
    def lines(self):
        return [call.argv for call in self.calls]


# ---- sandboxes -----------------------------------------------------------------------------

def sbx(answer=None):
    recorder = Recorder(answer or (lambda argv, options: done("[]") if argv[2:4] == ["ls", "--json"] else done()))
    return sandbox.Sandboxes(run=recorder), recorder


def test_create_scopes_the_github_token_to_the_sandbox_and_clones_the_workspace():
    boxes, recorder = sbx()
    boxes.create("example--widgets-coder", "claude", Path("/state/repos/example/widgets"),
                 token_command="/opt/factory/bin/factory token coder example/widgets", kits=("./mise",))
    assert recorder.lines == [
        ["sbx", "--no-input", "ls", "--json"],
        ["sbx", "--no-input", "secret", "rm", "github", "--sandbox", "example--widgets-coder", "-f"],
        ["sbx", "--no-input", "secret", "set", "github", "--sandbox", "example--widgets-coder",
         "--command", "/opt/factory/bin/factory token coder example/widgets", "-f"],
        ["sbx", "--no-input", "create", "--name", "example--widgets-coder", "--clone", "--kit", "./mise",
         "claude", "/state/repos/example/widgets"],
    ]
    # Never prompts, never reads the terminal, never runs from a project directory.
    assert all(call.options["stdin"] == subprocess.DEVNULL and call.options["cwd"] == "/" for call in recorder.calls)


def test_a_stale_sandbox_is_removed_before_a_new_one_is_created():
    listing = json.dumps([{"name": "example--widgets-coder"}])
    boxes, recorder = sbx(lambda argv, options: done(listing) if argv[2:4] == ["ls", "--json"] else done())
    boxes.create("example--widgets-coder", "claude", Path("/w"), token_command="/f token coder example/widgets")
    assert recorder.lines[1] == ["sbx", "--no-input", "rm", "--force", "example--widgets-coder"]


def test_agents_run_unattended_with_their_own_prompts_off():
    boxes, recorder = sbx()
    assert boxes.run_agent("box", "claude", "do it", timeout=5) == 0
    assert boxes.run_agent("box", "codex", "check it", timeout=5) == 0
    assert recorder.lines == [
        ["sbx", "--no-input", "exec", "box", "--", "claude", "--dangerously-skip-permissions", "-p", "do it"],
        ["sbx", "--no-input", "exec", "box", "--", "codex", "exec",
         "--dangerously-bypass-approvals-and-sandbox", "check it"],
    ]
    assert recorder.calls[0].options["timeout"] == 5
    assert recorder.calls[0].options["capture_output"] is False


def test_unknown_agents_and_failures_are_one_line_errors():
    boxes, recorder = sbx(lambda argv, options: done(code=1, stderr="warning\nerror: not signed in to Docker"))
    with pytest.raises(FactoryError, match="unknown agent"):
        boxes.create("box", "gpt", Path("/w"), token_command="x")
    with pytest.raises(FactoryError, match="listing sandboxes: error: not signed in to Docker"):
        boxes.names()


def test_a_command_that_outlives_its_time_is_a_timeout():
    def slow(argv, **options):
        raise subprocess.TimeoutExpired(argv, options["timeout"])

    with pytest.raises(sandbox.SandboxTimeout, match="still running after 5s"):
        sandbox.Sandboxes(run=slow).run_agent("box", "claude", "x", timeout=5)


@pytest.mark.parametrize("answer, expected", [
    (done("{}\n"), "{}\n"),
    (done("", code=1), None),
    (done(""), None),
    (done("x" * 11), None),
])
def test_read_file_returns_text_or_nothing(answer, expected):
    boxes, recorder = sbx(lambda argv, options: answer)
    assert boxes.read_file("box", "/tmp/v.json", limit=10) == expected
    assert recorder.lines[0] == ["sbx", "--no-input", "exec", "box", "--", "head", "-c", "11", "/tmp/v.json"]


# ---- checkout ------------------------------------------------------------------------------

def test_refresh_clones_once_then_resets_to_the_remote_default_branch(tmp_path):
    recorder = Recorder()
    tree = checkout.Checkout(PROJECT, tmp_path, Path("/opt/factory/bin/factory"), run=recorder)
    assert tree.refresh("main") == tmp_path / "repos" / "example" / "widgets"
    commands = [argv[5:] for argv in recorder.lines]
    assert commands[0][:3] == ["clone", "--quiet", "https://github.com/example/widgets.git"]
    assert commands[2:] == [
        ["fetch", "--quiet", "--prune", "origin"],
        ["checkout", "--quiet", "--force", "-B", "main", "origin/main"],
        ["clean", "--quiet", "-fdx"],
    ]
    # Git asks the factory for a read-only token; no credential is stored or inherited.
    assert recorder.lines[0][:5] == [
        "git", "-c", "credential.helper=", "-c",
        "credential.helper=!/opt/factory/bin/factory git-credential queue example/widgets",
    ]
    assert recorder.calls[0].options["env"]["GIT_TERMINAL_PROMPT"] == "0"

    (tmp_path / "repos" / "example" / "widgets" / ".git").mkdir(parents=True)
    recorder.calls.clear()
    tree.refresh("main")
    assert all(argv[5] != "clone" for argv in recorder.lines)


@pytest.mark.parametrize("branch", ["-x", "a..b", "", "main;rm"])
def test_refresh_refuses_a_branch_name_that_could_be_an_option(tmp_path, branch):
    tree = checkout.Checkout(PROJECT, tmp_path, Path("/f"), run=Recorder())
    with pytest.raises(FactoryError, match="unusable default branch"):
        tree.refresh(branch)


def test_git_failures_are_one_line_errors(tmp_path):
    recorder = Recorder(lambda argv, options: done(code=128, stderr="hint\nfatal: repository not found"))
    with pytest.raises(FactoryError, match="cloning example/widgets: fatal: repository not found"):
        checkout.Checkout(PROJECT, tmp_path, Path("/f"), run=recorder).refresh("main")


# ---- command line --------------------------------------------------------------------------

LOADED = config.parse({"project": [{"repo": "example/widgets"}, {"repo": "example/gadgets"}]})


def fake_hub(snapshots):
    class Hub:
        def __init__(self, loaded, project):
            self.project = project

        def snapshot(self):
            answer = snapshots[self.project.repo]
            if isinstance(answer, Exception):
                raise answer
            return answer
    return Hub


def test_dispatch_starts_a_run_only_for_projects_with_work(monkeypatch, capsys):
    monkeypatch.setattr(cli.config, "load", lambda: LOADED)
    started = []
    snapshots = {"example/widgets": Snapshot("main", issues=(object(),)), "example/gadgets": Snapshot("main")}
    code = cli.command_dispatch(None, hub=fake_hub(snapshots),
                                start=lambda slug: started.append(slug) or f"started factory-run@{slug}.service")
    output = capsys.readouterr().out
    assert code == 0 and started == ["example--widgets"]
    assert "example/widgets: issues=1" in output and "started factory-run@example--widgets.service" in output
    assert "example/gadgets" in output and "no work to do" in output


def test_one_failing_project_does_not_stop_the_others(monkeypatch, capsys):
    monkeypatch.setattr(cli.config, "load", lambda: LOADED)
    started = []
    snapshots = {"example/widgets": FactoryError("reading example/widgets: Bad credentials"),
                 "example/gadgets": Snapshot("main", review=(object(),))}
    code = cli.command_dispatch(None, hub=fake_hub(snapshots), start=lambda slug: started.append(slug) or "unit")
    assert code == 1 and started == ["example--gadgets"]
    assert "example/widgets: FAILED: reading example/widgets: Bad credentials" in capsys.readouterr().out


def test_start_unit_asks_systemd_without_waiting():
    unit = "factory-run@example--widgets.service"
    idle = Recorder(lambda argv, options: done(code=3) if "is-active" in argv else done())
    assert cli.start_unit("example--widgets", run=idle) == f"started {unit}"
    assert idle.lines == [["systemctl", "is-active", "--quiet", unit],
                          ["systemctl", "start", "--no-block", "--no-ask-password", unit]]


def test_start_unit_reports_a_run_that_is_already_going_and_starts_nothing():
    busy = Recorder()
    assert cli.start_unit("example--widgets", run=busy) == "factory-run@example--widgets.service is already running"
    assert all("start" not in argv for argv in busy.lines)


def test_start_unit_reports_a_refusal():
    refused = Recorder(lambda argv, options: done(code=1, stderr="Access denied"))
    with pytest.raises(FactoryError, match="cannot start factory-run@example--widgets.service: Access denied"):
        cli.start_unit("example--widgets", run=refused)


def test_git_credential_answers_get_and_nothing_else(monkeypatch, capsys):
    monkeypatch.setattr(cli.config, "load", lambda: LOADED)
    monkeypatch.setattr(cli.github, "mint", lambda *a, **k: SimpleNamespace(value="ghs_secret"))
    assert cli.main(["git-credential", "queue", "example/widgets", "get"]) == 0
    assert capsys.readouterr().out == "username=x-access-token\npassword=ghs_secret\n"
    for action in ("store", "erase"):
        assert cli.main(["git-credential", "queue", "example/widgets", action]) == 0
        assert capsys.readouterr().out == ""


def test_run_accepts_the_unit_instance_name(monkeypatch):
    monkeypatch.setattr(cli.config, "load", lambda: LOADED)
    seen = []

    class Run:
        def __init__(self, loaded, project, *rest, **options):
            seen.append(project.repo)

        def run(self):
            pass

    monkeypatch.setattr(cli, "ProjectRun", Run)
    monkeypatch.setattr(cli, "Hub", lambda *a, **k: None)
    assert cli.main(["run", "example--gadgets"]) == 0 and cli.main(["run", "example/widgets"]) == 0
    assert seen == ["example/gadgets", "example/widgets"]
    assert cli.main(["run", "example--other"]) == 1


def test_sandbox_names_fit_docker_sandboxes_limit():
    long = config.Project("an-organisation-with-a-long-name/" + "a-repository-with-a-very-long-name" * 2)
    for role in ("coder", "reviewer"):
        name = long.sandbox(role)
        assert len(name) <= 63 and name.endswith(f"-{role}") and "--" not in name[-12:]
    other = config.Project("an-organisation-with-a-long-name/" + "a-repository-with-a-very-long-name" * 2 + "x")
    assert other.sandbox("coder") != long.sandbox("coder")
    assert PROJECT.sandbox("coder") == "example--widgets-coder"


# ---- systemd units -------------------------------------------------------------------------

UNITS = ("factory.service", "factory-run@.service", "factory-sandboxd.service")


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    out = tmp_path_factory.mktemp("units")
    for unit in UNITS:
        subprocess.run(["sh", str(ROOT / "scripts/render-unit.sh"), str(ROOT), f"{unit}.in", str(out / unit)],
                       check=True, env={"SBX": "/usr/bin/sbx", "PATH": "/usr/bin:/bin"})
    return {unit: (out / unit).read_text() for unit in UNITS}


def test_units_are_rendered_without_placeholders_and_run_as_factory(rendered):
    for unit, text in rendered.items():
        assert "@FACTORY_ROOT@" not in text and "@SBX@" not in text
        assert "User=factory" in text and "Group=factory" in text
    assert f'ExecStart="{ROOT}/bin/factory" dispatch' in rendered["factory.service"]
    assert f'ExecStart="{ROOT}/bin/factory" run %i' in rendered["factory-run@.service"]
    assert "ExecStart=/usr/bin/sbx --no-input daemon start" in rendered["factory-sandboxd.service"]


def test_a_run_needs_the_sandbox_daemon_and_only_the_daemon_gets_kvm(rendered):
    run = rendered["factory-run@.service"]
    assert "Requires=factory-sandboxd.service" in run and "After=factory-sandboxd.service" in run
    assert "SupplementaryGroups=kvm" in rendered["factory-sandboxd.service"]
    assert "kvm" not in run and "kvm" not in rendered["factory.service"]


def test_render_refuses_paths_a_unit_file_cannot_carry(tmp_path):
    bad = tmp_path / "has space"
    shutil.copytree(ROOT / "systemd", bad / "systemd")
    result = subprocess.run(["sh", str(ROOT / "scripts/render-unit.sh"), str(bad), "factory.service.in",
                             str(tmp_path / "out")], capture_output=True, text=True,
                            env={"SBX": "/usr/bin/sbx", "PATH": "/usr/bin:/bin"})
    assert result.returncode != 0 and "cannot carry safely" in result.stderr


def test_polkit_rule_allows_only_starting_and_stopping_project_runs():
    rule = (ROOT / "polkit/50-factory.rules").read_text()
    assert 'subject.user !== "factory"' in rule
    assert "org.freedesktop.systemd1.manage-units" in rule
    assert r"/^factory-run@[a-z0-9-]+\.service$/" in rule
    assert 'verb === "start" || verb === "stop"' in rule
    # Every project's unit instance name must match the rule's pattern.
    assert all(c.islower() or c.isdigit() or c == "-" for c in config.Project("Exa_mple/Wid.gets").slug)
