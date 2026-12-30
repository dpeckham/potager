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
   - The factory listens to everybody who can write to the repository, and to the apps of their factories. Issues, pull requests and comments by anybody else are left alone, also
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
4. **Give the person's factory its own identity.** Everything it does on GitHub, it does as GitHub Apps of the person who runs it, so it shows up as `NAME[bot]`, and GitHub
   shows whose factory did what. It never uses a person's login, and does nothing until this is in place. There are two, because GitHub lets nobody approve their own work: a
   **builder**, which opens pull requests, and an **approver**, which says what the gates found, approves and merges. A person makes them once, for every repository they work on.
   Their names and keys are in `.factory/local`, never in git.
   - **If they have apps already,** for a project in another folder on this machine, run `.factory/factory apps --from FOLDER`. It copies the names and the keys.
   - **To make them,** run `.factory/factory apps`, with `--workflows` only if agents may change what is in `.github/workflows`. It waits for up to an hour, so run
     it in the background. It opens a page in the person's browser, where they press two buttons for each app: one makes it, one installs it, and they choose this
     repository only. On a machine without a browser, forward the port it prints. Run it again if it was cut short. If that was while GitHub was making an app, that app has no
     key here, so they delete it on GitHub first. The keys go in the `.factory/local` of the folder you run it in, so if that is a worktree, move them and `machine.toml` to the
     clone the factory runs from.
   - **If the repository is somebody else's,** its owner has to install both apps, or in an organization somebody who may manage its apps. The page shows the address to send
     them for each, and so does `.factory/factory check` for as long as one is missing. They choose *Only select repositories*. Installing an app lets it write to the repository, whatever becomes
     of the person's own access. Tell them that, and what to do
     when the person leaves: uninstall both, and run `git push origin --delete refs/factory-apps/NAME` for each. Do both at once:
     until the refs are gone, what the apps wrote before can count again if the person makes them private, and be built at the cost of others.
   - **The apps have to be public** for that, as the ones that `factory apps` makes are. Everybody can then see their names, descriptions and homepages, and others can install
     them, which gives nobody access to anything of the person's. For a person's own repositories private ones will do,
     also when others run a factory there. An app is made public in its settings on GitHub, under
     *Advanced*. Look at its homepage before that: older factories put the address of the project there.
   - **To make them by hand,** they need no webhook, and these repository permissions. It is under *Settings, Developer settings,
     GitHub Apps* on GitHub:

     | | Builder | Approver |
     |---|---|---|
     | *Contents*, *Issues*, *Pull requests* | read and write | read and write |
     | *Commit statuses* | read | read and write |
     | *Checks* | read | read |
     | *Actions* | read | no access |
     | *Workflows*, only if agents may change what is in `.github/workflows` | read and write | read and write |

     When an app that is installed already gets more permissions, its owner has to accept that on the installation's page. Until then it doesn't have them.
     A newer factory can need more. When an app lacks a permission, the factory that runs warns where it runs, on the dashboard and with `notify`, with the pages
     to do both on, and goes on.
     Both are installed on this repository, with *Install App*.
   - Then they generate a private key for each, and move the files to `.factory/local/github-app.pem` and `.factory/local/github-approver.pem` with `chmod 600`. They
     never go in the chat or in git. To keep them elsewhere, `.factory/local/machine.toml` can say so: `[github]`, `private_key = "~/keys/builder.pem"` and
     `approver_key = "~/keys/approver.pem"`.
   - Put the apps' client IDs in `.factory/local/machine.toml` as well, as `client_id` and `approver` under `[github]`. They aren't secrets, but they are the person's, and `factory.toml` is everybody's.
   - It works with only the builder, which then needs *Commit statuses* read and write. Nothing is approved then, so GitHub can't hold the factory to its gates.
   - **Protect the base branch,** if their plan has that for private repositories, and only when the factory has merged something: require a pull request with one
     approval, the status check `factory/check-pr` from any source and any other gate, and branches that are up to date. Leave what `merge` names allowed, and require a linear history only with `"squash"`. Don't protect `factory/*` and
     `factory-records`, where it works. Ask first: people can't push to that branch directly any more either. Whoever runs a factory has both its apps, so this holds the
     factory to its gates, and isn't a second person's yes. If the owner wants that, they require an approval from a code owner too.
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

It needs `git` 2.38 or newer, `gh` (2.94 or newer, which can tell what blocks an issue, and 2.99 or newer to attach pictures; put it in the project's `mise.toml` if it has one), `openssl`, `mise` and Python 3.11 or newer. mise gets Claude Code, Codex and Pi in the versions under `[tools]`. On Linux it also needs `bwrap` (the package is called bubblewrap). Windows isn't supported yet.

If a sandboxed command fails on a Mac and you can't find the folder it needs, `confine = false` under `[reach]` in `.factory/local/machine.toml` turns the
sandbox off for that machine. Agents can then reach everything the person can, so say so and let them decide.

## Joining a project that has the factory

For a person who can write to a repository where `.factory` is already, and wants to run it on their own machine, with their own apps and subscription:

1. **Clone it,** and leave the clone on the base branch: the factory works from there, and keeps it up to date.
2. **Do step 4** for their own apps. The owner of the repository installs them.
3. **Ask whose requests it may build,** because that uses the person's own AI subscription. Without a setting it is only theirs: what they asked for, and what the factory found by itself
   and nobody asked for. In `.factory/local/machine.toml`, above every `[table]`:
   ```toml
   builds_for = "anyone"   # or "me", which is how it is without this line
   ```
   This is for building and for repairs. Everybody whose factory runs shares the checks, the reviews, the merges and what runs on a schedule. Where one of those uses an agent, it is on
   the subscription of whoever's factory gets there first. `.factory/factory run build-feature NUMBER` builds one issue of somebody else's.
   **Ask which agents may run on their machine too.** What `factory.toml` turns on runs on any machine, unless its `machine.toml` says otherwise:
   ```toml
   [agents]
   update-docs = false      # left to the machines of others
   ```
   Or all are off but the ones named, so that one the project adds later doesn't use their subscription either:
   ```toml
   [agents]
   "*"           = false
   build-feature = true
   fix-bug       = true
   revise-pr     = true
   check-pr      = true
   merge-pr      = true
   ```
   Off means "not on this machine", and not "not needed": a pull request still waits for a check that is off here, which another machine
   then does, unless the build passed the same one already. The dashboard says so when none does it.
   It can't turn on what `factory.toml` leaves off. A person can still run any agent by hand, with `.factory/factory run NAME` or **Run now**.
   When the project gives an agent another name, the old one here stops nothing any more. `.factory/factory check` says so. The second way doesn't have that problem.
   **An agent can use another tool or model on their machine,** such as when they have no login for the one that the project chose:
   ```toml
   [agents]
   review-changes = { tool = "claude" }   # also `model` and `effort`
   ```
   The agent is on then. With another tool, the project's `model` and `effort` for it don't count here, because they were for the first one. `recheck = { tool = "claude" }` in there
   changes who looks at what a reviewer repaired. Nothing else about an agent can differ between machines, and this one then does no trials of it. If the reviewer becomes the same
   tool as the builder, say so: a second tool finds what the first one doesn't.
4. **Do steps 8 and 9.** If the person runs another factory on this machine, give this one its own page, as `port = 8701` under `[dashboard]` in `machine.toml`.
5. **Look at what waits already,** with `.factory/factory status`, before you start it with `.factory/factory`: it begins at once.

The factories find each other by themselves. Each says in the repository which apps it works as, and the others listen to an app for as long as its owner can write there.

## More than one machine

This is for several machines of one person. Each needs steps 8 and 9, its own clone, and both keys with the apps' client IDs. Then start `.factory/factory` on it. They share the work without knowing about each other, and no two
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
`factory.toml`.

The dashboard says so too, and there the person can press **Update** at the machine where their factory runs.

To do it for them, **run `.factory/factory updates --apply`** on that machine. It shows what is new, and the notes of the releases say what the person has to
do, so tell them that first. Then it files an issue for exactly that version, and brings it in as a pull request that is checked and reviewed like any change to the factory. What the project
changed stays. Where git can't keep both, the agent that builds does, and if that can't either, it asks on the issue. With more than one machine, step 8 below comes before the merge.
A setting that is new under `[upstream]` isn't added, because that section is the project's: the notes of the release say if one matters.
It needs an agent that builds to be on, `commit` under `[upstream]`, and a machine that can read the repository named there.

To have it done without a click, turn on `update-factory`. It has a `follow` of its own, and leaves every version whose releases have notes to the person. A release's notes are the
text of its annotated tag below the first line, and are for what a person has to do.

A copy from before `--apply` existed is updated by hand once, and so is one without an agent that builds:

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
5. The apps used to be the project's, named in `factory.toml`, and now they are the person's. Take `[github]` out of `factory.toml`, and put its `client_id` and `approver` in
   `.factory/local/machine.toml` on each of the person's machines. The factory doesn't start without them, and says what to put there.
   **A factory now builds and repairs only what the person who runs it asked for.** Where one is for a whole team, put `builds_for = "anyone"` at the top of its `machine.toml`. The
   dashboard says when something waits for this. Update every machine before a second person starts one: an older factory doesn't know the apps of others, and can take over their branches.
6. Read what changed in `DESIGN.md` and in this file too, for what a person has to do, and tell them.
7. Under `[upstream]`, set `version` to the one in the new `factory.toml`, and `commit` to the full hash of what you brought in. Then run
   `.factory/factory agents --names` on the branch, which reads the new settings and needs no keys. Show the person what gets better, and open a pull request
   when they agree. `.factory/factory check` is no test of the update: it checks the base branch, and needs the keys.
8. Once it is merged, a factory that runs brings it in and reloads itself when its running jobs are done. That works only where its clone is on the base branch, without
   changes of its own. Elsewhere the old one goes on, and says so where it runs and on the dashboard. With more than one machine, stop the factory on all of them before the merge, and pull on each before you start it again: an old version may
   not see what a new one is doing, and start the same job.

## Giving back

When a person asks you to send their improvements back to the factory:

1. Clone the repository that `[upstream]` names, and compare the project's `.factory` and skills with the version it started from.
2. Pick what would help any project. Leave out what is about this one: its settings, its probes, its own agents. The trials in `.factory/trials/done` say
   what was proven, and by how much.
3. Make the change in the factory's own words. Nothing from the project goes with it: no code, names, issues or numbers that would tell others about it.
4. Run `python3 tests/run.py`. Show the person what you will send, and open the pull request when they agree. Say what gets better and how
   they know.
