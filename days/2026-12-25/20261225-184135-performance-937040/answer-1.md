I changed nothing: the 25 extra lines in the factory's core are worth keeping.

| Where the lines came from | Lines |
|---|---|
| Keeping passwords and private keys out of reports, messages and records | 14 |
| The optional style agent | 10 |
| A tidy-up that put the rule for where agents may run in one place | 1 |

I found nothing unused to delete in the core. Getting the number back down would mean squeezing code onto fewer lines, moving it where it isn't counted, or removing protection or features. The first two would only improve the score, and the third would take away things you have. The increase is about 1%, just above the 20 lines the measure ignores as noise.

You will notice no difference, and there is nothing new to commit. I assumed you would rather keep the secret protection and the style agent than have the old line count back. I didn't rerun the tests, since no code changed.