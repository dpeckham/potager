Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as 10a2b96b4d21. `git diff 10a2b96b4d21a64ac8e5b70f8cb9510079b85cbc^1 10a2b96b4d21a64ac8e5b70f8cb9510079b85cbc` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# Trials now skip all earlier builds, and new records lose the factory version (#59)

The run record already had a field called `factory`: `Run.__init__` in factory/core/run.py (around line 50) sets it to the short commit hash of the factory version (`git log -1 --format=%h -- .factory`). The reviewer's repair (b0753e6) reuses that name. `Run.open` (around line 252) overwrites it with a true/false 'this proposal changed the factory', and `next_job` in factory/core/trials.py (line 72) skips any record where `r.get("factory")` is truthy. Two results. First, every build recorded before this change holds a non-empty hash, so trials treat it as a factory change and never try it again, even when it only touched the product. Trials therefore have nothing to work with until new builds land. Second, every run that opens a pull request now loses which factory version did it. To see it: give `next_job` a landed build record with `factory: "3dcc7cb"` and it is skipped; the same record with `factory: False` is picked. To repair: record the flag under a new name and read that name in trials.py, leaving `factory` as the version hash. Records already written since this change with a boolean in `factory` have no version. Older records must be judged by the files their commit touched, which `changed_factory()` already does. The existing tests pass through this because they only use records made by the new code.



Found in the review of #47, which was merged as c4ac5c89915242d7d6dfd0509b969ab0025eb2af. That was for #46, Infer factory vs. product changes from touched files instead of a Factory: title prefix:

> Requiring a `Factory:` title prefix to tell factory changes apart from product changes is annoying—for example, #39 was bounced back and asked for a manual rename even though it only touched `.factory/` and the agent could already tell it was a factory change.
> 
> ## What it should do
> 
> - **Drop the `Factory:` title prefix** as the way to distinguish factory changes from product changes.
> - **Enforce no mixing from the diff itself:**
>   - If a pull request does not touch `.factory/`, treat it as a product change (it may still touch shared files like `AGENTS.md`, `CLAUDE.md`, or `.github/`).
>   - If a pull request touches `.factory/`, treat it as a factory change, and require that every changed file belongs to the factory area (`.factory/`, `.agents/`, `.claude/`, `.github/`, `AGENTS.md`, `CLAUDE.md`).
>   - If a pull request mixes `.factory/` with product files, reject it and explain that a change can't alter both the factory and the product.
> - **Review `.factory/` changes before merge:** Any pull request that touches `.factory/` should be reviewed before merging (using the `before_merge` review path), so a build agent working on an unrelated product issue can't slip a factory change through by editing only `.factory/`.
> - **Stop relying on the title in records and trials:** Know whether a run changed the factory from what it actually touched rather than checking for a `Factory:` title prefix, so trials still skip factory runs.
> - **Update skills and docs** (including `submit` and `DESIGN.md`) so they no longer ask for a `Factory:` title prefix, while still keeping product and factory requests separate.
> 
> ## What was turned down and why
> 
> - **Keeping the `Factory:` title prefix:** adds friction and clutters titles for something the diff already makes obvious.
> - **Adding a GitHub label (e.g. `factory`) instead:** didn't seem to add enough value over simply enforcing no mixing plus reviewing `.factory/` before merge.

## The factory said

Trials can use your earlier builds again, including those recorded before the recent change, and only builds that changed the factory are skipped. New records keep which factory version did the work, even when the run opens a pull request.

Records already written with a plain yes or no in place of the version stay without one; I didn't try to fill it in.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 10a2b96b4d21a64ac8e5b70f8cb9510079b85cbc.

---

The pull request for it:

# Trials now skip all earlier builds, and new records lose the factory version (#62)

Trials can use your earlier builds again, including those recorded before the recent change, and only builds that changed the factory are skipped. New records keep which factory version did the work, even when the run opens a pull request.

Records already written with a plain yes or no in place of the version stay without one; I didn't try to fill it in.

Closes #59.

## The factory said

Every check passed.
