Get this pull request ready: repair what it was sent back for, or do what the person asks. Keep what it is for.
If a person only says that it is fine as it is, change nothing and begin your answer with "Go on".

**Not ready yet**, says review: Cleanup can still delete another repository’s tags



Cleanup can still delete another repository’s tags

In factory/core/basics.py, own_mirror() checks the directory layout but never verifies that Git considers it a bare repository. I created another checkout with git init --separate-git-dir pointing at mirror.git and gave it a local-only tag. Cleanup accepted it, changed its origin and deleted the tag when refreshing for an old worktree.

Refreshing the mirror can overwrite personal files

In factory/core/basics.py, own_mirror() rejects symbolic links but accepts hard-linked Git metadata. I hard-linked mirror.git/FETCH_HEAD to a file containing personal notes in the project. Cleaning an old worktree replaced the notes with Git fetch output.

Cleanup deletes folders that merely look like metadata files

In factory/core/disk.py, checkouts() and builds() recognize metadata by name without checking its type. I put personal files inside checkouts/1.pid and main-build/5.json. Cleanup recursively deleted both directories. These are not plain PID or build metadata files and should be left for human review.

Cleanup can clear a different project’s worktree

In factory/core/disk.py, belongs() checks that Git’s metadata points back to the worktree but does not verify which repository owns it. I moved a registered worktree away and created a worktree of another clone at its former path. Cleanup deleted the replacement worktree’s ignored target folder. The replacement should have been reported as unknown and left untouched.

The disk caretaker still writes through a linked local folder

The guard in factory/agents/disk/run runs after Work.__init__ and Run.work() have already used LOCAL. With .factory/local linked to another directory, I ran factory run disk and found new locks, run files and a populated mirror in the destination. Even factory clean --dry-run reads machine.toml through the link during import and crashes if that file contains invalid TOML.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure the tests pass with no network and no real agent calls. Run `python3 -m unittest discover tests/fast`, and the slow tests for what you changed (such as `python3 -m unittest discover tests/slow -k NAME`). Unless your job is to repair the slow tests, don't run the whole suite: it takes minutes, and the `tests` agent runs it every hour.

---

What was asked for:

# Leave nothing on the disk but main and a build of it (#10)

Some projects leave tens of gigabytes behind each time they are built, and it added up to hundreds. Now the factory clears up after itself. At rest, a machine has only the checkout of `main`, a build of it to start from, and what the factory needs to run. `DESIGN.md` has the reasoning under "Clearing up".

## What gets better

**Every job clears up after itself**, whether it worked, failed or was stopped. A script deletes the whole checkout, with all that was built in it. The explore and submit skills tell people's agents to do the same.

**Builds still start warm.** The new `prebuild` caretaker keeps a build of `main`, and jobs start from a copy. Nothing a job built gets back into it. `keep_main_build = false` does without.

**A `disk` caretaker clears what is left anyway**, by killed jobs and in forgotten worktrees, on every machine.
- In a worktree it takes only what a build makes again. The worktree itself goes after 14 days, if everything in it is on GitHub.
- It never touches the project's own folder. What it doesn't know, it reports and leaves alone.
- It records what it finds each day as bloat, by cause, and the dashboard shows it. A cause that comes back three days in a row becomes an issue.

`factory clean` does the same by hand, and `factory clean --dry-run` only says what it would do.

**The factory never runs a person's own Claude, Codex or Pi.** mise only warns when it can't get a tool, and the factory then ran the first one on the PATH. Now the job stops and says what to install.

## Before updating a project

- A version under `[tools]` has to be `latest` or a number. With `""`, which used to mean the one on the PATH, jobs stop with a message.
- List unusual build folders under `output`. It knows the common ones, such as `target` and `node_modules`.
- The version is now 0.5.0.

## Testing

On a Mac, 97 of 98 tests passed in the last full run. The other, `test_codex`, failed because of how the test itself passed a setting to mise's older Codex. That is repaired, and the six tests that run the agent tools passed afterwards. The full suite wasn't run again after that one-line change to the test.

Not tested: Linux, and a complete factory job on a large real project.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

## The factory said

**Not ready yet**, says gate: It conflicts with work that landed meanwhile. Merge `refs/remotes/origin/main`, keep what both sides meant to do, and commit.

## The factory said

I've merged in the newer work from main and committed it, after all tests that could run here passed. All that's left is to report back.

## The factory said

**Not ready yet**, says review: Cleanup can delete uncommitted work

## The factory said

I fixed all five problems. Cleanup now keeps worktrees with the hidden changes you described, reads folder names with spaces exactly, and leaves repositories inside build folders alone. Turning off the main build takes effect at once, and bloat of any size now counts towards an issue after three days.

Two choices you might want different. A repository inside a build folder stays even if its work is already saved elsewhere, along with any loose links in that folder, while the other files around it are still cleared. Since there's no size minimum, even very small leftovers that recur can now open an issue.

All tests passed in the last full run except one new one, which was set up wrongly; after correcting it, the cleanup tests passed. Four tests were skipped on this Linux machine.

## The factory said

**Not ready yet**, says review: Cleanup can delete a worktree’s only copy of a secret

## The factory said

**This is waiting for you.**

It was repaired 2 times, and still isn't right.

**Not ready yet**, says review: Cleanup can delete a worktree’s only copy of a secret



Cleanup can delete a worktree’s only copy of a secret

In factory/core/disk.py, output() treats every directory reported by git ls-files --ignored --directory as ignored. Git also reports directories whose contents happen to be ignored. I reproduced this with only .env in .gitignore and a worktree containing build/.env. Git confirmed that build/ itself was not ignored, but cleanup deleted the directory and its only copy of the secret after three days.

Cleanup can remove work that is no longer on GitHub

In factory/core/disk.py, spare() accepts any local remote-tracking ref as proof that a commit is on GitHub. Those refs can be stale. I pushed a commit, detached the worktree, deleted its local branch and removed the branch from the remote. After 30 simulated days, cleanup removed the worktree even though the remote contained only main. A later fetch with pruning can remove the remaining reference to that commit.

Cleanup deletes folders it does not recognize

In factory/core/disk.py, checkouts() classifies every unexpected name as surplus and deletes it. I created .factory/local/checkouts/notes/only with personal content and ran factory clean. It deleted the folder without establishing that it belonged to a job. builds() similarly deletes unrecognized entries in main-build. Unknown folders are supposed to be reported and left alone.

Trials can see the solution they are supposed to reproduce independently

In factory/core/work.py, checkout() copies the saved main build even when alone=True for a trial. Git resets tracked files but leaves ignored build output from the newer commit. I prebuilt a later commit whose check copied its source into an ignored output folder, then checked out the earlier commit with alone=True. The earlier source was restored, but the output still contained the later solution. This invalidates the independent comparison required by DESIGN.md.

Small recurring leftovers still never trigger an issue

In factory/core/disk.py, weigh() rounds each size to four decimal places in GB before note() decides whether to record it. Leftovers below about 50 KB become zero and are discarded. I verified that cleaning a small folder produced no ledger entry. Even if this happens every day, keeps_coming() cannot detect it, despite the requested removal of the size minimum.

Answer in a comment, and the factory goes on.

## dpeckham said

Fix all five, keeping `disk` as a conservative script that never deletes anything unsafe and leans on the existing `unknown` → 3-day issue path for anything genuinely ambiguous:

1. **Ignored directory check (`factory/core/disk.py`):** In `output()`, verify with `git check-ignore` that the directory itself is ignored before deleting it, not just files inside it.
2. **Remote check (`factory/core/disk.py`):** In `spare()`, check `HEAD` against the factory's pruned `MIRROR` after `refresh()` instead of stale local `refs/remotes`, and fail closed (keep the worktree) if `refresh()` fails. If a worktree is older than 14 days and not spare (e.g., local-only commits), leave it alone and report it as `unknown` so a person can decide what to do with it.
3. **Unrecognized entries (`factory/core/disk.py`):** In `checkouts()` and `builds()`, only delete entries matching the factory's own names (`<digit>`, stale `<digit>.pid`, and surplus `<digit>` / `<digit>.json`). Leave unrecognized entries untouched and report them as `unknown`.
4. **Trial isolation (`factory/core/work.py`):** In `Work.checkout()`, skip copying `main-build` when `alone=True`.
5. **Small recurring leftovers (`factory/core/disk.py`):** Track `bytes` (or occurrence count) in the ledger and daily summary so `note()` and `keeps_coming()` don't drop recurring leftovers under 50 KB due to GB rounding.

## The factory said

All five problems are fixed: cleanup now keeps the secret in the folder you described, asks GitHub before removing a worktree, leaves names it doesn't recognize, gives trials a clean start, and counts even tiny leftovers. The full test run passed, with four tests skipped on this Linux machine.

I assumed that anything left for you to decide, including an old worktree with work that exists only on your machine, should become an issue for a person after three days, not a job the factory does itself; and if GitHub can't be reached, old worktrees are simply kept.

## The factory said

**Not ready yet**, says review: Cleanup can still delete the only copy of a secret

## The factory said

Cleanup no longer deletes an old worktree when your project only links to its `.env` or other ignored file, rather than having its own copy. In the runs folder it now leaves links and anything that isn't one of its own run folders untouched, and reports them for you to decide; the cleanup tests and quick tests pass.

I assumed any such link in your project should count as "no other copy", even one pointing to a safe place elsewhere. If you keep secrets that way, old worktrees holding them will stay until you remove them yourself, and may show up as an issue for you after three days.

## The factory said

**Not ready yet**, says review: Cleanup can follow a link into the project and delete personal files

## The factory said

**This is waiting for you.**

It was repaired 2 times, and still isn't right.

**Not ready yet**, says review: Cleanup can follow a link into the project and delete personal files



Cleanup can follow a link into the project and delete personal files

In factory/core/disk.py, checkouts() and builds() trust their parent directories even when they are symbolic links. I linked .factory/local/checkouts to the project root, created 1/only in the project, and ran cleanup. It deleted the entire project folder 1. The cleanup must check the parent directories before looking for disposable entries inside them.

Cleanup can leave a worktree broken when it cannot inspect every folder

In factory/core/disk.py, spare() accepts Git's file listing even when Git warns that it cannot read a directory. I put a private file in an ignored directory, set that directory's permissions to 0300, and simulated 30 days of inactivity. Cleanup attempted to remove the worktree, deleted its .git file and most of its contents, and left a directory that Git could no longer use as a worktree. An incomplete inspection should leave the worktree intact and report it as unknown.

Dry-run changes the factory's files

In factory/core/disk.py, clean(dry=True) still acquires locks that create files and calls refresh() for old worktrees. I ran a dry-run with a leftover checkout and an old worktree in a project without a mirror. It created checkouts/1.lock, mirror.lock and a populated mirror.git. A dry-run can therefore download repository data and change local Git references when it is supposed to only describe the cleanup.

Recurring unknown links can still escape the three-day issue

In factory/core/disk.py, look() measures allocated disk blocks and keeps_coming() requires a positive byte count. I created an unrecognized short symbolic link under checkouts. Cleanup reported it as unknown, but its allocated size was zero and three consecutive daily summaries produced no issue. Count occurrences as well as bytes so genuinely ambiguous entries consistently reach the requested human review path.

Answer in a comment, and the factory goes on.

## dpeckham said

Fix all four findings in `factory/core/disk.py`, and also merge `origin/main` (the branch is behind and has conflicts):

1. **Symlinked parent directories:** Check `LOCAL`, `CHECKOUTS`, `BUILDS`, and `RUNS` before descending into them. If any of those parent directories is a symlink, do not touch or descend into it—report it as `unknown` and leave it alone.
2. **Incomplete inspection in `spare()`:** Fail closed when Git cannot inspect every directory (e.g., treat non-empty `stderr` warnings from `git ls-files` in `names()` or `spare()`, or unreadable directories, as an incomplete inspection). Leave the worktree intact and report it as `unknown` rather than attempting `git worktree remove`.
3. **Read-only `--dry-run`:** Make `clean(dry=True)` strictly read-only. Do not create directories, acquire/create lock files, or call `refresh()` / mutate `mirror.git` during a dry run.
4. **Count occurrences for recurring unknowns:** Track occurrence `count` per cause in the daily summary (`summed()`) and check `count > 0` (falling back to `bytes`/`bloat` for older rows) in `keeps_coming()`, so zero-block items like short unrecognized symlinks still trigger the three-day issue.
5. **Merge `origin/main`:** Merge `origin/main` and resolve conflicts while keeping both sides' intent.

## The factory said

Cleanup now leaves a linked factory folder alone and reports it, and keeps any old worktree it can't fully read. A dry run changes nothing, and unknown leftovers that take no space now reach you after three days. I also merged in the newer work from main; the tests I ran passed, with four skipped on this Linux machine.

Choices you might want different:
- **Linked folders:** if the factory's whole local folder is a link (say, to another disk), cleanup does nothing at all. If only its job folder is a link, jobs stop and ask you to remove the link.
- **Locked folders:** an old worktree with a read-only folder that a build wouldn't recreate is also kept for you to decide.
- **Dry run:** it no longer asks GitHub, so what it says about old worktrees is based on what was last fetched.

## The factory said

**Not ready yet**, says review: A damaged saved build can erase work in the project itself

## The factory said

I fixed all five problems: a damaged saved build or a linked lock file no longer touches your project or your notes, and cleanup now keeps a newly created secret, leaves moved or linked worktrees alone, and doesn't read or empty anything through a linked factory folder. The quick tests, the cleanup tests and the main job tests pass, with four skipped on this Linux machine.

Choices you might want different:
- **Damaged saved builds:** a job starts from scratch, which is slower, and the build is made again later.
- **Moved or linked worktrees:** they are left for you to sort out, and may become an issue after three days.
- **Linked factory folder:** the disk caretaker now only tells you to put the real folder back.

## The factory said

**Not ready yet**, says review: Cleanup can delete local Git tags from the project

## The factory said

**This is waiting for you.**

It was repaired 2 times, and still isn't right.

**Not ready yet**, says review: Cleanup can delete local Git tags from the project



Cleanup can delete local Git tags from the project

In factory/core/disk.py, ask_github() calls refresh() without verifying that mirror.git is an independent repository. I tested both an empty .factory/local/mirror.git directory and a link to the project's .git directory. With a worktree aged 30 days, cleanup changed the project's origin URL and deleted a local-only tag in both cases. Git must be prevented from falling back to the project or following a linked mirror.

Cleanup deletes unrecognized folders ending in .log

In factory/core/disk.py, runs() passes every old entry matching loop/*.log to recursive removal. I created .factory/local/loop/notes.log/only containing personal data and simulated 30 days of inactivity. Cleanup deleted the entire folder. Unrecognized directories should be reported and left alone.

Dry-run still reads through a linked runs folder

In factory/core/disk.py, unused() reads RUNS/<run>/pid even when RUNS is a symbolic link. I linked runs to the project, created a leftover checkout with its run name in 1.lock, and put non-UTF-8 data in the corresponding project pid file. factory clean --dry-run followed the link and crashed decoding that file. whose() also looks through the link during normal cleanup.

Factory status crashes while a job is running

In factory/core/commands.py, status() calls working() without importing it. I reproduced a NameError by running factory status with a run PID file present. The command cannot report active jobs.

Answer in a comment, and the factory goes on.

## dpeckham said

Fix all four findings:

1. **Independent `mirror.git` check (`factory/core/basics.py`, `factory/core/disk.py`):** Prevent `mirror()` from falling back to the project's `.git` (pass `--git-dir` pointing at `MIRROR`, and refuse if `MIRROR` is a symlink or not an independent bare repository—similar to `sound()` for builds). In `disk.py`, if `MIRROR` exists and isn't a valid independent bare repo (e.g., symlink or empty/damaged directory), leave it alone, report it as `unknown`, and fail closed in `ask_github()`, `last_known()`, and `clean()`.
2. **Only remove plain `.log` files in `loop/` (`factory/core/disk.py`):** In `runs()`, check all entries in `LOCAL / "loop"` and only delete plain regular files matching `*.log` older than `LOGS`; leave directories, symlinks, and unrecognized entries alone and report them as `unknown`.
3. **Don't follow a linked `runs/` folder in `unused()` / `whose()` (`factory/core/disk.py`):** Guard against `RUNS.is_symlink()` (and validate `RUN.fullmatch(run)`, `is_run(RUNS / run)`, and `plain(pid)`, handling read/decode errors) so neither `clean(dry=True)` nor `whose()` reads through a symlinked `runs` directory or crashes on non-UTF-8 files.
4. **Import `working` in `factory/core/commands.py`:** Add `working` to the import from `.basics` so `factory status` doesn't raise `NameError` when a run PID file is present.

## The factory said

I've committed the four fixes and I'm writing up the result now.

Cleanup can no longer change your project through a linked or damaged copy of GitHub, it keeps folders that only look like logs, and it doesn't read through a linked runs folder. `factory status` now lists running jobs instead of crashing. The quick tests and the cleanup, job and workflow tests pass, with four skipped on this Linux machine; one workflow test failed once, then passed in the later runs.

I assumed that if the factory's copy of GitHub is linked or damaged, jobs should stop and ask you to remove it, rather than replacing it on their own; after you remove it, it is made again.

## The factory said

**Not ready yet**, says review: Cleanup can still delete another repository’s tags
