**Not ready yet**, says review: Cleanup can delete uncommitted work



Cleanup can delete uncommitted work

In factory/core/disk.py, spare() trusts git status --porcelain before removing a worktree. I reproduced permanent loss of untracked notes with status.showUntrackedFiles=no and of edited tracked files marked --assume-unchanged. After 14 days, cleanup deleted both worktrees even though those changes were never on GitHub.

A space in a folder name can redirect deletion to tracked files

In factory/core/disk.py, ignored() reads Git's filenames through basics.out(), which strips leading whitespace. I created an ignored folder named ` target` beside a tracked folder named `target` containing an uncommitted edit. After three simulated days, cleanup deleted the tracked folder and its edit instead of the ignored folder.

Cleanup deletes repositories inside build folders

In factory/core/disk.py, output() checks for .git only directly inside the build folder. I put a separate Git repository containing unique local work under an ignored target/lib directory. Cleanup recursively deleted that repository along with target, without checking whether its work was saved anywhere.

Disabling the main build still lets jobs use it

In factory/core/work.py, checkout() copies an existing build whenever disk.built() finds one, even when keep_main_build is false. I ran prebuild, disabled the setting and started a job before the next cleanup. The job still used the saved build instead of starting from scratch.

Recurring bloat below 100 MB never raises an issue

In factory/core/disk.py, keeps_coming() requires at least 0.1 GB on each of three consecutive days. I checked three daily records with 0.09 GB from the same cause and it returned no causes. The requested three-day rule has no minimum size.

---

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