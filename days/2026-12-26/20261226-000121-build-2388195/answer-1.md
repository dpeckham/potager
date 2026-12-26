Each tests agent now runs the long tests for itself, so a pass on one kind of machine no longer makes the other skip them. `factory release` now needs a pass for every tests agent. If one is for a different kind of machine, it releases nothing and tells you to run `factory release VERSION` on that kind, which runs the tests there first. The fast tests and the related long tests pass; I didn't run the whole long suite.

Choices you might want to change:
- **Agents not limited to a kind of machine:** two of these now each run the tests on the same new work, rather than sharing one result.
- **Earlier results:** passes recorded before this change don't count for agents limited to a kind of machine, or for extra tests agents, so those tests may run once more.