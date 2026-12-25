# Long private keys still leak when an agent fails (#28)

In factory/core/work.py, Work.agent takes the last 1,500 characters of a failed agent's answer or log before redaction. This removes the BEGIN header that the new pattern needs. I ran a fake agent that returned a complete RSA private key longer than 1,500 characters and exited with an error. Its key material appeared in terminal output, the issue comment and the saved run record. The same error text goes to notifications.



Found in the review of #25, which was merged as 329b84eae4bbdf472a67f1fa56151ab3cfa0c569. That was for #25, security: Fixed and committed a confirmed private-key leak:

> Fixed and committed a confirmed private-key leak.
> 
> Before the fix, a fake private key appeared in comments, notifications, terminal output and saved records. Those reports now hide the key, even when it is incomplete. All 80 available tests passed, with nine skipped.