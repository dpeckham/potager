"""What the work leaves on this machine, and getting rid of it.

At rest there is only the checkout of the base branch, a build of it for each job that can run at once, and what the factory itself needs. Every job
takes its own checkout away when it ends. What is still there when nobody uses it is bloat: some job didn't do that, or couldn't. The `disk` agent clears
it, and keeps count of it by its cause, so that the cause can go too.
"""
import contextlib
import ctypes
import ctypes.util
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time

from .basics import LOCAL, MACHINE, MIRROR, PROJECT, SAFE, Stuck, dumps, hold, last, lock, machine, mirror, out, own_mirror, refresh, settings, working

CHECKOUTS, BUILDS, RUNS, LEDGER = LOCAL / "checkouts", LOCAL / "main-build", LOCAL / "runs", LOCAL / "bloat.jsonl"
CAUSES = {"unclean": "jobs that ended without clearing up", "crashed": "jobs that crashed or were killed", "lab": "copies left behind after exploring",
          "surplus": "checkouts and builds that are no longer used", "unknown": "something the factory doesn't know"}
DAY, GB = 86400, 1e9
LOGS, IDLE, GONE = 14 * DAY, 2 * DAY, 14 * DAY  # how long logs are kept, and how long nobody touched a copy before its build output goes, and then the copy
WEEK = 7 * DAY  # then the build of the base starts from nothing again, because most tools never take out what they no longer use
# Folders that a build makes again. They count only where git ignores them. A project adds its own with `output`.
OUTPUT = {"target", "node_modules", "build", "dist", ".build", "DerivedData", ".next", ".gradle", ".dart_tool", "__pycache__"}
RUN = re.compile(r"\d{8}-\d{6}-(.+?)-\d+(-\d+)?")  # how a run is named, with its agent in it
TAG = b"Signature: 8a477f597d28d172789f06886806bc55"  # what CACHEDIR.TAG starts with, https://bford.info/cachedir


# --- files

def look(path, but=()):
    """How many bytes a folder takes, and when anything in it last changed. Files with two names count once, and no link is followed."""
    total, newest, seen, todo = 0, 0, set(), [str(path)]
    skip = {str(p) for p in but}
    while todo:
        at = todo.pop()
        try:
            found = os.lstat(at)
            if at in skip:
                continue
            newest, folder = max(newest, found.st_ctime), stat.S_ISDIR(found.st_mode)  # unlike the other times, a program can't set this one back
            if found.st_nlink > 1 and not folder:
                if (found.st_dev, found.st_ino) in seen:
                    continue
                seen.add((found.st_dev, found.st_ino))
            total += found.st_blocks * 512
            if folder:
                with os.scandir(at) as inside:
                    todo += [e.path for e in inside]
        except OSError:  # it went away meanwhile, or can't be read
            continue
    return total, newest


def size(path, but=()):
    return look(path, but)[0]


def remove(path):
    """Takes a file or a folder away, also one that a tool made read-only. Returns whether it is gone. It never follows a link."""
    path = Path(path)
    for attempt in range(3):
        try:
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.exists():
                shutil.rmtree(path)
            return True
        except FileNotFoundError:
            continue  # something else is clearing it too
        except OSError:
            unlock(path)
            time.sleep(attempt)
    return not os.path.lexists(path)


def unlock(path):
    """Makes every folder in a folder one that can be cleared. From the top, because what is in a closed one can't be seen before."""
    todo = [path]
    while todo:
        at = todo.pop()
        with contextlib.suppress(OSError):
            os.chmod(at, 0o700)
            with os.scandir(at) as inside:
                todo += [e.path for e in inside if e.is_dir(follow_symlinks=False)]


def copy(source, target):
    """A copy that shares its blocks with the original until one of them changes, where the disk can do that: APFS, Btrfs, and XFS with reflinks."""
    if sys.platform == "darwin":
        clone = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True).clonefile  # a whole folder in one go, which `cp` does file by file
        if clone(os.fsencode(source), os.fsencode(target), 1) == 0:  # 1: not what a link points to
            return
        remove(target)
        out(["cp", "-cRp", source, target])
    else:
        out(["cp", "-a", "--reflink=auto", source, target])


def linked(folder):
    """Whether one of the factory's folders is reached through a link. What is in it may be anything, such as the project itself."""
    return LOCAL.is_symlink() or folder.is_symlink()


def plain(path):
    """Whether a file of the factory's can be written to: it isn't there yet, or is a file with no other name. A link may lead to somebody's notes."""
    try:
        found = os.lstat(path)
    except FileNotFoundError:
        return True
    return stat.S_ISREG(found.st_mode) and found.st_nlink <= 1


def is_folder(path):
    return path.is_dir() and not path.is_symlink()


# --- the checkouts, and the builds of the base branch that they start from

def kept():
    """How many builds of the base are kept: one for each job that can run at once. A build has its folder's path in it, so each works in one checkout only."""
    return max(1, machine().get("at_once", 2)) if settings()["project"].get("keep_main_build", True) else 0


def built(number):
    """What is known about the build kept for a checkout: its commit, and when it was last made from nothing. Nothing, if there is none, or none is wanted."""
    if number > kept() or linked(BUILDS):  # one may still be there from before, until it is cleared
        return None
    about = BUILDS / f"{number}.json"
    try:
        return json.loads(about.read_text()) if sound(BUILDS / str(number)) else None
    except (OSError, ValueError):
        return None


def sound(build):
    """Whether a saved build is a checkout with a repository of its own, so that git in a copy of it reaches nothing else, such as the project."""
    repository = build / ".git"
    if build.is_symlink() or repository.is_symlink() or (repository / "commondir").exists():
        return False
    if not (repository / "HEAD").is_file() or not all((repository / name).is_dir() for name in ("objects", "refs")):
        return False
    for at, folders, files in os.walk(repository):
        if at == str(repository) and "hooks" in folders:  # git is told to run none, and tools link theirs in
            folders.remove("hooks")
        if any(os.path.islink(os.path.join(at, name)) for name in folders + files):
            return False
    return True


def before(number):
    """Whether a run of a factory from before there were locks is still in a checkout."""
    try:
        return working((CHECKOUTS / f"{number}.pid").read_text(errors="replace"))
    except OSError:
        return False


def take(run, only=None):
    """A checkout that nobody uses, as its number and what holds it. The ones with a build come first. Nothing, if `only` that one would do and it is taken."""
    if CHECKOUTS.is_symlink():
        raise Stuck(f"{CHECKOUTS} is a link. Take it away, because what is in the folder it leads to would be cleared")
    CHECKOUTS.mkdir(exist_ok=True)
    number = 0
    first = [only] if only else [n for n in range(1, kept() + 1) if built(n)]
    while True:
        if first:
            at = first.pop(0)
        elif only:
            return None
        else:
            at = number = number + 1
        held = CHECKOUTS / f"{at}.lock"
        mine = hold(held) if plain(held) and not before(at) else None
        if not mine:
            continue
        place = CHECKOUTS / str(at)
        if os.path.lexists(place) and not is_folder(place):  # no checkout, so it isn't the factory's to take away
            mine.close()
            continue
        if os.path.lexists(place):  # whoever had it last didn't clear up
            if linked(CHECKOUTS):  # it may not be a checkout at all
                mine.close()
                continue
            note(*whose(last_run(mine)), place, f"checkouts/{at}")
            if not remove(place):
                mine.close()
                continue
        mine.seek(0)
        mine.truncate()
        mine.write(run)
        mine.flush()
        return at, mine


def last_run(held):
    """The run that had a checkout last, which its lock names."""
    held.seek(0)
    return held.read().strip()


@contextlib.contextmanager
def unused(number, dry):
    """Gives the run that had a checkout last, and nobody can take the checkout meanwhile. Gives nothing if somebody has it.

    `dry` makes and locks no file, so it goes by whether that run still works."""
    path = CHECKOUTS / f"{number}.lock"
    if not plain(path):  # nobody can tell who has it
        yield None
        return
    if not dry:
        mine = hold(path)
        with mine or contextlib.nullcontext():
            yield last_run(mine) if mine else None
        return
    run = path.read_text(errors="replace").strip() if path.is_file() else ""
    pid = pid_of(run)
    yield None if pid is not None and working(pid) else run


def whose(run):
    """Why something was left in a checkout, and by which agent. A run that ended by itself took its `pid` away."""
    return "unclean" if pid_of(run) is None else "crashed", agent(run)


def pid_of(run):
    """What the `pid` of a run says, or nothing if there is none. It is read only in a run's own folder, never through a link."""
    if Path(run).name != run or linked(RUNS) or not is_run(RUNS / run):
        return None
    path = RUNS / run / "pid"
    try:
        return path.read_text(errors="replace") if plain(path) else None
    except OSError:
        return None


def agent(run):
    found = RUN.fullmatch(run)
    return found[1] if found else ""


def is_run(path):
    """Whether something in the runs folder is a run's own folder. A link is not, wherever it leads, and neither is what a run isn't named like."""
    return bool(RUN.fullmatch(path.name)) and path.is_dir() and not path.is_symlink()


# --- keeping count

def weigh(cause, by, path, what):
    what_text = what.encode(errors="backslashreplace").decode()  # a file's name needn't be text
    return {"at": now(), "cause": cause, "what": what_text, "agent": by, **measured(size(path))}


def measured(count):
    """A size in GB, to read, and in bytes, because something small rounds to no GB at all and still counts."""
    return {"gb": round(count / GB, 4), "bytes": count}


def note(cause, by, path, what):
    """Writes down what is about to be cleared. The `disk` agent adds it up once a day."""
    found = weigh(cause, by, path, what)
    if not plain(LEDGER):  # `leftovers` says so
        return found
    with lock("bloat"), open(LEDGER, "a") as f:
        f.write(dumps(found) + "\n")
    return found


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def ledger():
    if linked(LEDGER) or not plain(LEDGER):
        return []
    return [json.loads(line) for line in LEDGER.read_text().splitlines()] if LEDGER.is_file() else []


# --- what nobody uses any more

def leftovers(dry=False):
    """Everything to clear, one at a time: (cause, agent, path, what it is, how it is taken away). While one is looked at nobody else can take it.

    Without a cause it is no bloat, but something that was meant to be there until now. Without a way to take it away it is only told, for a person to decide."""
    for folder in (LOCAL, CHECKOUTS, BUILDS, RUNS, LOCAL / "loop"):
        if folder.is_symlink():
            yield "unknown", "", folder, folder.name, None
    if LOCAL.is_symlink():  # the ledger and the copy of GitHub are in it, so nothing at all is cleared
        return
    if not plain(LEDGER):
        yield "unknown", "", LEDGER, LEDGER.name, None
    if os.path.lexists(MIRROR) and not own_mirror():
        yield "unknown", "", MIRROR, MIRROR.name, None
    yield from checkouts(dry)
    yield from builds(dry)
    yield from runs(dry)
    yield from copies(dry)


def checkouts(dry):
    if CHECKOUTS.is_symlink():
        return
    for place in sorted(CHECKOUTS.glob("*")):
        found = re.fullmatch(r"([1-9]\d*)(\.lock|\.pid)?", place.name)
        if not found or not (plain(place) if found[2] else is_folder(place)):  # the name alone doesn't make it the factory's
            yield "unknown", "", place, f"checkouts/{place.name}", None
            continue
        number, kind = found.groups()
        if kind == ".lock" or before(number):
            continue
        if kind == ".pid":
            yield "surplus", "", place, f"checkouts/{place.name}", remove
            continue
        with unused(number, dry) as run:
            if run is not None and os.path.lexists(place):
                yield *whose(run), place, f"checkouts/{place.name}", remove


def builds(dry):
    if BUILDS.is_symlink() or CHECKOUTS.is_symlink():  # without the locks nobody can tell whether a build is being copied
        return
    for place in sorted(BUILDS.glob("*")):
        found = re.fullmatch(r"([1-9]\d*)(\.json)?", place.name)
        if not found or not (plain(place) if found[2] else is_folder(place)):
            yield "unknown", "", place, f"main-build/{place.name}", None
            continue
        if int(found[1]) <= kept():
            continue
        if not dry:
            CHECKOUTS.mkdir(exist_ok=True)
        with unused(found[1], dry) as run:  # whoever has the checkout may be copying it
            if run is not None:
                yield "surplus", "", place, f"main-build/{place.name}", remove


def runs(dry):
    for run in [] if RUNS.is_symlink() else sorted(RUNS.glob("*")):
        if not is_run(run):
            yield "unknown", "", run, f"runs/{run.name}", None
            continue
        pid = run / "pid"
        if not plain(pid):
            yield "unknown", "", pid, f"pid of {run.name}", None
            continue
        if pid.exists():
            if working(pid.read_text(errors="replace")) or time.time() - run.stat().st_mtime < 60:
                continue
            if not dry:
                mine = hold(pid)
                if not mine:
                    continue
                mine.close()
        died = pid.exists()
        for part in ("tmp", "no-login"):
            if os.path.lexists(run / part) and not is_folder(run / part):
                yield "unknown", "", run / part, f"{part} of {run.name}", None
            elif os.path.lexists(run / part):
                yield "crashed" if died else "unclean", agent(run.name), run / part, f"{part} of {run.name}", remove
        if time.time() - run.stat().st_mtime > LOGS:
            yield None, "", run, f"the log of {run.name}", remove
    yield from loop_logs()


def loop_logs():
    """What the running factory keeps: logs, which go when they are old, and the folder of what people asked it to run."""
    loop = LOCAL / "loop"
    for path in [] if loop.is_symlink() else sorted(loop.glob("*")):
        if path.name == "asked" and path.is_dir() and not path.is_symlink():
            continue
        if path.suffix != ".log" or path.is_symlink() or not path.is_file() or not plain(path):
            yield "unknown", "", path, f"loop/{path.name}", None
        elif time.time() - path.stat().st_mtime > LOGS:
            yield None, "", path, f"the log {path.name}", remove


def copies(dry):
    """The project's other worktrees, which is where people explore. Only what a build makes again goes, and the copy itself only when everything in it is on GitHub."""
    inside, current = users(), None  # whether what is known about GitHub is current. It is asked once, and only if a copy is old enough to go
    for place, itself in worktrees():
        if not itself:
            print(f"{place} is left alone: it isn't the worktree that git has there", file=sys.stderr)
            yield "unknown", "", place, place.name, None
            continue
        idle = time.time() - look(place)[1]
        if idle < IDLE or inside is None or any(Path(p).is_relative_to(place) for p in inside):
            continue
        old = idle > GONE
        if old and current is None:
            current = last_known() if dry else ask_github()
        try:
            built, whole = list(output(place)), old and current and spare(place)
        except Stuck as stuck:  # something is wrong with this one, which is no reason to leave the others
            print(f"{place} is left alone: {stuck}", file=sys.stderr)
            if old:
                yield "unknown", "", place, place.name, None
            continue
        for folder in built:
            yield "lab", "", folder, f"{place.name}/{folder.relative_to(place)}", remove
        if whole:
            yield "lab", "", place, place.name, take_copy
        elif old and current:
            yield "unknown", "", place, place.name, None


def take_copy(place):
    """Removes a worktree. Whether it may go is asked again first, because clearing what was built can take long, and somebody may have come back."""
    inside = users()
    if inside is None or any(Path(p).is_relative_to(place) for p in inside) or not belongs(place) or not spare(place):
        return False
    return git(PROJECT, "worktree", "remove", place, check=False).returncode == 0


def ask_github():
    """Brings the factory's copy of GitHub up to date, also dropping what is no longer there. Returns whether that worked."""
    try:
        refresh()
        return True
    except (Stuck, OSError) as error:
        print(f"old copies are kept, because GitHub can't be asked what it has: {error}", file=sys.stderr)
        return False


def last_known():
    """For a dry run, which changes nothing: whether there is a copy of GitHub from before to go by."""
    if os.path.lexists(MIRROR) and not own_mirror():
        print("old copies are kept, because the factory's copy of GitHub is a link, or damaged", file=sys.stderr)
        return False
    there = MIRROR.is_dir()
    print("what is on GitHub is as last fetched, and is asked again before an old copy goes" if there else
          "can't tell which old copies would go, because nothing was fetched from GitHub yet", file=sys.stderr)
    return there


def git(place, *args, check=True):
    return out(["git", "--no-optional-locks", *SAFE, "-C", place, *args], check=check)


def names(place, *args, whole=False):
    """What git lists with `-z`, each name exactly as it is on the disk. A space at its start or end is part of it, and taking it away names another file.

    `whole` is for when nothing may be missing: git only warns about a folder it can't read, and lists the rest."""
    done = subprocess.run(["git", "--no-optional-locks", *SAFE, "-C", str(place), *args], capture_output=True)
    if done.returncode or whole and done.stderr.strip():
        raise Stuck(f"`git {args[0]}` in {place} failed: {last(os.fsdecode(done.stderr), 1500)}")
    return [os.fsdecode(name) for name in done.stdout.split(b"\0")]


def worktrees():
    """The ones somebody made beside the main one, each with whether its folder is still itself. Never the main one, this one, or one that was locked to
    keep it."""
    entries = [{}]
    for line in names(PROJECT, "worktree", "list", "--porcelain", "-z"):
        if line:
            key, _, value = line.partition(" ")
            entries[-1][key] = value
        else:
            entries.append({})
    for lines in entries[1:]:
        place = Path(lines.get("worktree", ""))
        if not lines or {"locked", "prunable", "bare"} & set(lines) or not (place / ".git").is_file():
            continue
        if not belongs(place):  # something else was put or linked where it was, and nothing there may be touched
            yield place, False
        elif not PROJECT.is_relative_to(place) and not place.is_relative_to(LOCAL):
            yield place, True


def belongs(place):
    """Whether what is at a worktree's path is that worktree: no link is on the way, its notes are in the project's repository and not another one's,
    and they lead back to the same path."""
    try:
        if place.resolve() != place:
            return False
        notes = place / (place / ".git").read_text().removeprefix("gitdir:").strip()
        ours = (PROJECT / git(PROJECT, "rev-parse", "--git-common-dir")).resolve() / "worktrees"
        return notes.resolve().parent == ours and (notes / (notes / "gitdir").read_text().strip()).resolve() == place / ".git"
    except (OSError, ValueError):
        return False


def users():
    """The folders that people's programs work in and start from, or nothing if that can't be told."""
    if sys.platform == "darwin":
        try:
            found = subprocess.run(["lsof", "-w", "-n", "-P", "-a", "-u", str(os.getuid()), "-d", "cwd,txt", "-Fn"], capture_output=True, text=True, timeout=120).stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
        return {os.path.realpath(line[1:]) for line in found.splitlines() if line.startswith("n/")} or None
    found = set()
    for process in Path("/proc").glob("[0-9]*"):
        for link in ("cwd", "exe"):
            with contextlib.suppress(OSError):  # another person's, or it just ended
                found.add(os.readlink(process / link))
    return found or None


def ignored(place):
    """What git ignores in a copy, from the top: a folder with nothing else in it is one entry, and ends in a slash."""
    return [name for name in names(place, "ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z") if name]


def without_repositories(folder):
    """A folder as what can be cleared of it: all of it, or if there are git repositories somewhere in it, what is beside them. Their work may be nowhere else."""
    try:
        with os.scandir(folder) as found:
            inside = list(found)
    except OSError:  # what can't be looked into stays
        return [], False
    here = {e.name for e in inside}
    if ".git" in here or {"HEAD", "objects", "refs"} <= here:  # the second is one without a checkout
        return [], False
    parts, whole = [], True
    for entry in inside:
        if entry.is_dir(follow_symlinks=False):
            below, all_of_it = without_repositories(Path(entry.path))
            parts, whole = parts + below, whole and all_of_it
        elif not entry.is_symlink():
            parts.append(Path(entry.path))
    return ([folder], True) if whole else (parts, False)


def output(place):
    """What is in a copy that a build makes again: its build folders, or parts of one that has a repository in it."""
    known = OUTPUT | {*settings()["project"].get("output", [])}
    for name in ignored(place):
        folder = place / name
        if not name.endswith("/") or folder.is_symlink() or not folder.resolve().is_relative_to(place):
            continue
        with contextlib.suppress(OSError):
            if folder.name in known or name.rstrip("/") in known or (folder / "CACHEDIR.TAG").is_file() and (folder / "CACHEDIR.TAG").read_bytes().startswith(TAG):
                # git also lists a folder that only happens to have nothing but ignored files in it. It goes only if the folder itself is ignored
                if git(place, "check-ignore", "-q", "--", f"./{name.rstrip('/')}", check=False).returncode == 0:
                    yield from without_repositories(folder)[0]


def closed_folder(place, but):
    """A folder that can't be read or emptied, or nothing. Removing a copy with one in it would stop half way, and leave it broken."""
    todo = [str(place)]
    while todo:
        at = todo.pop()
        try:
            with os.scandir(at) as inside:
                todo += [e.path for e in inside if e.is_dir(follow_symlinks=False) and Path(e.path) not in but]
        except OSError:
            return at
        if not os.access(at, os.R_OK | os.W_OK | os.X_OK):
            return at
    return None


def spare(place):
    """Whether nothing would be lost with a copy: all of it is committed and on GitHub, and what git ignores is also in the main one or can be built.

    What is on GitHub is what the factory's own copy of it says, so `refresh` comes first. The person's copy may remember branches that are gone."""
    # asked in full, whatever the person's git is set to leave out
    if git(place, "status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none"):
        return False
    head = git(place, "rev-parse", "HEAD")
    on_github = mirror("for-each-ref", "--contains", head, "--count=1", "refs/remotes/origin", "refs/pull", "refs/tags", check=False)
    if on_github.returncode or not on_github.stdout.strip():
        return False
    for entry in names(place, "ls-files", "-v", "-z"):  # git says nothing about changes to a file that was marked to be overlooked
        if entry and (entry[0].islower() or entry[0] == "S") and os.path.lexists(place / entry[2:]):
            return False
    inside = Path(git(place, "rev-parse", "--absolute-git-dir"))
    if any((inside / name).exists() for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "BISECT_LOG")):
        return False
    can_go = set(output(place))
    if closed := closed_folder(place, can_go):  # what can go is opened up when it is taken away
        raise Stuck(f"{closed} can't be read or emptied")
    for name in names(place, "ls-files", "--others", "--ignored", "--exclude-standard", "-z", whole=True):  # every file, and each repository as a folder
        path, same = place / name, PROJECT / name
        if not name or any(p in can_go for p in (path, *path.parents)):
            continue
        # the project's has to be a file of its own. Through a link it may be this very one, or one that goes with another copy
        if path.is_symlink() or not path.is_file() or same.resolve() != PROJECT.resolve() / name or not same.is_file() or path.read_bytes() != same.read_bytes():
            return False
    return True


def clean(dry=False, say=print):
    """Clears everything that nobody uses. Returns what it was. `dry` only looks."""
    found = []
    for cause, by, path, what, take_away in leftovers(dry):
        try:
            seen = (note if cause and take_away and not dry else weigh)(cause, by, path, what)
            gone = dry or not take_away or take_away(path)
        except (Stuck, OSError) as error:
            say(f"couldn't clear {what}: {error}")
            continue
        found.append(seen)
        if not take_away:  # not in the ledger, or it would be counted again each time it is seen. The day adds it once
            say(f"left alone, for a person to decide: {seen['what']}: {seen['gb']:.2f} GB, from {CAUSES[cause]}")
            continue
        say(f"{'would clear' if dry else 'cleared' if gone else 'could not clear all of'} {seen['what']}: {seen['gb']:.2f} GB" + (f", from {CAUSES[cause]}" if cause else ""))
    if not dry and not linked(RUNS):
        for run in RUNS.glob("*/pid"):  # what they left is cleared and counted
            if not is_run(run.parent) or not plain(run):
                continue
            mine = None if working(run.read_text(errors="replace")) else hold(run)
            if mine and time.time() - run.parent.stat().st_mtime >= 60:
                run.unlink(missing_ok=True)
        if own_mirror():
            for ref in mirror("for-each-ref", "--format=%(refname)", "refs/factory/").split():
                if not (RUNS / ref.removeprefix("refs/factory/") / "pid").exists():
                    mirror("update-ref", "-d", ref, check=False)
    return found


# --- what a day looked like

def own_folders():
    """The folders in .factory/local that this project's builds have for themselves."""
    text = dumps([source.get(key, {}) for source in (settings(), machine()) for key in ("reach", "env")])
    return {name for name in re.findall(r"\{local\}/([^/\"]+)", text)}


def rest():
    """What is there when nothing runs, in GB, by what it is for."""
    parts = {"checkouts": "checkouts", "main-build": "builds", "mirror.git": "mirror", "runs": "logs", "loop": "logs", "logins": "logins"}
    parts |= {name: "caches" for name in own_folders() if name not in parts}
    found, unknown = {"main": size(PROJECT, but=[LOCAL])}, []
    for path in [] if LOCAL.is_symlink() else LOCAL.glob("*"):
        if path.name in parts:
            found[parts[path.name]] = found.get(parts[path.name], 0) + size(path)
        elif path.is_dir():
            unknown.append((path.name, size(path)))
    found.pop("checkouts", None)  # of the jobs that run now
    in_main = sum(size(folder) for folder in output(PROJECT))  # what the person built there. It is theirs, so it is only told
    return {name: round(value / GB, 3) for name, value in found.items()}, round(in_main / GB, 3), unknown


def summed(found):
    """A day in one row: the bloat by its cause, also where there was none, so that nothing found isn't the same as nobody looked."""
    there, in_main, unknown = rest()
    found = found + [{"cause": "unknown", "what": name, "agent": "", **measured(value)} for name, value in unknown]
    space = shutil.disk_usage(LOCAL)
    return {"at": now(), "machine": MACHINE, "bloat": {cause: round(sum(f["gb"] for f in found if f["cause"] == cause), 4) for cause in CAUSES},
            "bytes": {cause: sum(f.get("bytes", round(f["gb"] * GB)) for f in found if f["cause"] == cause) for cause in CAUSES},
            "count": {cause: sum(f["cause"] == cause for f in found) for cause in CAUSES},
            "found": [{k: f[k] for k in ("cause", "what", "agent", "gb")} for f in sorted(found, key=lambda f: -f["gb"])[:20]],
            "rest": there, "main_output": in_main, "free": round(space.free / GB, 1), "size": round(space.total / GB, 1)}


def forget(count):
    """Takes what was added up out of the ledger, and leaves what was found meanwhile."""
    if linked(LEDGER) or not plain(LEDGER):
        return
    with lock("bloat"):
        left = ledger()[count:]
        LEDGER.write_text("".join(dumps(f) + "\n" for f in left))


def keeps_coming(rows, since):
    """The causes that left something on each of the last three days. `rows` are the days of one machine. `since` says for a cause what no longer counts."""
    found = []
    for cause in CAUSES:
        recent = [r for r in rows if r["at"] > since.get(cause, "")][-3:]
        days = [datetime.date.fromisoformat(r["at"][:10]) for r in recent]
        if len(recent) == 3 and (days[-1] - days[0]).days == 2 and all(r.get("count", r.get("bytes", r["bloat"])).get(cause, 0) > 0 for r in recent):
            found.append(cause)
    return found
