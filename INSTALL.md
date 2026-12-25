# Installing the factory

This is for the agent a person asks: *"Install the factory from <this repository's address>."* You are in their project. Do the work
yourself, find out what you can, and ask only for what only they have.

The project gets its own copy, and it is theirs to change. Put nothing outside the project.

1. **Get it.** Clone this repository into a temporary folder. If they named a branch, use that one.
2. **Copy it.** `factory/` becomes `.factory/` at the project's root, with its `LICENSE`: the factory is MIT licensed, and the notice stays with every
   copy. Each folder in `skills/` goes to `.agents/skills/`. Where a tool in use here looks elsewhere, link to that copy, as in
   `.claude/skills/submit -> ../../.agents/skills/submit`.
3. **Fill in `.factory/factory.toml`.**
   - `base` is the branch work lands in. The project's remote `origin` must be on GitHub. In a fork, that is the fork: the factory never
     touches the project it was forked from. GitHub turns issues off in a new fork, and the factory takes its work from them, so have the person turn them on
     under *Settings, General, Features*, or with `gh repo edit OWNER/FORK --enable-issues`.
   - `check` is the fast check: does it build, start and pass the quick tests? Not the whole suite. It runs in a checkout of its own, from a clean
     environment, so go through the project's tool manager if it has one, as in `mise exec -- ...`.
   - `try` runs the product for a person.
   - `full_check` is the whole test suite, `release` gives the product to customers. Leave empty what doesn't exist.
   - `[phases]` names the project's own build and test scripts, if it has any, so that the dashboard can say where the time went.
   - `commit` under `[upstream]` is the commit you copied. An update needs it, to tell what the project changed.
4. **Give the factory its own identity.** Everything it does on GitHub, it does as a GitHub App, so it shows up as `NAME[bot]`. It never uses a person's
   login, and does nothing until this is in place. The person does this once; the same app can serve several projects:
   - On GitHub, under *Settings, Developer settings, GitHub Apps*, they make a new app. No webhook. Repository permissions, read and write: *Contents*,
     *Issues*, *Pull requests*, and *Workflows* if agents may change what is in `.github/workflows`.
   - They install it on this repository only, with *Install App*. If the base branch is protected, the app has to be allowed to push to it.
   - They generate a private key, and move the file to `.factory/local/github-app.pem` with `chmod 600`. It never goes in the chat or in git. To keep
     it elsewhere, `.factory/local/machine.toml` can say so: `[github]` and `private_key = "~/keys/factory.pem"`.
   - Put the app's client ID, which isn't a secret, in `factory.toml` as `client_id` under `[github]`.
5. **Look through `.factory/agents`.** Each folder is an agent, with its settings under `[agents.NAME]` in `factory.toml`. Delete the ones that make
   no sense here, in both places, and set `tool` to what they have. **Write probes** for the few numbers that matter most to this product: how fast it starts or does its main job, how big it is. A probe is any
   program in `.factory/probes` that prints numbers; `.factory/agents/measure/run` says how.
6. **Sort out what is there already.** The factory's agents are told only what is in `.factory`. They don't get the project's `AGENTS.md`, `CLAUDE.md`,
   skills, hooks or settings for a tool. Read those, and put the few lines that a builder can't do without in `.factory/agents/_shared/every-agent.md`.
   What must never be done goes under `[[deny]]` in `factory.toml`. An older factory or issue templates may still tell people's agents to work
   another way. Change what contradicts the factory, show the person, and leave the rest.
7. **Commit and push it** to the base branch, once they agree. The factory works from what is on GitHub, not from this folder.
8. **Sign in each tool** that an agent uses, for the factory only. Have the person do it, and never put a login in the chat or in git. The
   factory can't see their own login.
   - Claude: they run `mise exec claude -- claude setup-token`, then put what it prints in `.factory/local/machine.toml`:
     ```toml
     [claude]
     env = { CLAUDE_CODE_OAUTH_TOKEN = "..." }
     ```
   - Codex: they run `mkdir -p .factory/local/logins/codex && CODEX_HOME="$PWD/.factory/local/logins/codex" mise exec codex -- codex login`.
   - Pi: they run `mkdir -p .factory/local/logins/pi && PI_CODING_AGENT_DIR="$PWD/.factory/local/logins/pi" mise exec pi -- pi`, then `/login`. Or they put the
     provider's key in `.factory/local/machine.toml`, as for Claude: `[pi]` and `env = { OPENROUTER_API_KEY = "..." }`. Pi works with many providers,
     so give the agent one, as in `model = "openrouter/some/model"`.
9. **Run `.factory/factory check`** until it passes. It also shows whether the app can sign in. It does what a build will do, without an agent, so it shows what this machine lacks. Agents and
   checks can reach only their own checkout. If a build needs a folder outside it, such as a compiler's cache, add it under `[reach]`. Start
   with none and add only what fails, never a folder with logins in it. Give a tool a cache of its own, not the person's: an agent that can write in that
   one can change what the person's own builds run. For Cargo, for example:
   ```toml
   [reach]
   write = ["{local}/cache"]

   [env]
   CARGO_HOME = "{local}/cache/cargo"
   ```
   In a Mac's sandbox some default folders can't be reached, so under `[env]`:
   - Clang and Swift need `CLANG_MODULE_CACHE_PATH`, such as `"{local}/cache/clang"`, and `SDKROOT`, which is what `xcrun --show-sdk-path` prints. That one
     differs between machines, so it goes under `[env]` in `.factory/local/machine.toml`.
   - Cargo needs `XDG_CONFIG_HOME`, such as `"{local}/cache/config"`, because it reads git's settings there.

   Commit and push what you changed.
10. **Run `.factory/factory run measure`**, so there is something to compare with.
11. Tell them, in a few lines, what you set up; how to ask for something, "say what you want, and tell me to submit it"; that `.factory/factory` starts it
    and keeps it going; and that `.factory/factory dashboard` shows the numbers.

It needs `git`, `gh`, `openssl`, `mise` and Python 3.11 or newer. mise gets Claude Code, Codex and Pi in the versions under `[tools]`. On Linux it also needs `bwrap` (the package is called bubblewrap). Windows isn't supported yet.

If a sandboxed command fails on a Mac and you can't find the folder it needs, `confine = false` under `[reach]` in `.factory/local/machine.toml` turns the
sandbox off for that machine. Agents can then reach everything the person can, so say so and let them decide.

## Updating

`.factory/factory updates` says whether there is a newer one. When the person wants it:

1. Clone this repository again. You need three versions: the one they started from (the tag or commit in `[upstream]`), the project's `.factory` and
   skills, and the new one.
2. Bring in what is new and keep what the project changed. If the new version now does the same thing itself, drop the project's.
3. Set `version` and `commit`, run `.factory/factory check`, show the person what gets better, and commit when they agree.

## Giving back

When a person asks you to send their improvements back to the factory:

1. Clone the repository that `[upstream]` names, and compare the project's `.factory` and skills with the version it started from.
2. Pick what would help any project. Leave out what is about this one: its settings, its probes, its own agents. The trials in `.factory/trials/done` say
   what was proven, and by how much.
3. Make the change in the factory's own words. Nothing from the project goes with it: no code, names, issues or numbers that would tell others about it.
4. Run `python3 -m unittest discover tests`. Show the person what you will send, and open the pull request when they agree. Say what gets better and how
   they know.
