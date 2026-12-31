"""How the potager asks a person: a heading that says so, then each decision with a name, the problem, and options with their pros and cons.

An agent writes what there is to decide, as JSON, and this lays it out. So it looks the same whichever agent asks, and what an agent gets wrong
costs the layout and never the question.
"""
import re

from .basics import hidden, objects

LETTERS = "ABC"  # as many options as a decision can have. The first is what the agent recommends
HEADING = re.compile(r"Needs a human(?:: \d+ decisions?)?|This is waiting for you\.")  # without the marks around it. The second is from earlier versions


def split(text):
    """What an agent said without its decisions, and the decisions. Whatever isn't complete stays in the text, so that nothing it asks gets lost."""
    text = hidden(text or "")  # before it is taken apart: a key could be spread over more than one part
    decisions = []
    for value, start, end in reversed([*objects(text)]):  # from the end, so that what comes before stays where it is
        found = read(value.get("decisions"))
        if found:
            text, decisions = text[:start] + text[end:], found + decisions
    return (re.sub(r"```(?:json)?\s*```", "", text).strip() if decisions else text), decisions


def read(decisions):
    """The decisions in a form that can be relied on, or nothing if one of them can't be used."""
    found = []
    for one in decisions if isinstance(decisions, list) else []:
        options = one.get("options") or [] if isinstance(one, dict) else None
        if not isinstance(options, list) or not all(isinstance(o, dict) and line(o.get("what")) for o in options) or not line(one.get("name")) or not line(one.get("problem")):
            return []
        found.append({"name": line(one["name"]), "problem": line(one["problem"]),
                      "options": [{key: line(o.get(key)) for key in ("what", "pros", "cons")} for o in options[:len(LETTERS)]]})
    return found


def line(value):
    """Text of an agent's on one line, that can't open a tag or a comment of its own in the page around it."""
    if isinstance(value, list):
        value = "; ".join(v for v in value if isinstance(v, str))
    return hidden(" ".join(value.split())).replace("<", "&lt;") if isinstance(value, str) else ""


def page(why, decisions, details="", pictures="", end=""):
    """The whole question. `pictures` go right under the choices, because they show them. `end` says what happens without an answer. `details` are what it is based on: folded away when there are decisions to read instead, and in full when there are none."""
    choices = [(n, one["options"]) for n, one in enumerate(decisions, 1) if one["options"]]
    parts = [f"## Needs a human{f': {counted(len(choices))}' if choices else ''}", why or "Something here is for you to decide or do."]
    if choices:
        such = ", ".join(f"{n}{LETTERS[min(at % 2, len(options) - 1)]}" for at, (n, options) in enumerate(choices[:3]))
        parts.append(f"**To answer, comment with your choices**, such as `{such}`, or `all recommended`. {end or 'Nothing more happens until you do.'}")
    for n, one in enumerate(decisions, 1):
        parts += [f"### {n}. {one['name']}", one["problem"]]
        if one["options"]:
            parts.append("\n".join(["| Option | Pros | Cons |", "|---|---|---|", *(row(at, o) for at, o in enumerate(one["options"]))]))
    if pictures.strip():
        parts.append(pictures.strip())
    if details:
        parts.append(f"<details><summary>Technical details</summary>\n\n{details}\n\n</details>" if decisions else details)
    if not choices:
        parts.append(end or "Answer in a comment, and the potager goes on.")
    return "\n\n".join(parts)


def choices(text):
    """The decisions in a question that `page` laid out, to show them somewhere else: [{n, name, problem, options}]."""
    cell = r"((?:\\\||[^|\n])*)"
    plain = lambda said: said.replace("\\|", "|").replace("&lt;", "<")
    found = []
    for n, name, body in re.findall(r"^### (\d+)\. ([^\n]+)\n\n(.*?)(?=^### |\Z)", text.split("<details>")[0], re.M | re.S):
        rows = re.findall(rf"^\| \*\*([{LETTERS}])(?: \(recommended\))?:\*\* {cell} \| {cell} \| {cell} \|$", body, re.M)
        found.append({"n": int(n), "name": plain(name), "problem": plain(body.split("\n\n")[0].strip()),
                      "options": [{"letter": letter, **{key: plain(said) for key, said in zip(("what", "pros", "cons"), cells)}} for letter, *cells in rows]})
    return found


def row(at, option):
    what, pros, cons = (re.sub(r"\\*\|", r"\\|", option[key]) or "Not said" for key in ("what", "pros", "cons"))
    return f"| **{LETTERS[at]}{'' if at else ' (recommended)'}:** {what} | {pros} | {cons} |"


def counted(number):
    return f"{number} decision{'s' * (number != 1)}"


def told(why, decisions):
    """The same in short, for where there is no room for the options: a message, or the record of a run."""
    return "\n\n".join(p for p in (why, "\n".join(f"{n}. {one['name']}: {one['problem']}" for n, one in enumerate(decisions, 1))) if p)
