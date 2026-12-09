"""App assertions and token minting. Signs with a throwaway key; never contacts GitHub."""

import base64
import json
import subprocess

import pytest

from factory import FactoryError, cli, config, github


@pytest.fixture(scope="module")
def keypair(tmp_path_factory):
    directory = tmp_path_factory.mktemp("keys")
    private, public = directory / "app.pem", directory / "app.pub"
    subprocess.run(["openssl", "genrsa", "-out", str(private), "2048"], check=True, capture_output=True)
    subprocess.run(["openssl", "rsa", "-in", str(private), "-pubout", "-out", str(public)],
                   check=True, capture_output=True)
    return private, public


def decode(part):
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


class FakeGitHub:
    """Answers the two calls a token needs, and records what was asked."""

    def __init__(self, *, installation=(200, {"id": 77}), token=None):
        self.calls = []
        self.installation = installation
        self.token = token or (201, {
            "token": "ghs_example", "expires_at": "2030-01-01T00:00:00Z",
            "permissions": {"contents": "read", "metadata": "read"},
            "repositories": [{"full_name": "example/widgets"}],
        })

    def __call__(self, method, url, *, bearer, body=None):
        self.calls.append((method, url, body))
        assert bearer.count(".") == 2
        return self.installation if method == "GET" else self.token


def client(keypair, transport, now=1_800_000_000):
    app = config.App("Iv1.example", keypair[0])
    return github.AppClient(app, transport=transport, clock=lambda: now)


def test_assertion_is_a_short_lived_rs256_jwt_signed_by_the_app_key(keypair, tmp_path):
    private, public = keypair
    assertion = client(keypair, FakeGitHub()).assertion()
    header, payload, signature = assertion.split(".")
    assert json.loads(decode(header)) == {"alg": "RS256", "typ": "JWT"}
    claims = json.loads(decode(payload))
    assert claims["iss"] == "Iv1.example"
    assert claims["iat"] == 1_800_000_000 - 60
    assert 0 < claims["exp"] - 1_800_000_000 <= 600
    signature_file = tmp_path / "sig"
    signature_file.write_bytes(decode(signature))
    verified = subprocess.run(
        ["openssl", "dgst", "-sha256", "-verify", str(public), "-signature", str(signature_file)],
        input=f"{header}.{payload}".encode(), capture_output=True)
    assert verified.returncode == 0, verified.stdout


def test_token_is_asked_for_one_repository_and_given_permissions(keypair):
    fake = FakeGitHub()
    token = client(keypair, fake).token("example/widgets", {"contents": "read", "metadata": "read"})
    assert token.value == "ghs_example" and token.expires_at == "2030-01-01T00:00:00Z"
    assert "ghs_example" not in repr(token)
    assert fake.calls[0][:2] == ("GET", "https://api.github.com/repos/example/widgets/installation")
    method, url, body = fake.calls[1]
    assert (method, url) == ("POST", "https://api.github.com/app/installations/77/access_tokens")
    assert body == {"repositories": ["widgets"], "permissions": {"contents": "read", "metadata": "read"}}


def test_refuses_a_token_wider_than_requested(keypair):
    widened = FakeGitHub(token=(201, {"token": "ghs_x", "permissions": {"contents": "write"},
                                      "repositories": [{"full_name": "example/widgets"}]}))
    with pytest.raises(FactoryError, match="granted more"):
        client(keypair, widened).token("example/widgets", {"contents": "read"})
    elsewhere = FakeGitHub(token=(201, {"token": "ghs_x", "permissions": {"contents": "read"},
                                        "repositories": [{"full_name": "example/other"}]}))
    with pytest.raises(FactoryError, match="scoped it to"):
        client(keypair, elsewhere).token("example/widgets", {"contents": "read"})


@pytest.mark.parametrize("answer, message", [
    ((404, {"message": "Not Found"}), "Is the App installed"),
    ((401, {"message": "Bad credentials"}), "rejected the App's key"),
    ((500, {"message": "boom"}), "HTTP 500: boom"),
])
def test_github_failures_become_one_line_errors(keypair, answer, message):
    with pytest.raises(FactoryError, match=message):
        client(keypair, FakeGitHub(installation=answer)).token("example/widgets", {"contents": "read"})


def test_unreadable_key_is_reported_without_a_traceback(tmp_path):
    app = config.App("Iv1.example", tmp_path / "absent.pem")
    with pytest.raises(FactoryError, match="cannot sign"):
        github.AppClient(app, transport=FakeGitHub()).assertion()


@pytest.mark.parametrize("repo", ["widgets", "a/b/c", "a/b?x=1", "../x/y", ""])
def test_repository_names_cannot_alter_the_request(keypair, repo):
    with pytest.raises(FactoryError):
        client(keypair, FakeGitHub()).installation(repo)


def test_purposes_give_agents_no_more_than_they_need():
    purposes = github.PURPOSES
    assert purposes["coder"].role == "coder" and purposes["queue"].role == "coder"
    assert purposes["reviewer"].role == "reviewer" and purposes["merge"].role == "reviewer"
    # The reviewing agent can read and nothing else. So can the factory's own queue token.
    assert set(purposes["reviewer"].permissions.values()) == {"read"}
    assert set(purposes["queue"].permissions.values()) == {"read"}
    # Labelling a pull request needs write access to pull requests.
    assert purposes["merge"].permissions["pull_requests"] == "write"
    assert purposes["merge"].permissions["issues"] == "write"
    # Only the factory's own merge step may write as the reviewer.
    assert purposes["merge"].permissions["contents"] == "write"
    forbidden = {"workflows", "administration", "secrets", "members", "organization_administration"}
    for purpose in purposes.values():
        assert not forbidden & set(purpose.permissions)


def loaded_config(keypair):
    return config.parse({
        "apps": {"coder": {"client_id": "Iv1.coder", "private_key": str(keypair[0])},
                 "reviewer": {"client_id": "Iv1.reviewer", "private_key": str(keypair[0])}},
        "project": [{"repo": "example/widgets"}],
    })


def test_mint_only_serves_configured_projects(keypair):
    loaded = loaded_config(keypair)
    fake = FakeGitHub()
    with pytest.raises(FactoryError, match="not a project"):
        github.mint(loaded, "coder", "example/other", transport=fake)
    with pytest.raises(FactoryError, match="unknown purpose"):
        github.mint(loaded, "admin", "example/widgets", transport=fake)
    assert fake.calls == []


def test_mint_signs_as_the_app_the_purpose_names(keypair):
    loaded = loaded_config(keypair)
    seen = []

    def transport(method, url, *, bearer, body=None):
        seen.append(json.loads(decode(bearer.split(".")[1]))["iss"])
        return FakeGitHub()(method, url, bearer=bearer, body=body)

    github.mint(loaded, "reviewer", "example/widgets", transport=transport)
    assert set(seen) == {"Iv1.reviewer"}


def test_token_command_prints_only_the_token(keypair, monkeypatch, capsys):
    monkeypatch.setattr(cli.config, "load", lambda: loaded_config(keypair))
    monkeypatch.setattr(cli.github, "mint", lambda *a, **k: github.Token("ghs_secret", "later"))
    assert cli.main(["token", "coder", "example/widgets"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "ghs_secret\n" and captured.err == ""


def test_errors_exit_nonzero_on_stderr_without_a_token(monkeypatch, capsys):
    def refuse():
        raise FactoryError("no factory configuration at /etc/factory/factory.toml")

    monkeypatch.setattr(cli.config, "load", refuse)
    assert cli.main(["token", "coder", "example/widgets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "no factory configuration" in captured.err
