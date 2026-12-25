I fixed all five problems. Cleanup now keeps worktrees with the hidden changes you described, reads folder names with spaces exactly, and leaves repositories inside build folders alone. Turning off the main build takes effect at once, and bloat of any size now counts towards an issue after three days.

Two choices you might want different. A repository inside a build folder stays even if its work is already saved elsewhere, along with any loose links in that folder, while the other files around it are still cleared. Since there's no size minimum, even very small leftovers that recur can now open an issue.

All tests passed in the last full run except one new one, which was set up wrongly; after correcting it, the cleanup tests passed. Four tests were skipped on this Linux machine.