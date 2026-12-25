Get this pull request ready: repair what it was sent back for, or do what the person asks. Keep what it is for.
If a person only says that it is fine as it is, change nothing and begin your answer with "Go on".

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

A person said something about it. Do what the last thing said asks for.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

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
