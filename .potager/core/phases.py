"""Where the time of a run went: to the AI, or to ordinary programs, and what those were doing.

It is worked out from trace.jsonl, the steps that every launcher leaves, so a new launcher has nothing to add. A step has one phase, told from its
tool or its shell command. The AI has what is left of a turn when no step is running, so also the network and the start of the tool.
"""
from fnmatch import fnmatchcase
import json
import math
import os
import re

from .basics import Stuck
from .shell import commands

WORK = ("testing", "building", "editing", "reading", "other")  # the first of these counts, in one command as well as in steps side by side
PHASES = ("ai", *WORK[::-1][1:], "other", "check", "landing", "rest")  # `rest` is the checkout, GitHub and the agents' own scripts

names = lambda table: {name: phase for phase, listed in table.items() for name in listed.split()}
PROGRAMS = names({
    "testing": "pytest unittest tox nox jest vitest mocha ava karma cypress playwright ctest rspec minitest phpunit pest busted bats gotestsum cargo-nextest",
    "building": "cc c++ gcc g++ clang clang++ ld rustc swiftc javac kotlinc scalac ghc tsc webpack rollup esbuild parcel nix-build configure autoreconf protoc "
                "compileall pip",
    "editing": "apply_patch patch tee cp mv rm mkdir rmdir touch ln chmod truncate unzip prettier black gofmt goimports rustfmt clang-format swiftformat",
    "reading": "cat head tail less more sed awk gawk grep egrep fgrep rg ag find fd ls tree wc diff cmp file stat jq yq sort uniq cut nl column tr du df "
               "which type pwd od xxd hexdump strings nm otool objdump basename dirname realpath readlink curl wget gh man test [ [["})
VERBS = {tool: names(table) for tool, table in {
    "cargo": {"testing": "test t nextest bench miri tarpaulin llvm-cov mutants", "building": "build b check c clippy run r doc d rustc install fetch",
              "editing": "fmt fix add remove", "reading": "tree metadata search"},
    "go": {"testing": "test", "building": "build install run vet generate get mod", "editing": "fmt fix", "reading": "doc list"},
    "deno": {"testing": "test bench", "building": "check compile cache install bundle", "editing": "fmt"},
    "git": {"editing": "apply am mv rm restore checkout switch reset stash clean", "reading": "diff log show status grep blame ls-files ls-tree cat-file "
            "rev-parse rev-list merge-base branch describe shortlog reflog"},
    "docker": {"building": "build buildx"}, "podman": {"building": "build buildx"}, "nix": {"building": "build", "testing": "flake"},
}.items()}
# These do what the names of their tasks say, and without a name that says it, what stands here.
TASKS = {**dict.fromkeys("make gmake ninja cmake gradle gradlew mvn mvnw ant xcodebuild meson bazel bazelisk sbt zig".split(), "building"),
         **dict.fromkeys("just task rake invoke npm pnpm yarn bun mise turbo nx mix cabal stack dotnet flutter dart swift uv poetry pdm bundle composer hatch "
                         "python setup.py manage.py brew apt apt-get".split(), "other")}
TESTS = re.compile(r"(?<![a-zA-Z])(?:tests?|testing|check|specs?|e2e|verify)(?![a-z])|[a-z](?:Tests?|Check)(?![a-z])")
BUILDS = re.compile(r"(?<![a-zA-Z])(?:build|compile|bundle|dist|typecheck|install|ci|i|add|sync|run)(?![a-z])|[a-z]Build(?![a-z])|^assemble")
VALUED = {"-C", "-f", "-w", "--prefix", "--manifest-path", "--project", "--directory", "--cwd", "--dir", "--config", "--file", "--filter", "--workspace",
          "-c", "--git-dir", "--work-tree", "-scheme", "-project", "-workspace", "-destination", "-configuration", "-sdk", "-derivedDataPath"}
# What only starts another program: its options that take a value, and how many words of its own come after them.
STARTERS = {"env": ("-u --unset -C --chdir", 0), "timeout": ("-s --signal -k --kill-after", 1), "gtimeout": ("-s --signal -k --kill-after", 1),
            "nice": ("-n --adjustment", 0), "ionice": ("-c -n", 0), "time": ("-f -o", 0), "stdbuf": ("-i -o -e", 0), "xargs": ("-n -P -I -L -d -s -E -a", 0),
            "sudo": ("-u -g", 0), "exec": ("-a", 0), "caffeinate": ("-t -w", 0), "xcrun": ("--sdk --toolchain", 0), "npx": ("-p --package", 0),
            "flock": ("-w", 1), "uv run": ("--with --python -p --extra --group --package --project --directory --env-file", 0),
            "direnv exec": ("", 1), "rustup run": ("", 1), "coverage run": ("--rcfile --source --omit --include --data-file", 0),
            **dict.fromkeys(("command", "builtin", "nohup", "setsid", "arch", "bunx", "xvfb-run", "poetry run", "pdm run", "pipenv run", "bundle exec", "npm exec",
                             "pnpm exec", "pnpm dlx", "yarn exec", "yarn dlx", "bun x"), ("", 0))}
SHELLS, SCRIPTS = {"sh", "bash", "zsh", "dash", "ksh"}, {"python", "node", "ruby", "perl", "php", "bun", "deno", "tsx", "ts-node"}
BEFORE = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "export", "local", "declare", "readonly"}
AROUND = {"for", "case", "select", "function", "done", "fi", "esac", "}"}
SAYS = {"echo", "printf", ":", "true"}


def own(settings):
    """The project's own commands: {phase: patterns}."""
    found = settings.get("phases", {})
    for phase, patterns in found.items():
        if phase not in WORK or not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
            raise Stuck(f"[phases] in potager.toml has a list of commands for {', '.join(WORK[:-1])} or {WORK[-1]}. This is different: {phase} = {patterns}")
    return found


# --- what a step is

def of_step(tool, command, mine):
    kind = of_tool(tool)
    return of_command(command, mine) if command and kind == "other" else kind


def of_tool(tool):
    """Every AI tool has names of its own, but they say what they do."""
    if tool.lower() in ("agent", "subagent", "task"):  # its own steps count as what they are, and the rest is thinking
        return "ai"
    says = {w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", tool)}
    return "editing" if says & {"edit", "write", "patch", "change"} else "reading" if says & {"read", "grep", "glob", "find", "ls", "search", "fetch", "view"} else "other"


def of_command(text, mine={}):
    try:
        found = set(kinds(text, mine))
    except Exception:  # an agent can write anything, and the work matters more than the record of it
        found = ()
    return next((kind for kind in WORK if kind in found), "other")


def kinds(text, mine, known=()):
    known = dict(known)  # the variables that were given a value on the way
    for command in commands(text):
        yield from of_words(command.words, command, mine, known)


def of_words(words, command, mine, known):
    """The phases of one command, once everything that only stands in front of it is taken off."""
    value = lambda word: known.get(re.sub(r"^\$\{?(\w+)\}?$", r"\1", word), word) if word.startswith("$") else word
    for _ in range(30):
        while words and (not words[0] or words[0] in BEFORE or re.match(r"\w+\+?=", words[0])):
            name, given, rest = words[0].partition("=")
            if given:
                known[name] = rest
            words = words[1:]
        if not words or words[0] in AROUND:
            if command.writes:
                yield "editing"
            return
        if value(words[0]) != words[0]:
            words = value(words[0]).split() + words[1:]
            continue
        kind = theirs(words, mine)
        if kind:
            yield kind
            return
        name = os.path.basename(words[0].strip("${}")).split("@")[0]
        name = name.lower() if words[0][0] == "$" else name
        name = name if name in PROGRAMS else re.sub(r"(?<=[a-z+])-?[\d.]+$", "", name)  # python3.12, clang-19
        starter = next((s for s in (" ".join([name, *words[1:2]]), name) if s in STARTERS), None)
        if name == "command" and words[1:2] and words[1][:2] in ("-v", "-V"):
            yield "reading"
            return
        if name == "mise" and words[1:2] and words[1] in ("exec", "x"):
            script = option(words[1:], "-c|--command")
            if script:
                yield from kinds(value(script[0]), mine)
                return
            words = words[words.index("--") + 1:] if "--" in words else [w for w in words[2:] if "@" not in w]
        elif starter:
            valued, skipped = STARTERS[starter]
            words = without_options(words[len(starter.split()):], valued.split())[skipped:]
        elif name == "eval":
            yield from kinds(" ".join(map(value, words[1:])), mine)
            return
        elif name in SHELLS:
            script, file = option(words, r"-\w*c", "-o"), without_options(words[1:], ["-o"])
            if script or not file:
                yield from kinds(value(script[0]) if script else command.given, mine)
                return
            words = [file[0] if "/" in file[0] else "./" + file[0], *file[1:]]
        elif name in SCRIPTS and option(words, "-m", "-W", "-X"):
            words = option(words, "-m", "-W", "-X")
        else:
            break
    else:
        return
    if name in ("find", "fd"):
        for flag in {"-exec", "-execdir", "-ok", "-x", "--exec"} & set(words):
            yield from of_words(words[words.index(flag) + 1:], command, mine, known)
    passes_on = name in SAYS or words == ["cat"] and bool(command.given)  # as in `git commit -m "$(cat <<E`
    kind = "other" if passes_on else of_program(name, words)
    yield "editing" if command.writes and (passes_on or kind == "reading") else kind  # what another program prints can go to a file without it being editing


def of_program(name, words):
    if name in ("sed", "perl") and any(re.fullmatch(r"-[aelnprsuzE0]*i(\..*)?|--in-place.*", w) for w in words[1:]):
        return "editing"
    if name in SCRIPTS:
        file = without_options([w for w in words[1:] if w != "run"], [])
        if file and file[0] in ("manage.py", "setup.py"):
            return of_program(file[0], file)
        if "--test" in words or file and not {"-c", "-e", "-"} & set(words[1:2]) and re.search(r"[./]", file[0]) and says(os.path.basename(file[0])) == "testing":
            return "testing"
    verbs = [w for w in without_values(words[1:]) if w[0] not in "-+/." and "=" not in w]
    if name in VERBS:
        kind = next((VERBS[name].get(v, "other") for v in verbs), "other")
        return "building" if kind == "testing" and "--no-run" in words else kind
    if name in TASKS:
        if name in ("npm", "pnpm", "yarn", "bun", "mise") and verbs[:1] and verbs[0] in ("run", "run-script", "r"):
            verbs = verbs[1:]
        if TASKS[name] == "other":  # only the first word is what it does
            verbs = verbs[:1]
        if name in ("pnpm", "yarn", "bun") and verbs and PROGRAMS.get(verbs[0]) in ("testing", "building"):
            return PROGRAMS[verbs[0]]
        found = {says(v) for v in verbs}
        return next((kind for kind in WORK if kind in found), TASKS[name])
    if name in PROGRAMS:
        return PROGRAMS[name]
    return says(name) or "other" if "/" in words[0] else "other"


def says(word):
    """What the name of a task or a script says that it does."""
    return "testing" if TESTS.search(word.replace("_", "-")) else "building" if BUILDS.search(word.replace("_", "-")) else None


def theirs(words, mine):
    """The same patterns as in [[deny]]: `*` is anything, and " *" at the end also nothing."""
    rest = " ".join(words[1:])[:2000]
    ways = {f"{first} {rest}".strip() for first in (words[0], words[0].removeprefix("./"), os.path.basename(words[0]))}
    return next((phase for phase in WORK for p in mine.get(phase, []) if any(fnmatchcase(w, way) for w in ways for way in {p, p.removesuffix(" *")})), None)


def option(words, flag, *valued):
    """What comes after one of a program's own options. Options after the first other word are for something else."""
    words = words[1:]
    while words and words[0].startswith("-") and words[0] != "--":
        if re.fullmatch(flag, words[0]):
            return words[1:]
        words = words[2:] if words[0] in valued else words[1:]
    return []


def without_options(words, valued):
    while words and words[0].startswith("-") and words[0] != "-":
        if words[0] == "--":
            return words[1:]
        words = words[2:] if words[0] in valued else words[1:]
    return words


def without_values(words):
    return [w for before, w in zip(["", *words], words) if w and before not in VALUED]


# --- how long

def of_turn(trace, began, ended, mine):
    """The seconds of each phase in a turn. A moment counts once, however many steps are running then."""
    changes = []
    for start, end, kind in steps(trace, ended, mine):
        start, end = max(start, began), min(end, ended)
        if start < end and kind != "ai":
            changes += [(start, kind, 1), (end, kind, -1)]
    spent, running, last = dict.fromkeys(PHASES, 0), dict.fromkeys(WORK, 0), began
    for at, kind, more in [*sorted(changes), (ended, "other", 0)]:
        spent[next((k for k in WORK if running[k]), "ai")] += at - last
        running[kind] += more
        last = at
    return {kind: round(seconds, 1) for kind, seconds in spent.items() if seconds >= .05}


def steps(trace, ended, mine):
    """[(start, end, phase)]. A line that can't be read is left out: a tool can be stopped while it writes one."""
    found, open_ = [], {}
    for line in trace.read_text(errors="replace").splitlines() if trace.is_file() else []:
        try:
            entry = json.loads(line)
            at, key = float(entry["at"]), str(entry["step"])
            if not math.isfinite(at):
                continue
            if "tool" in entry:
                open_[key] = at, of_step(str(entry["tool"]), str(entry.get("what") or ""), mine)
            elif key in open_:
                start, kind = open_.pop(key)
                took = float(entry.get("seconds", at - start))
                found.append((start if abs(at - start - took) <= .1 else at - took, at, kind))  # `seconds` is rounded, but a tool can know better
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return found + [(start, ended, kind) for start, kind in open_.values()]


def of_run(seconds, turns, checks, landing):
    """All of a run. Together these are its seconds."""
    spent = {kind: sum(turn.get("phases", {}).get(kind, 0) for turn in turns) for kind in PHASES}
    spent.update(check=sum(c["seconds"] for c in checks), landing=landing)
    spent["rest"] = max(0, seconds - sum(spent.values()))
    return {kind: round(s, 1) for kind, s in spent.items() if s >= .05}


def programs(spent):
    return sum(seconds for kind, seconds in spent.items() if kind != "ai")


def told(spent):
    """In words, longest first."""
    total = sum(spent.values()) or 1
    share = lambda s: f"{s / 60:.1f}m ({100 * s / total:.0f}%)"
    rest = ", ".join(f"{kind} {s / 60:.1f}m" for kind, s in sorted(spent.items(), key=lambda x: -x[1]) if kind != "ai")
    return f"AI {share(spent.get('ai', 0))}, programs {share(programs(spent))}" + (f": {rest}" if rest else "")
