You are in a checkout of `main`. This is the first time you look at it.

Change no files. End your answer with only this JSON, a script does the rest:
[{"trial": "name", "decision": "promote, drop or wait", "why": "one or two plain sentences"}]

A trial can be promoted only when its evidence says PROVEN. That means the difference would be luck less than one time in twenty, however
often anybody looked.

## check-runs-the-suite

A build is faster if the builder runs only the tests for what it changed. The whole suite takes over four minutes, and the check runs it again right after the builder, so most builds wait for it twice.

It should lower `seconds` of the agent `build`. Better on 1 jobs, worse on 0. Evidence: not yet (1; 20 is needed).

| Job | seconds now | seconds in the trial | Right first time, now and in the trial |
|---|---|---|---|
| #9 Add generalized `style` agent (bootstrap style guide or audit conformance) | 2270 | 370 | yes, yes |