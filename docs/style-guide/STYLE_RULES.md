# Style rules for agents

For any change to something a person sees or reads: `factory/core/dashboard.html`, terminal output, GitHub and Slack messages, docs and skills.
Why, and the values: [`BRAND_AND_STYLE_GUIDE.md`](BRAND_AND_STYLE_GUIDE.md), [`tokens/design-tokens.json`](tokens/design-tokens.json).

## Words

- MUST use plain words that someone who doesn't read code understands, in short direct sentences.
- MUST use sentence case. No capitals for emphasis, exclamation marks or emoji.
- MUST use the terms already there: Needs you / Moving / Waiting; better / worse / no real change; landed; sent back; taken out.
- MUST NOT add to the five release verdicts, or make advice block anything.
- MUST say why something can't be done, and what to do about it.
- MUST match the singular and plural to the number.
- MUST write "the factory" in lower case within a sentence.
- MUST NOT put Markdown in text the page shows as plain text.

## Dashboard

- MUST use the CSS variables for colour. No new hex value outside `:root`; a new variable needs a light and a dark value, here and in the tokens.
- MUST keep text at 4.5:1 or better, and large text and controls at 3:1, in both themes.
- MUST NOT use `--good`, `--warn` or `--bad` for text, or colour as the only sign of anything.
- MUST use `system-ui,sans-serif`. No web fonts, images, libraries or requests to other sites.
- MUST put text from the project in as text (`textContent`), never as HTML.
- MUST use real `button`, `a`, `details` and `table` elements, with `aria-pressed` on a choice and a label on its group.
- MUST work by keyboard, keep the browser's focus outline, and not add new ways to lose focus.
- MUST fit a 320px screen; wide tables go in `.wide`.
- MUST say when there is nothing to show. Missing is not zero.
- SHOULD size new text in `rem`, and make new touch controls 44px high.
- MUST NOT add shadows, gradients, animation, custom scrollbars or a second accent colour.

## Terminal, GitHub and Slack

- Terminal progress is a lower-case clause without a full stop. Errors are raised as `Stuck`, which prints `factory:`.
- What waits for a person goes through `asking.page()`: the heading "Needs a human", how to answer, and numbered decisions with options, pros and cons. Long output goes in `<details>`.
- Everything sent out goes through `hidden()`.

## Before it ships

- [ ] Read every new string aloud: would the person who asked understand it?
- [ ] Looked at the page in light and dark, wide and 320px
- [ ] Used it with the keyboard only
- [ ] Tried it with nothing to show, one of something, and very long titles
- [ ] No status told by colour alone
- [ ] Tokens and guide updated if a value, word or component changed
