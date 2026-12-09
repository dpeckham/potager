# factory

Dave Peckham's software factory for an Ubuntu 26.04 LTS host. On a timer it
will read his GitHub issues, which he uses as his to-do list, and start
coding agents.

Today `bin/factory` logs a startup line and exits 0. That gives the fleet a
unit to install, a timer to schedule, and a program to fill in later. Running
it again is safe. The entry point only writes that log line.

A separate fleet repository clones this one onto the host and runs
`scripts/install.sh`. That command takes no arguments. The checkout that
contains the script is the install location.

## Language

`bin/factory` is POSIX `/bin/sh` (dash on Ubuntu). The program prints one line
and exits, so it stays on the base system, and ShellCheck can lint it. Python 3
is also in Ubuntu 26.04's stock packages. When the factory starts calling
GitHub and launching agents, that work can be Python behind this same entry
point. The systemd unit can stay pointed at `bin/factory`.

## Layout

| Path | Purpose |
| --- | --- |
| `bin/factory` | Entry point. Logs the time, version, git commit, and `no work to do`. |
| `systemd/factory.service.in` | Oneshot service template. `@FACTORY_ROOT@` is the checkout path. |
| `systemd/factory.timer` | Timer. Every 15 minutes, with catch-up after downtime. |
| `scripts/install.sh` | Install the units for this checkout, reload systemd, enable the timer. |
| `scripts/uninstall.sh` | Disable the timer and remove the unit files. |
| `scripts/render-service.sh` | Substitute the checkout path into the service unit. Used by `install.sh`. |
| `scripts/check.sh` | ShellCheck, a smoke test of `bin/factory`, and `systemd-analyze verify`. |

The version string is the `VERSION=` line in `bin/factory`.

## Install

On the host, from a checkout, as root:

```sh
sudo ./scripts/install.sh
```

The fleet repository does the same thing after it clones. The clone path is
the fleet's choice:

```sh
git clone https://github.com/dpeckham/factory.git /opt/factory
sudo /opt/factory/scripts/install.sh
```

`install.sh` writes `/etc/systemd/system/factory.service` with the absolute
path of that checkout and copies `factory.timer` next to it. A second run
replaces those files and leaves the timer enabled. `bin/factory` is executed
from the checkout on every run, so changes to the script apply on the next
tick. Run `install.sh` again after a pull when the unit files themselves
changed, and after the checkout moves.

The service runs as the unprivileged system user `factory`:

| | |
| --- | --- |
| User | `factory` |
| Group | `factory` |
| Home and state | `/var/lib/factory` (mode `0750`) |
| Shell | `/usr/sbin/nologin` |

`install.sh` creates that account. The checkout has to be readable and
traversable by `factory`. A clone made with umask `022` already is. `git
rev-parse` is invoked with `safe.directory` set to the checkout, so a
root-owned tree still reports a commit.

Only `factory.timer` is enabled. Each tick starts `factory.service`
(`Type=oneshot`). The service stays active until the process exits, which
keeps runs from overlapping. `Persistent=true` records the last elapse and,
after the host has been off, runs a missed tick when the timer starts again.

A stuck run holds the oneshot, and the next tick waits. Stop it with:

```sh
sudo systemctl stop factory.service
```

## Logs

Standard output and standard error go to the journal.

```sh
journalctl -u factory.service
journalctl -u factory.timer
```

A normal run looks like this:

```text
2026-12-09T13:41:00Z factory version=0.1.0 commit=778dde7abcde no work to do
```

`commit` is `unknown` when `git rev-parse` cannot read the checkout. The
script says so on stderr, which is in the same journal.

## Changing the schedule

The default is `OnCalendar=*:0/15`, which elapses at minute 00, 15, 30, and
45. `AccuracySec=1min` lets systemd place the run within about a minute of
that mark.

Change one host without editing the repo. The empty `OnCalendar=` drops the
schedule from the installed unit; the following line sets the new one.

```sh
sudo systemctl edit factory.timer
```

```ini
[Timer]
OnCalendar=
OnCalendar=*:0/30
```

`systemctl edit` reloads systemd. Confirm with:

```sh
systemctl list-timers factory.timer
```

Running `install.sh` again leaves this drop-in in place. `uninstall.sh`
removes it.

## GitHub credentials

Reading issues will need a GitHub token. Put it on the host, outside this
repository. The service loads `/etc/factory/factory.env` when the file exists
(`EnvironmentFile=-/etc/factory/factory.env`). `install.sh` creates
`/etc/factory` (mode `0750`, owner `root`, group `factory`). Create the file
on the host:

```sh
sudo install -m 0640 -o root -g factory /dev/null /etc/factory/factory.env
sudoedit /etc/factory/factory.env
```

```text
GITHUB_TOKEN=github_pat_...
```

Group `factory` can read that file. The repository has no tokens, hostnames,
or checkout paths in it.

The service starts without waiting for `network-online.target`. When
`bin/factory` starts calling GitHub, add `After=network-online.target` and
`Wants=network-online.target` to the service.

## Uninstall

```sh
sudo ./scripts/uninstall.sh
```

This disables the timer and removes:

- `/etc/systemd/system/factory.service`
- `/etc/systemd/system/factory.timer`
- drop-ins under `factory.service.d` and `factory.timer.d` (`systemctl edit`)

It leaves the `factory` user, `/var/lib/factory`, and `/etc/factory` (where a
token file would live). Remove those as well with:

```sh
sudo userdel factory
sudo rm -rf /var/lib/factory /etc/factory
```

## Checks

From a checkout:

```sh
./scripts/check.sh
```

That runs ShellCheck on the shell scripts, a smoke test of `bin/factory`
(UTC timestamp, version, git commit, and `no work to do`, including a run
from another directory), and `systemd-analyze verify` on the rendered service
and the timer. It needs `shellcheck`, `git`, and `systemd-analyze`. Ubuntu
26.04 has git and systemd-analyze. Install ShellCheck with:

```sh
sudo apt install shellcheck
```

Installing and removing the systemd units is covered by `scripts/install.sh`
and `scripts/uninstall.sh`, which need root.
