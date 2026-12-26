# The design

[`GOAL.md`](GOAL.md) says what we want and why. This says how, as lightly as we can. Where the two disagree, the goal wins.

```mermaid
flowchart LR
    explore(["<b>Explore</b><br/>anywhere"]) -->|"an idea, described"| issue["Issue"]
    explore -->|"an idea, working"| pr["Pull request"]
    explore -->|"not worth it"| gone(["Dropped"])
    issue --> build["<b>Build</b>"] --> pr
    pr --> gates["<b>Gates</b><br/>as light or heavy<br/>as you like"]
    gates -->|yes| main[("<b>main</b>")]
    gates -->|no| fix["<b>Fix</b>"] --> pr
    main --> review["<b>Review</b><br/>afterwards"] -->|"a real problem"| issue
    main <--> care["<b>Caretakers</b><br/>security, performance,<br/>docs, packaging, ..."]
    main --> release(["<b>Release</b><br/>a person decides"])

    classDef person fill:#dbe7ff,stroke:#2563eb,color:#111
    classDef factory fill:#f1f1f1,stroke:#777,color:#111
    class explore,gone,release person
    class issue,pr,build,gates,fix,review,main,care factory
```

Blue is a person. Grey is the factory. People decide what to ask for and what to release. The factory also improves itself, which is a
[loop of its own](#the-factory-improves-itself).

## Everything has its place

Someone who works in a single chat window uses it for everything: researching, working out what the product should do, getting it built, and
fixing the thing that builds it. It all gets tangled. Here each has a place, and each ends in something different.

| What you are doing | Where | What comes out |
|---|---|---|
| Finding something out | Any chat | An answer, kept if it is worth keeping |
| Working out what the product should do | Exploring | An issue or a pull request |
| Getting it built | The factory; you don't have to do anything | A change in `main` |
| Deciding what customers get | The release page | A release |
| Making the factory better | Any chat | A hunch, which becomes a trial |
| Seeing where everything is | The dashboard | What needs you, what is moving, what is waiting and for what |

**This is order, not rules.** People can say anything anywhere, and **submit** works out what it is: "the settings page is confusing" is about
the product, "builds take forever" is about the factory. If one conversation held both, it files both, separately.

The one firm line is between the product and the factory. **A change to the product can't also change the factory**, or we could never tell
which of them made things better. The files say which it is, so nobody has to label it. A change that touches `.factory` is one to the factory, and
everything it changes has to belong there: `.factory`, `.agents`, `.claude`, `.github`, `AGENTS.md` or `CLAUDE.md`. Any other is one to the product, and may
change those shared files too.

## Explore

Exploring is how a person finds out what they want. It has to be fast, so it has none of the factory's rigor. It starts from the product
as it is now, and can end in an answer, a picture, a specification or working software.

**We don't build a tool for this.** T3 Code, Slack, Grokbot or whatever comes next will do. The person shouldn't need to know about
branches, terminals or pull requests.

What we give those tools is a few short **skills**:

| Skill | What it tells the agent |
|---|---|
| **explore** | Start from the product as it is now, show rather than tell, stay away from production and customer data |
| **submit** | Turn what the person decided into something the factory can use |
| **add-agent** | Add an agent on a schedule to the factory |

They have to work in any agent, because we can't know which one a person will use:

- **One copy, in the open [Agent Skills](https://agentskills.io) format,** kept in the project so that they come with it. Where a tool looks for skills in a folder of
  its own, that folder points to the same copy.
- **Plain words.** They name no agent, and use no feature that only one of them has.
- **They say what the result should be, not which tool to use.** An agent on a laptop may file an issue from the command line, and one in
  a chat may use its own connection to GitHub. The factory can't tell the difference.
- **An agent without skills can be given the same text** as ordinary instructions.

Pictures are attached to the issue or pull request itself. The GitHub command line does that with
[`--attach`](https://docs.github.com/en/github-cli/github-cli/attaching-files-with-github-cli).

For the product, **submit** turns "I want this one" into:

- **an issue**, when the idea was only described or drawn
- **a pull request**, when it was built and the person likes it

Either one says what they want, why, and what they hope it will do, with the pictures. The tool writes that, not the person. Something already
clear, such as a bug or a single screenshot, can skip exploring and be an issue straight away.

## The path to `main`

**Merging is fast and can be undone. Releasing is deliberate.** So `main` is protected in the lightest way that works, no person has to approve anything
along the path, and whatever is slow happens afterwards. Everything goes the same way, whether a person made it while exploring, a caretaker
did, or the factory is changing itself.

1. **Build.** An agent turns an issue into a pull request. What was built while exploring is one already.
2. **Gates.** Every gate has to say yes to exactly this version. At first there is one, which runs the project's fast check. How much that checks is up to
   the project: "does it compile" is a gate, and so is an hour of tests on two kinds of machine. A script also looks for secrets, and for changes to the
   product that change the factory too.
3. **Fix.** A no goes to an agent, not to a person. After two repairs that weren't enough, it asks a person.
4. **Merge.** If `main` moved on meanwhile, git puts the two together first and the gates look again. So what was checked is what lands.
5. **Review,** once it is in `main`. An agent reads it, preferably with another model than the one that built it.

A gate with a kind of machine of its own waits for one: **if that machine is off, the work waits, and the dashboard says so.** The person built the factory
they wanted, and a machine that is off doesn't change that.

If the person doesn't like something after it lands, they ask for it to be changed or taken out. That is one more request. On a pull request, a comment is
enough.

### Reviewing afterwards

Nobody has read what an agent built, or what a person made while exploring. Reading it takes minutes, so it happens after merging and before releasing. The
release page shows what hasn't been read yet.

- **Only real problems count:** it doesn't do what was asked, or it can do harm. Not taste.
- **The reviewer files an issue** and repairs nothing. The issue is built like any other, so one model can write the code and another judge it. Serious ones
  go before other requests.
- **It ends.** When a repair of a repair is wrong again, a person is asked.
- **Some things can't wait,** such as what changes a database or a login. `before_merge` names those files, and a pull request that touches one is reviewed
  first. So is every pull request that changes `.factory`, so that work on the product can't slip a change to the factory through.

A reviewer that looks before merging may make a **small repair** itself, or settle a conflict, so that a typing mistake doesn't take another round. What is
small isn't its own judgement. Scripts allow it once for each pull request, up to 20 lines, only in files that the pull request already changes, and never in the
tests, the check or the factory. The gates run again, and a different model looks at the repair after it is merged.

That leaves something to a model that used to be settled by scripts, so **the dashboard keeps score:** how often those repairs turned out wrong, beside work
that was sent back and work that was good as it was. After ten of them, or four weeks, the factory asks a person, once, whether to go on with it.

### When `main` breaks

Two changes can each be good and not work together, and people can push to `main` directly. A script runs the fast check on whatever lands that no gate saw
in exactly this form. If it fails, the script finds the change that did it, takes it out again, and asks for it to be built again. Repairing it in place would keep everybody else waiting.

## When the factory has a question

The best question is one it never has to ask. In order of preference:

1. **Ask while the person is still there.** **Submit** asks what a builder would need to know, before anything is filed.
2. **Decide, and say so.** Undoing is cheap, so the builder takes its best guess and notes what it assumed.
3. **Ask only when it can't sensibly go on:** it needs something only a person has, it can't be undone, the request contradicts itself, or a
   trial comes down to taste.

**The question is kept on the issue or pull request, and sent to Slack.** Slack is where people will see it. GitHub is where the agents look,
and where the reason is still on record later, so the answer goes there as a comment.

- Only the work that needs the answer waits.
- Passwords and keys never go in Slack or on an issue.

Sending is one line in the config that names a script, so Slack can be swapped for something else.

## Caretakers

These keep the project on track, and do the engineering a product manager shouldn't have to think about: security, performance, long tests, packaging,
documentation, tidying up, disk space. Nobody asks them to.

They are **many independent agents, each on its own schedule**. They don't know about each other, and nothing waits for them. Each has
a short prompt that says what to care about. It works on `main`, and its repairs take the same path as everything else. It doesn't start if there
is nothing new to look at.

Long tests need no judgement while they pass. The factory runs `full_check` itself and notes the commit it passed on, and the `tests` agent
is only woken when it fails. A pass counts only for the agent that ran it, so one kind of machine never stands in for another.

Adding one is a few lines in `factory.toml` and a folder with its name. Removing it is deleting both.

### Clearing up

Some projects leave tens of gigabytes behind each time they are built. **At rest, a machine has only the checkout of `main`,** a build of it to start from,
and what the factory needs to run: its logins, its copy of GitHub, the tools' caches, and logs for 14 days.

- **Every job clears up after itself,** whether it worked, failed or was stopped. A script does that, not the agent. The whole checkout goes, with all that was
  built in it. **Explore** and **submit** tell people's agents to do the same.
- **The `disk` caretaker clears what is left anyway:** by a job that was killed, or in a worktree where somebody explored and that nobody touched for two days. It
  runs on every machine, and is a script. In a worktree it takes only what a build makes again. The worktree itself goes after 14 days, if everything in it
  is on GitHub, as GitHub says then. One that has to stay is reported, for a person to decide, also one with a folder that can't be read through. Before a worktree goes, this is asked once more, and a folder that was moved or linked to where a worktree was is left alone. A git repository inside a build folder stays, because its work may be nowhere else. It never touches the project's own folder, and what it doesn't know it reports and leaves alone. That includes anything in the runs folder that isn't a run's own folder, links too. A link in the project
  doesn't count as another copy of a file. Nothing is looked for through a factory folder that is a link. `factory clean --dry-run` changes nothing, so it
  goes by what was last fetched from GitHub.
- **Builds still start warm.** The `prebuild` caretaker keeps a build of `main` for each job that can run at once, and a job starts from a copy. On APFS, Btrfs, and
  XFS with reflinks a copy takes no space until it changes. There is one for each because a build has the path of its folder in it. A saved build without a sound repository of its own isn't used. Nothing a job built gets into it,
  so no agent can leave something there for the next one. `keep_main_build = false` does without.

**Bloat is what the caretaker finds:** what somebody else should have cleared. It is recorded each day by its cause, also when it is nothing, and should go to
zero. A cause that comes back three days in a row becomes an issue, once. However small it is, it counts. The issue about what the factory doesn't know is
for a person, because no agent should get rid of that. Beside it are recorded what is there at rest and what each run used, or the
number could look good because nobody looked. None of this counts when a release is judged.

## Measuring

**The rule is to measure everything.** A **probe** is any script that prints numbers. Probes are separate from the agents, because nothing
keeps its own score.

| | For example |
|---|---|
| The product | speed, memory, size, test results, whatever matters for this one |
| Customers | who uses a feature, whether it did what was hoped |
| Money | what it costs to run, and what it earns |
| The factory | time from "I want this" to "I have it", cost, how often the first try is kept |
| Each agent | time, tokens, cost, and what became of its work: landed, nothing to repair, stuck or undone |

The person in charge says how much each number counts and which direction is better. When one gets worse, the performance agent wins it back.

## Release

This is the person's one real decision about what customers get. The dashboard shows:

- what changed since the last release
- what got better and what got worse
- what hasn't been measured or reviewed yet
- whether the latest commit has passed `full_check`

It may suggest an answer. It never blocks one. `factory try` runs the product, and `factory release VERSION` releases it. The one thing a release
has to have is a pass of `full_check`, if there is one: on a commit that hasn't passed yet, it is run first. With tests agents for several
kinds of machine, it has to have passed for each. A release is tested and made from nothing, not from the build of `main`, which may be of a later commit.

## The factory improves itself

The factory is judged as strictly as the product. Its setup is files in the project, so a change to it is an issue, gets built, passes the
gates and lands in `main` like any other. What it does when it lands depends on what was asked:

| | For example | What lands |
|---|---|---|
| **The factory has a hunch** | "Codex would build this for less" | A trial. The factory stays as it is until the trial is won |
| **A person has a complaint** | "Builds take forever" | The builder looks for the cause, and repairs it |
| **A person gives a direction** | "Use Codex for builds" | What they choose after a [pause](#a-pause-before-a-direction): a trial, or the change itself |
| **Something is broken** | A script crashes | The repair, at once |

#### A pause before a direction

A change to the product affects one thing. A change to the factory affects everything built after it, and it is easy to ask for one out of
frustration with a single bad result. So before a direction is filed, **submit** asks the person to stop and think, once, in the same
conversation. It says:

- what it understood, and what else the change would affect
- what the record shows: whether the problem is a pattern or happened once, and whether this was tried before
- that a change to the builder can run alongside the factory as it is, until it proves better

Then it asks: **try it, or just do it?** It suggests the trial, unless the record gives a reason not to. For example:

> You want Codex to do the builds. Claude's last 30 builds were kept first time 26 times, and the one that annoyed you today was one of the
> other four. I can run Codex alongside Claude and switch when it proves better. Or I can switch now. Which would you like?

The person's answer is final, and nobody asks again.

#### The improver

The **improver** is an agent whose product is the factory. It reads what every run took and what became of the work, and looks for waste
and repeated failures. Its hunches can be about anything in the config: another model, a shorter prompt, another agent, or one fewer.

#### How the factory can safely change itself

- The factory as it is now builds the change and checks it. Runs already going finish on the version they started with, and new ones use the new version.
- The fast check for a factory change is that the factory still starts with it.
- If runs start failing after a change, a script goes back to the last version that worked. It needs no agent, because the agents may be what
  broke.

### Trials

> hunch → trial → evidence → promoted, or dropped

**The change runs alongside the factory as it is, until it proves better.** The factory does its job and lands it as usual, so nobody waits. Then
the trial does the same job from the same commit, without being able to see how it was done the first time. Its work is only compared. In the
end the change becomes the factory, or it is dropped.

For now a trial can change only the builder: its prompt, its tool or its model.

**The judge decides when a change goes into the main factory.** It is an agent like any other, on its own schedule. It looks at every trial that is
running and promotes the change, drops it, or lets it run on, and writes down why. The improver proposes and the judge decides, so
no agent rules on its own idea.

**What makes it rigorous:**

1. **One difference at a time.** Otherwise we won't know what helped.
2. **Say first what should happen:** which number should fall. This is written down before the trial starts.
3. **Neither side judges itself.** Scripts run the same check on both results and compare the numbers.
4. **Count everything,** including failures and the cost of the trial. Cheaper but worse is not an improvement.
5. **Run until the difference is unlikely to be luck.** A script works that out, with a test that stays honest when it is looked at along the
   way. The judge can't promote a change before then. After that it weighs everything else: what got worse, what it cost, and whether the gain is worth having.
6. **It has to prove better.** If it is worse, or there is no real difference, the factory stays as it is.
7. **One trial at a time for each part of the factory,** so that two trials can't muddy each other.
8. **A trial can't touch what judges it:** the probes, the fast check, the judge, or what agents can reach. Only a person changes those.
9. **Keep the record.** Hunches that failed are kept with their evidence, so nobody tries them again without a new reason.

Nobody has to approve what the judge decides. Why is kept with the trial, and undoing it is one request. Every run
records which version of the factory did it, so a change in the numbers can be traced to a change in the factory.

**Taking things out is tested too.** The improver would rather take an instruction out than put one in. That is how the factory stays light.

## How it is made

**Almost everything is a script that may or may not call an agent.** There is one command, `factory`, and each agent is a folder with its name:

```
.factory/
  factory              the command
  factory.toml         every setting: the project's commands, how much each number counts, the agents, and what they may not do
  agents/
    build/             prompt.md: what it is told
    security/          the same
    performance/       and `before`, a script that runs first and says whether there is anything to do
    judge/             and `after`, a script that does what the agent decided
    ...
    _shared/           what every agent is told
  probes/              the scripts that measure the product
  trials/              what is being tried, and in trials/done what came of it
  tools/               one small launcher for each agent tool, the sandbox, and Slack
  core/                the machinery
```

**Reading `factory.toml` shows the whole factory.** The folders have only what doesn't fit in a setting: prompts and scripts. An agent is a few lines in it:

```toml
[agents.security]
about = "Finds and repairs security problems"
when  = "1d"       # a time, or what it waits for: see below
tool  = "codex"
on    = "intel"    # only on a machine that says it is this; most agents leave it out

[[agents.security.deny]]   # on top of the [[deny]] for everybody
edit  = "docs/*"           # or `run`, for a command
why   = "Another agent looks after the documentation."
```

`when` is what joins the agents together. Each starts by itself when it sees something on GitHub that is for it, and what it leaves there is what the next one
sees:

| `when` | The agent starts | At first |
|---|---|---|
| `issue` | when somebody asks for something, or answers | **build** |
| `pull` | on every new version of a pull request. It is a gate | **gate**, a script |
| `failed` | when a gate said no, or a person said something about a pull request | **fix** |
| `ready` | when every gate said yes | **merge**, a script |
| `merged` | afterwards | **review** |
| `main` | when something landed | **guard**, **measure**, **performance**, **trial** |
| a time | that long after it last did | the rest |

Another gate is a few more lines. One that only has a check of its own needs no folder:

```toml
[agents.gate-intel]
about = "Runs the fast check on Intel"
when  = "pull"
on    = "intel"
check = "mise exec -- make test"   # without this, the project's own
```

| Command | |
|---|---|
| `factory` | Start everything, and keep going |
| `factory run NAME` | Run one agent now |
| `factory dashboard` | A web page with what needs a person and where everything else is, the numbers as graphs, what is in the next release, and what each agent is doing and when it runs next. A scheduled agent can be run now from it: it is queued, and starts when there is room. Its data is at `/api`, for other dashboards and agents |
| `factory release` | What would be released. With a version, release it |
| `factory try` | Run the product |
| `factory clean` | Clear what nobody uses any more from this machine. With `--dry-run`, only say what |
| `factory trials` | What is being tried, what was tried, and what came of it |
| `factory status` | What needs you, what is moving, what is waiting and for what, and what it has cost |

- **Scripts don't call each other.** Each reads from Git and GitHub, does one job, and writes back. If one crashes, run it again.
- **Git and GitHub hold everything**. Where a piece of work is follows from its issue, its pull request, the result that each agent put on the newest commit,
  and the comments. It is worked out again at every look, in `core/flow.py`, and kept nowhere else. The dashboard is a view of that, for people who don't want to
  read GitHub.
- **Agents look every 30 seconds,** and again as soon as one is done, so handing over takes no time worth saving. Checks and merges always have room beside long
  builds.
- **The records are in Git too.** What each run was told, did and cost, and every number measured, is in the project's repository, on a
  branch of its own, `factory-records`. On `main`, every measurement would look like something new to measure.
- **A run says where its time went:** to the AI, or to ordinary programs, and what those were for: reading, editing, building, testing, the fast check,
  landing. That tells whether a faster model or a faster build would help. It is worked out from the steps every launcher records anyway, in `core/phases.py`.
- **The records don't grow for ever.** The last 30 days are kept in full, 3 months as an average for each day, and 12 months as an average for each week. Older
  than that goes, and so does the branch's history when a month ends. If this becomes unwieldy we will use a database; only
  `core/records.py` knows how it is stored.
- **One small launcher for each agent tool** is all that knows how to call it. Changing the agent for a job is changing a word.
  mise gets the tools, in the versions that `factory.toml` names. The factory never uses the ones that a person has: if mise can't get a tool, the job stops.
- **An agent is told only what is in the factory.** Not the instructions, skills, hooks or settings that the project or the person has for the same
  tool, and nothing that an earlier agent left behind. So what an agent does follows from `.factory`, and a trial compares what it says it compares.
- **A rule means the same in every tool.** Each one asks `tools/_policy.py` before each step. If that can't answer, the step isn't done. It steers an
  agent early and tells it why; the sandbox and the check before landing are what hold it.
- **Every agent works in its own checkout and can reach nothing else.** It can't push or see any login. Scripts do that for it.
  Git runs in the sandbox as well wherever an agent has been, because a checkout's own setup can tell git to start programs. What lands is checked in a
  copy that no agent can reach.
- **On GitHub the factory is itself.** It acts as its own GitHub Apps, `NAME[bot]`, with tokens for one repository that last an hour. It never acts as a person,
  so what people did and what the factory did are never confused. Without an app it stops.
- **It listens to the repository's owner and its own apps, and to nobody else.** So a repository can be public. Issues, pull requests, comments and reviews
  by anybody else are as if they weren't there: they start nothing, no agent is told of them, and no pull request of a stranger's is checked, fixed,
  merged or reviewed. The factory knows its own words by who GitHub says wrote them, never by a mark in the text, which anybody can paste.
- **One app builds and another approves,** because GitHub lets nobody approve their own work. The builder pushes and opens pull requests. The approver says what
  each gate found, approves and merges. So GitHub itself can refuse whatever hasn't been through the gates, also from the factory.
- **Prompts start almost empty.** We add a line when we have seen an agent go wrong without it, and try again without it when a better
  model arrives.

The test for every part: **could we delete it in six months without touching the rest?**

## Where it runs

Wherever we want, on one machine or several. For example, someone explores on their laptop while two others do the factory's work: a newer
one with plenty of memory, and an older Intel one for what only Intel can do.

- **Each machine says what it is** in a small private file that isn't committed, which also holds its logins: `is = ["mac", "intel"]`.
- **Any machine can take any job, unless the job says otherwise:** `on = "intel"`.
- **An issue can ask for a kind of machine too,** with a label: `on:intel`.
- **Two machines never do the same job.** A machine claims a job before it starts, by pushing a branch named after it, such as `factory/issue-123`. Git lets only one of
  them succeed. The finished work takes the claim's place on that branch, and the pull request comes from there. The machines don't need to know about each other, so
  adding one is starting `factory` on it.
- **Each machine says that it is there,** so the dashboard can tell "waiting for intel, last seen 3 hours ago" from "being built". What a machine was
  building when it went away is started again when it is back. To let another one start again, delete the branch.
- **Numbers are compared only with numbers from the same machine.** Otherwise the product would seem to get slower whenever the older one measured
  it. Both sides of a trial run on the same machine too.

## Installing and updating

**To install it,** a person opens their project in any agent and says: *"Install the factory from <this repository's address>."* `INSTALL.md`
tells the agent how. It finds out what it can about the project by itself, writes the config, checks that it works, and tells the person what it set up.

The project gets **its own copy**, committed in `.factory`. It is theirs, so they and their factory can change any of it. There are no layers of
defaults and overrides. The copy remembers where it came from and which version it was. The factory is MIT licensed, and
the license travels with every copy.

**To update it:**

1. `factory updates` says whether there is a newer release.
2. When a person says yes, the agent in their project merges it. It has the version they started from, their copy and the new one, so it
   can tell what they changed. The record of trials says why.
3. It sorts out any conflicts. A change that won its trial here is kept, unless the new version does the same thing itself.
4. The result gets the same check as any other change to the factory.

Nothing updates by itself.

## Out of scope

- **Work from outside.** Only the owner's requests count, so a repository that an organization owns has nobody who can ask. There is no list of other
  people to trust, and no label that lets an outsider's issue in. That is worth it when there is enough outside work to sort through.
- **Sharing numbers between projects.** Each project learns from its own.
- **How a reply in Slack gets back to the issue.** Each project uses whatever connector suits it.
