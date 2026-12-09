"""The host's checkout of a project: the read-only base every sandbox is cloned from.

Nothing is ever committed here. Each run resets it to the remote default
branch, so a sandbox always starts from what is on GitHub.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from pathlib import Path

from . import FactoryError

BRANCH_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,200}")


class Checkout:
    def __init__(self, project, state_dir, factory_bin, *, run=subprocess.run):
        owner, name = project.repo.split("/", 1)
        self.project = project
        self.path = Path(state_dir) / "repos" / owner / name
        self.url = f"https://github.com/{project.repo}.git"
        self.run = run
        # Git asks the factory for a fresh read-only token each time. Nothing is stored in the checkout.
        self.helper = f"!{shlex.quote(str(factory_bin))} git-credential queue {shlex.quote(project.repo)}"

    def _git(self, arguments, *, cwd=None, what):
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": os.environ.get("HOME", "/nonexistent"),
            "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C",
        }
        # The empty value drops any helper inherited from other configuration.
        command = ["git", "-c", "credential.helper=", "-c", f"credential.helper={self.helper}", *arguments]
        try:
            result = self.run(command, cwd=cwd, env=environment, capture_output=True, text=True,
                              check=False, timeout=900, stdin=subprocess.DEVNULL)
        except FileNotFoundError:
            raise FactoryError("git is not installed") from None
        except subprocess.TimeoutExpired:
            raise FactoryError(f"{what}: git did not finish") from None
        if result.returncode:
            detail = (result.stderr or "").strip().splitlines()
            raise FactoryError(f"{what}: {detail[-1][:300] if detail else 'git failed'}")
        return result.stdout

    def refresh(self, default_branch):
        """Make the checkout equal to the remote default branch. Returns its path."""
        if not BRANCH_RE.fullmatch(default_branch) or ".." in default_branch:
            raise FactoryError(f"unusable default branch name {default_branch!r}")
        if not (self.path / ".git").is_dir():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._git(["clone", "--quiet", self.url, str(self.path)], what=f"cloning {self.project.repo}")
        self._git(["remote", "set-url", "origin", self.url], cwd=self.path, what="setting the remote")
        self._git(["fetch", "--quiet", "--prune", "origin"], cwd=self.path, what=f"fetching {self.project.repo}")
        self._git(["checkout", "--quiet", "--force", "-B", default_branch, f"origin/{default_branch}"],
                  cwd=self.path, what=f"checking out {default_branch}")
        self._git(["clean", "--quiet", "-fdx"], cwd=self.path, what="cleaning the checkout")
        return self.path
