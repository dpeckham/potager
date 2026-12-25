# What the factory did

days/<day>/         the last 30 days, in full: runs.jsonl, numbers.jsonl, and a folder for each run with what the agent was told and answered
averages/day/       one average a day for every number, for the last 3 months
averages/week/      one average a week, for the last 12 months
kept/               the few older lines still needed: the last release's numbers, and where each agent last looked

It doesn't grow for ever. What is older than that is taken out, and each month the branch starts a new history.

`factory dashboard` draws it.
