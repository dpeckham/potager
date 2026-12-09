"""Act on GitHub as one of the factory's Apps, with short-lived tokens.

An App's private key never leaves the host. The factory signs a ten-minute
assertion with it and trades that for an installation token that lasts one
hour, works on one repository, and carries only the permissions its purpose
needs. That token, not the key, is what an agent's sandbox is given.
"""

from __future__ import annotations

import base64
import json
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import FactoryError
from .config import REPO_RE

API = "https://api.github.com"
# GitHub rejects an assertion that lives longer than ten minutes.
ASSERTION_LIFETIME = 540
CLOCK_SKEW = 60


@dataclass(frozen=True)
class Purpose:
    """Why a token is wanted: which App issues it, and with what reach."""
    role: str
    permissions: dict


READ_CI = {"checks": "read", "statuses": "read", "actions": "read", "metadata": "read"}
PURPOSES = {
    # The coding agent: push branches, open pull requests, comment and label.
    "coder": Purpose("coder", {"contents": "write", "pull_requests": "write", "issues": "write", **READ_CI}),
    # The reviewing agent reads. It cannot push, approve or merge.
    "reviewer": Purpose("reviewer", {"contents": "read", "pull_requests": "read", "issues": "read", **READ_CI}),
    # The factory itself, acting: label, comment, review, merge. Never given to an agent.
    "merge": Purpose("reviewer", {"contents": "write", "pull_requests": "write", "issues": "write", **READ_CI}),
    # The factory itself, looking for work and fetching the checkout. Read-only.
    "queue": Purpose("coder", {"contents": "read", "pull_requests": "read", "issues": "read", "metadata": "read"}),
}


@dataclass(frozen=True)
class Token:
    value: str
    expires_at: str

    def __repr__(self):
        return f"Token(expires_at={self.expires_at!r})"


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def openssl_sign(key_path, message):
    """RS256 with the system's OpenSSL, so the host needs no Python packages."""
    try:
        result = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", str(key_path), "-binary"],
            input=message, capture_output=True, check=False, timeout=20,
        )
    except FileNotFoundError:
        raise FactoryError("openssl is not installed") from None
    except subprocess.TimeoutExpired:
        raise FactoryError("openssl did not finish signing") from None
    if result.returncode or not result.stdout:
        raise FactoryError(f"cannot sign with the App key at {key_path}; is it readable and a private key?")
    return result.stdout


def http_json(method, url, *, bearer, body=None):
    """One GitHub API call. Returns (status, parsed body); HTTP errors do not raise."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {bearer}",
        "User-Agent": "factory",
        **({"Content-Type": "application/json"} if data else {}),
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.load(error)
        except ValueError:
            return error.code, {}
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise FactoryError(f"cannot reach GitHub: {getattr(error, 'reason', error)}") from None


def check_repo(repo):
    if not REPO_RE.fullmatch(repo):
        raise FactoryError(f"{repo!r} is not an owner/name repository")
    return repo


class AppClient:
    """One GitHub App, addressed by its client id and private key file."""

    def __init__(self, app, *, transport=http_json, sign=openssl_sign, clock=time.time):
        self.app = app
        self.transport = transport
        self.sign = sign
        self.clock = clock

    def assertion(self):
        now = int(self.clock())
        header = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode())
        claims = {"iat": now - CLOCK_SKEW, "exp": now + ASSERTION_LIFETIME, "iss": self.app.client_id}
        payload = b64url(json.dumps(claims, separators=(",", ":")).encode())
        signature = b64url(self.sign(self.app.private_key, f"{header}.{payload}".encode()))
        return f"{header}.{payload}.{signature}"

    def _call(self, method, path, *, body=None, what):
        status, answer = self.transport(method, f"{API}{path}", bearer=self.assertion(), body=body)
        if status == 404:
            raise FactoryError(f"{what}: not found. Is the App installed on that repository?")
        if status == 401:
            raise FactoryError(f"{what}: GitHub rejected the App's key or client id")
        if not 200 <= status < 300:
            raise FactoryError(f"{what}: GitHub answered HTTP {status}: {str(answer.get('message', ''))[:200]}")
        return answer

    def slug(self):
        """The App's name on GitHub. Pull requests and reviews it makes carry this login."""
        return str(self._call("GET", "/app", what="the App's own description")["slug"])

    def installation(self, repo):
        answer = self._call("GET", f"/repos/{check_repo(repo)}/installation", what=f"installation for {repo}")
        return int(answer["id"])

    def token(self, repo, permissions):
        """A one-hour token for this repository alone, with at most these permissions."""
        name = check_repo(repo).split("/", 1)[1]
        answer = self._call(
            "POST", f"/app/installations/{self.installation(repo)}/access_tokens",
            body={"repositories": [name], "permissions": dict(permissions)},
            what=f"token for {repo}",
        )
        granted = answer.get("permissions", {})
        widened = {key: level for key, level in granted.items()
                   if _rank(level) > _rank(permissions.get(key))}
        if widened:
            raise FactoryError(f"token for {repo}: GitHub granted more than was asked ({sorted(widened)})")
        repositories = [entry.get("full_name") for entry in answer.get("repositories", [])]
        if repositories and repositories != [repo]:
            raise FactoryError(f"token for {repo}: GitHub scoped it to {repositories}")
        return Token(str(answer["token"]), str(answer.get("expires_at", "")))


def _rank(level):
    return {None: 0, "read": 1, "write": 2, "admin": 3}.get(level, 3)


def mint(config, purpose, repo, **client_options):
    """A token for a configured project. Refuses repositories the factory does not work on."""
    if purpose not in PURPOSES:
        raise FactoryError(f"unknown purpose {purpose!r}; expected one of {', '.join(PURPOSES)}")
    config.project(repo)
    chosen = PURPOSES[purpose]
    return AppClient(config.app(chosen.role), **client_options).token(repo, chosen.permissions)
