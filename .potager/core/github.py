"""Who the potager is on GitHub: its own app, never the person whose machine this is.

The app belongs to the person who runs the potager here. Its client id and its private key stay on the machine, where agents can't see them. With those
it gets a token for this repository alone, which is good for an hour and is never written down.
"""
import base64
import datetime
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
SERVER = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")


class Refused(Exception):
    """The app can't be used. The message says what a person has to do."""


class Missing(Refused):
    """GitHub doesn't know it, or not yet."""


class Away(Refused):
    """GitHub doesn't answer, or not now. It isn't for a person to mend."""


def ask(path, bearer="", body=None, why=None):
    """One question to GitHub. `why` says what an error means here: {code: message}."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "potager", "Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    request = urllib.request.Request(f"{API}{path}", data=None if body is None else json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        raise (Missing if error.code == 404 else Away if error.code == 429 or error.code >= 500 else Refused)((why or {}).get(error.code, f"GitHub answered {error.code} to {path}")) from None
    except (OSError, ValueError) as error:
        raise Away(f"couldn't reach GitHub: {error}") from None


def install_page(slug):
    return f"{SERVER}/apps/{urllib.parse.quote(slug)}/installations/new"


class App:
    def __init__(self, client_id, key, repository):
        self.client_id, self.key, self.repository = client_id, Path(key).expanduser(), repository
        self.token, self.until, self.name, self.email, self.may, self.owner = "", 0, "", "", {}, {}
        self.account, self.installed_at = {}, ""  # where it is installed, and its page there

    def ask(self, path, bearer, body=None):
        return ask(path, bearer, body, {401: "GitHub doesn't accept the app's key or client id", 404: f"the app isn't installed on {self.repository}"})

    def proof(self):
        """That this is the app: a claim signed with its key, good for a few minutes."""
        if not self.key.is_file():
            raise Refused(f"the private key of the potager's GitHub App isn't at {self.key}. INSTALL.md says how to get one")
        part = lambda data: base64.urlsafe_b64encode(data).rstrip(b"=")
        now = int(time.time())
        claim = part(b'{"alg":"RS256","typ":"JWT"}') + b"." + part(json.dumps({"iat": now - 60, "exp": now + 540, "iss": self.client_id}).encode())
        try:
            signed = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(self.key)], input=claim, capture_output=True)
        except FileNotFoundError:
            raise Refused("openssl isn't installed, and signing in as the GitHub App needs it") from None
        if signed.returncode:
            raise Refused(f"{self.key} isn't a private key that openssl can use")
        return (claim + b"." + part(signed.stdout)).decode()

    def sign_in(self, again=False):
        """`again` gets a new token although the old one is still good, with what the app may do by now."""
        if not again and time.time() < self.until - 600:
            return
        proof = self.proof()
        this = self.ask("/app", proof)
        self.owner = this.get("owner") or {}
        try:
            installed = self.ask(f"/repos/{self.repository}/installation", proof)
        except Missing:
            raise Missing(f"{this['slug']} isn't installed on {self.repository}. {self.repository.split('/')[0]} installs it at {install_page(this['slug'])}") from None
        place = installed["id"]
        self.account, self.installed_at = installed.get("account") or {}, installed.get("html_url") or f"{SERVER}/settings/installations/{place}"
        given = self.ask(f"/app/installations/{place}/access_tokens", proof, {"repositories": [self.repository.split("/")[1]]})
        if not self.name:
            name = f"{this['slug']}[bot]"
            number = self.ask(f"/users/{urllib.parse.quote(name)}", given["token"])["id"]
            self.name, self.email = name, f"{number}+{name}@users.noreply.github.com"  # how GitHub knows whose commit it is
        self.token, self.until = given["token"], datetime.datetime.fromisoformat(given["expires_at"]).timestamp()  # last: with these it counts as signed in
        self.may = given.get("permissions", {})

    def permissions_page(self):
        """Where its owner changes what it may do."""
        whose = f"/organizations/{urllib.parse.quote(self.owner['login'])}" if self.owner.get("type") == "Organization" else ""
        return f"{SERVER}{whose}/settings/apps/{urllib.parse.quote(self.name.removesuffix('[bot]'))}/permissions"

    def lacks(self, needs, again=False):
        """Which of these permissions it wasn't given, each as "name (read)" or "name (write)", by the names that GitHub's pages use."""
        self.sign_in(again)
        return [f"{'commit statuses' if name == 'statuses' else name.replace('_', ' ')} ({how})" for name, how in needs.items() if self.may.get(name) not in (how, "write")]

    def author(self):
        self.sign_in()
        return {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in (("NAME", self.name), ("EMAIL", self.email))}

    def env(self):
        """For gh and git: everything they do on GitHub is done by the app. The person's own setup of git is left out, since it can lead to their login.

        gh is told the repository. By itself it can choose another one, and in a fork that is the one it was forked from."""
        author = self.author()
        there = f"{SERVER}/{self.repository}"
        setup = [("credential.helper", ""), ("credential.helper", '!f() { test "$1" = get && echo username=x-access-token && echo "password=$GH_TOKEN"; }; f'),
                 *(("url." + there + ".insteadOf", f"{ssh}{self.repository}") for ssh in ("git@github.com:", "ssh://git@github.com/"))]
        host = urllib.parse.urlsplit(SERVER).netloc  # without it, a GH_HOST of the person's decides whose server `owner/name` is on
        return {**{k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")}, **author, **ALONE,
                "GH_TOKEN": self.token, "GH_HOST": host, "GH_REPO": f"{host}/{self.repository}".lstrip("/"), "GIT_CONFIG_COUNT": str(len(setup)),
                **{f"GIT_CONFIG_{what}_{i}": value for i, pair in enumerate(setup) for what, value in zip(("KEY", "VALUE"), pair)}}


ALONE = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
