"""Docker Sandboxes: one disposable microVM per agent run.

An agent works on a private clone of the project inside the sandbox. The host
checkout is mounted read-only. GitHub and model credentials stay on the host;
the sandbox sees placeholders that the sandbox proxy swaps on the way out.
"""

from __future__ import annotations

import json
import subprocess

from . import FactoryError

# How each agent is started unattended. The sandbox is the boundary, so the
# agent's own permission prompts are turned off.
AGENT_COMMANDS = {
    "claude": lambda prompt: ["claude", "--dangerously-skip-permissions", "-p", prompt],
    "codex": lambda prompt: ["codex", "exec", "--dangerously-bypass-approvals-and-sandbox", prompt],
}
SETUP_TIMEOUT = 900


class SandboxTimeout(FactoryError):
    """A command in or about a sandbox was still running when its time was up."""


class Sandboxes:
    def __init__(self, *, run=subprocess.run, executable="sbx"):
        self.run = run
        self.executable = executable

    def _sbx(self, arguments, *, timeout=SETUP_TIMEOUT, capture=True, what):
        try:
            result = self.run(
                [self.executable, "--no-input", *arguments],
                capture_output=capture, text=True, check=False, timeout=timeout, cwd="/",
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            raise FactoryError("Docker Sandboxes (sbx) is not installed") from None
        except subprocess.TimeoutExpired:
            raise SandboxTimeout(f"{what}: still running after {timeout}s") from None
        return result

    def _checked(self, arguments, *, what, **options):
        result = self._sbx(arguments, what=what, **options)
        if result.returncode:
            detail = ((result.stderr or "") + (result.stdout or "")).strip().splitlines()
            raise FactoryError(f"{what}: {detail[-1][:300] if detail else f'sbx exited {result.returncode}'}")
        return result

    def names(self):
        result = self._checked(["ls", "--json"], what="listing sandboxes")
        try:
            return {entry["name"] for entry in json.loads(result.stdout or "[]")}
        except (ValueError, KeyError, TypeError):
            raise FactoryError("listing sandboxes: sbx printed something other than JSON") from None

    def remove(self, name):
        """Delete a sandbox and the GitHub credential scoped to it. Fine if neither exists."""
        if name in self.names():
            self._checked(["rm", "--force", name], what=f"removing sandbox {name}")
        self._sbx(["secret", "rm", "github", "--sandbox", name, "-f"], what=f"removing the secret of {name}")

    def create(self, name, agent, workspace, *, token_command, kits=()):
        """Create a clone-mode sandbox whose GitHub token comes from `token_command` on the host."""
        if agent not in AGENT_COMMANDS:
            raise FactoryError(f"unknown agent {agent!r}")
        self.remove(name)
        self._checked(["secret", "set", "github", "--sandbox", name, "--command", token_command, "-f"],
                      what=f"setting the GitHub credential of {name}")
        arguments = ["create", "--name", name, "--clone"]
        for kit in kits:
            arguments += ["--kit", kit]
        self._checked([*arguments, agent, str(workspace)], what=f"creating sandbox {name}")

    def execute(self, name, argv, *, timeout, capture=False, what):
        """Run a command inside the sandbox. Output goes to the journal unless captured."""
        return self._sbx(["exec", name, "--", *argv], timeout=timeout, capture=capture, what=what)

    def run_agent(self, name, agent, prompt, *, timeout):
        return self.execute(name, AGENT_COMMANDS[agent](prompt), timeout=timeout,
                            what=f"{agent} in {name}").returncode

    def read_file(self, name, path, *, limit=200_000):
        """A file's text from inside the sandbox, or None if it is absent, empty or too large."""
        result = self.execute(name, ["head", "-c", str(limit + 1), path], timeout=60, capture=True,
                              what=f"reading {path} in {name}")
        if result.returncode or not result.stdout or len(result.stdout) > limit:
            return None
        return result.stdout
