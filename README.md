# Potager

**potager** *(noun)* — `/pɔ.ta.ʒe/` (`poh-tah-ZHAY`, English `/ˌpɒt.əˈʒeɪ/` or `/poʊˈtɑː.ʒeɪ/`). Short for the French *jardin potager*: a small, structured kitchen garden tended for daily use, combining practicality with deliberate design. The name draws on [@poteto](https://github.com/poteto)'s garden analogy for agent-driven codebases—tending an environment rather than running an assembly line.

People decide what they want and what ships. Agents do the rest.

- [`GOAL.md`](GOAL.md) says what we want and why, and [`DESIGN.md`](DESIGN.md) how.
- **To install it,** open your project in any agent and say: *Install the factory from `https://github.com/dpeckham/potager`.* [`INSTALL.md`](INSTALL.md) tells it how.

**Who it listens to:** everybody who can write to the repository, and the GitHub Apps of their factories. What anybody else opens or writes is left alone, so the repository can be public.

**Everybody who runs it has bots of their own.** You make two GitHub Apps once, with `.factory/factory apps`, and use them in every repository that you work on. Whoever has a
repository installs them there. So GitHub shows whose factory did what. Several people can run one for the same project: they share the work, and yours builds only what you
asked for, unless you say otherwise. [`INSTALL.md`](INSTALL.md#joining-a-project-that-has-the-factory) says how to join.

**It does nothing until you say so.** Every agent comes switched off. Turn on the ones you want in `.factory/factory.toml`, where a line says what each does. With none on, `.factory/factory` says so and stops.

| The agents | What they do |
|---|---|
| **Workers** | Take an issue or a pull request all the way: `build-feature`, `fix-bug`, `check-pr`, `revise-pr`, `merge-pr`, `review-changes` |
| **Caretakers** | Each looks after one thing in the product: `revert-broken-main`, `run-all-tests`, `find-security-holes`, `update-dependencies`, `update-docs`, `tidy-up`, `keep-it-on-brand`, `measure-it`, `speed-it-up`, `optimize-external-api-use`. [`OPTIONAL_CARETAKERS.md`](OPTIONAL_CARETAKERS.md) has ideas for more |
| **Factory improvers** | Look at the factory itself, and you decide what changes: `conduct-factory-retrospective`, `run-factory-trial` |

**To ask for something,** say what you want to any agent in your project, and tell it to submit it. Or write an issue. To keep one for later, make a label `factory:hold` once and add it as you write the issue. The factory leaves it alone until you take the label off. It also waits while the issue's status on GitHub is "Draft", or while GitHub says that an open issue blocks it.

**When it needs you,** it says so on the issue or pull request, under the heading "Needs a human", with the choices and the one it recommends. Answer in a comment, such as `1A, 2B`.

**It needs** macOS or Linux, Python 3.11 or newer, `mise`, and a repository on GitHub, yours or an organization's. [`INSTALL.md`](INSTALL.md) has the rest.

**To run it:** `.factory/factory` starts what you turned on and keeps going. `.factory/factory dashboard` shows what needs you, where everything else is, and the numbers as graphs. `.factory/factory help` lists the rest. When a change to the factory lands, a running one finishes what it is doing and then reloads itself. When it can't, such as when its checkout is on another branch, it goes on as it is, and says there and on the dashboard how far behind it is, why, and what to do.

**The dashboard** is a web page at `http://localhost:8700/` for as long as the factory runs. It says what needs you, with the choices, and shows what is pending, being worked on and done. Below that are
the agents, their history, the next release and the numbers. It opens at once and fills in what is on its way when GitHub has answered. It updates itself every 30 seconds, or when you click the circle at the top, and **Old view** goes to the page as it was before. **Run now** starts a scheduled agent as soon as there is room. When there is a newer factory, it says what is new, and **Update** brings in exactly that version. Everything on it is also JSON, for other dashboards and agents: `/api` is all
of it, and `/api/board`, `/api/graphs`, `/api/advice`, `/api/changes`, `/api/releases`, `/api/agents`, `/api/runs` and `/api/trials` are its parts. They wait for GitHub, unless you add `?local`: then you get what this machine knows already, without the board. To reach it from
other machines, say so in `.factory/local/machine.toml`. There is no password, and whoever can open the page can press **Run now**, so use an address on a private network, never a public one:

```toml
[dashboard]
host  = "100.64.0.7"       # this machine's address on that network
names = ["factory-mini"]   # what else people call it
```

**Update** works only at the machine itself, since a newer factory is code that runs there. Everybody else sees the command instead. `others_may_update = true` under `[dashboard]` lets whoever can open the page press it.
Behind a proxy on this machine that counts as everybody else too. This keeps a click from doing it by mistake. It is no lock against somebody who can reach the page and makes up what a browser would say.

**To give something back,** ask any agent in your project: *Send our improvements to the factory back as a pull request, the ones that would help every
project.* Your copy remembers where it came from, so the agent knows where to send them. [`INSTALL.md`](INSTALL.md#giving-back) tells it how.

| | |
|---|---|
| [`factory/agents/`](factory/agents) | A folder for each agent, with its prompt and scripts. Schedules are in `factory.toml` |
| `factory/` | What a project gets, as `.factory`: the agents, the command, its settings, and the machinery |
| `skills/` | What the people's own agents get: **explore**, **submit**, **attach-pictures** and **add-agent** |
| `tests/` | `python3 tests/run.py` runs all of them, several at once. `python3 tests/run.py fast` takes seconds, `slow` is the rest. They use no network and no real agent |

MIT licensed. Every copy carries the [license](LICENSE).
