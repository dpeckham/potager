Fix the bug this describes. First make it happen, with a test that fails because of it. If you can't, change nothing, and say what you tried and what you need to know.
Find the cause, not only the place where it shows. Look for the same mistake elsewhere, and fix it there too. Keep the change as small as that allows.
Before committing, re-read what was asked for and check every concrete requirement and test it names; if one can't be run here, say so plainly. Review your own diff for cleanup of any map, cache, listener, timer or wrapper you added, and verify every other path or mode you claim the fix covers.
If `docs/style-guide/STYLE_RULES.md` exists, follow it on every UI change.
