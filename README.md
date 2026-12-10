# factory

A software factory for an Ubuntu host. GitHub issues are its to-do list. On a
timer it looks at each configured repository, and where there is work it has
one AI agent write the code and a different one review it. Pull requests that
pass review are merged. The ones that do not go back to the coder.

It runs unattended. Agents run in disposable microVMs
([Docker Sandboxes](https://docs.docker.com/ai/sandboxes/)), not on the host.

## How work flows

1. You open an issue and give it the `factory` label.
2. Every 15 minutes the dispatcher asks GitHub what each project has to do. A
   project with work gets a run. A project that already has a run going does
   not get a second one.
3. The run starts a sandbox for the coding agent and tells it which issues and
   which sent-back pull requests are in its queue. The agent decides how to
   batch them, pushes branches and opens pull requests that say `Closes #N`.
4. For each new pull request, the run starts a separate sandbox for the
   reviewing agent. That agent can only read. It checks out the pull request,
   runs the tests, and writes a verdict file.
5. The run, as plain code on the host, acts on the verdict. Approve: it
   approves and squash-merges, and GitHub closes the issues. Request changes:
   it posts the review and adds `factory:rework`, which puts the pull request
   back in the coder's queue.
6. The run repeats until nothing is left, then exits.

GitHub is the only record of state. Nothing about a project is remembered on
the host between runs.

### Labels

| Label | Meaning |
| --- | --- |
| `factory` | An issue the factory should do. Only labelled issues are work. |
| `factory:rework` | A pull request the reviewer sent back. The coder removes the label when it resubmits. |
| `factory:needs-human` | The factory stopped and left a comment saying why. It ignores the item until you remove the label. |

The names can be changed in the configuration. The run creates the labels.

Only issues carrying the `factory` label are picked up, and only pull requests
opened by the coder App are reviewed or merged. On a public repository anyone
can open an issue or a pull request; neither becomes work unless someone with
permission to label the repository says so.

### Order

The coder starts every branch from the default branch, so an issue that needs
another issue's change cannot be done before that change is merged. Record
that on GitHub as a dependency ("blocked by", under the issue's
Relationships). A labelled issue with an open blocker is not work: the
dispatcher line counts it as `blocked`, and it joins the queue once all its
blockers are closed. Merging a pull request that says `Closes #N` closes the
blocker, so a chain of issues can be labelled at once and is worked in order.

### What stops a loop

- An item leaves the queue after one attempt. If the coder finishes without
  opening a pull request for an issue, or without resubmitting a sent-back
  pull request, the factory hands that item to a person.
- A pull request gets three review rounds. A request for changes, a review
  that produced no usable verdict, and failed checks each use one. After the
  third it is handed to a person.
- A run makes at most six passes over a project, and systemd ends it after
  twelve hours.
- The coding agent has two hours per attempt and the reviewer 45 minutes.

An agent that exits with an error (a usage limit, an outage) fails the run and
leaves the queue as it was. The next tick tries again.

## Who can do what

The factory acts on GitHub as two GitHub Apps, not as a person. The host holds
their private keys and mints one-hour tokens for a single repository.

| Actor | Where it runs | GitHub access |
| --- | --- | --- |
| Coding agent | Its own sandbox | Coder App: push branches, open and edit pull requests, comment, label |
| Reviewing agent | Its own sandbox | Reviewer App, read-only. Cannot push, comment, approve or merge. |
| The factory | Host, as user `factory` | Reads with a read-only coder token. Labels, comments, reviews and merges as the reviewer App. |

GitHub does not let a pull request's author approve it. With a branch rule on
the default branch (pull request required, one approval, not by the last
pusher, stale approvals dismissed), the coder cannot merge its own work, and a
push after approval cancels the approval. The reviewer's approval is tied to
the commit it reviewed, and the merge is refused if the head has moved.

Tokens and model sign-ins stay on the host. A sandbox holds placeholders, and
the sandbox proxy swaps in the real credential on the way out. Neither App may
change files under `.github/workflows` or repository settings.

The reviewing agent's verdict is the approval, so a pull request that talks
the reviewer into approving would be merged. Required status checks on the
branch rule are the control for that; the factory waits for them and sends a
pull request back when they fail.

## Layout

| Path | Purpose |
| --- | --- |
| `bin/factory` | Entry point. Runs the package with the system `python3` and no third-party packages. |
| `src/factory/cli.py` | Commands: `dispatch`, `run`, `check`, `token`, `git-credential`. |
| `src/factory/config.py` | Reads `/etc/factory/factory.toml`. |
| `src/factory/github.py` | Signs as an App with `openssl` and mints scoped tokens. |
| `src/factory/hub.py` | Reads a repository's state and makes the factory's changes, through `gh`. |
| `src/factory/project.py` | One project's run: code, review, merge or send back. |
| `src/factory/sandbox.py`, `checkout.py` | Docker Sandboxes and the host checkout. |
| `src/factory/prompts/` | What the coding and reviewing agents are told. |
| `systemd/` | `factory.timer`, the dispatcher, the per-project run template, the sandbox daemon. |
| `polkit/50-factory.rules` | Lets user `factory` start and stop `factory-run@*` and nothing else. |
| `scripts/` | `install.sh`, `uninstall.sh`, `render-unit.sh`, `check.sh`. |

## Install

The fleet repository clones this one onto the host and runs, as root:

```sh
sudo ./scripts/install.sh
```

It takes no arguments and is safe to run again. The checkout that contains
the script is the install location; it must not be writable by `factory`. The
script:

- creates the system user `factory` (home `/var/lib/factory`, no login shell)
  and adds it to group `kvm`;
- creates `/etc/factory` (mode `0750`, `root:factory`);
- installs `factory.service`, `factory.timer`, `factory-run@.service` and
  `factory-sandboxd.service`, with this checkout's path written into them;
- installs the polkit rule;
- enables the timer.

The host needs `python3`, `git`, `gh`, `openssl`, `sbx` (Docker Sandboxes),
KVM, and polkit. Ubuntu 26.04 has the first four as packages and polkit by
default; fleet's provisioner installs the rest.

### Configuration

`/etc/factory/factory.toml` names the Apps and the projects. It is not in this
repository because it names private repositories. See
[`examples/factory.toml`](examples/factory.toml).

```toml
[apps.coder]
client_id = "Iv23..."
private_key = "/etc/factory/github-app-coder.pem"

[apps.reviewer]
client_id = "Iv23..."
private_key = "/etc/factory/github-app-reviewer.pem"

[[project]]
repo = "owner/name"
```

The key files are `root:factory`, mode `0640`. Each App has to be installed on
every project repository. A project can also set `coder` and `reviewer`
(`claude` or `codex`; the defaults are `claude` and `codex`) and `kits`, a
list of Docker Sandboxes mixin kits to add to its sandboxes.

Check a host's configuration against GitHub:

```sh
sudo -u factory -H /path/to/checkout/bin/factory check
```

### Sign-ins, once per host

Docker Sandboxes keeps these on the host under `/var/lib/factory`. Run each as
user `factory`. Fleet does not do them yet.

```sh
# Docker, with an access token on standard input
sudo -u factory -H sbx login --username <docker-id> --password-stdin
sudo -u factory -H sbx policy init balanced

# Claude subscription: sign in inside any Claude sandbox; the token stays on the host
sudo -u factory -H sbx exec -it <sandbox> -- claude auth login

# Codex subscription: the browser calls back to port 1455 on the host
ssh -L 1455:localhost:1455 <host> 'sudo -u factory -H sbx secret set openai --oauth'
```

A long-lived token from `claude setup-token` does not work with the built-in
Claude sandbox: stored as the Anthropic secret it is sent as an API key, and
stored as a custom secret the proxy drops the header.

## Operate

```sh
systemctl list-timers factory.timer            # next tick
journalctl -u factory.service                  # what the dispatcher found
journalctl -u 'factory-run@*'                  # every project's runs
journalctl -u factory-run@owner--name          # one project
sudo systemctl stop factory-run@owner--name    # stop one project's run
sudo systemctl start factory.service           # look for work now
```

A project's unit instance is its repository in lower case with `/` written as
`--` and `.` or `_` as `-`.

A dispatcher line looks like this:

```text
2026-12-09T23:16:22Z factory owner/name: issues=0 rework=1 failed_checks=0 review=0 merge=0 waiting=0 blocked=0; started factory-run@owner--name.service
```

To change the schedule on one host, use `sudo systemctl edit factory.timer`,
clear `OnCalendar=` and set a new value. `install.sh` leaves that drop-in in
place.

## Uninstall

```sh
sudo ./scripts/uninstall.sh
```

This stops the timer, any runs and the sandbox daemon, and removes the units
and the polkit rule. It leaves the `factory` user, `/var/lib/factory` (which
holds the sign-ins and checkouts) and `/etc/factory` (which holds the App
keys).

## Develop

```sh
mise trust && mise install && mise run setup
mise run test        # unit tests; they contact nothing
mise run check       # ShellCheck and the unit tests
./scripts/check.sh   # on Linux: also systemd-analyze verify on the rendered units
```

The unit tests replace GitHub, `gh`, `sbx`, `git` and `systemctl` with
recorders. They do not prove that GitHub grants what a token asks for, or that
an agent behaves. That is checked by running the factory against a scratch
repository on a host.
