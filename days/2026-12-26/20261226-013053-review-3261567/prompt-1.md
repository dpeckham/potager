Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as f08966d05696. `git diff f08966d05696c7c7fa3d675dfaa1cadd614e3e45^1 f08966d05696c7c7fa3d675dfaa1cadd614e3e45` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# The preview cannot be built on Python 3.11 (#77)

docs/style-guide/scripts/build_site.py line 78 puts a regular expression containing backslashes inside an f-string expression. Python 3.11 rejects this with a SyntaxError, although INSTALL.md explicitly supports Python 3.11 and the style agent runs this script automatically. The preview builds successfully on Python 3.14.



Found in the review of #76, which was merged as 9487ac75ead1425620794b4ee7e611aca31c81bb. That was for #76, style: I wrote the style guide in docs/style-guide and committed it; the product itself is unchanged:

> I wrote the style guide in `docs/style-guide` and committed it; the product itself is unchanged.
> 
> It comes with short rules for coding agents, the design values in a file, and a script that builds a preview page. The script runs and the fast tests pass. There was no browser here, so I haven't seen the preview or the dashboard on screen, and there's no picture.
> 
> You'll have a written description of how the factory looks and talks today, plus a list of things to fix. The main ones are that the dashboard loses a keyboard user's place when it redraws or reloads, its button outlines are very faint, and its text ignores the browser's font size setting. I assumed the plain look with no logo is intentional, and that the pictures in the `design` folder are old sketches rather than the brand.

## The factory said

The style guide preview now builds on Python 3.11 as well as newer versions. I checked it on a real 3.11.

You'll also notice one other change: the "Before it ships" checklist in the preview now shows empty boxes (☐) where it showed "[ ]" before. I had no browser here, so there's no picture and I haven't seen the page on screen.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in f08966d05696c7c7fa3d675dfaa1cadd614e3e45.

---

The pull request for it:

# The preview cannot be built on Python 3.11 (#80)

The style guide preview now builds on Python 3.11 as well as newer versions. I checked it on a real 3.11.

You'll also notice one other change: the "Before it ships" checklist in the preview now shows empty boxes (☐) where it showed "[ ]" before. I had no browser here, so there's no picture and I haven't seen the page on screen.

Closes #77.

## The factory said

Every check passed.
