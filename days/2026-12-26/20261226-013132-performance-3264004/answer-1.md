I changed nothing and committed nothing: the growth in core code comes from features and safety fixes, and I found nothing worth cutting.

The count is right: core went from 2408 to 2732 non-blank lines, 324 more. All of that was already there when I last looked; the two pieces of work since then only touched the style guide.

| Where it grew | Lines added | What the changes I read there do |
|---|---|---|
| `loop.py` | 105 | Reloads the factory when it changes, and handles "Run now" |
| `dashboard.py` | 69 | Shows schedules and the "Run now" button |
| `flow.py` | 45 | Listens only to the owner and the factory's own apps, and requires review for factory changes |
| `commands.py` | 36 | Requires all the tests to pass before a release, and allows the optional style agent |
| `records.py` | 31 | Tracks which test passes count, and hides secrets |
| Other core files | 38 | Smaller changes, including more secret hiding and limits on which files a change may touch |

A search for unused functions, names and imports in core turned up nothing to remove (its one hit, `log_message`, is needed by the web server). I could lower the number by squeezing lines together or moving code out of the folder that gets counted, but that wouldn't make the product any smaller or simpler. I didn't run the tests, since no code changed.

You won't notice any difference. The size figure will still show as worse than the last release, and I've assumed you would rather keep the new features and protections than have a smaller number.