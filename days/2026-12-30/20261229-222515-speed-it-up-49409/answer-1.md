I changed nothing: I found no speed-up big enough to be worth making.

- **Size:** the code on this machine grew from 4333 to 4460 lines. That comes with the two changes since my last look: waiting for draft or blocked issues, and a faster dashboard. Trimming it would not make anything faster. I didn't break down the other, older increase reported for factory1.
- **Speed:** the help command starts in about 0.16 seconds, and the quick tests take under 15 seconds on a busy machine.
- **Left alone:** the text status command could probably show up a little sooner by asking GitHub for two things at once. I couldn't time that against the real GitHub, so I didn't count it as a clear win.

You won't notice any difference. I assumed you want to keep both new features as they are, even though they make the product somewhat larger.