# Installing the potager

This is for the agent a person asks: *"Install the potager from <this repository's address>."* You are in their project. Do the work
yourself, find out what you can, and ask only for what only they have.

The project gets its own copy, and it is theirs to change. Put nothing outside the project.

1. **Get it.** Clone this repository into a temporary folder. If they named a branch, use that one.
2. **Copy it.** `potager/` becomes `.potager/` at the project's root, with its `LICENSE`: the potager is MIT licensed, and the notice stays with every
   copy. Each folder in `skills/` goes to `.agents/skills/`. Where a tool in use here looks elsewhere, link to that copy, as in
   `.claude/skills/submit -> ../../.agents/skills/submit`.
   Append the short reminder in `.agents/skills/submit/reminder.md` to the project's root `AGENTS.md`, creating it if needed.
   Do the same for `CLAUDE.md` if it exists or the project uses Claude. Keep the project's instructions and links intact. Skip a file that already points to the submit skill.
3. **Fill in `.potager/potager.toml`.**
   - `base` is the branch work lands in. The project's remote `origin` must be on GitHub. In a fork, that is the fork: the potager never
     touches the project it was forked from. GitHub turns issues off in a new fork, and the potager takes its work from them, so have the person turn them on
     under *Settings, General, Features*, or with `gh repo edit OWNER/FORK --enable-issues`.
   - The potager listens to everybody who can write to the repository, and to the apps of their potagers. Issues, pull requests and comments by anybody else are left alone, also
     by people who can only read or triage. Show the person who that is, because each of them can have code built and merged:
     `gh api --paginate repos/OWNER/NAME/collaborators --jq '.[] | select(.permissions.push) | .login'`.
     An account that a program uses counts as a person, so one that comments by itself should be a GitHub App, or not be able to write.
   - With an existing backlog, recommend opting in before turning workers on. The commented `[issues]` and `[pull_requests]` blocks let the team choose
     independently. Use `potager:go` to select work and `potager:hold` to pause it, or names the team already uses. Omit `require_label` where the team
     wants all eligible work taken up. Only issues have a default hold label. Leave `merge-pr` off if they merge by hand.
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
4. **Give the person's potager its own identity.** Everything it does on GitHub, it does as GitHub Apps of the person who runs it, so it shows up as `NAME[bot]`, and GitHub
   shows whose potager did what. It never uses a person's login, and does nothing until this is in place. There are two, because GitHub lets nobody approve their own work: a
   **builder**, which opens pull requests, and an **approver**, which says what the gates found, approves and merges. A person makes them once, for every repository they work on.
   Their names and keys are in `.potager/local`, never in git.
   - **If they have apps already,** for a project in another folder on this machine, run `.potager/potager apps --from FOLDER`. It copies the names and the keys.
   - **To make them,** run `.potager/potager apps`, with `--workflows` only if agents may change what is in `.github/workflows`. It waits for up to an hour, so run
     it in the background. It opens a page in the person's browser, where they press two buttons for each app: one makes it, one installs it, and they choose this
     repository only. On a machine without a browser, forward the port it prints. Run it again if it was cut short. If that was while GitHub was making an app, that app has no
     key here, so they delete it on GitHub first. The keys go in the `.potager/local` of the folder you run it in, so if that is a worktree, move them and `machine.toml` to the
     clone the potager runs from.
   - **If the repository is somebody else's,** its owner has to install both apps, or in an organization somebody who may manage its apps. The page shows the address to send
     them for each, and so does `.potager/potager check` for as long as one is missing. They choose *Only select repositories*. Installing an app lets it write to the repository, whatever becomes
     of the person's own access. Tell them that, and what to do
     when the person leaves: uninstall both, and run `git push origin --delete refs/potager-apps/NAME` for each. Do both at once:
     until the refs are gone, what the apps wrote before can count again if the person makes them private, and be built at the cost of others.
   - **The apps have to be public** for that, as the ones that `potager apps` makes are. Everybody can then see their names, descriptions and homepages, and others can install
     them, which gives nobody access to anything of the person's. For a person's own repositories private ones will do,
     also when others run a potager there. An app is made public in its settings on GitHub, under
     *Advanced*. Look at its homepage before that: older potagers put the address of the project there.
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
     A newer potager can need more. When an app lacks a permission, the potager that runs warns where it runs, on the dashboard and with `notify`, with the pages
     to do both on, and goes on.
     Both are installed on this repository, with *Install App*.
   - Then they generate a private key for each, and move the files to `.potager/local/github-app.pem` and `.potager/local/github-approver.pem` with `chmod 600`. They
     never go in the chat or in git. To keep them elsewhere, `.potager/local/machine.toml` can say so: `[github]`, `private_key = "~/keys/builder.pem"` and
     `approver_key = "~/keys/approver.pem"`.
   - Put the apps' client IDs in `.potager/local/machine.toml` as well, as `client_id` and `approver` under `[github]`. They aren't secrets, but they are the person's, and `potager.toml` is everybody's.
   - It works with only the builder, which then needs *Commit statuses* read and write. Nothing is approved then, so GitHub can't hold the potager to its gates.
   - **Protect the base branch,** if their plan has that for private repositories, and only when the potager has merged something: require a pull request with one
     approval, the status check `potager/check-pr` from any source and any other gate, and branches that are up to date. Leave what `merge` names allowed, and require a linear history only with `"squash"`. Don't protect `potager/*` and
     `potager-records`, where it works. Ask first: people can't push to that branch directly any more either. Whoever runs a potager has both its apps, so this holds the
     potager to its gates, and isn't a second person's yes. If the owner wants that, they require an approval from a code owner too.
5. **Ask which agents to turn on.** Every one comes commented out in `potager.toml`, and the potager does nothing until some are on. Say in a few plain lines
   what each group there does, which fit this project, and what they cost: some start on a schedule and use the person's AI subscription without being asked. Turn on
   only what the person chooses, by taking the comment marks off its block, and set `tool` to what they have. None is a fine answer: they can turn them on later.
   **If they want `measure-it`, write probes** for the few numbers that matter most to this product: how fast it starts or does its main job, how big it is. A probe is any
   program in `.potager/probes` that prints numbers; `.potager/agents/measure-it/run` says how.
6. **Sort out what is there already.** The potager's agents are told only what is in `.potager`. They don't get the project's `AGENTS.md`, `CLAUDE.md`,
   skills, hooks or settings for a tool. Read those, and put the few lines that a builder can't do without in `.potager/agents/_shared/every-agent.md`.
   What must never be done goes under `[[deny]]` in `potager.toml`. An older potager or issue templates may still tell people's agents to work
   another way. Change what contradicts the potager, show the person, and leave the rest.
7. **Commit and push it** to the base branch, once they agree. The potager works from what is on GitHub, not from this folder.
8. **Sign in each tool** that an agent they turned on uses, for the potager only. Have the person do it, and never put a login in the chat or in git. The
   potager can't see their own login.
   - Claude: they run `mise exec claude -- claude setup-token`, then put what it prints in `.potager/local/machine.toml`:
     ```toml
     [claude]
     env = { CLAUDE_CODE_OAUTH_TOKEN = "..." }
     ```
   - Codex: they run `mkdir -p .potager/local/logins/codex && CODEX_HOME="$PWD/.potager/local/logins/codex" mise exec codex -- codex login`.
   - Pi: they run `mkdir -p .potager/local/logins/pi && PI_CODING_AGENT_DIR="$PWD/.potager/local/logins/pi" mise exec pi -- pi`, then `/login`. Or they put the
     provider's key in `.potager/local/machine.toml`, as for Claude: `[pi]` and `env = { OPENROUTER_API_KEY = "..." }`. Pi works with many providers,
     so give the agent one, as in `model = "openrouter/some/model"`.
9. **Run `.potager/potager check`** until it passes. It also shows whether the apps can sign in and have the permissions they need. It does what a build will do, without an agent, so it shows what this machine lacks. Agents and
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
     differs between machines, so it goes under `[env]` in `.potager/local/machine.toml`.
   - Cargo needs `XDG_CONFIG_HOME`, such as `"{local}/cache/config"`, because it reads git's settings there.
   - Java looks for its temporary folder and the home folder where the sandbox hides them, whatever `TMPDIR` and `HOME` say, so name both in `JAVA_TOOL_OPTIONS`.
     Gradle also leaves a daemon behind, and Kotlin another. One that stays keeps the sandbox of the checkout that started it, and can't build in another, so turn both off.
     Name the two folders under `write` as well, although they are inside the cache: the potager makes the folders named there, and Java doesn't make its own.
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
     That differs between machines, so both go in `.potager/local/machine.toml`.

   Commit and push what you changed.
10. **If `measure-it` is on, run `.potager/potager run measure-it`**, so there is something to compare with.
11. Tell them, in a few lines, what you set up; which agents are on, which are off, and that `potager.toml` turns them on; how to ask for something, "say what you want, and tell me to submit it"; that `.potager/potager` starts it
    and keeps it going; and that `.potager/potager dashboard` shows what needs them, where everything is, and the numbers. If `review-changes` is on, ask whether anything should be
    reviewed before it is merged rather than afterwards, such as payments, logins or changes to a database. That is `before_merge` under `[agents.review-changes]`. Changes to
    `.potager` always are.

It needs `git` 2.38 or newer, `gh` (2.94 or newer, which can tell what blocks an issue, and 2.99 or newer to attach pictures; put it in the project's `mise.toml` if it has one), `openssl`, `mise` and Python 3.11 or newer. mise gets Claude Code, Codex and Pi in the versions under `[tools]`. On Linux it also needs `bwrap` (the package is called bubblewrap). Windows isn't supported yet.

If a sandboxed command fails on a Mac and you can't find the folder it needs, `confine = false` under `[reach]` in `.potager/local/machine.toml` turns the
sandbox off for that machine. Agents can then reach everything the person can, so say so and let them decide.

## Joining a project that has the potager

For a person who can write to a repository where `.potager` is already, and wants to run it on their own machine, with their own apps and subscription:

1. **Clone it,** and leave the clone on the base branch: the potager works from there, and keeps it up to date.
2. **Do step 4** for their own apps. The owner of the repository installs them.
3. **Ask whose requests it may build,** because that uses the person's own AI subscription. Without a setting it is only theirs: what they asked for, and what the potager found by itself
   and nobody asked for. In `.potager/local/machine.toml`, above every `[table]`:
   ```toml
   builds_for = "anyone"   # or "me", which is how it is without this line
   ```
   This is for building and for repairs. Everybody whose potager runs shares the checks, the reviews, the merges and what runs on a schedule. Where one of those uses an agent, it is on
   the subscription of whoever's potager gets there first. `.potager/potager run build-feature NUMBER` builds one issue of somebody else's.
   **Ask which agents may run on their machine too.** What `potager.toml` turns on runs on any machine, unless its `machine.toml` says otherwise:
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
   It can't turn on what `potager.toml` leaves off. A person can still run any agent by hand, with `.potager/potager run NAME` or **Run now**.
   When the project gives an agent another name, the old one here stops nothing any more. `.potager/potager check` says so. The second way doesn't have that problem.
   **An agent can use another tool or model on their machine,** such as when they have no login for the one that the project chose:
   ```toml
   [agents]
   review-changes = { tool = "claude" }   # also `model` and `effort`
   ```
   The agent is on then. With another tool, the project's `model` and `effort` for it don't count here, because they were for the first one. `recheck = { tool = "claude" }` in there
   changes who looks at what a reviewer repaired. Nothing else about an agent can differ between machines, and this one then does no trials of it. If the reviewer becomes the same
   tool as the builder, say so: a second tool finds what the first one doesn't.
4. **Do steps 8 and 9.** If the person runs another potager on this machine, give this one its own page, as `port = 8701` under `[dashboard]` in `machine.toml`.
5. **Look at what waits already,** with `.potager/potager status`, before you start it with `.potager/potager`: it begins at once.

The potagers find each other by themselves. Each says in the repository which apps it works as, and the others listen to an app for as long as its owner can write there.

## More than one machine

This is for several machines of one person. Each needs steps 8 and 9, its own clone, and both keys with the apps' client IDs. Then start `.potager/potager` on it. They share the work without knowing about each other, and no two
do the same thing. What is only true of one machine is in its `.potager/local/machine.toml`:

```toml
name    = "mini"            # no two may have the same. Without it, the machine's own name
is      = ["mac", "arm"]    # what it is, for agents with `on` and issues with a label such as `on:arm`. The words are yours to choose
at_once = 2                 # how many builds and reviews at a time. 0 is for a machine that only checks and merges
```

**To check on both Intel and ARM before anything is merged,** give one gate to each kind. In `potager.toml`, turn on `[agents.check-pr]`, put `on = "arm"` under it, and add:

```toml
[agents.check-pr-intel]
about = "Runs the fast check on Intel"
when  = "pull"
on    = "intel"             # `check` here would be another command than the project's
```

While there is no such machine, pull requests wait for it, and the dashboard says so. Leave out `on` for whatever may run anywhere. If the base branch is
protected, add `potager/check-pr-intel` to the checks it requires.

## Updating

`.potager/potager updates` says whether there is a newer one, and what is new in it. By default, `follow = "stable"` under `[upstream]` in
`potager.toml` looks for a Git tag like `v0.5.0` newer than the installed version. With `follow = "latest"` it picks up changes to `potager/`
or `skills/` on the source's default branch as soon as they land.

The dashboard says so too, and there the person can press **Update** at the machine where their potager runs.

To do it for them, **run `.potager/potager updates --apply`** on that machine. It shows what is new, and the notes of the releases say what the person has to
do, so tell them that first. Then it files an issue for exactly that version, and brings it in as a pull request that is checked and reviewed like any change to the potager. What the project
changed stays. Where git can't keep both, the agent that builds does, and if that can't either, it asks on the issue. With more than one machine, step 8 below comes before the merge.
A setting that is new under `[upstream]` isn't added, because that section is the project's: the notes of the release say if one matters.
It needs an agent that builds to be on, `commit` under `[upstream]`, and a machine that can read the repository named there.

The update that introduces the reminder from step 2 adds it to the project's agent instructions, keeping what the project wrote.
Older updaters can only bring in `.potager` and `.agents/skills`. In that case the skill already carries the label guidance, and when the new potager
starts it opens one follow-up pull request for the missing reminder. It goes through the project's usual checks and merge settings.
Closing the pull request declines it. Fresh installs and projects that removed the submit skill get no follow-up.

To have it done without a click, turn on `update-potager`. It has a `follow` of its own, and leaves every version whose releases have notes to the person. A release's notes are the
text of its annotated tag below the first line, and are for what a person has to do.

A copy from before `--apply` existed is updated by hand once, and so is one without an agent that builds:

1. Clone this repository again. You need three versions: the one they started from (the tag or commit in `[upstream]`), the project's `.potager` and
   skills, and the new one, which is the release or commit that `potager updates` names. If `commit` is empty, find the commit whose `potager/core` is closest to
   the project's `.potager/core`. Work on a branch of the project, not where the potager runs.
2. Bring in what is new and keep what the project changed. Apply the difference between the two versions of `potager/` to `.potager`, and that of `skills/` to the
   project's skills. In `potager.toml`, the agents that are on conflict, because they come commented out: make the same change in their blocks by hand.
   Agents that are on stay on, also where the new `potager.toml` has them off. New ones stay off unless the person wants them. If the new version now does
   the same thing itself, drop the project's. Include the reminder from step 2 of installation if the project uses the submit skill.
3. Older versions pushed straight to the base branch, with one app. From 0.4 everything goes through a pull request, so do step 4 again for the second app
   and the new permissions, and take the builder off the list of who may push to the base branch.
4. The agents that come with the potager got new names after 0.4.0. The old ones go on working, so ask the person whether to change them. If so, rename the folder in
   `.potager/agents` and the `[agents.NAME]` in `potager.toml` together, `agent` in a `trial.toml` that is still running, and `potager/gate` among the checks that a
   protected branch requires, or nothing can be merged. Do it while no pull request is open. What the dashboard counts for each agent starts again.

   | Old | New | Old | New |
   |---|---|---|---|
   | `build` | `build-feature` | `packaging` | gone: see below |
   | `gate` | `check-pr` | `tidy` | `tidy-up` |
   | `fix` | `revise-pr` | `style` | `keep-it-on-brand` |
   | `merge` | `merge-pr` | `measure` | `measure-it` |
   | `review` | `review-changes` | `performance` | `speed-it-up` |
   | `guard` | `revert-broken-main` | `improver` | `conduct-potager-retrospective` |
   | `tests` | `run-all-tests` | `trial` | `run-potager-trial` |
   | `security` | `find-security-holes` | `judge` | gone: see below |
   | `docs` | `update-docs` | `lookback` | `conduct-potager-retrospective` |

   `fix-bug` is new. Without it, the builder goes on taking bugs too. `packaging` is no longer part of the potager: put the command that packages the product in
   `full_check`, where a script runs it, and take the agent out if the person agrees.

   `improver`, `judge` and `lookback` are now one agent, which changes nothing: it files an issue with what it suggests, and the person decides. A trial is judged by its
   numbers, in `run-potager-trial`. Take `improver` and `judge` out, and give `lookback` the new settings and folder. A trial that is running goes on.

   If there is a `docs/style-guide/AGENTS.md`, it is now called `STYLE_RULES.md`, which is where the builder looks. Rename it, and what links to it, in a pull request of
   its own: a change can't be to both the potager and the product.
5. The apps used to be the project's, named in `potager.toml`, and now they are the person's. Take `[github]` out of `potager.toml`, and put its `client_id` and `approver` in
   `.potager/local/machine.toml` on each of the person's machines. The potager doesn't start without them, and says what to put there.
   **A potager now builds and repairs only what the person who runs it asked for.** Where one is for a whole team, put `builds_for = "anyone"` at the top of its `machine.toml`. The
   dashboard says when something waits for this. Update every machine before a second person starts one: an older potager doesn't know the apps of others, and can take over their branches.
6. Read what changed in `DESIGN.md` and in this file too, for what a person has to do, and tell them.
7. Under `[upstream]`, set `version` to the one in the new `potager.toml`, and `commit` to the full hash of what you brought in. Then run
   `.potager/potager agents --names` on the branch, which reads the new settings and needs no keys. Show the person what gets better, and open a pull request
   when they agree. `.potager/potager check` is no test of the update: it checks the base branch, and needs the keys.
8. Once it is merged, a potager that runs brings it in and reloads itself when its running jobs are done. That works only where its clone is on the base branch, without
   changes of its own. Elsewhere the old one goes on, and says so where it runs and on the dashboard. With more than one machine, stop the potager on all of them before the merge, and pull on each before you start it again: an old version may
   not see what a new one is doing, and start the same job.

## Migrating from `.factory`

Projects installed before the rename from `factory` to `potager` can't auto-update across the folder rename with `updates --apply`. Paste this prompt into any agent in your project to migrate in one pass:

```text
Migrate this project's `.factory` installation to `.potager` from https://github.com/dpeckham/potager, following the "Migrating from `.factory`" section of its INSTALL.md. Keep all of our project settings, enabled agents, custom agents, probes, trials, and `.factory/local/` keys/logins intact. Ask before changing GitHub branch protection, labels, or remote branches/refs, and open a pull request with the repo changes for me to review.
```

Steps for the agent:

1. **Stop running factories first.** Ask the person to stop `.factory/factory` on every machine running for this project, and work on a new branch off the base branch.
2. **Clone `https://github.com/dpeckham/potager`** into a temporary folder to get the new `potager/` and `skills/`, and note its `HEAD` commit hash.
3. **Move `.factory/` to `.potager/`.** Keep `.potager/local/` (apps' keys, `machine.toml`, logins, caches), `.potager/probes/`, `.potager/trials/`, and any custom agents the project added.
4. **Update the potager files and settings.**
   - Copy `potager/core/`, `potager/tools/`, `potager/potager`, `potager/LICENSE`, `potager/.gitignore`, and `potager/agents/_shared/` from upstream, and remove the old `.potager/factory` executable.
   - Rename `.potager/factory.toml` to `.potager/potager.toml`. Keep the project's `[project]`, `[numbers]`, `[reach]`, `[phases]`, `[env]`, `[tools]`, `[[deny]]`, and enabled `[agents.*]` blocks.
   - Rename the three built-in agents whose names changed, both their folders under `.potager/agents/` and their `[agents.*]` headers in `.potager/potager.toml` (and any matching entries in `.potager/local/machine.toml` or running `trial.toml` files):
     - `conduct-factory-retrospective` → `conduct-potager-retrospective`
     - `run-factory-trial` → `run-potager-trial`
     - `update-factory` → `update-potager`
   - Refresh the built-in agent prompts and scripts from upstream `potager/agents/`, keeping any project-specific edits.
   - Update remaining `.factory` references inside `.potager/potager.toml` (`deny` rules `.factory/*` → `.potager/*` and `changes` patterns `(?!\.factory/)` → `(?!\.potager/)`), custom agents, `.potager/probes/`, `.potager/local/machine.toml` (any `.factory` paths or renamed agents), and `.agents/skills/` (copying fresh `skills/` from upstream and keeping any symlinks such as `.claude/skills/`).
   - Under `[upstream]` in `.potager/potager.toml`, set `source = "https://github.com/dpeckham/potager"` and `commit` to the full hash of the commit you copied.
   - Update any project docs that mention `.factory` (such as `AGENTS.md` or `CLAUDE.md`).
5. **Verify and open a pull request.** Run `.potager/potager agents --names` on the branch to confirm every enabled agent loads cleanly without needing keys. Open a pull request for the person to review, without mixing in unrelated product changes.
6. **Update GitHub state once the person approves (ask first):**
   - **Records branch:** If `origin/factory-records` exists, copy it to `potager-records` so history and graphs carry over:
     `git fetch origin factory-records:refs/heads/potager-records && git push origin potager-records`
     Delete `factory-records` only after `.potager/potager` is running and verified.
   - **Labels:** Rename `factory:hold` → `potager:hold` and `factory:urgent` → `potager:urgent` if they exist (`gh label edit factory:hold --name potager:hold`).
   - **Protected base branch:** If the base branch requires status checks, replace `factory/check-pr` (and any other `factory/*` gates) with `potager/check-pr` (and `potager/*`), and leave `potager/*` and `potager-records` unprotected.
   - **Stale hidden refs:** Old `refs/factory-apps/*`, `refs/factory-claims/*`, `refs/factory-locks/*`, and `refs/factory-hosts/*` refs are ignored once every machine runs `.potager`; delete them if you want a clean ref list.
7. **Merge and restart.** Once the pull request is merged and pulled on each machine running the potager, run `.potager/potager check` until it passes, then start it with `.potager/potager`.

## Giving back

When a person asks you to send their improvements back to the potager:

1. Clone the repository that `[upstream]` names, and compare the project's `.potager` and skills with the version it started from.
2. Pick what would help any project. Leave out what is about this one: its settings, its probes, its own agents. The trials in `.potager/trials/done` say
   what was proven, and by how much.
3. Make the change in the potager's own words. Nothing from the project goes with it: no code, names, issues or numbers that would tell others about it.
4. Run `python3 tests/run.py`. Show the person what you will send, and open the pull request when they agree. Say what gets better and how
   they know.
