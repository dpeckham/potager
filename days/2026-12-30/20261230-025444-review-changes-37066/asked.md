# Let one caretaker look after several repositories (#141)

## Problem
To enforce one policy across ten repos, you have to maintain ten copies of the same caretaker.

## Solution
Define the caretaker once. Wherever you start `factory`, it runs the caretaker separately for each listed repo. Omit `repo` or use `repo = []` to work on the current repo.

## Example
```toml
[agents.policy-x]
about = "Check that the README names a support team"
when = "1d"
tool = "codex"
repo = ["acme/checkout", "acme/mobile"]
```