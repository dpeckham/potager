"""Whether an agent may do what it is about to. Every tool asks this before each step, so a rule means the same in all of them.

It is given the step as JSON: `tool_name` and `tool_input`, and `cwd` where that isn't the checkout. No is exit code 2, with the reason on stderr.
"""
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import re
import shlex
import sys

EDITORS = {"edit", "write", "multiedit", "notebookedit", "apply_patch"}
BETWEEN = ";&|()`\n"
IN_FRONT = {"env", "sudo", "command", "exec", "nohup", "time", "nice", "then", "do", "else", "!", "{"}
PASSED_ON = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*$", re.S | re.M)  # text for a command, not commands


def commands(text):
    """Each command in a line of shell, on its own: `cd x && A=1 git push` has `cd x` and `git push`."""
    text = PASSED_ON.sub(r"\3", text).replace("\\\n", " ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=BETWEEN)
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        words = list(lexer)
    except ValueError:  # a quote that isn't closed
        words = re.sub(f"([{re.escape(BETWEEN)}])", r" \1 ", text).replace("\n", ";").split()
    found = [[]]
    for word in words:
        if word and set(word) <= set(BETWEEN):
            found.append([])
        else:
            found[-1].append(word)
    for words in found:
        while words and (words[0] in IN_FRONT or re.match(r"\w+=", words[0])):
            words = words[1:]
        if not words:
            continue
        words = [os.path.basename(words[0]), *words[1:]]
        yield " ".join(words)
        if words[0] in ("sh", "bash", "zsh"):
            script = next((after for flag, after in zip(words[1:], words[2:]) if re.fullmatch(r"-\w*c", flag)), None)
            if script:
                yield from commands(script)


def files(step, workdir):
    """What a step changes, from the top of the checkout."""
    if step["tool_name"].lower() not in EDITORS:
        return
    given, at = step["tool_input"], step.get("cwd") or workdir
    if isinstance(given, str):
        given = {"command": given}
    paths = [given[key] for key in ("path", "file_path", "notebook_path") if given.get(key)]
    paths += re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", given.get("command") or "", re.M)
    if not paths:
        raise ValueError(f"can't tell what {step['tool_name']} would change")
    for path in paths:
        yield os.path.relpath(os.path.realpath(os.path.join(at, os.path.expanduser(path))), os.path.realpath(workdir))


def refused(rules, step, workdir):
    """Why a step may not be done, or nothing."""
    given = step["tool_input"]
    command = given.get("command") if isinstance(given, dict) and step["tool_name"].lower() not in EDITORS else None
    doing = {"run": list(commands(command)) if isinstance(command, str) else [], "edit": list(files(step, workdir))}
    for rule in rules:
        kind = "run" if "run" in rule else "edit"
        ways = [rule[kind], *([rule[kind][:-2]] if kind == "run" and rule[kind].endswith(" *") else [])]
        if any(fnmatchcase(what, way) for what in doing[kind] for way in ways):
            return f"The potager doesn't allow this (`{rule[kind]}`). {rule['why']}"
    return ""


if __name__ == "__main__":
    try:
        why = refused(json.loads(Path(sys.argv[1]).read_text()), json.load(sys.stdin), sys.argv[2])
    except Exception as error:  # not knowing is a no
        why = f"The potager couldn't check this step, so it isn't done: {type(error).__name__}: {error}"
    if why:
        print(why, file=sys.stderr)
        sys.exit(2)
