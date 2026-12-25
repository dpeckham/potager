Get this pull request ready: repair what it was sent back for, or do what the person asks. Keep what it is for.
If a person only says that it is fine as it is, change nothing and begin your answer with "Go on".

**Not ready yet**, says review: Agent startup errors can still leak long private keys



Agent startup errors can still leak long private keys

factory/tools/_tool.py:43 still takes the last 1,500 characters of a failed mise command's stderr before saving it as the agent's answer. This removes the key's opening line before the new redaction runs. I reproduced this with a fake mise that printed a long RSA private key and exited with an error. Key material appeared in the terminal, issue comment, saved record and notification. The ordinary agent answer, log and failed-check cases passed. All 81 available tests passed, with nine skipped. The remaining fix requires changing a file outside this pull request.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

---

What was asked for:

# Long private keys still leak when an agent fails (#28)

In factory/core/work.py, Work.agent takes the last 1,500 characters of a failed agent's answer or log before redaction. This removes the BEGIN header that the new pattern needs. I ran a fake agent that returned a complete RSA private key longer than 1,500 characters and exited with an error. Its key material appeared in terminal output, the issue comment and the saved run record. The same error text goes to notifications.



Found in the review of #25, which was merged as 329b84eae4bbdf472a67f1fa56151ab3cfa0c569. That was for #25, security: Fixed and committed a confirmed private-key leak:

> Fixed and committed a confirmed private-key leak.
> 
> Before the fix, a fake private key appeared in comments, notifications, terminal output and saved records. Those reports now hide the key, even when it is incomplete. All 80 available tests passed, with nine skipped.

## The factory said

Long private keys are now hidden when an agent fails, in the terminal, the issue comment, the saved record and notifications. I applied the same protection to other error messages that show only the end of some output, such as a failed check.

One side effect: if some output contains a key's opening line with no closing line, everything after it shows as "(hidden)", which can hide the rest of an error message.

It is built. It goes into `main` once it has passed the checks.

---

The pull request for it:

# Long private keys still leak when an agent fails (#31)

Long private keys are now hidden when an agent fails, in the terminal, the issue comment, the saved record and notifications. I applied the same protection to other error messages that show only the end of some output, such as a failed check.

One side effect: if some output contains a key's opening line with no closing line, everything after it shows as "(hidden)", which can hide the rest of an error message.

Closes #28.

## The factory said

**Not ready yet**, says review: Agent startup errors can still leak long private keys
