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
   - The factory listens to everybody who can write to the repository, and to its own apps. Issues, pull requests and comments by anybody else are left alone, also
     by people who can only read or triage. Show the person who that is, because each of them can have code built and merged:
     `gh api --paginate repos/OWNER/NAME/collaborators --jq '.[] | select(.permissions.push) | .login'`.
     An account that a program uses counts as a person, so one that comments by itself should be a GitHub App, or not be able to write.
   - `merge` is how work lands: `"merge"`, or `"squash"` where the repository allows only that. `gh api repos/OWNER/NAME --jq '.allow_merge_commit, .allow_squash_merge'`
     says what it allows. The base branch can allow less: one that requires a linear history takes no merge commits, and
     `gh api repos/OWNER/NAME/rules/branches/BASE` shows the rules that a ruleset has for it.
   - `check` is the fast check, which every pull request has to pass: does it build, start and pass the quick tests? Not the whole suite. How much it does is for the
     person to say: only compiling or linting is fine to start with. It runs in a checkout of its own, from a clean
     environment, so go through the project's tool manager if it has one, as in `mise exec -- ...`.
   - `try` runs the product for a person. It should work with nothing started beforehand, and end with the product open. For a phone app, that means starting an
     emulator or simulator when no phone is connected, not only installing the app.
   - `full_check` is the whole test suite, and packaging the product if it is packaged, as in `make test && make package`. `release` gives the product to customers. Leave empty what doesn't exist. Nothing is released that
     `full_check` hasn't passed on.
   - `[phases]` names the project's own build and test scripts, if it has any, so that the dashboard can say where the time went.
   - `commit` under `[upstream]` is the commit you copied. An update needs it, to tell what the project changed.
4. **Give the factory its own identity.** Everything it does on GitHub, it does as a GitHub App, so it shows up as `NAME[bot]`. It never uses a person's
   login, and does nothing until this is in place. There are two, because GitHub lets nobody approve their own work: a **builder**, which opens pull requests, and
   an **approver**, which says what the gates found, approves and merges. The person does this once; the same apps can serve several projects.
   - **To make them,** run `.factory/factory apps`, with `--workflows` only if agents may change what is in `.github/workflows`. It waits for up to an hour, so run
     it in the background. It opens a page in the person's browser, where they press two buttons for each app: one makes it, one installs it, and they choose this
     repository only. If an organization owns the repository, the apps are made there, so whoever presses the buttons has to be allowed to manage its
     apps, as its owners are. The keys and client IDs then go where they belong by themselves. On a machine without a browser, forward the port it prints. Run it again
     if it was cut short. If that was while GitHub was making an app, that app has no key here, so they delete it on GitHub first. The keys go in the `.factory/local` of the folder you run it in, so if that is a worktree, move them to the clone the factory runs from.
   - **To use apps they have, or to make them by hand,** they need no webhook, and these repository permissions. By hand is under *Settings, Developer settings,
     GitHub Apps* on GitHub:

     | | Builder | Approver |
     |---|---|---|
     | *Contents*, *Issues*, *Pull requests* | read and write | read and write |
     | *Commit statuses* | read | read and write |
     | *Checks* | read | read |
     | *Actions* | read | no access |
     | *Workflows*, only if agents may change what is in `.github/workflows` | read and write | read and write |

     When an app that is installed already gets more permissions, its owner has to accept that on the installation's page. Until then it doesn't have them.
     They install both on this repository, with *Install App*.
   - Then they generate a private key for each, and move the files to `.factory/local/github-app.pem` and `.factory/local/github-approver.pem` with `chmod 600`. They
     never go in the chat or in git. To keep them elsewhere, `.factory/local/machine.toml` can say so: `[github]`, `private_key = "~/keys/builder.pem"` and
     `approver_key = "~/keys/approver.pem"`.
   - Put the apps' client IDs, which aren't secrets, in `factory.toml` as `client_id` and `approver` under `[github]`.
   - It works with only the builder, which then needs *Commit statuses* read and write. Nothing is approved then, so GitHub can't hold the factory to its gates.
   - **Protect the base branch,** if their plan has that for private repositories, and only when the factory has merged something: require a pull request with one
     approval, the status check `factory/check-pr` and any other gate, and branches that are up to date. Leave what `merge` names allowed, and require a linear history only with `"squash"`. Don't protect `factory/*` and
     `factory-records`, where it works. Ask first: people can't push to that branch directly any more either.
5. **Ask which agents to turn on.** Every one comes commented out in `factory.toml`, and the factory does nothing until some are on. Say in a few plain lines
   what each group there does, which fit this project, and what they cost: some start on a schedule and use the person's AI subscription without being asked. Turn on
   only what the person chooses, by taking the comment marks off its block, and set `tool` to what they have. None is a fine answer: they can turn them on later.
   **If they want `measure-it`, write probes** for the few numbers that matter most to this product: how fast it starts or does its main job, how big it is. A probe is any
   program in `.factory/probes` that prints numbers; `.factory/agents/measure-it/run` says how.
6. **Sort out what is there already.** The factory's agents are told only what is in `.factory`. They don't get the project's `AGENTS.md`, `CLAUDE.md`,
   skills, hooks or settings for a tool. Read those, and put the few lines that a builder can't do without in `.factory/agents/_shared/every-agent.md`.
   What must never be done goes under `[[deny]]` in `factory.toml`. An older factory or issue templates may still tell people's agents to work
   another way. Change what contradicts the factory, show the person, and leave the rest.
7. **Commit and push it** to the base branch, once they agree. The factory works from what is on GitHub, not from this folder.
8. **Sign in each tool** that an agent they turned on uses, for the factory only. Have the person do it, and never put a login in the chat or in git. The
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
9. **Run `.factory/factory check`** until it passes. It also shows whether the apps can sign in and have the permissions they need. It does what a build will do, without an agent, so it shows what this machine lacks. Agents and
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
   - Java looks for its temporary folder and the home folder where the sandbox hides them, whatever `TMPDIR` and `HOME` say, so name both in `JAVA_TOOL_OPTIONS`.
     Gradle also leaves a daemon behind, and Kotlin another. One that stays keeps the sandbox of the checkout that started it, and can't build in another, so turn both off.
     Name the two folders under `write` as well, although they are inside the cache: the factory makes the folders named there, and Java doesn't make its own.
     For an Android app, for example:
     ```toml
     [reach]
     write = ["{local}/cache", "{local}/cache/tmp", "{local}/cache/home"]

     [env]
     GRADLE_USER_HOME  = "{local}/cache/gradle"
     ANDROID_USER_HOME = "{local}/cache/android"
     JAVA_TOOL_OPTIONS = "'-Djava.io.tmpdir={local}/cache/tmp' '-Duser.home={local}/cache/home'"
     GRADLE_OPTS       = "-Dorg.gradle.daemon=false -Dorg.gradle.project.kotlin.compiler.execution.strategy=in-process"
     ```
     If the Android SDK is in the person's home folder, as Android Studio puts it, name it under `read` in `[reach]` and as `ANDROID_HOME` under `[env]`, with its full path.
     That differs between machines, so both go in `.factory/local/machine.toml`.

   Commit and push what you changed.
10. **If `measure-it` is on, run `.factory/factory run measure-it`**, so there is something to compare with.
11. Tell them, in a few lines, what you set up; which agents are on, which are off, and that `factory.toml` turns them on; how to ask for something, "say what you want, and tell me to submit it"; that `.factory/factory` starts it
    and keeps it going; and that `.factory/factory dashboard` shows what needs them, where everything is, and the numbers. If `review-changes` is on, ask whether anything should be
    reviewed before it is merged rather than afterwards, such as payments, logins or changes to a database. That is `before_merge` under `[agents.review-changes]`. Changes to
    `.factory` always are.

It needs `git` 2.38 or newer, `gh` (2.99 or newer, to attach pictures; put it in the project's `mise.toml` if it has one), `openssl`, `mise` and Python 3.11 or newer. mise gets Claude Code, Codex and Pi in the versions under `[tools]`. On Linux it also needs `bwrap` (the package is called bubblewrap). Windows isn't supported yet.

If a sandboxed command fails on a Mac and you can't find the folder it needs, `confine = false` under `[reach]` in `.factory/local/machine.toml` turns the
sandbox off for that machine. Agents can then reach everything the person can, so say so and let them decide.

## More than one machine

Each needs steps 8 and 9, its own clone, and both keys. Then start `.factory/factory` on it. They share the work without knowing about each other, and no two
do the same thing. What is only true of one machine is in its `.factory/local/machine.toml`:

```toml
name    = "mini"            # no two may have the same. Without it, the machine's own name
is      = ["mac", "arm"]    # what it is, for agents with `on` and issues with a label such as `on:arm`. The words are yours to choose
at_once = 2                 # how many builds and reviews at a time. 0 is for a machine that only checks and merges
```

**To check on both Intel and ARM before anything is merged,** give one gate to each kind. In `factory.toml`, turn on `[agents.check-pr]`, put `on = "arm"` under it, and add:

```toml
[agents.check-pr-intel]
about = "Runs the fast check on Intel"
when  = "pull"
on    = "intel"             # `check` here would be another command than the project's
```

While there is no such machine, pull requests wait for it, and the dashboard says so. Leave out `on` for whatever may run anywhere. If the base branch is
protected, add `factory/check-pr-intel` to the checks it requires.

## Updating

`.factory/factory updates` says whether there is a newer one, and what is new in it. It tells of releases only, unless `follow = "latest"` is under `[upstream]` in
`factory.toml`. When the person wants it:

1. Clone this repository again. You need three versions: the one they started from (the tag or commit in `[upstream]`), the project's `.factory` and
   skills, and the new one, which is the release or commit that `factory updates` names. If `commit` is empty, find the commit whose `factory/core` is closest to
   the project's `.factory/core`. Work on a branch of the project, not where the factory runs.
2. Bring in what is new and keep what the project changed. Apply the difference between the two versions of `factory/` to `.factory`, and that of `skills/` to the
   project's skills. In `factory.toml`, the agents that are on conflict, because they come commented out: make the same change in their blocks by hand.
   Agents that are on stay on, also where the new `factory.toml` has them off. New ones stay off unless the person wants them. If the new version now does
   the same thing itself, drop the project's.
3. Older versions pushed straight to the base branch, with one app. From 0.4 everything goes through a pull request, so do step 4 again for the second app
   and the new permissions, and take the builder off the list of who may push to the base branch.
4. The agents that come with the factory got new names after 0.4.0. The old ones go on working, so ask the person whether to change them. If so, rename the folder in
   `.factory/agents` and the `[agents.NAME]` in `factory.toml` together, `agent` in a `trial.toml` that is still running, and `factory/gate` among the checks that a
   protected branch requires, or nothing can be merged. Do it while no pull request is open. What the dashboard counts for each agent starts again.

   | Old | New | Old | New |
   |---|---|---|---|
   | `build` | `build-feature` | `packaging` | gone: see below |
   | `gate` | `check-pr` | `tidy` | `tidy-up` |
   | `fix` | `revise-pr` | `style` | `keep-it-on-brand` |
   | `merge` | `merge-pr` | `measure` | `measure-it` |
   | `review` | `review-changes` | `performance` | `speed-it-up` |
   | `guard` | `revert-broken-main` | `improver` | `conduct-factory-retrospective` |
   | `tests` | `run-all-tests` | `trial` | `run-factory-trial` |
   | `security` | `find-security-holes` | `judge` | gone: see below |
   | `docs` | `update-docs` | `lookback` | `conduct-factory-retrospective` |

   `fix-bug` is new. Without it, the builder goes on taking bugs too. `packaging` is no longer part of the factory: put the command that packages the product in
   `full_check`, where a script runs it, and take the agent out if the person agrees.

   `improver`, `judge` and `lookback` are now one agent, which changes nothing: it files an issue with what it suggests, and the person decides. A trial is judged by its
   numbers, in `run-factory-trial`. Take `improver` and `judge` out, and give `lookback` the new settings and folder. A trial that is running goes on.

   If there is a `docs/style-guide/AGENTS.md`, it is now called `STYLE_RULES.md`, which is where the builder looks. Rename it, and what links to it, in a pull request of
   its own: a change can't be to both the factory and the product.
5. Read what changed in `DESIGN.md` and in this file too, for what a person has to do, and tell them.
6. Under `[upstream]`, set `version` to the one in the new `factory.toml`, and `commit` to the full hash of what you brought in. Then run
   `.factory/factory agents --names` on the branch, which reads the new settings and needs no keys. Show the person what gets better, and open a pull request
   when they agree. `.factory/factory check` is no test of the update: it checks the base branch, and needs the keys.
7. Once it is merged, a factory that runs brings it in and reloads itself when its running jobs are done. That works only where its clone is on the base branch, without
   changes of its own. With more than one machine, stop the factory on all of them before the merge, and pull on each before you start it again: an old version may
   not see what a new one is doing, and start the same job.

## Giving back

When a person asks you to send their improvements back to the factory:

1. Clone the repository that `[upstream]` names, and compare the project's `.factory` and skills with the version it started from.
2. Pick what would help any project. Leave out what is about this one: its settings, its probes, its own agents. The trials in `.factory/trials/done` say
   what was proven, and by how much.
3. Make the change in the factory's own words. Nothing from the project goes with it: no code, names, issues or numbers that would tell others about it.
4. Run `python3 -m unittest discover tests`. Show the person what you will send, and open the pull request when they agree. Say what gets better and how
   they know.
