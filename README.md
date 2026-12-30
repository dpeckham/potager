# What the factory did

days/<day>/         the last 30 days, in full: runs.jsonl, numbers.jsonl, passed.jsonl, and a folder for each run with what the agent was told and answered,
and the pictures it made
averages/day/       one average a day for every number, for the last 3 months
averages/week/      one average a week, for the last 12 months
kept/               the few older lines still needed: the last release's numbers, where each agent last looked,
and each tests agent's and release's last pass of all the tests

It doesn't grow for ever. What is older than that is taken out, and each month the branch starts a new history.

`factory dashboard` draws it.
