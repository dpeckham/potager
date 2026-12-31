"""Runs the probes on one version of the product."""
import json
import os

from .basics import HERE, MACHINE, last, mirror
from .work import Work


def probes():
    return [p for p in sorted((HERE / "probes").glob("*")) if p.is_file() and os.access(p, os.X_OK)]


def probe(work, commit):
    """The numbers of what is in a checkout, and the probes that didn't work."""
    rows, broken = [], []
    landed = mirror("log", "-1", "--format=%cd", "--date=format-local:%Y-%m-%dT%H:%M:%SZ", commit, env={"TZ": "UTC"})
    for path in probes():
        code, log = work.shielded([path], f"probe-{path.stem}")
        found = []
        for line in log.splitlines():
            try:
                row = json.loads(line)
                found.append({**row, "value": float(row["value"]), "name": str(row["name"])})
            except (ValueError, KeyError, TypeError):
                continue
        rows += [{**r, "probe": path.name, "commit": commit, "machine": MACHINE, "at": landed} for r in found]
        if code or not found:
            broken.append(f"The probe {path.name} didn't work: {last(log, 400) or 'it printed nothing'}")
    return rows, broken


def measure(commit):
    work = Work("probe")
    try:
        work.checkout(commit)
        return probe(work, commit)
    finally:
        work.close()
