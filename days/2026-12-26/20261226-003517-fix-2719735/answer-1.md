I've committed the four fixes and I'm writing up the result now.

Cleanup can no longer change your project through a linked or damaged copy of GitHub, it keeps folders that only look like logs, and it doesn't read through a linked runs folder. `factory status` now lists running jobs instead of crashing. The quick tests and the cleanup, job and workflow tests pass, with four skipped on this Linux machine; one workflow test failed once, then passed in the later runs.

I assumed that if the factory's copy of GitHub is linked or damaged, jobs should stop and ask you to remove it, rather than replacing it on their own; after you remove it, it is made again.