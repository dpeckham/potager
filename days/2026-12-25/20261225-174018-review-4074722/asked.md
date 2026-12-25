# security: Fixed and committed a confirmed private-key leak (#25)

Fixed and committed a confirmed private-key leak.

Before the fix, a fake private key appeared in comments, notifications, terminal output and saved records. Those reports now hide the key, even when it is incomplete. All 80 available tests passed, with nine skipped.

## The factory said

Every check passed.