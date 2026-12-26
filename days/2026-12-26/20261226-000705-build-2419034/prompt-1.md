Build what this asks for.
If `docs/style-guide/AGENTS.md` exists, follow it on every UI change.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure the tests pass with no network and no real agent calls. Run `python3 -m unittest discover tests/fast`, and the slow tests for what you changed (such as `python3 -m unittest discover tests/slow -k NAME`). Unless your job is to repair the slow tests, don't run the whole suite: it takes minutes, and the `tests` agent runs it every hour.

---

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
