# An unfinished key can let a pull request merge while waiting for a person (#27)

The new pattern in factory/core/basics.py hides everything after an unfinished key, including the WAITING marker appended by Run.stuck in factory/core/run.py. I reproduced this by asking for a change on a pull request and having the fix agent return an unfinished fake key without changing anything. The comment said it was waiting for a person, but the next scheduled job merged the unchanged pull request without a reply.



Found in the review of #25, which was merged as 329b84eae4bbdf472a67f1fa56151ab3cfa0c569. That was for #25, security: Fixed and committed a confirmed private-key leak:

> Fixed and committed a confirmed private-key leak.
> 
> Before the fix, a fake private key appeared in comments, notifications, terminal output and saved records. Those reports now hide the key, even when it is incomplete. All 80 available tests passed, with nine skipped.