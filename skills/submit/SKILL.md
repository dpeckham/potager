---
name: submit
description: Use before opening a GitHub issue or pull request, or when someone wants Potager to build, fix, pause, resume or save work for later. Check [issues] or [pull_requests] in .potager/potager.toml for require_label and hold_label before filing. Apply the project's labels at creation.
---

# Submit

Hand what the person decided to the potager. It builds from what you write, without having seen this conversation. You do the writing, and they
never need to hear about branches, issues or pull requests.

**If it was only talked about or drawn, file an issue.** If it was built here and they have used it and like it, open a pull request
with the code, against the branch that the potager's work lands in. Leave it for the checks and whoever merges here. Unrelated wants go separately.
Several changes to one part of the product go together.

**Read `.potager/potager.toml` first.** Use `[issues]` for an issue and `[pull_requests]` for a pull request. Each has its own optional
`require_label` and `hold_label`. Only issues have a default hold label, `potager:hold`. Neither has a required label by default.
Make missing labels first. Include the labels as you file it (`--label` with `gh`), because work can start within a minute.

- **Build this, or have the potager take a pull request.** Add the required label if configured. Leave it off work intended for people.
- **Save this for later.** File an issue with the hold label, even if it was built here. Tell them that only what you write and show is kept.
- **Build a saved issue.** On the existing issue, add any required label and remove the hold in the same edit.
- **Pause or resume.** A hold wins. Keep any required label in place and add or remove the hold on the item itself. Once a pull request is open,
  change its labels directly. If it has no hold label configured, remove its required label to pause and put it back to resume. If neither
  label is configured, tell the person that labels can't pause that pull request. Work already running continues.

Say what they want, why, and what they hope it will do for them or their customers. Include the pictures, what they turned down and why, and
anything about how it felt to use that they cared about. Keep their own words where they matter. Describe what it should do, not how to code it.

If something doesn't work as it should, add the label `bug`. If it is something new, or should work in another way than it was meant to, don't.

If it can't wait, because people can't work or something is doing harm, add the label `potager:urgent`. If it is only about one kind of machine that the potager
runs on, add `on:` and that kind, as in `on:intel`.

If it is about something people see and there is no picture yet, think of making one: how it is now, how they want it, or both. It is a suggestion. Leave it
out if the words are clear, and don't hold up something urgent for it.

A single sentence or screenshot can be the whole request. Don't pad it, and don't make them fill anything in.

**Ask now what a builder would have to ask later,** while they are here. Look at the product and the code first, and ask only what you can't
find out and couldn't sensibly decide. Often that is nothing.

Before you send it, look through the words and pictures for passwords, keys and customers' details, and leave them out. Attach the pictures
themselves; with the GitHub command line that is `--attach FILE`, and the **attach-pictures** skill has the rest. Always name the repository
that the git remote `origin` points at, as in `--repo OWNER/NAME`. In a fork, it can otherwise go to the project it was forked from. Finish with one line
on what you sent, and the link.

## When it is about the potager

"The settings page is confusing" is about the product. "Builds take forever" is about the potager that builds it. File potager requests
separately from product requests, even if both came up together: one change can't alter both. Say in the issue that it is about the potager.
A pull request that changes `.potager` can only change the potager's own files, and is reviewed before it is merged.

- **A complaint, or something broken:** file it. The potager looks for the cause.
- **A direction,** such as "use Codex for builds": pause first, once. It will affect everything built from now on. Tell them what else it
  changes, and what the project's history shows: is this a pattern or did it happen once, and has it been tried before? If there isn't enough
  history to tell, say that. Then ask: run it alongside the potager as it is and switch when it proves better, or switch now? Suggest the first
  unless the history says otherwise. Only another tool, model, effort or prompt for an agent that builds can run alongside, and every job is then paid for
  twice. `HOW` in `.potager/core/trials.py` says what such a trial looks like. Their answer is final. Put it in the issue.
