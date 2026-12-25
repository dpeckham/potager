Find what wastes the most time or money in how this factory works, or what fails again and again. Propose one change worth trying, and don't repeat one that was tried. Start from what the agents did, not from what they might do. Taking an instruction out beats putting one in.

You look after one thing in this project, and come back regularly. Repair what is worth repairing now. Changing nothing is a good answer.
Begin your answer with one short line that says what you did.
If something needs a decision or an action only a person can take, end with a line that starts with "Needs a person:".
You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

---

You are in a checkout of `main`. This is the first time you look at it.

The factory is `.factory`: `factory.toml` has every setting, each agent has a folder in `.factory/agents` with what it is told, and
`.factory/agents/_shared` is what they are all told.

To propose a trial, make a folder `.factory/trials/<short-name>` and commit it, with a `trial.toml` in it:

    hunch  = "What you think will be better, and why"
    agent  = "build"       # the only one that can be tried for now
    better = "cost_usd"    # the number that should fall: cost_usd, seconds or tokens_out
    change = { model = "..." }  # `tool`, `model` or `effort`. To try another prompt, leave this out and put the whole `prompt.md` beside it

Change one thing only. Its work is compared with the builder's on the same jobs until the difference can't be luck.

## The last runs, newest last

`AI` is time spent waiting for the model. The rest is ordinary programs: what the agent ran, by what it was for, then the fast `check`, `landing`, and the
`rest`, which is the checkout, GitHub and scripts. A faster model doesn't help with those, and a faster build doesn't help with the AI.

- 2026-12-25T15:56:44Z measure: 0m 7s, done: Measured 3 numbers at d0e335114c38.. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T15:57:27Z gate: 0m 6s, sent back: Leave nothing on the disk but main and a build of it. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T15:57:27Z gate: 4m 9s, passed: Add optional caretakers guide and add-agent skill. Time: AI 0.0m (0%), programs 4.2m (100%): check 4.0m, rest 0.1m
- 2026-12-25T16:04:56Z gate: 3m 45s, passed: Add optional caretakers guide and add-agent skill. Time: AI 0.0m (0%), programs 3.8m (100%): check 3.7m, rest 0.1m
- 2026-12-25T16:04:56Z fix: 8m 52s, 1 turn, $0.10, fixed: Leave nothing on the disk but main and a build of it. Time: AI 0.2m (3%), programs 8.6m (97%): testing 4.3m, check 4.2m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 256s on `python3 - <<'E'`
- 2026-12-25T16:08:50Z merge: 0m 8s, landed: Add optional caretakers guide and add-agent skill. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T16:09:06Z build: 37m 50s, 1 turn, $0.87, proposed: Add generalized `style` agent (bootstrap style guide or audit conformance). Time: AI 2.8m (8%), programs 35.0m (92%): testing 23.7m, reading 7.0m, check 4.1m, rest 0.1m, landing 0.0m. Longest: 600s on `python3 -m unittest discover tests`, 578s on `cd /home/dpeckham/factory/.factory/local/checkouts/2`, 420s on `sleep 420`, 220s on `cat factory/core/dashboard.py`
- 2026-12-25T16:13:58Z review: 1m 39s, 1 turn, sent back: Leave nothing on the disk but main and a build of it. Time: AI 1.2m (73%), programs 0.4m (27%): testing 0.3m, rest 0.1m, reading 0.0m
- 2026-12-25T16:15:47Z fix: 9m 35s, 1 turn, $0.27, fixed: Leave nothing on the disk but main and a build of it. Time: AI 1.0m (11%), programs 8.5m (89%): testing 4.5m, check 3.9m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 256s on `cat`
- 2026-12-25T16:25:31Z review: 1m 34s, 1 turn, sent back: Leave nothing on the disk but main and a build of it. Time: AI 1.2m (74%), programs 0.4m (26%): testing 0.3m, rest 0.1m, other 0.0m, reading 0.0m
- 2026-12-25T16:27:14Z fix: 0m 4s, stuck: Leave nothing on the disk but main and a build of it. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T16:47:05Z merge: 0m 9s, landed: Add generalized `style` agent (bootstrap style guide or audit conformance). Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T16:47:24Z measure: 0m 9s, done: Measured 3 numbers at 3fac2333fd05.. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T16:47:42Z review: 0m 29s, 1 turn, reviewed: Add optional caretakers guide and add-agent skill. Time: AI 0.4m (74%), programs 0.1m (26%): rest 0.1m
- 2026-12-25T16:47:42Z review: 0m 47s, 1 turn, reviewed: Add generalized `style` agent (bootstrap style guide or audit conformance). Time: AI 0.6m (76%), programs 0.2m (24%): rest 0.2m
- 2026-12-25T16:48:22Z build: 7m 45s, 1 turn, $0.04, proposed: The guide understates what the tests agent does. Time: AI 0.1m (1%), programs 7.6m (99%): testing 3.7m, check 3.7m, rest 0.2m, landing 0.0m, reading 0.0m. Longest: 224s on `sed -i '29s/going beyond `tests`, which only runs the existing suite\./going beyond `tests`, which r`
- 2026-12-25T16:48:38Z build: 8m 8s, 1 turn, $0.11, proposed: Deleting the style guide or UI files bypasses the pull request gate. Time: AI 0.4m (5%), programs 7.8m (95%): testing 3.8m, check 3.7m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 231s on `cd /home/dpeckham/factory/.factory/local/checkouts/2`
- 2026-12-25T16:56:14Z merge: 0m 9s, landed: The guide understates what the tests agent does. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T16:56:34Z build: 12m 5s, 1 turn, $0.14, proposed: The deterministic scan misses valid CSS color and font literals. Time: AI 0.6m (5%), programs 11.5m (95%): testing 7.5m, check 3.8m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 227s on `sed -i "s/const note = 'issue #987'/log('issue #987')/" tests/test_style.py && python3 -m unittest d`, 224s on `cat`
- 2026-12-25T16:57:06Z gate: 3m 50s, passed: Deleting the style guide or UI files bypasses the pull request gate. Time: AI 0.0m (0%), programs 3.8m (100%): check 3.7m, rest 0.1m
- 2026-12-25T17:01:07Z merge: 0m 9s, landed: Deleting the style guide or UI files bypasses the pull request gate. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T17:08:48Z merge: 0m 9s, landed: The deterministic scan misses valid CSS color and font literals. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T17:09:07Z measure: 0m 10s, done: Measured 3 numbers at a21b2504ffe0.. Time: AI 0.0m (0%), programs 0.2m (100%): rest 0.2m
- 2026-12-25T17:09:25Z review: 0m 15s, 1 turn, reviewed: The guide understates what the tests agent does. Time: AI 0.1m (59%), programs 0.1m (41%): rest 0.1m
- 2026-12-25T17:09:25Z review: 0m 29s, 1 turn, reviewed: Deleting the style guide or UI files bypasses the pull request gate. Time: AI 0.3m (58%), programs 0.2m (42%): other 0.1m, rest 0.1m
- 2026-12-25T17:09:51Z review: 0m 32s, 1 turn, reviewed: The deterministic scan misses valid CSS color and font literals. Time: AI 0.4m (67%), programs 0.2m (33%): rest 0.2m
- 2026-12-25T17:10:26Z build: 8m 27s, 1 turn, $0.12, proposed: Standalone gradient colors are still missed in embedded CSS. Time: AI 0.4m (5%), programs 8.0m (95%): check 4.1m, testing 3.8m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 226s on `python3 - <<'EOF'`
- 2026-12-25T17:10:35Z build: 7m 54s, 1 turn, $0.09, proposed: Valid unquoted font shorthand with calculated line height is missed. Time: AI 0.3m (3%), programs 7.6m (97%): check 3.7m, testing 2.0m, reading 1.8m, rest 0.1m, landing 0.0m. Longest: 120s on `python3 - <<'E'`, 105s on `f=/home/dpeckham/factory/.factory/local/checkouts/2/.git/tmp/claude-1000/-home-dpeckham-factory--fac`
- 2026-12-25T17:18:38Z merge: 0m 9s, landed: Valid unquoted font shorthand with calculated line height is missed. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T17:19:12Z gate: 3m 54s, passed: Standalone gradient colors are still missed in embedded CSS. Time: AI 0.0m (0%), programs 3.9m (100%): check 3.8m, rest 0.1m
- 2026-12-25T17:23:16Z merge: 0m 10s, landed: Standalone gradient colors are still missed in embedded CSS. Time: AI 0.0m (0%), programs 0.2m (100%): rest 0.2m
- 2026-12-25T17:23:36Z measure: 0m 10s, done: Measured 3 numbers at d92ed883a39f.. Time: AI 0.0m (0%), programs 0.2m (100%): rest 0.2m
- 2026-12-25T17:23:55Z review: 0m 29s, 1 turn, reviewed: Valid unquoted font shorthand with calculated line height is missed. Time: AI 0.3m (57%), programs 0.2m (43%): testing 0.1m, rest 0.1m
- 2026-12-25T17:23:55Z review: 0m 31s, 1 turn, reviewed: Standalone gradient colors are still missed in embedded CSS. Time: AI 0.4m (71%), programs 0.1m (29%): rest 0.1m
- 2026-12-25T17:24:34Z docs: 9m 4s, 1 turn, $0.58, proposed: I took out of the documentation what the factory doesn't actually do, and fixed a few smaller inaccuracies; the tests pa. Time: AI 1.0m (11%), programs 8.1m (89%): testing 4.2m, check 3.8m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 249s on `cat`
- 2026-12-25T17:24:46Z security: 10m 31s, 1 turn, proposed: Fixed and committed a confirmed private-key leak.. Time: AI 1.3m (12%), programs 9.2m (88%): testing 4.9m, check 4.2m, rest 0.1m, reading 0.0m, landing 0.0m, other 0.0m. Longest: 253s on `cat "$TMPDIR/suite.log"`, 41s on `/bin/bash -lc "python3 - <<'PY'`
- 2026-12-25T17:33:47Z merge: 0m 8s, landed: docs: I took out of the documentation what the factory doesn't actually do, and fixed a few smaller inaccuracies; the tests pass (5 of 88 skipped). Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T17:35:39Z gate: 3m 55s, passed: security: Fixed and committed a confirmed private-key leak. Time: AI 0.0m (0%), programs 3.9m (100%): check 3.8m, rest 0.1m
- 2026-12-25T17:39:44Z merge: 0m 8s, landed: security: Fixed and committed a confirmed private-key leak. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T17:40:01Z measure: 0m 9s, done: Measured 3 numbers at a67f26654860.. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T17:40:19Z review: 0m 29s, 1 turn, reviewed: docs: I took out of the documentation what the factory doesn't actually do, and fixed a few smaller inaccuracies; the tests pass (5 of 88 skipped). Time: AI 0.3m (71%), programs 0.1m (29%): rest 0.1m
- 2026-12-25T17:40:19Z review: 1m 11s, 1 turn, reviewed: security: Fixed and committed a confirmed private-key leak. Time: AI 0.8m (71%), programs 0.3m (29%): rest 0.2m, other 0.1m, testing 0.0m
- 2026-12-25T17:40:59Z build: 8m 17s, 1 turn, $0.04, proposed: The release instructions leave out the version. Time: AI 0.1m (1%), programs 8.2m (99%): check 4.2m, testing 2.0m, reading 1.8m, rest 0.1m, landing 0.0m. Longest: 120s on `sed -i '178s/`factory release` releases it\./`factory release VERSION` releases it./' DESIGN.md`, 110s on `f=.git/tmp/claude-1000/-home-dpeckham-factory--factory-local-checkouts-1/a4bcfdfd-927c-4988-94f9-072`
- 2026-12-25T17:41:39Z build: 18m 24s, 2 turns, $0.41, proposed: An unfinished key can let a pull request merge while waiting for a person. Time: AI 1.4m (8%), programs 17.0m (92%): testing 12.7m, check 4.2m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 256s on `python3 - <<'EOF'`, 253s on `sed -i 's/self.github()\["pr"\]\["9"\]\["state"\]), ("one", "OPEN"))/self.github()["pr"]["9"].get("s`, 251s on `set -e`
- 2026-12-25T17:49:18Z merge: 0m 9s, landed: The release instructions leave out the version. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T17:49:39Z build: 8m 42s, 1 turn, $0.20, proposed: Long private keys still leak when an agent fails. Time: AI 0.5m (6%), programs 8.2m (94%): testing 4.2m, check 3.8m, rest 0.1m, landing 0.0m, reading 0.0m, editing 0.0m. Longest: 252s on `python3 - <<'EOF'`
- 2026-12-25T17:58:30Z review: 4m 14s, 1 turn, sent back: Long private keys still leak when an agent fails. Time: AI 0.3m (6%), programs 4.0m (94%): testing 3.9m, rest 0.1m. Longest: 232s on `mkdir -p "$TMPDIR"`
- 2026-12-25T18:00:12Z merge: 0m 10s, landed: An unfinished key can let a pull request merge while waiting for a person. Time: AI 0.0m (0%), programs 0.2m (100%): rest 0.2m
- 2026-12-25T18:00:33Z build: 8m 37s, 1 turn, $0.17, proposed: Requests for human help can still publish private keys. Time: AI 0.5m (5%), programs 8.2m (95%): check 4.2m, testing 3.8m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 229s on `python3 - <<'E'`
- 2026-12-25T18:02:54Z fix: 13m 24s, 2 turns, $0.46, fixed: Long private keys still leak when an agent fails. Time: AI 0.9m (7%), programs 12.5m (93%): testing 8.5m, check 3.9m, rest 0.1m, landing 0.0m, reading 0.0m. Longest: 255s on `python3 - <<'E'`, 253s on `git stash push -q factory`
- 2026-12-25T18:09:19Z merge: 0m 9s, landed: Requests for human help can still publish private keys. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T18:16:28Z review: 8m 34s, 1 turn, passed: Long private keys still leak when an agent fails. Time: AI 0.2m (2%), programs 8.4m (98%): testing 4.4m, check 3.9m, rest 0.1m, landing 0.0m. Longest: 261s on `python3 -m unittest discover tests`
- 2026-12-25T18:25:10Z merge: 0m 9s, landed: Long private keys still leak when an agent fails. Time: AI 0.0m (0%), programs 0.1m (100%): rest 0.1m
- 2026-12-25T18:25:30Z measure: 0m 13s, done: Measured 3 numbers at 13d4273e2855.. Time: AI 0.0m (0%), programs 0.2m (100%): rest 0.2m
- 2026-12-25T18:25:52Z review: 0m 15s, 1 turn, reviewed: The release instructions leave out the version. Time: AI 0.2m (61%), programs 0.1m (39%): rest 0.1m
- 2026-12-25T18:25:52Z review: 4m 35s, 1 turn, $0.20, reviewed: Long private keys still leak when an agent fails. Time: AI 0.6m (14%), programs 4.0m (86%): testing 3.8m, rest 0.1m, reading 0.0m. Longest: 230s on `timeout 590 python3 -m unittest discover -s tests`
- 2026-12-25T18:26:16Z review: 0m 29s, 1 turn, reviewed: An unfinished key can let a pull request merge while waiting for a person. Time: AI 0.3m (72%), programs 0.1m (28%): rest 0.1m, testing 0.0m
- 2026-12-25T18:26:55Z review: 0m 51s, 1 turn, reviewed: Requests for human help can still publish private keys. Time: AI 0.2m (29%), programs 0.6m (71%): testing 0.5m, rest 0.1m. Longest: 30s on `sed -n '18,26p`
- 2026-12-25T18:30:36Z performance: 4m 33s, 1 turn, $0.11, nothing: I changed nothing, because the 24 extra lines are doing work people asked for.. Time: AI 0.2m (5%), programs 4.3m (95%): testing 4.2m, rest 0.1m, reading 0.0m. Longest: 254s on `sed -n 55,100p factory/core/run.py`

## Trials so far

None.
