I changed nothing: I found no speed or size problem where a fix would make a clear enough difference.

- **Size:** the core has grown, from 2,408 lines at the last release to 2,732 when it was last recorded, and it is 4,333 now. The changes since then add features, and a quick search for unused functions and imports turned up nothing to delete. Shrinking it would mean removing features or squeezing code into fewer lines, and neither is worth it.
- **Startup:** the help command takes about 145–160 ms. Saving compiled Python would cut that to about 100 ms, but it means writing extra files into your project and risking stale ones. I don't think 60 ms is worth that.
- **Quick tests:** they take about 11–15 seconds, mostly in a few end-to-end checks. Saving compiled Python didn't make them any faster.

You won't notice any difference, because the product is as it was. I assumed you wouldn't want extra files in your project for a saving of less than a tenth of a second when a command starts.