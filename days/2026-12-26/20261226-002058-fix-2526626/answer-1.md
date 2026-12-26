I fixed all five problems: a damaged saved build or a linked lock file no longer touches your project or your notes, and cleanup now keeps a newly created secret, leaves moved or linked worktrees alone, and doesn't read or empty anything through a linked factory folder. The quick tests, the cleanup tests and the main job tests pass, with four skipped on this Linux machine.

Choices you might want different:
- **Damaged saved builds:** a job starts from scratch, which is slower, and the build is made again later.
- **Moved or linked worktrees:** they are left for you to sort out, and may become an issue after three days.
- **Linked factory folder:** the disk caretaker now only tells you to put the real folder back.