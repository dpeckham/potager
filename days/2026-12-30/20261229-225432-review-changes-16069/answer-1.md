I found no problems. The change does what was asked, and I saw nothing in it that would lose data, let anyone in or break what people rely on.

- **Product code:** the diff to `.factory/core` is identical to the diff to `factory/core` between upstream commits `abb0fa5` and `4a9809d`. Both commits are in this repository.
- **This project's own changes:** `.factory` differs from the upstream `factory/` folder in the same files, by the same line counts, as it did before the update.
- **Settings:** the only change to `factory.toml` is the recorded upstream commit.
- **Compile:** `.factory/core` compiles.
- **`gh` version:** the new code needs `gh` 2.94 or newer. The project pins 2.108.0, which is also what is installed here.

I didn't run the factory itself, because this checkout has no GitHub App or login set up. So I haven't checked the new issue-status and "blocked by" queries against real GitHub.

{"problems": []}