# Requests for human help can still publish private keys (#29)

In factory/core/run.py, Run.done uses `Needs a person:\W*(.+)` to extract a request. When a private key immediately follows the colon, `\W*` consumes the opening dashes, so the redactor no longer recognizes the key. I ran the security agent with `Needs a person: ` followed by a complete fake RSA key and confirmed that its body appeared in the newly created GitHub issue. The same extracted text is sent to the notifier.



Found in the review of #25, which was merged as 329b84eae4bbdf472a67f1fa56151ab3cfa0c569. That was for #25, security: Fixed and committed a confirmed private-key leak:

> Fixed and committed a confirmed private-key leak.
> 
> Before the fix, a fake private key appeared in comments, notifications, terminal output and saved records. Those reports now hide the key, even when it is incomplete. All 80 available tests passed, with nine skipped.