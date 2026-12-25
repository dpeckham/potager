Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as 08b6ecb31e72. `git diff 08b6ecb31e72120886372e7e68cf2dfecc7fe3e4^1 08b6ecb31e72120886372e7e68cf2dfecc7fe3e4` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# Standalone gradient colors are still missed in embedded CSS (#19)

In factory/agents/style/before, only_a_number requires punctuation after a standalone numeric color outside the four stylesheet extensions. I checked that a gradient ending with a line containing only #000 followed by ); on the next line produces no finding in .vue, .svelte or .html files, even inside a style block. The same line is detected in .css.



Found in the review of #18, which was merged as d86734a99e1444c1c4a42566c7d5b172f7b96756. That was for #15, The deterministic scan misses valid CSS color and font literals:

> In factory/agents/style/before, the literal matcher ignores numeric shorthand colors on lines without a colon or equals sign, matches color functions case-sensitively, and requires quotes in CSS font shorthand. I checked the matcher with a standalone #000 gradient stop and with `a { color: RGB(100, 20, 20); font: 16px Arial; }`. It returned no findings for either, even though these are valid raw CSS values without an allow comment.
> 
> 
> 
> Found in the review of #12, which was merged as a71de338cc7f0d3aad6c316734f3ffe536c1abbb. That was for #9, Add generalized `style` agent (bootstrap style guide or audit conformance):
> 
> > ## Summary
> > 
> > Add a generalized **`style`** agent (`factory/agents/style/`) that any project using `dpeckham/factory` can enable:
> > 
> > - **If no style guide exists (Bootstrap mode):** Scours the repository (and any optional external brand sources configured in `factory.toml`) and creates a canonical, agent-ready branding & style guide under `docs/style-guide/` (plus a zero-dependency HTML/print-PDF generator for human review).
> > - **If a style guide exists (Audit mode):** Runs a deterministic scan on recently changed UI files for raw color/font literals outside token definitions, then evaluates conformance, drift, contrast, and guide staleness.
> > 
> > ## Proposed Layout in `factory/`
> > 
> > ```text
> > factory/agents/style/
> > ├── prompt.md   # Dual-mode prompt (Bootstrap vs. Audit)
> > ├── before      # Detects mode (BOOTSTRAP vs. AUDIT) + runs deterministic hex/font scan
> > └── after       # In Bootstrap: builds HTML site & commits; in Audit: publishes conformance report
> > ```
> > 
> > ### `factory/factory.toml` entry
> > 
> > ```toml
> > [agents.style]
> > when   = "weekly"   # or "pull" if used as a UI conformance gate
> > # Optional per-project overrides:
> > # guide_dir     = "docs/style-guide"
> > # allow_comment = "look-and-feel: allow"
> > # token_paths   = ["docs/style-guide/tokens/", "theme.css"]
> > # ui_extensions = [".css", ".scss", ".html", ".vue", ".tsx", ".jsx", ".dart", ".rs", ".swift"]
> > # sources       = ["https://example.com"]
> > ```
> > 
> > ## Agent Prompt (`factory/agents/style/prompt.md`)
> > 
> > - **BOOTSTRAP mode (no style guide exists yet):**
> >   - Scour CSS/Tailwind/theme files, desktop/mobile/web UI code, bundled fonts, logos, icons, and copy (plus any configured external `sources`).
> >   - Produce under `guide_dir` (default `docs/style-guide/`):
> >     1. `BRAND_AND_STYLE_GUIDE.md` — Brand identity & voice, logo/asset inventory, color layers, typography, spacing/radii/touch targets, component patterns, domain visual standards, plus two mandatory critical sections:
> >        - **Gaps, Inconsistencies & What We Should Fix** (`P0`/`P1`/`P2`).
> >        - **Platform Style Guide Alignment & Critical Divergence Review** — where the product conforms to or diverges from Apple HIG (macOS/iOS), Microsoft Fluent (Windows), and Material Design 3 (Android), explicitly questioning whether each non-standard habit (e.g., ALL CAPS on buttons, red affirmative actions, placeholder-only fields, custom scrollbars, fixed font scaling) is justified.
> >     2. `AGENTS.md` — Terse, enforceable rules and pre-ship checklist for coding agents.
> >     3. `tokens/design-tokens.json` — Machine-readable W3C-style design tokens.
> >     4. `tokens/tokens.css` — Ready-to-use CSS custom properties (Light & Dark themes).
> >     5. Optional `scripts/build_site.py` — Zero-dependency script generating a human-readable, interactive HTML/print-to-PDF site (`dist/index.html`) using a readable system font for prose so the design-system specimens pop.
> > - **AUDIT mode (style guide exists):**
> >   - Review the deterministic scan output (`scan.json`) and recent commits/PRs against `BRAND_AND_STYLE_GUIDE.md` and `tokens/design-tokens.json`.
> >   - Report concrete violations/drift (raw literals without an allow comment, contrast regressions `<4.5:1` / `<3:1`, wrong surface/font usage, casing/terminology drift, platform HIG/Fluent/Material regressions) and guide staleness.
> >   - Lead with the single most important finding, cite exact file paths/lines/PRs, and leave out whatever conforms.
> > 
> > ## Deterministic `before` & `after` Scripts
> > 
> > - **`before`:** Checks whether `<guide_dir>/BRAND_AND_STYLE_GUIDE.md` exists to select `BOOTSTRAP` or `AUDIT`. In `AUDIT` mode, scans recently changed UI files (excluding `token_paths` and lines carrying `allow_comment`) for raw hex/rgb/`Color(0x...)` literals and passes the summary to the agent.
> > - **`after`:** In `BOOTSTRAP` mode, runs `scripts/build_site.py` if present and outputs the commit message for the new guide; in `AUDIT` mode, records the conformance report in the factory's history/advice stream (without modifying product files).
> > 
> > ## Builder Integration
> > 
> > In `factory/agents/build/prompt.md` (or `_shared`), add one line:
> > > If `docs/style-guide/AGENTS.md` exists, follow it on every UI change.

## The factory said

The style check now catches colours like `#000` on their own line at the end of a gradient in `.vue`, `.svelte` and `.html` files, and in the other UI files it reads. Inside a style block it now treats these colours the same way it does in a `.css` file. All tests that ran passed (5 were skipped), including a new one for this case.

I assumed that a number like `#458` alone on a line in ordinary page text, outside any style block or gradient, should still be read as an issue number rather than reported as a colour.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 08b6ecb31e72120886372e7e68cf2dfecc7fe3e4.

---

The pull request for it:

# Standalone gradient colors are still missed in embedded CSS (#22)

The style check now catches colours like `#000` on their own line at the end of a gradient in `.vue`, `.svelte` and `.html` files, and in the other UI files it reads. Inside a style block it now treats these colours the same way it does in a `.css` file. All tests that ran passed (5 were skipped), including a new one for this case.

I assumed that a number like `#458` alone on a line in ordinary page text, outside any style block or gradient, should still be read as an issue number rather than reported as a colour.

Closes #19.

## The factory said

Every check passed.
