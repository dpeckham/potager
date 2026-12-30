I found no real problems. The change does what was asked: it cuts work from each dashboard load, and I saw nothing that loses data, widens access or breaks existing behaviour.

- **Tests:** the full run through `tests/run.py` had 308 tests, 0 failures and 7 skipped. The skips I saw in the output were because a sandbox wasn't available here.
- **Deciding what to start:** the factory still reads open and merged pull requests one after the other. Only the dashboard reads them at the same time.
- **Who is listened to:** asking GitHub about edits in batches applies the same trust rules, and the answers are cached on the same keys as before.
- **The merge-during-load trade-off:** the pull request describes it, and it only affects what is shown until the next look.
- **Not checked:** I didn't measure the load-time figures, and I didn't run the batched query against real GitHub, only the tests' fake `gh`.

{"problems": []}