**Not ready yet**, says review: Agent startup errors can still leak long private keys



Agent startup errors can still leak long private keys

factory/tools/_tool.py:43 still takes the last 1,500 characters of a failed mise command's stderr before saving it as the agent's answer. This removes the key's opening line before the new redaction runs. I reproduced this with a fake mise that printed a long RSA private key and exited with an error. Key material appeared in the terminal, issue comment, saved record and notification. The ordinary agent answer, log and failed-check cases passed. All 81 available tests passed, with nine skipped. The remaining fix requires changing a file outside this pull request.

---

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