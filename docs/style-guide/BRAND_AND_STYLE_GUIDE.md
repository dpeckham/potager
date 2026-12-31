# Brand and style guide

How the potager looks and reads today. It describes what is in the repository; where the code and this guide differ, see
[Gaps](#gaps-inconsistencies--what-we-should-fix). Values are in [`tokens/design-tokens.json`](tokens/design-tokens.json), rules for agents in
[`STYLE_RULES.md`](STYLE_RULES.md).

## Identity

**The product is "the potager".** A person says what they want and what ships; agents do the rest. It is written in lower case in a sentence ("the potager"),
and capitalised only where a sentence or heading starts. The command is `potager`, the folder `.potager`. Its accounts on GitHub are `NAME[bot]`.

There is no logo, wordmark, icon, favicon, bundled font or brand colour. The look is deliberately plain: black, white, greys, one blue for data and three
status colours. The dashboard's heading is **the project's name**, not the potager's: the page belongs to the project.

## Surfaces

| Surface | Where it comes from |
|---|---|
| Dashboard, a web page on desktop and, over a private network, on phones | `potager/core/dashboard.html`, `dashboard.py` |
| Terminal: help, progress, errors, `status`, `release` | `potager/potager`, `potager/core/` |
| Issues, pull requests and comments on GitHub | `potager/core/run.py`, `flow.py`, `potager/agents/` |
| Messages to people, through Slack | `tell()` in `potager/core/basics.py`, `potager/tools/slack` |
| What people read: README, GOAL, DESIGN, INSTALL, skills | the root and `skills/` |

## Voice

- **Plain words for someone who doesn't read code.** "What needs you", "Right first time", "Where the time went".
- **Short sentences, said directly, with contractions:** "Can't tell yet", "GitHub can’t be reached, so what is on its way isn’t known."
- **Say why, and what to do next.** "It runs only on a machine that is intel." "Run git push origin --delete refs/potager-claims/issue-12 to let another machine start again."
- **Say when you don't know,** and say "Nothing." rather than leaving an empty space.
- **The person decides.** Advice ends "You decide." and never blocks.
- **The person is "you"; the potager and its agents are "it".** Agent names are lower case: build, gate, fix, merge, review.
- No jargon where a plain word works, no exclamation marks, no emoji, no praise or apology.

### Words that carry meaning

| Say | For |
|---|---|
| Thumbs up, Thumbs down, Needs more thought, Can't tell yet, Nothing to release | The advice on a release. These five only |
| better, worse, no real change | A number against the last release |
| Needs you, Moving, Waiting | The three states of work, in this order |
| Running now, Queued, Due now, In 3h | When an agent runs |
| landed | A change that reached `main` |
| taken out | A change that was reverted |
| sent back | Work a gate said no to |
| Needs a person: | The line in an agent's answer that asks for someone |
| Needs a human | The heading of everything on GitHub that waits for a person |
| gate, trial, release | As DESIGN.md defines them |

## Assets

| Asset | What it is |
|---|---|
| Status dot | A circle drawn in CSS (`.sign`), 12px beside the advice, 8px beside a verdict or group heading |
| Charts | SVG drawn by the page itself |
| Flowchart in `DESIGN.md` | Mermaid. Blue is a person, grey is the potager |
| `design/*.png` | Sketches from when the design was being chosen. History, not brand assets: don't copy their colours or components |

## Colour

Four layers. The dashboard follows the system's light or dark setting (`color-scheme: light dark`); there is no switch.

**Surfaces and text**

| Token | CSS | Light | Dark | Use |
|---|---|---|---|---|
| bg | `--bg` | `#fff` | `#191919` | Page |
| fill | `--fill` | `#f6f6f6` | `#242424` | Cards |
| ink | `--ink` | `#191919` | `#efefef` | Text, links, pressed buttons, tooltip background |
| soft | `--soft` | `#666` | `#9c9c9c` | Secondary text, chart labels, "no change" dot |
| line | `--line` | `#e4e4e4` | `#333` | Rules, borders, axes |

**Data:** `--series`, `#257de0` light and `#338ced` dark. One series to a chart. The value at the last release is a dashed `soft` line, and a release is an
upright `line`.

**Status:** `--good #0aac23`, `--warn #fbb315`, `--bad #dc3c3d`. Dots only, never text, and always beside words that say the same.

**Diagram:** person `#dbe7ff` with `#2563eb`; potager `#f1f1f1` with `#777`; text `#111`.

### Contrast, measured

| Pair | Light | Dark | Needed |
|---|---|---|---|
| ink on bg | 17.6 | 15.3 | 4.5 |
| soft on bg | 5.7 | 6.4 | 4.5 |
| soft on fill | 5.3 | 5.7 | 4.5 |
| series on bg | 4.1 | 5.1 | 3 (a line, not text) |
| good dot on bg | 3.0 | 5.8 | 3 if it carries meaning alone |
| warn dot on bg | **1.8** | 9.7 | 3 if it carries meaning alone |
| bad dot on bg | 4.4 | 4.0 | 3 |
| line on bg | **1.3** | **1.4** | 3 where it is all that shows a control |

## Typography

One family, the system's: `system-ui, sans-serif`. `pre` uses it too. Line height 1.5. Numbers that are compared use `tabular-nums`.

| Role | Size | Weight |
|---|---|---|
| Advice | 26px | 600 |
| Page title (`h1`), current number (`.now`) | 20px | 700, 600 |
| Section (`h2`) | 17px | 700 |
| Body, controls, tables | 14px | 400; table headings 500 |
| Group (`h3`), in `soft` | 13px | 600 |
| Tooltip | 12px | 400 |
| Chart labels | 11 units of a 340-wide drawing, so they scale with the chart | 400 |

**Sentence case everywhere:** headings, buttons, table headings. No capitals for emphasis, no letter spacing.

The terminal uses the person's own font and colours. The potager adds none.

## Space, shape and touch

- Page: at most 1180px, padding 28px top, 20px sides, 80px bottom.
- Between sections 40px; above a group heading 22px; between charts 28px by 32px; between cards 10px; between buttons in a row 6px.
- Table cells 7px above and below, 14px to the right. Rows are divided by a 1px `line`; there are no upright rules or stripes.
- Radius 6px for buttons and the tooltip, 8px for cards. No shadows, gradients or animation.
- Buttons are padded 4px by 10px, about **31px tall**. That passes WCAG 2.2's 24px and is under Apple's 44pt and Material's 48dp.

## Components

| Component | How it is built |
|---|---|
| Advice | Dot, then the verdict large, then one paragraph saying why and "You decide." |
| Button | Text only, transparent, 1px `line` border. One kind: there is no primary or destructive style |
| Choice of one (range, agent filter) | Buttons in a row with `aria-pressed`; the pressed one is `ink` with `bg` text. The row has `role="group"` and a label |
| Card | `fill`, 1px `line`, radius 8. Only for "Next scheduled runs" |
| Table | In a `.wide` box that scrolls sideways. Numbers on the right |
| Section | `h2`, an optional `soft` note, then content |
| Disclosure | `details` and `summary`, for each run |
| Chart | Name, current value, verdict; then the line. Pointer or arrow keys show a point in a tooltip |
| Empty | A sentence that says so, and how to change it where that is possible |
| Loading | The heading says that it is looking. The lanes are there with “…” for their number and still, blank cards, never a zero. Once there is something to show, an update never blanks it |
| Error | A sentence with `role="alert"`, saying what couldn't be done and why |

There are no text fields, dialogs, menus, toasts or custom scrollbars.

## The visual standards of numbers and status

This product is about telling someone how things stand, so:

- **What needs the person comes first,** and is said even when it is nothing.
- **Never colour alone.** Every dot has words beside it.
- **Don't make noise look like news.** A chart's scale spans at least a tenth of its value.
- **Time runs along the bottom,** releases are marked, and the current value is written at the end of the line.
- **Missing is not zero.** What wasn't recorded is left out, and the page says it was.
- **Units are always said:** `$0.42`, `12 min`, `3 h`, `%`.
- **Text from the project is only ever inserted as text,** never as markup.

## Writing for the terminal, GitHub and Slack

- **Terminal:** progress lines are a lower-case clause without a full stop ("nothing new since it last looked"). Errors start `potager:` and say what to do.
  Commands, files and settings go in backticks.
- **GitHub comments:** open with a bold plain sentence when a person has to notice ("**Not ready yet**, says gate: …"), fold long output in `<details>`, and end
  with what the run took in `<sub>`.
- **When it waits for a person:** the heading "Needs a human: 2 decisions", why it stopped, and how to answer: "comment with your choices, such as `1A, 2B`".
  Then each decision, numbered: a short name, the problem in plain words, and at most three options with their pros and cons, the recommended one first.
  Every option has a real downside. `potager/core/asking.py` lays it out. With nothing to choose, it ends "Answer in a comment, and the potager goes on."
- **Slack:** one bold lead with the number and title, the reason, then the link.
- **Never a secret.** Everything that leaves goes through `hidden()`.

## Gaps, Inconsistencies & What We Should Fix

No `P0` was found: all text meets 4.5:1 in both themes and no state is shown by colour alone. The page was judged from its code, not in a browser.

| | What | Where |
|---|---|---|
| `P1` | Pressing a range or filter button, or Run now, redraws the whole page, so keyboard and screen reader users lose their place | `draw`, `redraw` in `dashboard.html` |
| `P1` | The page reloads itself every minute (every 10 seconds while something is queued), which loses focus too; only an opened run holds it off | end of `dashboard.html` |
| `P1` | Button borders are 1.3:1 (light) and 1.4:1 (dark), so an unpressed button barely looks like one | `button` style |
| `P1` | Sizes are all in `px`, so the browser's own font size setting is ignored (zoom still works) | `dashboard.html` styles |
| `P2` | Backticks show as typed in the advice: "\`full_check\` hasn't passed…" | `advise` in `dashboard.py` |
| `P2` | "1 requests delivered", "Better on 1 jobs" | "The potager" and "Trials" in `dashboard.html` |
| `P2` | Lengths of time are written three ways: `1.5 h`, `2.5 min`, `1h 30m` | `time`, `mins`, `span` |
| `P2` | Both `'` and `’` are used in words on the same page | `dashboard.html`, `dashboard.py` |
| `P2` | On touch, tapping a chart shows no point; dragging is needed | `line` in `dashboard.html` |
| `P2` | Buttons are about 31px tall, small for a finger | `button` style |
| `P2` | The amber dot is 1.8:1 on white, and release lines are faint. Words carry the meaning, but the marks are easy to miss | `--warn`, `--line` |
| `P2` | No favicon, so the tab is hard to find | `dashboard.html` |
| `P2` | Printing leaves out what is inside closed runs and the buttons that say which range is shown, and prints dark if the browser keeps the dark theme | print style |
| `P2` | Dates are always written in English style | `when`, `line` |

## Platform Style Guide Alignment & Critical Divergence Review

The dashboard is one web page, and the rest is a terminal program for Mac and Linux; Windows isn't supported yet.
No native app is built, so the platform guides apply as they would to a web page and a command line tool.

| Habit | Apple HIG (macOS, iOS) | Fluent (Windows) | Material 3 (Android) | Justified? |
|---|---|---|---|---|
| System font | Conforms: San Francisco | Conforms where the browser gives Segoe UI | Conforms: Roboto | Yes |
| Follows light and dark | Conforms | Conforms; high contrast themes are untested | Conforms | Yes. Dots are backgrounds, which forced colours may remove; the words remain |
| Fixed `px` text | Diverges: Dynamic Type | Diverges: text scaling | Diverges: `sp` units | **No.** Use `rem` |
| 31px buttons | Fine with a mouse, under 44pt for touch | Close to the 32px standard control | Under 48dp | On desktop yes, on a phone no |
| Sentence case | Conforms (Apple also allows title case on buttons) | Conforms | Conforms | Yes |
| One outlined button style, no primary action | Acceptable | Acceptable | Acceptable | Yes: Run now repeats on every row. The border needs more contrast |
| Segmented choice made of separate buttons | Differs from a segmented control | Differs from a pivot | Differs from segmented buttons | Yes: plain, labelled, and announces what is pressed |
| Tables on a phone scroll sideways | Differs from lists | Acceptable | Differs from lists | Acceptable for a page mostly read at a desk |
| Hover tooltips on charts | Weak on touch | Conforms with a mouse and keys | Weak on touch | Only on desktop |
| Page reloads itself | Diverges | Diverges | Diverges | **No.** Update what changed instead |
| Red, amber, green | Conforms when paired with words | Same | Same | Yes |
| Capitals, red for yes, placeholders for labels, custom scrollbars | None of these | None | None | |
| Terminal output without colour | Conforms | Conforms | Not applicable | Yes |
