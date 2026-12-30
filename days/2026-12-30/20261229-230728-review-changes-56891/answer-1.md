I found no problems, so the change is fine to merge. I changed and committed nothing.

**It does what was asked:**
- The warning names the app, the permission and read or write, with links for adding and accepting it.
- It is printed where the factory runs, shown on the dashboard under what needs you, and sent with `notify`.
- The factory keeps going. It compares again at start and after a reload, and the warning clears once the permission is accepted.
- It doesn't report missing permissions when GitHub can't be reached.

**Harm:** I found no way for it to lose data or let anyone in. One behaviour change to know about: a missing permission no longer stops the factory from starting or from beginning an update. `factory check` still fails on it.

**Tests run:** the new permission tests, the app, check and start tests in `test_factory.py`, the update, style and app tests, and the fast tests all passed. Three tests were skipped. I didn't run the whole slow suite, and didn't open the dashboard in a browser.

{"problems": []}