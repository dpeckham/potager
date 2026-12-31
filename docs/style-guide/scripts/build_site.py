#!/usr/bin/env python3
"""Draws the style guide as one page, dist/index.html, from the guide and its tokens. Standard library only."""
import html
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
TOKENS = json.loads((ROOT / "tokens/design-tokens.json").read_text(encoding="utf-8"))
THEMES = ("light", "dark")


def hexes(group):
    return {k: v["$value"]["hex"] for k, v in group.items() if not k.startswith("$")}


def luminance(colour):
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [p / 12.92 if p <= .04045 else ((p + .055) / 1.055) ** 2.4 for p in parts]
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + .05) / (low + .05)


def slug(text):
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def inline(text):
    code = []

    def keep(found):
        code.append(f"<code>{html.escape(found[1])}</code>")
        return f"\0{len(code) - 1}\0"
    text = html.escape(re.sub(r"(?<!\\)`((?:\\`|[^`])+?)(?<!\\)`", keep, text), quote=False).replace("\\`", "`")
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)

    def link(found):
        label, to = found[1], found[2]
        if to == "BRAND_AND_STYLE_GUIDE.md":
            to = "#brand-and-style-guide"
        elif to == "STYLE_RULES.md":
            to = "#style-rules-for-agents"
        elif not to.startswith(("#", "https://")):
            to = "../" + to
        return f'<a href="{to}">{label}</a>'
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)
    return re.sub("\0(\\d+)\0", lambda found: code[int(found[1])], text)


def markdown(source):
    """Only what the guide uses: headings, paragraphs, lists and tables."""
    out = []
    for block in re.split(r"\n\s*\n", source.strip()):
        lines = block.split("\n")
        if lines[0].startswith("#"):
            level = len(lines[0]) - len(lines[0].lstrip("#"))
            title = lines[0].lstrip("# ")
            out.append(f'<h{level} id="{slug(title)}">{inline(title)}</h{level}>')
            lines = lines[1:]
            if not lines:
                continue
        if lines[0].startswith("|"):
            rows = [[c.strip() for c in line.strip("|").split("|")] for line in lines]
            head = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in rows[2:])
            out.append(f'<div class="wide"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
        elif lines[0].startswith("- "):
            items = []
            for line in lines:
                if line.startswith("- "):
                    items.append(line[2:])
                else:
                    items[-1] += " " + line.strip()
            boxed = [re.sub(r"^\[ \] ", "☐ ", i) for i in items]
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in boxed) + "</ul>")
        else:
            out.append(f"<p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)


def specimens():
    colour, font = TOKENS["color"], TOKENS["font"]
    status = hexes(colour["status"])
    parts = ['<h2 id="specimens">Specimens</h2><p>Drawn from the tokens.</p>']
    for theme in THEMES:
        c = hexes(colour[theme])
        swatches = "".join(
            f'<button class="swatch" data-copy="{v}"><i style="background:{v}"></i><b>{name}</b><span>{v}</span><span>{contrast(v, c["bg"]):.1f}:1 on bg</span></button>'
            for name, v in {**c, **{k: status[k] for k in ("good", "warn", "bad")}}.items())
        parts.append(f"<h3>{theme.title()} colours</h3><div class='swatches'>{swatches}</div>")
    family = ",".join(font["family"]["ui"]["$value"])
    rows = []
    for name, token in TOKENS["typography"].items():
        if name.startswith("$"):
            continue
        value = token["$value"]
        size = font["size"][value["fontSize"].strip("{}").split(".")[-1]]["$value"]["value"]
        weight = font["weight"][value["fontWeight"].strip("{}").split(".")[-1]]["$value"]
        rows.append(f'<p style="font:{weight} {size}px/1.5 {family}">{name}: What needs you, and 1,234 numbers <small>({size}px, {weight})</small></p>')
    parts.append("<h3>Type</h3>" + "".join(rows))
    demo = """<div class="demo" id="demo">
<p class="advice"><i class="dot" style="background:var(--warn)"></i>Needs more thought</p><p>Worse than the last release: start time. You decide.</p>
<div role="group" aria-label="How far back" class="choice"><button aria-pressed="true">Last 30 days</button><button aria-pressed="false">3 months</button><button aria-pressed="false">6 months</button></div>
<div class="card"><b>security</b><div>In 3h 20m</div><div class="soft">Jan 2, 9:00 AM</div></div>
<p class="soft">Made-up data.</p>
<svg viewBox="0 0 340 100" role="img" aria-label="An example line: the value rises above where it was at the last release">
<line x1="6" x2="290" y1="82" y2="82" stroke="var(--line)"/><line x1="6" x2="290" y1="58" y2="58" stroke="var(--soft)" stroke-width="1.5" stroke-dasharray="6 4"/>
<line x1="150" x2="150" y1="14" y2="82" stroke="var(--line)"/><text x="150" y="11" text-anchor="middle">v1.2</text>
<path d="M6 66L60 60L120 62L180 44L240 48L290 30" fill="none" stroke="var(--series)" stroke-width="2"/><circle cx="290" cy="30" r="4" fill="var(--series)"/>
<text x="299" y="34">1.4</text><text x="6" y="96">Dec 1</text><text x="290" y="96" text-anchor="end">Dec 26</text></svg>
</div>"""
    parts.append('<h3>Components</h3><p><button id="theme" aria-pressed="false">Show dark</button></p>' + demo)
    return "\n".join(parts)


def build():
    light, dark = (hexes(TOKENS["color"][t]) for t in THEMES)
    status = hexes(TOKENS["color"]["status"])
    variables = lambda c: "".join(f"--{k}:{v};" for k, v in {**c, **{k: status[k] for k in ("good", "warn", "bad")}}.items())
    guide = markdown((ROOT / "BRAND_AND_STYLE_GUIDE.md").read_text(encoding="utf-8"))
    rules = markdown((ROOT / "STYLE_RULES.md").read_text(encoding="utf-8"))
    contents = "".join(f'<a href="#{slug(t)}">{html.escape(t)}</a>' for t in
                       re.findall(r"^## (.+)$", (ROOT / "BRAND_AND_STYLE_GUIDE.md").read_text(encoding="utf-8"), re.M))
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Potager style guide</title>
<style>
body{{margin:0 auto;max-width:60rem;padding:2rem 1.25rem 5rem;font:1rem/1.55 system-ui,sans-serif;background:#fff;color:#191919;overflow-wrap:break-word}}
h1{{font-size:1.7rem}}h2{{margin-top:2.5rem}}a{{color:inherit}}code{{font-size:.9em;background:#f6f6f6;padding:0 .2em}}
nav{{display:flex;flex-wrap:wrap;gap:.25rem 1rem}}
.wide{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:.9rem}}th,td{{text-align:left;vertical-align:top;padding:.4rem .8rem .4rem 0;border-top:1px solid #e4e4e4}}
button{{font:inherit;color:inherit;background:none;border:1px solid #767676;border-radius:6px;padding:4px 10px;cursor:pointer}}
.swatches{{display:grid;grid-template-columns:repeat(auto-fill,minmax(9rem,1fr));gap:.6rem}}
.swatch{{display:flex;flex-direction:column;text-align:left;border-color:#e4e4e4}}.swatch i{{height:3rem;border:1px solid #767676;border-radius:4px}}
.demo{{{variables(light)}background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:16px 20px;font:14px/1.5 system-ui,sans-serif}}
.demo.dark{{{variables(dark)}}}
.demo button{{border-color:var(--line)}}.demo button[aria-pressed=true]{{background:var(--ink);color:var(--bg);border-color:var(--ink)}}
.choice{{display:flex;flex-wrap:wrap;gap:6px}}.soft{{color:var(--soft)}}
.advice{{display:flex;gap:10px;align-items:center;font-size:26px;font-weight:600;margin:0}}.dot{{width:12px;height:12px;border-radius:50%}}
.card{{max-width:200px;margin-top:14px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--fill)}}
svg{{display:block;width:100%;max-width:420px;overflow:visible}}svg text{{fill:var(--soft);font-size:11px}}
@media print{{nav,#theme{{display:none}}body{{max-width:none;padding:0;font-size:10pt}}h2,h3{{break-after:avoid}}tr,.demo,.swatch{{break-inside:avoid}}*{{print-color-adjust:exact;-webkit-print-color-adjust:exact}}}}
</style></head><body>
<nav aria-label="Contents"><a href="#specimens">Specimens</a>{contents}<a href="#style-rules-for-agents">Rules for agents</a></nav>
<main>{guide}
{specimens()}
{rules}</main>
<script>
document.getElementById("theme").onclick=e=>{{const on=document.getElementById("demo").classList.toggle("dark");e.target.setAttribute("aria-pressed",on);e.target.textContent=on?"Show light":"Show dark"}};
document.querySelectorAll(".demo .choice button").forEach(b=>b.onclick=()=>b.parentNode.querySelectorAll("button").forEach(o=>o.setAttribute("aria-pressed",o==b)));
document.querySelectorAll("[data-copy]").forEach(b=>b.onclick=()=>navigator.clipboard&&navigator.clipboard.writeText(b.dataset.copy));
</script></body></html>
"""
    out = ROOT / "dist/index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    build()
