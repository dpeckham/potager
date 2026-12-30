The change does what was asked, and I found no real problem that could lose data, let anyone in or break what people rely on. I changed nothing.

**What I checked:**
- **Starting an issue:** both the scheduler and `build` itself refuse blocked and draft issues, including `factory:urgent` ones. Repairs to open pull requests don't go through these checks, so they carry on.
- **Unreadable status:** no issue is started. A build that fails this check just before starting posts no comment on the issue, so it can start again later.
- **Blocker data:** real `gh` 2.108.0, pointed at a local stand-in for GitHub, returns the `blockedBy` shape the code and the test stand-in assume.
- **Tests:** the slow suite ran 254 tests with 0 failures. 7 were skipped because no nested sandbox was available. I didn't run the fast suite.

**Not checked:** I couldn't reach the real GitHub because `gh` isn't logged in here. Whether the factory's GitHub App can read the "Draft" status is therefore still untested. The change's own note already asks for that check with a test issue.

{"problems": []}