"""Host configuration: which repositories the factory works on, and as whom.

The file lives on the host, outside this repository, because it names private
repositories and points at private keys. Nothing in it is itself a secret.
"""

from __future__ import annotations

import hashlib
import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import FactoryError

DEFAULT_PATH = Path("/etc/factory/factory.toml")
REPO_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}")
LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 :._/-]{0,49}")
ROLES = ("coder", "reviewer")
AGENTS = ("claude", "codex")


@dataclass(frozen=True)
class App:
    """One of the factory's GitHub Apps: its client id and where its private key is."""
    client_id: str
    private_key: Path


@dataclass(frozen=True)
class Labels:
    ready: str = "factory"
    rework: str = "factory:rework"
    needs_human: str = "factory:needs-human"


@dataclass(frozen=True)
class Project:
    repo: str
    coder: str = "claude"
    reviewer: str = "codex"
    kits: tuple = ()

    @property
    def slug(self):
        """The repository as one word, for systemd unit instances."""
        return self.repo.lower().replace("/", "--").replace(".", "-").replace("_", "-")

    def sandbox(self, role):
        """This project's sandbox for a role. Docker Sandboxes allows 63 characters."""
        base = self.slug
        if len(base) > 40:
            base = f"{base[:33].rstrip('-')}-{hashlib.sha256(self.repo.encode()).hexdigest()[:6]}"
        return f"{base}-{role}"


@dataclass(frozen=True)
class Config:
    apps: dict
    projects: dict
    labels: Labels = field(default_factory=Labels)

    def project(self, repo):
        try:
            return self.projects[repo]
        except KeyError:
            raise FactoryError(f"{repo} is not a project in the factory configuration") from None

    def by_slug(self, slug):
        for project in self.projects.values():
            if project.slug == slug:
                return project
        raise FactoryError(f"no project in the factory configuration has the name {slug}")

    def app(self, role):
        try:
            return self.apps[role]
        except KeyError:
            raise FactoryError(f"the factory configuration has no [apps.{role}] section") from None


def config_path():
    return Path(os.environ.get("FACTORY_CONFIG", DEFAULT_PATH))


def _table(value, where):
    if not isinstance(value, dict):
        raise FactoryError(f"{where} must be a table")
    return value


def _string(table, key, where, default=None):
    value = table.get(key, default)
    if not isinstance(value, str) or not value:
        raise FactoryError(f"{where}.{key} must be a non-empty string")
    return value


def _only(table, allowed, where):
    unknown = sorted(set(table) - set(allowed))
    if unknown:
        raise FactoryError(f"{where} has unknown keys: {', '.join(unknown)}")


def _app(table, role):
    where = f"apps.{role}"
    _only(table, {"client_id", "private_key"}, where)
    key = Path(_string(table, "private_key", where))
    if not key.is_absolute():
        raise FactoryError(f"{where}.private_key must be an absolute path")
    return App(_string(table, "client_id", where), key)


def _labels(table):
    _only(table, {"ready", "rework", "needs_human"}, "labels")
    defaults = Labels()
    values = {name: _string(table, name, "labels", getattr(defaults, name))
              for name in ("ready", "rework", "needs_human")}
    for name, value in values.items():
        if not LABEL_RE.fullmatch(value):
            raise FactoryError(f"labels.{name} is not a usable GitHub label")
    if len(set(values.values())) != len(values):
        raise FactoryError("labels.ready, labels.rework and labels.needs_human must differ")
    return Labels(**values)


def _project(table, index):
    where = f"project[{index}]"
    _only(table, {"repo", "coder", "reviewer", "kits"}, where)
    repo = _string(table, "repo", where)
    if not REPO_RE.fullmatch(repo) or repo.endswith(".git") or ".." in repo:
        raise FactoryError(f"{where}.repo must look like owner/name")
    kits = table.get("kits", [])
    if not isinstance(kits, list) or not all(isinstance(kit, str) and kit and not kit.startswith("-") for kit in kits):
        raise FactoryError(f"{where}.kits must be a list of kit references")
    project = Project(repo, _string(table, "coder", where, "claude"), _string(table, "reviewer", where, "codex"),
                      tuple(kits))
    for role in ROLES:
        if getattr(project, role) not in AGENTS:
            raise FactoryError(f"{where}.{role} must be one of {', '.join(AGENTS)}")
    return project


def parse(document):
    _only(document, {"apps", "labels", "project"}, "the configuration")
    apps_table = _table(document.get("apps", {}), "apps")
    _only(apps_table, ROLES, "apps")
    apps = {role: _app(_table(apps_table[role], f"apps.{role}"), role) for role in apps_table}
    entries = document.get("project", [])
    if not isinstance(entries, list):
        raise FactoryError("project must be an array of tables: [[project]]")
    projects = {}
    for index, entry in enumerate(entries):
        project = _project(_table(entry, f"project[{index}]"), index)
        if project.repo in projects or project.slug in {known.slug for known in projects.values()}:
            raise FactoryError(f"project {project.repo} is listed twice")
        projects[project.repo] = project
    return Config(apps, projects, _labels(_table(document.get("labels", {}), "labels")))


def load(path=None):
    path = Path(path) if path else config_path()
    try:
        with open(path, "rb") as stream:
            document = tomllib.load(stream)
    except FileNotFoundError:
        raise FactoryError(f"no factory configuration at {path}") from None
    except PermissionError:
        raise FactoryError(f"cannot read the factory configuration at {path}") from None
    except tomllib.TOMLDecodeError as error:
        raise FactoryError(f"{path} is not valid TOML: {error}") from None
    return parse(document)
