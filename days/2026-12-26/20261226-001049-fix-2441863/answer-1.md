Cleanup now leaves a linked factory folder alone and reports it, and keeps any old worktree it can't fully read. A dry run changes nothing, and unknown leftovers that take no space now reach you after three days. I also merged in the newer work from main; the tests I ran passed, with four skipped on this Linux machine.

Choices you might want different:
- **Linked folders:** if the factory's whole local folder is a link (say, to another disk), cleanup does nothing at all. If only its job folder is a link, jobs stop and ask you to remove the link.
- **Locked folders:** an old worktree with a read-only folder that a build wouldn't recreate is also kept for you to decide.
- **Dry run:** it no longer asks GitHub, so what it says about old worktrees is based on what was last fetched.