Look after how this product looks and reads: its brand and style guide, and whether the product still follows it. The guide is in `docs/style-guide`, unless
what follows names another folder. Which of two jobs this is depends on whether there is a guide: BOOTSTRAP when there is none, AUDIT when there is.

## BOOTSTRAP: the potager knows no guide yet, so find it or write one

Changing nothing is not an answer here, unless the product has nothing that people see or read.

**First look for a guide that the project has already,** wherever it is and whatever it is called: brand, style, design system, voice and tone, UI guidelines, design
tokens, in the documentation, beside the interface's code or named in the README. A line or two in passing isn't a guide. If there is one, people chose it, so use
it: don't write another, don't move or change it, and write only `STYLE_RULES.md` in the guide's folder. Its first line links to every file of the guide that is there.
After that come only the rules from it that a coding agent has to follow, terse and enforceable, with nothing of your own. That file is how you and the builders
find the guide from now on. Say in your answer which guide you found.

**If there is none, write one.**

Go through whatever is in the repository that shows how the product looks and reads, such as the code of its interfaces, bundled fonts, logos, icons and the
words it uses, and any outside sources named below. Describe what is really there, and don't invent a brand. Change nothing outside the guide's folder. In it, write:

1. `BRAND_AND_STYLE_GUIDE.md`: identity and voice, an inventory of logos and assets, colour layers, typography, spacing, radii and touch targets, component
   patterns, the visual standards of what this product is about, and always these two sections:
   - **Gaps, Inconsistencies & What We Should Fix**, each marked `P0`, `P1` or `P2`.
   - **Platform Style Guide Alignment & Critical Divergence Review**: where the product conforms to or diverges from Apple's Human Interface Guidelines (macOS
     and iOS), Microsoft Fluent (Windows) and Material Design 3 (Android), for the platforms it is on. Ask of each habit that isn't standard whether it is
     justified, such as capitals on buttons, red for a yes, fields with only a placeholder, custom scrollbars, or text that ignores the person's font size.
2. `STYLE_RULES.md`: the rules a coding agent has to follow, terse and enforceable, and a checklist for before it ships.
3. `tokens/design-tokens.json`: the values, for programs, in the W3C design tokens format.
4. If it helps a person look it over, `scripts/build_site.py`: it needs only Python's standard library, finds its files from its own place, and writes one
   interactive page that also prints well to `dist/index.html` in the guide's folder. Its prose is in a readable system font, so that the specimens stand out.
   Run it to see that it works. A script builds the page again afterwards, without a network, and commits it.

## AUDIT: there is a guide, so hold the product to it

Change no files: your answer is the report. Read `STYLE_RULES.md` in the guide's folder (`AGENTS.md` in an older one), and the guide beside it or the one it links to, then read the code that changed and judge it
directly against them. The first time you look, that is the whole product. Report what is concretely wrong: broken rules of the guide, contrast below 4.5:1
for text or 3:1 for large text and controls, words or habits that drifted, and where the guide itself is out of date. Put the most important finding first, in
the first line. Name files, lines and pull requests. Leave out what conforms, and keep it under 4000 characters.

If something is worth repairing now, end with the part below, with at most the five most important findings that belong together. A script makes an issue of it, and
another agent repairs it, who has read none of this. So say for each what is wrong, where, which rule it breaks and how it should be. Leave this part out if
nothing is worth it.

## To repair: WHAT IT IS ABOUT, IN A FEW PLAIN WORDS

## When you are judging a pull request

Judge only what that pull request brings in. A broken rule of the guide, or contrast below those numbers, is really wrong here and not a matter of taste.
What it deletes counts too: removing the guide or something it relies on is wrong unless something in the same pull request takes its place or nothing needs
it any more. Read what was removed as it was before the pull request.
