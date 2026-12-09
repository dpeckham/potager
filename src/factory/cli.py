"""Command line of the factory. `bin/factory` is the entry point systemd runs."""

from __future__ import annotations

import argparse
import datetime
import os
import subprocess
import sys
from pathlib import Path

from . import VERSION, FactoryError, config, github
from .checkout import Checkout
from .hub import Hub
from .project import ProjectRun
from .sandbox import Sandboxes

ROOT = Path(__file__).resolve().parents[2]
FACTORY_BIN = ROOT / "bin" / "factory"
RUN_UNIT = "factory-run@{slug}.service"


def state_dir():
    """Where checkouts live. systemd sets STATE_DIRECTORY for the factory's units."""
    return Path(os.environ.get("STATE_DIRECTORY", "/var/lib/factory").split(":")[0])


def commit():
    """The checkout's commit, or "unknown". The checkout may belong to another user."""
    try:
        result = subprocess.run(
            ["git", "-c", f"safe.directory={ROOT}", "-C", str(ROOT), "rev-parse", "--short=12", "HEAD"],
            capture_output=True, text=True, check=False, timeout=10,
            env={"GIT_OPTIONAL_LOCKS": "0", "PATH": "/usr/bin:/bin:/usr/local/bin"},
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else "unknown"


def log(message):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"{stamp} factory {message}", flush=True)


def command_token(arguments):
    """Print a short-lived token and nothing else: Docker Sandboxes reads it from stdout."""
    token = github.mint(config.load(), arguments.purpose, arguments.repo)
    sys.stdout.write(token.value + "\n")
    return 0


def command_check(arguments):
    """Prove the configuration works: every project can be reached as both Apps."""
    loaded = config.load()
    if not loaded.projects:
        log("check: no projects configured")
        return 1
    failures = 0
    for repo in loaded.projects:
        for purpose in ("queue", "reviewer"):
            role = github.PURPOSES[purpose].role
            try:
                token = github.mint(loaded, purpose, repo)
            except FactoryError as error:
                failures += 1
                log(f"check: {repo} as {role}: FAILED: {error}")
            else:
                log(f"check: {repo} as {role}: ok (token expires {token.expires_at})")
    return 1 if failures else 0


def command_git_credential(arguments):
    """Git's credential-helper protocol: answer "get" with a fresh token, ignore the rest."""
    if arguments.action == "get":
        token = github.mint(config.load(), arguments.purpose, arguments.repo)
        sys.stdout.write(f"username=x-access-token\npassword={token.value}\n")
    return 0


def start_unit(slug, *, run=subprocess.run):
    """Ask systemd to run a project. Returns what happened, for the log.

    systemd will not start a second copy of a unit that is running, so a project
    never has two runs at once. Asking first only makes the log say which it was.
    """
    unit = RUN_UNIT.format(slug=slug)
    try:
        if run(["systemctl", "is-active", "--quiet", unit], check=False, timeout=30).returncode == 0:
            return f"{unit} is already running"
        result = run(["systemctl", "start", "--no-block", "--no-ask-password", unit],
                     capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        raise FactoryError(f"cannot start {unit}: {error}") from None
    if result.returncode:
        raise FactoryError(f"cannot start {unit}: {(result.stderr or '').strip()[:300]}")
    return f"started {unit}"


def command_dispatch(arguments, *, hub=Hub, start=start_unit):
    """Look at every project and start a run for each one that has work."""
    log(f"version={VERSION} commit={commit()} dispatch")
    loaded = config.load()
    if not loaded.projects:
        log("no projects configured")
        return 0
    failures = 0
    for project in loaded.projects.values():
        try:
            snapshot = hub(loaded, project).snapshot()
            if snapshot.actionable:
                log(f"{project.repo}: {snapshot.summary()}; {start(project.slug)}")
            else:
                log(f"{project.repo}: {snapshot.summary()}; no work to do")
        except FactoryError as error:
            failures += 1
            log(f"{project.repo}: FAILED: {error}")
    return 1 if failures else 0


def command_run(arguments):
    """Work through one project's queue. systemd runs this as factory-run@<project>."""
    loaded = config.load()
    name = arguments.project
    project = loaded.project(name) if "/" in name else loaded.by_slug(name)

    def project_log(message):
        log(f"{project.repo}: {message}")

    project_log(f"version={VERSION} commit={commit()} run")
    ProjectRun(
        loaded, project, Hub(loaded, project), Sandboxes(),
        Checkout(project, state_dir(), FACTORY_BIN), FACTORY_BIN, log=project_log,
    ).run()
    return 0


def parser():
    top = argparse.ArgumentParser(prog="factory", description=__doc__)
    top.set_defaults(handler=command_dispatch)
    commands = top.add_subparsers(metavar="COMMAND")

    dispatch = commands.add_parser("dispatch", help="Look for work in every project (what the timer runs).")
    dispatch.set_defaults(handler=command_dispatch)

    token = commands.add_parser(
        "token", help="Print a one-hour GitHub token for one project.",
        description="Print a one-hour GitHub token for one configured project. "
                    "The token goes to standard output and is never logged.")
    token.add_argument("purpose", choices=sorted(github.PURPOSES))
    token.add_argument("repo", metavar="OWNER/NAME")
    token.set_defaults(handler=command_token)

    check = commands.add_parser("check", help="Verify the configuration against GitHub.")
    check.set_defaults(handler=command_check)

    run = commands.add_parser("run", help="Work through one project's queue until it is empty.")
    run.add_argument("project", metavar="PROJECT", help="owner/name, or the project's unit instance name")
    run.set_defaults(handler=command_run)

    credential = commands.add_parser("git-credential", help="Git credential helper for a project checkout.")
    credential.add_argument("purpose", choices=sorted(github.PURPOSES))
    credential.add_argument("repo", metavar="OWNER/NAME")
    credential.add_argument("action", nargs="?", default="")
    credential.set_defaults(handler=command_git_credential)
    return top


def main(argv=None):
    arguments = parser().parse_args(argv)
    try:
        return arguments.handler(arguments)
    except FactoryError as error:
        print(f"factory: {error}", file=sys.stderr)
        return 1
