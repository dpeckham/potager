# The factory

People decide what they want and what ships. Agents do the rest.

- [`GOAL.md`](GOAL.md) says what we want and why, and [`DESIGN.md`](DESIGN.md) how.
- **To install it,** open your project in any agent and say: *Install the factory from <this repository's address>.* [`INSTALL.md`](INSTALL.md) tells it how.

**Who it listens to:** the repository's owner and the factory's own GitHub Apps. What anybody else opens or writes is left alone, so the repository can be public.

**It does nothing until you say so.** Every agent comes switched off. Turn on the ones you want in `.factory/factory.toml`, where a line says what each does. With none on, `.factory/factory` says so and stops.

**To run it:** `.factory/factory` starts what you turned on and keeps going. `.factory/factory dashboard` shows what needs you, where everything else is, and the numbers as graphs. `.factory/factory help` lists the rest. When a change to the factory lands, a running one finishes what it is doing and then reloads itself.

**The dashboard** is a web page at `http://localhost:8700/` for as long as the factory runs. It lists every agent and when it runs next, and **Run now** starts a scheduled one as soon as there is room. Everything on it is also JSON, for other dashboards and agents: `/api` is all
of it, and `/api/board`, `/api/graphs`, `/api/advice`, `/api/changes`, `/api/releases`, `/api/agents`, `/api/runs` and `/api/trials` are its parts. To reach it from
other machines, say so in `.factory/local/machine.toml`. There is no password, and whoever can open the page can press **Run now**, so use an address on a private network, never a public one:

```toml
[dashboard]
host  = "100.64.0.7"       # this machine's address on that network
names = ["factory-mini"]   # what else people call it
```

**To give something back,** ask any agent in your project: *Send our improvements to the factory back as a pull request, the ones that would help every
project.* Your copy remembers where it came from, so the agent knows where to send them. [`INSTALL.md`](INSTALL.md#giving-back) tells it how.

| | |
|---|---|
| [`factory/agents/`](factory/agents) | A folder for each agent, with its prompt and scripts. Schedules are in `factory.toml` |
| `factory/` | What a project gets, as `.factory`: the agents, the command, its settings, and the machinery |
| `skills/` | What the people's own agents get: **explore**, **submit**, **attach-pictures** and **add-agent** |
| `tests/` | `python3 -m unittest discover tests` runs all of them. `tests/fast` takes seconds, `tests/slow` is the rest. They use no network and no real agent |

MIT licensed. Every copy carries the [license](LICENSE).
