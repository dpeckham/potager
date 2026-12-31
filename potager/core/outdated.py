"""Is the potager here the newest one on the base branch? And if not, why, and what a person can do.

The loop prints what this says and the dashboard shows it. It is worked out again each time from the mirror and the checkout, so it goes away by itself."""
import time

from .basics import BASE, MACHINE, PROJECT, Stuck, base, mirror, out


def head():
    return out(["git", "rev-parse", "HEAD"], PROJECT)


def version():
    """The potager that is committed in this checkout."""
    return out(["git", "rev-parse", "HEAD:.potager"], PROJECT, check=False).stdout.strip()


def reason(why, do="", run=""):
    """Why it is behind, what a person does about it, and the command for that, if there is one."""
    return {"why": why, "do": do, "run": run}


def in_use():
    """What somebody is doing in this checkout, so that nothing may be pulled into it."""
    # Without the option, git writes to the index, and a command that the person gives meanwhile can fail on its lock.
    found, branch = [], out(["git", "branch", "--show-current"], PROJECT)
    if out(["git", "--no-optional-locks", "status", "--porcelain", "--untracked-files=no"], PROJECT):
        found.append(reason("The checkout has changes that aren't committed.", "Commit them, or take them out. This lists them:", "git status"))
    if branch != base():
        found.append(reason(f"The checkout is on the branch {branch}, not on {base()}." if branch else f"The checkout is on no branch, and not on {base()}.",
                            f"Go back to {base()} when you are done there:", f"git switch {base()}"))
    return found


def compared(*args, check=True):
    """git in the mirror, which sees the commits that only the checkout has too."""
    return mirror(*args, check=check, env={"GIT_ALTERNATE_OBJECT_DIRECTORIES": out(["git", "rev-parse", "--path-format=absolute", "--git-path", "objects"], PROJECT)})


def missing(commit):
    """When each change to the potager landed on the base branch that this commit doesn't have, the newest first."""
    if compared("rev-parse", f"{commit}:.potager", check=False).stdout == compared("rev-parse", f"{BASE}:.potager", check=False).stdout:
        return []
    return compared("log", "--first-parent", "--format=%ct", f"{commit}..{BASE}", "--", ".potager").split()


def own_commits():
    """Does the checkout have commits that aren't on the base branch?"""
    return compared("rev-list", "--count", f"{BASE}..{head()}") != "0"


def reasons(state, checkout):
    """Why what is new isn't pulled. `state` is what the loop here says about itself, or None when none runs. `checkout` says whether the checkout is behind, and not only the loop in memory."""
    found = in_use()
    if checkout and not found:
        if own_commits():
            found = [reason(f"The checkout has commits of its own that aren't on {base()}, so nothing can be pulled into it.", "Put your commits on top of what is new, and push them or open a pull request:",
                            f"git pull --rebase origin {base()}")]
        elif not state:
            found = [reason("No potager runs here, and only one that runs pulls what is new.", "Start it, or pull by hand:", f"git pull --ff-only origin {base()}")]
        else:
            found = state.get("unpulled", [])
    return found


def notice(state):
    """{waits, say, reasons}, or None when there is nothing to say. Only right after a fetch: without one, nobody knows what is newest."""
    if state and state.get("reload"):
        return {"waits": True, "say": "The potager changed; it reloads when what runs now is finished.", "reasons": []}
    try:
        here = missing(head())
        behind = max(here, missing(state["commit"]) if state and state.get("commit") else [], key=len)  # the loop in memory can be older than the checkout, which each run uses
        found = (reasons(state, bool(here)) if behind else []) + (state or {}).get("hurdles", [])
    except Stuck as stuck:  # no reason to stop: the potager works as it did
        return {"waits": False, "say": f"It isn't known whether the potager on {MACHINE} is the newest one.", "reasons": [reason(str(stuck))]}
    if not found:  # nothing is new, or the next look pulls it
        return None
    if not behind:  # somebody committed a potager here that isn't on the base branch
        return {"waits": False, "say": f"The potager on {MACHINE} isn't the one that is committed in its checkout.", "reasons": found}
    since = time.localtime(int(behind[-1]))
    date = f"{time.strftime('%B', since)} {since.tm_mday}"
    much = f"{len(behind)} changes behind {base()}, the oldest from {date}" if len(behind) > 1 else f"1 change behind {base()}, from {date}"
    return {"waits": False, "say": f"The potager on {MACHINE} is {much}.", "reasons": found}


def as_text(said):
    """A notice for a terminal."""
    return "\n".join([said["say"], *(f"  {' '.join(filter(None, (r['why'], r['do'])))}" + (f"\n    {r['run']}" if r["run"] else "") for r in said["reasons"])])
