# Potager

**potager** *(noun)* — `/pɔ.ta.ʒe/` (`poh-tah-ZHAY`, English `/ˌpɒt.əˈʒeɪ/` or `/poʊˈtɑː.ʒeɪ/`). Short for the French *jardin potager*: a small, structured kitchen garden tended for daily use, combining practicality with deliberate design. The name draws on [@poteto](https://github.com/poteto)'s garden analogy for agent-driven codebases—tending an environment rather than running an assembly line.

People decide what they want and what ships. Agents do the rest.

- [`GOAL.md`](GOAL.md) says what we want and why, and [`DESIGN.md`](DESIGN.md) how.
- **To install it,** open your project in any agent and say: *Install the potager from `https://github.com/dpeckham/potager`.* [`INSTALL.md`](INSTALL.md) tells it how.
- **Migrating from `.factory`?** See [Migrating from `.factory`](INSTALL.md#migrating-from-factory) for a prompt you can paste into any agent.

**Who it listens to:** everybody who can write to the repository, and the GitHub Apps of their potagers. What anybody else opens or writes is left alone, so the repository can be public.

**Everybody who runs it has bots of their own.** You make two GitHub Apps once, with `.potager/potager apps`, and use them in every repository that you work on. Whoever has a
repository installs them there. So GitHub shows whose potager did what. Several people can run one for the same project: they share the work, and yours builds only what you
asked for, unless you say otherwise. [`INSTALL.md`](INSTALL.md#joining-a-project-that-has-the-potager) says how to join.

**It does nothing until you say so.** Every agent comes switched off. Turn on the ones you want in `.potager/potager.toml`, where a line says what each does. With none on, `.potager/potager` says so and stops.

| The agents | What they do |
|---|---|
| **Workers** | Take an issue or a pull request all the way: `build-feature`, `fix-bug`, `check-pr`, `revise-pr`, `merge-pr`, `review-changes` |
| **Caretakers** | Each looks after one thing in the product: `revert-broken-main`, `run-all-tests`, `find-security-holes`, `update-dependencies`, `update-docs`, `tidy-up`, `keep-it-on-brand`, `measure-it`, `speed-it-up`, `optimize-external-api-use`. [`OPTIONAL_CARETAKERS.md`](OPTIONAL_CARETAKERS.md) has ideas for more |
| **Potager improvers** | Look at the potager itself, and you decide what changes: `conduct-potager-retrospective`, `run-potager-trial` |

**To ask for something,** say what you want to any agent in your project, and tell it to submit it. Or write an issue. By default, you can save one for later by adding `potager:hold` as you file it. The potager also waits while an issue's status on GitHub is "Draft" or an open issue blocks it.

**With an existing backlog, start with opt-in.** In `.potager/potager.toml`, choose issues and pull requests independently. You can use the same two GitHub labels for both.

```toml
[issues]
require_label = "potager:go"
hold_label = "potager:hold"

[pull_requests]
require_label = "potager:go"
hold_label = "potager:hold"
```

Put `potager:go` on an issue to have it built. The potager adds the required PR label when it opens a pull request. Put it on a person's PR to have the enabled agents take it up.
To pause either one, add `potager:hold`, even if it already has `potager:go`. Take off the hold to resume. The dashboard shows **On hold** and **Waiting for opt-in** separately.

**To take everything except what you set aside,** omit `require_label` in either section or both.

```toml
[issues]
hold_label = "potager:hold"

[pull_requests]
hold_label = "potager:hold"
```

The names are yours to choose. Without any settings, only issues have a hold label (`potager:hold`), and neither needs a label to start.
Labels govern new work. A running build continues, and once a PR exists, its own labels apply. Permissions, checks and agent settings still count.
Leave `merge-pr` off to merge by hand.

**When it needs you,** it says so on the issue or pull request, under the heading "Needs a human", with the choices and the one it recommends. Answer in a comment, such as `1A, 2B`.

**It needs** macOS or Linux, Python 3.11 or newer, `mise`, and a repository on GitHub, yours or an organization's. [`INSTALL.md`](INSTALL.md) has the rest.

**To run it:** `.potager/potager` starts what you turned on and keeps going. `.potager/potager dashboard` shows what needs you, where everything else is, and the numbers as graphs. `.potager/potager help` lists the rest. When a change to the potager lands, a running one finishes what it is doing and then reloads itself. When it can't, such as when its checkout is on another branch, it goes on as it is, and says there and on the dashboard how far behind it is, why, and what to do.

**The dashboard** is a web page at `http://localhost:8700/` for as long as the potager runs. It says what needs you, with the choices, and shows what is pending, being worked on and done. Below that are
the agents, their history, the next release and the numbers. It opens at once and fills in what is on its way when GitHub has answered. It updates itself every 30 seconds, or when you click the circle at the top, and **Old view** goes to the page as it was before. **Run now** starts a scheduled agent as soon as there is room. When there is a newer potager, it says what is new, and **Update** brings in exactly that version. Everything on it is also JSON, for other dashboards and agents: `/api` is all
of it, and `/api/board`, `/api/graphs`, `/api/advice`, `/api/changes`, `/api/releases`, `/api/agents`, `/api/runs` and `/api/trials` are its parts. They wait for GitHub, unless you add `?local`: then you get what this machine knows already, without the board. To reach it from
other machines, say so in `.potager/local/machine.toml`. There is no password, and whoever can open the page can press **Run now**, so use an address on a private network, never a public one:

```toml
[dashboard]
host  = "100.64.0.7"       # this machine's address on that network
names = ["potager-mini"]   # what else people call it
```

**Update** works only at the machine itself, since a newer potager is code that runs there. Everybody else sees the command instead. `others_may_update = true` under `[dashboard]` lets whoever can open the page press it.
Behind a proxy on this machine that counts as everybody else too. This keeps a click from doing it by mistake. It is no lock against somebody who can reach the page and makes up what a browser would say.

**To give something back,** ask any agent in your project: *Send our improvements to the potager back as a pull request, the ones that would help every
project.* Your copy remembers where it came from, so the agent knows where to send them. [`INSTALL.md`](INSTALL.md#giving-back) tells it how.

| | |
|---|---|
| [`potager/agents/`](potager/agents) | A folder for each agent, with its prompt and scripts. Schedules are in `potager.toml` |
| `potager/` | What a project gets, as `.potager`: the agents, the command, its settings, and the machinery |
| `skills/` | What the people's own agents get: **explore**, **submit**, **attach-pictures** and **add-agent** |
| `tests/` | `python3 tests/run.py` runs all of them, several at once. `python3 tests/run.py fast` takes seconds, `slow` is the rest. They use no network and no real agent |

MIT licensed. Every copy carries the [license](LICENSE).
