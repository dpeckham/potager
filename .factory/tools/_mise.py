"""Lets mise work inside the sandbox, where the person's own mise can only be read."""
import os
from pathlib import Path


def own_mise(place):
    """The environment with which mise installs what a project's mise.toml asks for in the checkout, where git doesn't see it, and still finds what the
    person has. Without it, a change that adds a tool would fail every check until somebody installed that tool by hand."""
    if "MISE_DATA_DIR" in os.environ or not (Path(place) / ".git").is_dir():  # the project gave it a folder under [env]
        return {}
    mine = Path(place) / ".git/mise"
    return {"MISE_DATA_DIR": str(mine), "MISE_CACHE_DIR": str(mine / "cache"), "MISE_STATE_DIR": str(mine / "state"),
            "MISE_SHARED_INSTALL_DIRS": str(Path.home() / ".local/share/mise/installs")}
