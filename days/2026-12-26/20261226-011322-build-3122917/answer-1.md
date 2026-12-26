Committed the fix for #71; the fast tests and the reload tests passed. Writing up the result now.

Rolling back to an old version can no longer delete build files or stop the factory through the folder `.factory/local/asked`. If a rollback would bring back a main process that empties that folder, the factory now keeps the current one running and says so in its output. Agent runs still use the rolled-back version.

I chose this over moving your files aside and completing the rollback, because the old version could still delete files that later builds put there. If you restart the factory by hand while it is rolled back that far, move that folder somewhere safe first.