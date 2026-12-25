I changed nothing, because the 24 extra lines are doing work people asked for.

- **Size:** the core went from 2408 to 2432 lines, a rise of about 1% where the measure allows 20 lines of noise.
- **Cause:** 10 lines came with the optional `style` agent, and the other 14 with fixes that stop private keys from being published.
- **Why it stays:** removing or squeezing that code to get the number back would risk those protections or make them harder to read, for very little gain.
- **Tests:** they pass, with 93 run and 5 skipped.

You won't notice any difference: the product is slightly bigger because it now has the optional style check and hides private keys in more places. I assumed you would rather keep both than have the smaller size back.