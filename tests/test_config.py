"""Host configuration parsing. No host, no GitHub."""

import pytest

from factory import FactoryError, config

VALID = """
[apps.coder]
client_id = "Iv1.coder"
private_key = "/etc/factory/github-app-coder.pem"

[apps.reviewer]
client_id = "Iv1.reviewer"
private_key = "/etc/factory/github-app-reviewer.pem"

[[project]]
repo = "example/widgets"

[[project]]
repo = "example/gadgets.io"
coder = "codex"
reviewer = "claude"
"""


def load(tmp_path, text):
    path = tmp_path / "factory.toml"
    path.write_text(text)
    return config.load(path)


def test_loads_projects_apps_and_default_labels(tmp_path):
    loaded = load(tmp_path, VALID)
    assert list(loaded.projects) == ["example/widgets", "example/gadgets.io"]
    assert loaded.project("example/widgets").coder == "claude"
    assert loaded.project("example/widgets").reviewer == "codex"
    assert loaded.project("example/gadgets.io").coder == "codex"
    assert loaded.app("reviewer").client_id == "Iv1.reviewer"
    assert str(loaded.app("coder").private_key) == "/etc/factory/github-app-coder.pem"
    assert (loaded.labels.ready, loaded.labels.rework, loaded.labels.needs_human) == (
        "factory", "factory:rework", "factory:needs-human")


def test_slug_is_one_safe_word():
    assert config.Project("Example/Gadgets.io_v2").slug == "example--gadgets-io-v2"


def test_unknown_project_is_refused(tmp_path):
    with pytest.raises(FactoryError, match="not a project"):
        load(tmp_path, VALID).project("example/other")


@pytest.mark.parametrize("text, message", [
    ("[[project]]\nrepo = 'no-owner'\n", "owner/name"),
    ("[[project]]\nrepo = 'a/b/c'\n", "owner/name"),
    ("[[project]]\nrepo = 'a/../b'\n", "owner/name"),
    ("[[project]]\nrepo = 'a/b'\ncoder = 'gpt'\n", "must be one of"),
    ("[[project]]\nrepo = 'a/b'\nbranch = 'x'\n", "unknown keys: branch"),
    ("[[project]]\nrepo = 'a/b'\n[[project]]\nrepo = 'a/b'\n", "listed twice"),
    ("[[project]]\nrepo = 'a/b.c'\n[[project]]\nrepo = 'a/b-c'\n", "listed twice"),
    ("project = 'a/b'\n", "array of tables"),
    ("[apps.merger]\nclient_id = 'x'\nprivate_key = '/k'\n", "unknown keys: merger"),
    ("[apps.coder]\nclient_id = 'x'\nprivate_key = 'relative.pem'\n", "absolute path"),
    ("[apps.coder]\nprivate_key = '/k'\n", "client_id"),
    ("[labels]\nready = 'same'\nrework = 'same'\n", "must differ"),
    ("[labels]\nready = ''\n", "non-empty"),
    ("[secrets]\ntoken = 'x'\n", "unknown keys: secrets"),
])
def test_rejects_bad_configuration(tmp_path, text, message):
    with pytest.raises(FactoryError, match=message):
        load(tmp_path, text)


def test_missing_and_malformed_files_are_one_line_errors(tmp_path):
    with pytest.raises(FactoryError, match="no factory configuration"):
        config.load(tmp_path / "absent.toml")
    with pytest.raises(FactoryError, match="not valid TOML"):
        load(tmp_path, "[[project\n")


def test_path_comes_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("FACTORY_CONFIG", str(tmp_path / "elsewhere.toml"))
    assert config.config_path() == tmp_path / "elsewhere.toml"
    monkeypatch.delenv("FACTORY_CONFIG")
    assert config.config_path() == config.DEFAULT_PATH


def test_the_example_configuration_is_valid():
    from pathlib import Path
    loaded = config.load(Path(__file__).resolve().parents[1] / "examples" / "factory.toml")
    assert list(loaded.projects) == ["example/widgets", "example/gadgets"]
    assert loaded.project("example/gadgets").reviewer == "claude"
