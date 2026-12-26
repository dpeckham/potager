Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as 6ba2e90c733f. `git diff 6ba2e90c733f738c708775fcd5e9122255334199^1 6ba2e90c733f738c708775fcd5e9122255334199` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# Factory: The installed style agent is out of date (#58)

The three files in `.factory/agents/style/` copy an older version of `factory/agents/style/`. Change #36 had already removed the CSS scanner and switched audits to checking changed code directly against the guide. The installed agent still runs that scanner and requires CSS tokens. Compare the directories with `git diff HEAD:factory/agents/style HEAD:.factory/agents/style`. The weekly Claude schedule and edit restriction are correct, and `.factory/factory agents --names` confirms registration.



Found in the review of #39, which was merged as ea6fc546b2e90416ddcfe01623aac17b1eafeddd. That was for #39, Factory: Enable the style agent for this repository:

> Opt this repository into the `style` agent:
> 
> - Copy `factory/agents/style/` into `.factory/agents/style/`
> - Enable `[agents.style]` weekly (`when = "1w"`, `tool = "claude"`) in `.factory/factory.toml` with the standard `.factory/*` edit deny rule
> 
> Verified locally with `.factory/factory agents --names`.

## The factory said

**This didn't land.**

I committed nothing, because taking those three files out removes the whole fix. The out-of-date style checker would stay as it is, and the request could be marked done without anything changing.

**What I need from you:** rename request #58 to "Factory: The installed style agent is out of date" and run it again. That marks it as a change to the factory, so the same update is allowed through. The update already prepared makes the installed copy match the current version, and the style agent's tests pass.

What is still wrong: A change to the product can't also change the factory. Take these out:

.factory/agents/style/after
.factory/agents/style/before
.factory/agents/style/prompt.md

## dpeckham said

Title has been updated to start with `Factory:` — please run this again.

## The factory said

I updated the installed style agent to match the current version. Its weekly check now compares recent changes directly against the style guide, instead of running the old scanner for hand-written colours and fonts, and a new guide no longer has to include the extra CSS colour file.

The style agent's tests and the quick tests pass. I didn't run the agent for real, so you'll first see the new behaviour at its next weekly run after this lands.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 6ba2e90c733f738c708775fcd5e9122255334199.

---

The pull request for it:

# Factory: The installed style agent is out of date (#65)

I updated the installed style agent to match the current version. Its weekly check now compares recent changes directly against the style guide, instead of running the old scanner for hand-written colours and fonts, and a new guide no longer has to include the extra CSS colour file.

The style agent's tests and the quick tests pass. I didn't run the agent for real, so you'll first see the new behaviour at its next weekly run after this lands.

Closes #58.

## The factory said

Every check passed.
