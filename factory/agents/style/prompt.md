Look after how this product looks and reads: its brand and style guide, and whether the product still follows it. The guide is in `docs/style-guide`, unless
what follows names another folder. Which of two jobs this is depends on whether there is a guide: BOOTSTRAP when there is none, AUDIT when there is.

## BOOTSTRAP: there is no guide yet, so write one

Changing nothing is not an answer here, unless the product has nothing that people see or read.

Go through the CSS, Tailwind and theme files, the code of the web, desktop and mobile interfaces, bundled fonts, logos, icons and the words the product uses,
and any outside sources named below. Describe what is really there, and don't invent a brand. Change nothing outside the guide's folder. In it, write:

1. `BRAND_AND_STYLE_GUIDE.md`: identity and voice, an inventory of logos and assets, colour layers, typography, spacing, radii and touch targets, component
   patterns, the visual standards of what this product is about, and always these two sections:
   - **Gaps, Inconsistencies & What We Should Fix**, each marked `P0`, `P1` or `P2`.
   - **Platform Style Guide Alignment & Critical Divergence Review**: where the product conforms to or diverges from Apple's Human Interface Guidelines (macOS
     and iOS), Microsoft Fluent (Windows) and Material Design 3 (Android), for the platforms it is on. Ask of each habit that isn't standard whether it is
     justified, such as capitals on buttons, red for a yes, fields with only a placeholder, custom scrollbars, or text that ignores the person's font size.
2. `AGENTS.md`: the rules a coding agent has to follow, terse and enforceable, and a checklist for before it ships.
3. `tokens/design-tokens.json`: the values, for programs, in the W3C design tokens format.
4. `tokens/tokens.css`: the same as CSS custom properties, with a light and a dark theme.
5. If it helps a person look it over, `scripts/build_site.py`: it needs only Python's standard library, finds its files from its own place, and writes one
   interactive page that also prints well to `dist/index.html` in the guide's folder. Its prose is in a readable system font, so that the specimens stand out.
   Run it to see that it works. A script builds the page again afterwards, without a network, and commits it.

## AUDIT: there is a guide, so look for where the product left it

Change no files: your answer is the report. Read `BRAND_AND_STYLE_GUIDE.md` and `tokens/design-tokens.json`, the scan in `scan.json` below, and what landed
lately. The scan only finds colours and fonts written out by hand, and can be wrong, so look at what it found before you believe it. Report what is concretely
wrong: such values without a comment that allows them, contrast that fell below 4.5:1 for text or 3:1 for large text and controls, the wrong surface or font,
casing or words that drifted, habits that broke with the platform's guidelines, and where the guide itself is out of date. Put the most important finding
first, in the first line. Name files, lines and pull requests. Leave out what conforms, and keep it under 4000 characters.

## When you are judging a pull request

Judge only what that pull request brings in. A broken rule of the guide, or contrast below those numbers, is really wrong here and not a matter of taste.
What it deletes counts too, and `scan.json` lists it: removing the guide, its tokens or a stylesheet is wrong unless something in the same pull request takes
its place or nothing needs it any more. Read what was removed as it was before the pull request.
