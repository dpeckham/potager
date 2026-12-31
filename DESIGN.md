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
    main <--> care["<b>Agents on a schedule</b><br/>the ones you turned on:<br/>security, speed, docs, ..."]
    main --> release(["<b>Release</b><br/>a person decides"])

    classDef person fill:#dbe7ff,stroke:#2563eb,color:#111
    classDef potager fill:#f1f1f1,stroke:#777,color:#111
    class explore,gone,release person
    class issue,pr,build,gates,fix,review,main,care potager
```

Blue is a person. Grey is the potager. People decide what to ask for and what to release. The potager also improves itself, which is a
[loop of its own](#the-potager-improves-itself).

## Everything has its place

Someone who works in a single chat window uses it for everything: researching, working out what the product should do, getting it built, and
fixing the thing that builds it. It all gets tangled. Here each has a place, and each ends in something different.

| What you are doing | Where | What comes out |
|---|---|---|
| Finding something out | Any chat | An answer, kept if it is worth keeping |
| Working out what the product should do | Exploring | An issue or a pull request |
| Getting it built | The potager; you don't have to do anything | A change in `main` |
| Deciding what customers get | The release page | A release |
| Making the potager better | Any chat | An issue for the potager, or a trial |
| Seeing where everything is | The dashboard | What needs you, and what is pending, being worked on and done, with the step each thing is at and why something is stuck |

**This is order, not rules.** People can say anything anywhere, and **submit** works out what it is: "the settings page is confusing" is about
the product, "builds take forever" is about the potager. If one conversation held both, it files both, separately.

The one firm line is between the product and the potager. **A change to the product can't also change the potager**, or we could never tell
which of them made things better. The files say which it is, so nobody has to label it. A change that touches `.potager` is one to the potager, and
everything it changes has to belong there: `.potager`, `.agents`, `.claude`, `.github`, `AGENTS.md` or `CLAUDE.md`. Any other is one to the product, and may
change those shared files too.

## Explore

Exploring is how a person finds out what they want. It has to be fast, so it has none of the potager's rigor. It starts from the product
as it is now, and can end in an answer, a picture, a specification or working software.

**We don't build a tool for this.** T3 Code, Slack, Grokbot or whatever comes next will do. The person shouldn't need to know about
branches, terminals or pull requests.

What we give those tools is a few short **skills**:

| Skill | What it tells the agent |
|---|---|
| **explore** | Start from the product as it is now, show rather than tell, stay away from production and customer data |
| **submit** | Turn what the person decided into something the potager can use |
| **attach-pictures** | Put a picture on an issue or pull request, because agents tend to think that GitHub doesn't take any |
| **add-agent** | Add an agent on a schedule to the potager |

They have to work in any agent, because we can't know which one a person will use:

- **One copy, in the open [Agent Skills](https://agentskills.io) format,** kept in the project so that they come with it. Where a tool looks for skills in a folder of
  its own, that folder points to the same copy.
- **Plain words.** They name no agent, and use no feature that only one of them has.
- **They say what the result should be, not which tool to use.** An agent on a laptop may file an issue from the command line, and one in
  a chat may use its own connection to GitHub. The potager can't tell the difference.
- **An agent without skills can be given the same text** as ordinary instructions.

Pictures are attached to the issue or pull request itself. The GitHub command line does that with
[`--attach`](https://docs.github.com/en/github-cli/github-cli/attaching-files-with-github-cli).

**A picture is better than a description of it.** The skills suggest showing something early, and versions beside each other to choose from. Agents are asked for
pictures of what people will see, or have to decide on, and the potager puts them under whatever it tells a person: that something is built, repaired, stuck, or
needs an answer. GitHub takes uploads from a person's login, but not from an app (tried in December 2026), so those are kept with the records and shown from there, for as long as the records are kept in full.

For the product, **submit** turns "I want this one" into:

- **an issue**, when the idea was only described or drawn
- **a pull request**, when it was built and the person likes it

Either one says what they want, why, and what they hope it will do, with the pictures. The tool writes that, not the person. Something already
clear, such as a bug or a single screenshot, can skip exploring and be an issue straight away.

An idea for later is always an issue, also when it was built, with its hold label (`potager:hold` by default). The dashboard shows it under *On hold*.
With `require_label` under `[issues]`, the rest of the backlog waits under *Waiting for opt-in* until it has that label. A hold wins over approval.
The submit skill puts the right labels on at creation. The potager includes the required label when it files work for itself and leaves it off questions for people.

Pull requests have their own optional `require_label` and `hold_label` under `[pull_requests]`. The potager applies the required label when it opens one.
Changing an issue's labels leaves a running build and any existing pull request alone. Each worker reads the item's labels again after claiming it,
and the merger checks again before each attempt. A comment, a failed check and `potager:urgent` all wait for the same permission to start.

Two things that GitHub says keep a build from starting in the same way, and it starts by itself once they no longer hold:

- **An open issue blocks it**, by GitHub's own *blocked by* links, not by words in the text. The blocker counts for as long as it is open, also
  when it is on hold or waits for a person. Issues that block each other in a circle can never start, so they are under *Needs you*.
- **Its status is "Draft"**, so it is still being written. Only that name counts: "Backlog" is in the same category and is built, as is an issue
  without a status. GitHub's statuses are a preview and can change, so when they can't be read, no issue is started, and the potager says why.

`potager:urgent` gets around neither.

## The path to `main`

**Merging is fast and can be undone. Releasing is deliberate.** So the way to `main` is as light as it can be: no person has to approve anything
along it, and whatever is slow happens afterwards. Everything goes the same way, whether a person made it while exploring, an agent on a schedule
did, or the potager is changing itself.

1. **Build.** An agent turns an issue into a pull request. A bug has an agent of its own, which first makes it happen and then repairs what causes it. What was built while exploring is one already.
2. **Gates.** Every gate has to say yes to exactly this version. At first there is one, which runs the project's fast check. How much that checks is up to
   the project: "does it compile" is a gate, and so is an hour of tests on two kinds of machine. A script also looks for secrets, and for changes to the
   product that change the potager too.
3. **Fix.** A no goes to an agent, not to a person. After two repairs that weren't enough, it [asks a person](#when-the-potager-has-a-question), who can also accept what a
   reviewer found. A check that fails can't be accepted.
4. **Merge.** If `main` moved on meanwhile, git puts the two together first and the gates look again. So what was checked is what lands.
5. **Review,** once it is in `main`. An agent reads it, preferably with another model than the one that built it.

A gate with a kind of machine of its own waits for one: **if that machine is off, the work waits, and the dashboard says so.** The person built the potager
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
  first. So is every pull request that changes `.potager`, so that work on the product can't slip a change to the potager through.

A reviewer that looks before merging may make a **small repair** itself, or settle a conflict, so that a typing mistake doesn't take another round. What is
small isn't its own judgement. Scripts allow it once for each pull request, up to 20 lines, only in files that the pull request already changes, and never in the
tests, the check or the potager. The gates run again, and a different model looks at the repair after it is merged.

That leaves something to a model that used to be settled by scripts, so **the dashboard keeps score:** how often those repairs turned out wrong, beside work
that was sent back and work that was good as it was. The [retrospective](#the-retrospective) gets the same numbers, and can suggest to stop allowing them.

### When `main` breaks

Two changes can each be good and not work together, and people can push to `main` directly. A script runs the fast check on whatever lands that no gate saw
in exactly this form. If it fails, the script finds the change that did it, takes it out again, and asks for it to be built again. Repairing it in place would keep everybody else waiting.

## When the potager has a question

The best question is one it never has to ask. In order of preference:

1. **Ask while the person is still there.** **Submit** asks what a builder would need to know, before anything is filed.
2. **Decide, and say so.** Undoing is cheap, so the builder takes its best guess and notes what it assumed.
3. **Ask only when it can't sensibly go on:** it needs something only a person has, it can't be undone, the request contradicts itself, or a
   trial comes down to taste.

**Every question looks the same,** whichever agent asks. It is headed "Needs a human", and says why. Then comes each thing to decide: the problem in plain
words, and at most three options with their pros and cons, the recommended one first. Pictures go under them, and technical details are folded away. An answer can be as
short as `1A, 2B` or `all recommended`. Agents write down only what there is to decide, and `core/asking.py` lays it out. If it can't read that, the person gets
what the agent said, so no question is lost.

**The question is kept on the issue or pull request.** GitHub is where the agents look, and where the reason is still on record later, so the answer goes there
as a comment. With `notify` set, the person also gets a message, such as in Slack, which is where people will see it.

- Only the work that needs the answer waits.
- Leaving things as they are can be an answer too. On an issue, that closes it.
- A question about work that somebody asked for is assigned to them.
- An agent that nobody waits for files an issue too, when it needs an answer, and when it couldn't do its job. It is assigned to the repository's owner, or
  to nobody if that is an organization: then `notify` tells the team. It asks once, and closes the second kind itself when it works again.
- Passwords and keys never go in Slack or on an issue.

Sending is one line in the config that names a script, so Slack can be swapped for something else.

## Agents on a schedule

These do the engineering a product manager shouldn't have to think about: security, performance, long tests, dependencies,
documentation, tidying up, the product's style, and what external services will cost.

They are **many independent agents, each on its own schedule**. They don't know about each other, and nothing waits for them. Each has
a short prompt that says what to care about. It works on `main`, and its repairs take the same path as everything else. It doesn't start if there
is nothing new to look at, and a script of its own can say what counts as that.

Long tests need no judgement while they pass. The potager runs `full_check` itself and notes the commit it passed on, and the `run-all-tests` agent
is only woken when it fails. A pass counts only for the agent that ran it, so one kind of machine never stands in for another.

Adding one is a few lines in `potager.toml` and a folder with its name. Turning it off is commenting out its lines in `potager.toml`.

## Measuring

**The rule is to measure everything.** A **probe** is any script that prints numbers. Probes are separate from the agents, because nothing
keeps its own score.

| | For example |
|---|---|
| The product | speed, memory, size, test results, whatever matters for this one |
| Customers | who uses a feature, whether it did what was hoped |
| Money | what it costs to run, and what it earns |
| The potager | time from "I want this" to "I have it", cost, how often the first try is kept |
| Each agent | time, tokens, cost, and what became of its work: landed, nothing to repair, stuck or undone |

The person in charge says how much each number counts and which direction is better. When one gets worse, **speed-it-up** wins it back. Once a week it also looks for the next thing to gain.

## Release

This is the person's one real decision about what customers get. The dashboard shows:

- what changed since the last release
- what got better and what got worse
- what hasn't been measured or reviewed yet
- whether the latest commit has passed `full_check`

It may suggest an answer, and its advice never stops one. `potager try` runs the product, and `potager release VERSION` releases the newest version that has been
measured, so `measure-it` has to have run. The only other thing a release has to have is a pass of `full_check`, if there is one: on a commit that hasn't passed
yet, it is run first. With tests agents for several kinds of machine, it has to have passed for each.

## The potager improves itself

The potager is judged as strictly as the product. Its setup is files in the project, so a change to it is an issue, gets built, passes the
gates and lands in `main` like any other. What it does when it lands depends on what was asked:

| | For example | What lands |
|---|---|---|
| **The potager has a suggestion** | "Codex would build this for less" | What the person answers: the change, a trial of it first, or nothing |
| **A person has a complaint** | "Builds take forever" | The builder looks for the cause, and repairs it |
| **A person gives a direction** | "Use Codex for builds" | What they choose after a [pause](#a-pause-before-a-direction): a trial, or the change itself |
| **Something is broken** | A script crashes | The repair, at once |

#### A pause before a direction

A change to the product affects one thing. A change to the potager affects everything built after it, and it is easy to ask for one out of
frustration with a single bad result. So before a direction is filed, **submit** asks the person to stop and think, once, in the same
conversation. It says:

- what it understood, and what else the change would affect
- what the record shows: whether the problem is a pattern or happened once, and whether this was tried before
- that another tool, model or prompt for a builder can run alongside the potager as it is, until it proves better

Then it asks: **try it, or just do it?** It suggests the trial, unless the record gives a reason not to. For example:

> You want Codex to do the builds. Claude's last 30 builds were kept first time 26 times, and the one that annoyed you today was one of the
> other four. I can run Codex alongside Claude and switch when it proves better. Or I can switch now. Which would you like?

The person's answer is final, and nobody asks again.

#### The retrospective

**conduct-potager-retrospective** is an agent that looks at the potager itself. Every two weeks it reads what each run took and what became of the work, and looks
for waste, for what keeps failing, and for what lands on a person and shouldn't. It can be about anything: another model, a shorter prompt, one agent fewer.
It changes nothing. It files one issue with its best suggestion and the numbers behind it, and makes no other until that is answered or closed.

**A person decides how their potager works.** The answer is a comment, and then the change is built, reviewed and merged like any other.

#### How the potager can safely change itself

- The potager as it is now builds the change and checks it. Runs already going finish on the version they started with, and new ones use the new version.
- The fast check for a potager change is that the potager still starts with it.
- If runs start failing after a change, a script goes back to the last version that worked. It needs no agent, because the agents may be what
  broke.

### Trials

> hunch → trial → evidence → a person decides

**A trial is for when a person wants proof first.** The change runs alongside the potager as it is. The potager does its job and lands it as usual, so nobody waits. Then
the trial does the same job from the same commit, without being able to see how it was done the first time. Its work is only compared, so every
job is paid for twice.

For now a trial can change only an agent that builds from issues: its prompt, its tool, its model, or how hard it thinks.

**Numbers say when a trial is over, not an agent.** **run-potager-trial** is a script, and a trial needs it turned on. If the change proved better, it asks the person whether to have it. If it
proved worse, or there is no clear difference after 20 jobs, the potager stays as it is, and the builder puts the trial away.

**What makes it rigorous:**

1. **One difference at a time.** Otherwise we won't know what helped.
2. **Say first what should happen:** which number should fall. This is written down before the trial starts.
3. **Neither side judges itself.** Scripts run the same check on both results and compare the numbers.
4. **Count everything,** including failures and the cost of the trial. Cheaper but worse is not an improvement.
5. **Run until the difference is unlikely to be luck.** A script works that out, with a test that stays honest when it is looked at along the
   way. Only then is the person asked, who weighs everything else: what got worse, and whether the gain is worth having.
6. **It has to prove better.** If it is worse, or there is no real difference, the potager stays as it is.
7. **One trial at a time for each part of the potager,** so that two trials can't muddy each other.
8. **A trial can't touch what judges it:** the probes, the fast check, or what agents can reach. Only a person changes those.
9. **Keep the record.** Hunches that failed are kept with their evidence, so nobody tries them again without a new reason.

Why something was decided is kept with the trial, and undoing it is one request. Every run
records which version of the potager did it, so a change in the numbers can be traced to a change in the potager.

**Taking things out counts too.** The retrospective would rather take an instruction out than put one in. That is how the potager stays light.

## How it is made

**Almost everything is a script that may or may not call an agent.** There is one command, `potager`, and each agent is a folder with its name:

```
.potager/
  potager              the command
  potager.toml         every setting: the project's commands, how much each number counts, the agents, and what they may not do
  agents/
    build-feature/     prompt.md: what it is told
    speed-it-up/       and `before`, a script that runs first and says whether there is anything to do
    keep-it-on-brand/  and `after`, a script that acts on what the agent answered
    measure-it/        only `run`, a script that does the job without an agent
    ...
    _shared/           what more than one agent is told, such as how to ask a person something
  probes/              the scripts that measure the product
  trials/              what is being tried, and in trials/done what came of it
  tools/               one small launcher for each agent tool, the sandbox, and Slack
  core/                the machinery
```

**Nothing runs that a person didn't turn on.** Every agent comes commented out in `potager.toml`, so a new potager does nothing: `potager` says that nothing is
enabled, and stops. People turn agents on one at a time, as they come to know what each does.

**Reading `potager.toml` shows the whole potager.** The folders have only what doesn't fit in a setting: prompts and scripts. An agent is a few lines in it:

```toml
[agents.find-security-holes]
about = "Finds and repairs security problems"
when  = "1d"       # a time, or what it waits for: see below
tool  = "codex"
on    = "intel"    # only on a machine that says it is this; most agents leave it out
deny  = [{ edit = ".potager/*", why = "That is the potager, not the product." }]   # on top of the [[deny]] for everybody. Or `run`, for a command
changes = '(?!\.potager/)'   # the only files it may change: here, all but the potager's
```

**A caretaker can't change the potager.** Nobody asked for what it does, so nobody would expect that. `deny` says so when it tries, which saves it the
work, but a shell command gets around it. `changes` is what holds: a script compares it with the finished work, and sends back what doesn't fit. Those who
build what a person asked for can change the potager, because a person can ask for that.

`when` is what joins the agents together. Each starts by itself when it sees something on GitHub that is for it, and what it leaves there is what the next one
sees:

| `when` | The agent starts | The ones that come with it |
|---|---|---|
| `issue` | when somebody asks for something, or answers. An issue with the label `bug` goes to fix-bug | **build-feature**, **fix-bug** |
| `pull` | on every new version of a pull request. It is a gate | **check-pr**, a script |
| `failed` | when a gate said no, or a person said something about a pull request | **revise-pr** |
| `ready` | when every gate said yes | **merge-pr**, a script |
| `merged` | afterwards | **review-changes** |
| `main` | when something landed | **revert-broken-main**, **measure-it**, **speed-it-up**, **run-potager-trial** |
| a time | that long after it last did | the rest |

Another gate is a few more lines. One that only has a check of its own needs no folder:

```toml
[agents.check-pr-intel]
about = "Runs the fast check on Intel"
when  = "pull"
on    = "intel"
check = "mise exec -- make test"   # without this, the project's own
```

| Command | |
|---|---|
| `potager` | Start what is turned on, and keep going. With nothing on, it says so and stops |
| `potager agents` | Every agent: which are on, when they run and what they last did, and which are off |
| `potager run NAME` | Run one agent now. With a number, on that issue or pull request |
| `potager dashboard` | A web page with what needs a person and where everything else is, step by step, the numbers as graphs, what is in the next release, and what each agent is doing and when it runs next. A scheduled agent can be run now from it: it is queued, and starts when there is room. A newer potager can be brought in from it. Its data is at `/api`, for other dashboards and agents |
| `potager release` | What would be released. With a version, release it |
| `potager try` | Run the product |
| `potager check` | Run the fast check on `main` as it is, to see that this machine can do the work |
| `potager updates` | Whether there is a newer potager, and what is new in it. With `--apply` it brings in that version |
| `potager trials` | What is being tried, what was tried, and what came of it |
| `potager status` | What needs you, what is moving, what is waiting and for what, and what it has cost |

- **Scripts don't call each other.** Each reads from Git and GitHub, does one job, and writes back. If one crashes, run it again.
- **Git and GitHub hold everything**. Where a piece of work is follows from its issue, its pull request, the result that each agent put on the newest commit,
  and the comments. It is worked out again at every look, in `core/flow.py`, and kept nowhere else. The dashboard is a view of that, for people who don't want to
  read GitHub.
- **Agents look every 30 seconds,** and again as soon as one is done, so handing over takes no time worth saving. Checks and merges always have room beside long
  builds.
- **A potager that is behind its own base branch says so,** with the reason and what to do, and goes on: the old version did work. It never touches what a person
  has in the checkout. What it says is worked out in `core/outdated.py`, right after a fetch, since without one nobody knows what is newest.
- **The records are in Git too.** What each run was told, did and cost, and every number measured, is in the project's repository, on a
  branch of its own, `potager-records`. On `main`, every measurement would look like something new to measure.
- **A run says where its time went:** to the AI, or to ordinary programs, and what those were for: reading, editing, building, testing, the fast check,
  landing. That tells whether a faster model or a faster build would help. It is worked out from the steps every launcher records anyway, in `core/phases.py`.
- **The records don't grow for ever.** The last 30 days are kept in full, 3 months as an average for each day, and 12 months as an average for each week. Older
  than that goes, and so does the branch's history when a month ends. If this becomes unwieldy we will use a database; only
  `core/records.py` knows how it is stored.
- **One small launcher for each agent tool** is all that knows how to call it. Changing the agent for a job is changing a word.
  mise gets the tools, in the versions that `potager.toml` names.
- **An agent is told only what is in the potager.** Not the instructions, skills, hooks or settings that the project or the person has for the same
  tool, and nothing that an earlier agent left behind. So what an agent does follows from `.potager`, and a trial compares what it says it compares.
- **A rule means the same in every tool.** Each one asks `tools/_policy.py` before each step. If that can't answer, the step isn't done. It steers an
  agent early and tells it why; the sandbox and the check before landing are what hold it.
- **Every agent works in its own checkout and can reach nothing else.** It can't push or see any login. Scripts do that for it.
  Git runs in the sandbox as well wherever an agent has been, because a checkout's own setup can tell git to start programs. What lands is checked in a
  copy that no agent can reach.
- **On GitHub each person's potager is itself.** It acts as GitHub Apps that belong to whoever runs it, `NAME[bot]`, with tokens for one repository that last an hour. It never
  acts as a person, so what people did and what the potager did are never confused, and it shows on whose machine something was done. Who asked for it is in the issue. Without an app it stops.
- **The potagers of several people work as one.** Each says which apps it works as, with a ref such as `refs/potager-apps/NAME`. The others take what such an app writes for the
  potager's own while GitHub says that its owner can write to the repository. An app keeps its access when its owner loses theirs, so the owner is what counts. GitHub doesn't tell
  whose a private app is, but installs one only where its owner is, so it counts as the repository's owner's. Whatever opened it, a pull request from a branch of this repository keeps that branch: nobody builds over it.
- **Whoever runs a potager pays for it, so it builds and repairs only what they asked for,** until they set `builds_for = "anyone"`. What nobody asked for, such as what a
  scheduled agent found, is for whoever is there, and so are checks, reviews, merges and schedules. No label hands work to somebody, because whoever can triage could then spend their subscription.
- **The project says which agents there are, and each machine which of them it starts by itself.** `[agents]` in `machine.toml` can leave any of them to others, or all but some. It can't turn on
  one that `potager.toml` leaves off, because what an agent does lands for everybody, and a gate that only one machine knows would hold nobody else back. A gate that is off on a machine
  is still needed there: another has to do it, unless the build passed the same check already.
- **A machine can choose the tool, model and effort of an agent, and nothing else about it.** Those are what a person pays for and has a login for. What the agent is told, may do and
  is held to is the project's, so what lands was judged by the same rules wherever it was made.
- **It listens to whoever can write to the repository and to their potagers' apps, and to nobody else.** GitHub knows who can, so the potager has no list of its own, and
  who loses that access loses the potager too. They can have code built and merged, on the project's machines and at its cost. If two people answer a question
  differently, the last answer counts. An organization's moderators can change what others wrote without being able to write to the repository, so an
  issue that somebody like that changed last waits until a person has looked at it, and no agent is told what they wrote. Apps write into pull requests all the time,
  so there it is only left out. Whoever can triage can set labels, and so start or hold what a person or the potager wrote, but not put words in it. So a repository can be public. Issues, pull requests, comments and reviews
  by anybody else are as if they weren't there: they start nothing, no agent is told of them, and no pull request of a stranger's is checked, fixed,
  merged or reviewed. The potager knows its own words by who GitHub says wrote them, never by a mark in the text, which anybody can paste.
- **One app builds and another approves,** because GitHub lets nobody approve their own work. The builder pushes and opens pull requests. The approver says what
  each gate found, approves and merges. So GitHub itself can refuse whatever hasn't been through the gates, also from the potager. Both are the same person's, so it isn't a
  second person's yes. What a gate found counts whoever's approver says it.
- **Prompts start almost empty.** We add a line when we have seen an agent go wrong without it, and try again without it when a better
  model arrives.

The test for every part: **could we delete it in six months without touching the rest?**

## Where it runs

Wherever we want, on one machine or several. For example, someone explores on their laptop while two others do the potager's work: a newer
one with plenty of memory, and an older Intel one for what only Intel can do. For now they run macOS or Linux. The goal has Windows too, but there is no
sandbox for it yet.

- **Each machine says what it is** in a small private file that isn't committed, which also holds its logins: `is = ["mac", "intel"]`.
- **Any machine of the same person can take any job, unless the job says otherwise:** `on = "intel"`.
- **An issue can ask for a kind of machine too,** with a label: `on:intel`.
- **Two machines never do the same job.** A machine claims a job by pushing a hidden Git ref such as `refs/potager-claims/issue-123`.
  Each claim says which locks it holds. The same atomic push advances `refs/potager-locks/version` from the value the machine saw. If another machine
  got there first, it checks the locks again. Once the work is ready, one push publishes `potager/issue-123` and takes the claim away.
- **Readers can share an issue or pull request.** Set `lock = "read"` for independent checks. The default, `"write"`, gives the agent the issue or pull
  request to itself. Use it for repairs, including reviews that can push a fix. Merging also takes `named_lock = "merge"` so only one merge changes the base at a time.
- **Agents without an input share** `named_lock = "caretaking"`. Give two agents `named_lock = "documentation"` to let one of them work alongside
  other caretakers. A lock name can be any nonempty string. It has no effect on the branch name. Separately, `alone = true` keeps the local machine free of other jobs.
- **Each machine says that it is there,** so the dashboard can tell "waiting for intel, last seen 3 hours ago" from "being built". What a machine was
  building when it went away is started again when it is back. If that run has stopped, another machine can take over once you run
  `git push origin --delete refs/potager-claims/issue-123` for that job. Update all machines together. New versions respect older branch claims,
  but older versions cannot see hidden claims.
- **Numbers are compared only with numbers from the same machine.** Otherwise the product would seem to get slower whenever the older one measured
  it. Both sides of a trial run on the same machine too.

## Installing and updating

**To install it,** a person opens their project in any agent and says: *"Install the potager from <this repository's address>."* `INSTALL.md`
tells the agent how. It finds out what it can about the project by itself, writes the config, turns on the agents the person wants, checks that it works, and tells the person what it set up.

The project gets **its own copy**, committed in `.potager`. It is theirs, so they and their potager can change any of it. There are no layers of
defaults and overrides. The copy remembers where it came from and which version it was. The potager is MIT licensed, and
the license travels with every copy.

**To update it:**

1. `potager updates` says whether there is a newer release. With `follow = "latest"` under `[upstream]` it tells of every change, released or not.
   The dashboard says so too, with what is new and the notes of the releases, which say what a person has to do. It looks once an hour.
2. When a person says yes, with **Update** on the dashboard or `potager updates --apply`, the potager files an issue for exactly the version they saw. Whoever builds issues brings it in: git merges the
   version they started from, their copy and the new one, so what they changed is kept, and that takes no agent.
3. The agent only settles what git can't. A change that won its trial here is kept, unless the new version does the same thing itself. If both can't be kept, it asks.
4. The result gets the same check as any other change to the potager.

An older updater can bring in the submit skill but can't add its reminder to the project's root instructions. When the upgraded potager starts,
it proposes the missing reminder in one pull request. All machines use the same branch and respect a person's decision to close it.

To publish a stable version of the potager, raise `version` under `[upstream]` in `potager/potager.toml` and push the matching Git tag
(for example, `v0.5.0`) on the merged commit. A GitHub Release page is optional. Reserve the lines below an annotated tag's subject
for instructions that need a person, since they stop unattended updates.

Only somebody at the machine can press **Update**, unless `others_may_update` under `[dashboard]` in its `machine.toml` is true: a newer potager is code that runs there.

Nothing updates by itself, unless somebody turns on `update-potager`. It does the same without a click, once a day, with a `follow` of its own. A version with notes is left to a
person, because a script can't tell whether they ask for something. So is one that was asked for before and didn't stay.

## Out of scope

- **Work from outside.** Only requests by people who can write to the repository count, and no label lets an outsider's issue in. That is worth it
  when there is enough outside work to sort through.
- **Sharing numbers between projects.** Each project learns from its own.
- **How a reply in Slack gets back to the issue.** Each project uses whatever connector suits it.
