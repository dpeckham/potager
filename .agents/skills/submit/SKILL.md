---
name: submit
description: Use when a person has decided they want something built, changed, fixed or taken out, in the product or in the factory that builds it, and says so ("I want this one", "send it", "fix this", "builds take forever"), or wants an idea kept for later ("save this for later"). Hands their decision to the factory as a GitHub issue or a pull request.
---

# Submit

Hand what the person decided to the factory. It builds from what you write, without having seen this conversation. You do the writing, and they
never need to hear about branches, issues or pull requests.

**If it was only talked about or drawn, file an issue.** If it was built here and they have used it and like it, open a pull request
with the code, against the branch that the factory's work lands in. Don't merge it: the factory checks it, repairs it if it has to, and merges it. Unrelated wants go separately; several changes to one part of the product go together.

Say what they want, why, and what they hope it will do for them or their customers. Include the pictures, what they turned down and why, and
anything about how it felt to use that they cared about. Keep their own words where they matter. Describe what it should do, not how to code it.

If something doesn't work as it should, add the label `bug`. If it is something new, or should work in another way than it was meant to, don't.

If it can't wait, because people can't work or something is doing harm, add the label `factory:urgent`. If it is only about one kind of machine that the factory
runs on, add `on:` and that kind, as in `on:intel`.

If they want it kept for later, file an issue, also when it was built here: a pull request would be merged. Tell them that the code isn't kept then, only
what you write and show. Add the label `factory:hold` as you file it, not afterwards, because a build can start within a minute. The factory leaves the issue
alone until the label is off, so take it off when they say they want it now.

Make a label that isn't there yet.

If it is about something people see and there is no picture yet, think of making one: how it is now, how they want it, or both. It is a suggestion. Leave it
out if the words are clear, and don't hold up something urgent for it.

A single sentence or screenshot can be the whole request. Don't pad it, and don't make them fill anything in.

**Ask now what a builder would have to ask later,** while they are here. Look at the product and the code first, and ask only what you can't
find out and couldn't sensibly decide. Often that is nothing.

Before you send it, look through the words and pictures for passwords, keys and customers' details, and leave them out. Attach the pictures
themselves; with the GitHub command line that is `--attach FILE`, and the **attach-pictures** skill has the rest. Always name the repository
that the git remote `origin` points at, as in `--repo OWNER/NAME`. In a fork, it can otherwise go to the project it was forked from. Finish with one line
on what you sent, and the link.

## When it is about the factory

"The settings page is confusing" is about the product. "Builds take forever" is about the factory that builds it. File factory requests
separately from product requests, even if both came up together: one change can't alter both. Say in the issue that it is about the factory.
A pull request that changes `.factory` can only change the factory's own files, and is reviewed before it is merged.

- **A complaint, or something broken:** file it. The factory looks for the cause.
- **A direction,** such as "use Codex for builds": pause first, once. It will affect everything built from now on. Tell them what else it
  changes, and what the project's history shows: is this a pattern or did it happen once, and has it been tried before? If there isn't enough
  history to tell, say that. Then ask: run it alongside the factory as it is and switch when it proves better, or switch now? Suggest the first
  unless the history says otherwise. Only another tool, model, effort or prompt for an agent that builds can run alongside, and every job is then paid for
  twice. `HOW` in `.factory/core/trials.py` says what such a trial looks like. Their answer is final. Put it in the issue.
