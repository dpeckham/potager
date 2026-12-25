"""Where the time of a run went. `model` is waiting for the AI; everything else is ordinary programs.

A step has one phase, told from its tool or its command. Tests that compile first count as testing: nothing says where one ends.
"""
import json
import re
import shlex

ORDER = ("model", "reading", "editing", "building", "testing", "other", "checking", "landing", "around")
WEIGHT = ("testing", "building", "editing", "reading", "other")  # of commands in one line, or steps side by side, the first counts

TOOLS = {**dict.fromkeys(("Read", "Grep", "Glob", "LS", "LSP", "WebFetch", "WebSearch", "web_search"), "reading"),
         **dict.fromkeys(("Edit", "Write", "MultiEdit", "NotebookEdit", "file_change"), "editing"),
         **dict.fromkeys(("Task", "Agent"), "model")}  # another agent: its own steps, if it shows them, count as what they are
COMMANDS = {
    "testing": r"cargo (\+\S+ )?(test|t|nextest|bench|miri)\b(?!.* --no-run)|(python3? (-\S+ )*-m )?(pytest|unittest|tox)\b|(go|swift|flutter|dart|deno|dotnet|mix|zig build) test\b"
               r"|(npm|pnpm|yarn|bun)( run)? test|(npx |bunx |pnpm exec )?(jest|vitest|playwright|mocha)\b|node --test|(make|just|rake|gradlew?|mvn) (\S+ )*(test|check)\b|ctest\b|rspec\b|xcodebuild .*\btest",
    "building": r"cargo (\+\S+ )?(build|b|check|c|clippy|run|r|doc|rustc|test|nextest)\b|(npm|pnpm|yarn|bun)( run)? (build|ci|install|i|add)\b|(npx |bunx )?(tsc|vite|webpack|esbuild)\b"
                r"|(go|swift|zig|flutter|dotnet) (build|vet|run)\b|(make|cmake|ninja|just|gradlew?|mvn|rustc|clang|gcc|cc|swiftc|xcodebuild)\b|pip3? install\b|uv sync\b|bundle install\b",
    "editing": r"(sed|perl) (.* )?-\w*i|(apply_patch|patch|tee|cargo fmt|rustfmt|prettier|mkdir|touch|cp|mv|rm|ln|chmod)\b|git (apply|mv|rm)\b",
    "reading": r"(cat|head|tail|less|sed|awk|grep|egrep|rg|ugrep|find|fd|ls|tree|wc|diff|file|stat|jq|sort|uniq|cut|nl|du|which)\b|git (.* )?(diff|log|show|status|grep|blame|ls-files|rev-parse|branch)\b|gh .*\b(view|list|diff)\b|curl\b",
}
LEAD = re.compile(r"((if|then|else|elif|do|while|until|time|command|exec|env|nohup|!|\{)|\w+=\S*|mise (exec|x)( (?!--( |$))\S+)* --|timeout( -\S+)* \S+|nice( -n \S+)?)( |$)")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?(?:^\s*\2\s*$|\Z)", re.S | re.M)


def parts(command):
    """The programs a line of shell starts, one by one, without what stands before them or what is only text in it."""
    lines = [line for line in HEREDOC.sub(r"\3\n", command).split("\n") if not line.lstrip().startswith("#")]
    line = shlex.shlex(" ; ".join(lines).replace("\\ ; ", " "), posix=True, punctuation_chars=True)
    line.whitespace_split, line.commenters = True, ""
    try:
        words = list(line)
    except ValueError:  # quotes that don't close
        words = re.findall(r"[;&|]+|[^\s;&|]+", " ; ".join(lines))
    found, writes = [[]], False
    for n, word in enumerate(words):
        if re.fullmatch(r"[;&|()]+", word):
            found.append([])
        elif re.fullmatch(r"&?>+[|&]?", word):
            target = words[n + 1] if n + 1 < len(words) else ""
            writes |= "&" not in word[1:] and not target.startswith("/dev/") and not found[-1][-1:] == ["2"]
        else:
            found[-1].append(word)
    return [" ".join(words) for words in found if words], writes


def of_command(command, extra=None, depth=0):
    """The project's own patterns, `[phases]` in factory.toml, go before the general ones."""
    programs, writes = parts(command)
    seen = set()
    for text in programs:
        while lead := LEAD.match(text):
            text = text[lead.end():]
        inner = re.match(r"(?:\S*/)?(?:ba|z|da)?sh (?:-\w+ )*-\w*c (.+)", text, re.S)
        if inner and depth < 3:
            seen.add(of_command(inner[1], extra, depth + 1))
            continue
        for patterns in (extra or {}, COMMANDS):
            kind = next((k for k in WEIGHT if k in patterns and re.match(r"(\S*/)?(" + patterns[k] + ")", text)), None)
            if kind:
                seen.add(kind)
                break
    if writes and not seen & {"testing", "building"}:  # what a build or a test prints is often kept in a file
        seen.add("editing")
    return next((k for k in WEIGHT if k in seen), "other")


def of_step(tool, command, extra=None):
    return of_command(command, extra) if command else TOOLS.get(tool, "other")


def of_turn(trace, began, ended, extra=None):
    """Seconds of each phase of a turn, from its trace.jsonl. Together they are the whole turn: steps side by side aren't counted twice."""
    steps, spans = {}, []
    for line in trace.read_text().splitlines() if trace.is_file() else []:
        try:
            entry = json.loads(line)
        except ValueError:
            continue  # it was stopped while it wrote
        if "tool" in entry:
            steps[entry["step"]] = (entry["at"], of_step(entry["tool"], entry["what"], extra))
        elif entry["step"] in steps:
            at, kind = steps.pop(entry["step"])
            spans.append((entry["at"] - entry.get("seconds", entry["at"] - at), entry["at"], kind))
    spans += [(at, ended, kind) for at, kind in steps.values()]
    spans = [(max(a, began), min(b, ended), kind) for a, b, kind in spans if kind != "model"]
    edges = sorted({began, ended, *(t for a, b, _ in spans for t in (a, b) if began <= t <= ended)})
    spent = {}
    for a, b in zip(edges, edges[1:]):
        now = {kind for start, end, kind in spans if start <= a and end >= b}
        kind = next((k for k in WEIGHT if k in now), "model")
        spent[kind] = spent.get(kind, 0) + b - a
    return {k: round(spent[k], 1) for k in ORDER if spent.get(k)}


def of_run(record):
    """The whole run: its turns, every time the fast check ran, landing, and what is left: the checkout, GitHub, an agent's scripts."""
    spent = {}
    for turn in record.get("turns", []):
        for kind, seconds in turn.get("phases", {}).items():
            spent[kind] = spent.get(kind, 0) + seconds
    spent["checking"] = sum(c["seconds"] for c in record.get("checks", []))
    spent["landing"] = record.get("landing", 0)
    spent["around"] = max(0, record["seconds"] - sum(spent.values()))
    return {k: round(spent[k], 1) for k in ORDER if spent.get(k, 0) >= .05}
