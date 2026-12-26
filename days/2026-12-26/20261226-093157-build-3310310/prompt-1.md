Build what this asks for.

Run only the tests for what you changed. Don't run the whole suite, also where you are told to make sure that it passes: the check runs all of it on your work before it lands, and gives it back to you if something fails.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure the tests pass with no network and no real agent calls. Run `python3 -m unittest discover tests/fast`, and the slow tests for what you changed (such as `python3 -m unittest discover tests/slow -k NAME`). Unless your job is to repair the slow tests, don't run the whole suite: it takes minutes, and the `tests` agent runs it every hour.

---

# Infer factory vs. product changes from touched files instead of a Factory: title prefix (#46)

Requiring a `Factory:` title prefix to tell factory changes apart from product changes is annoying—for example, #39 was bounced back and asked for a manual rename even though it only touched `.factory/` and the agent could already tell it was a factory change.

## What it should do

- **Drop the `Factory:` title prefix** as the way to distinguish factory changes from product changes.
- **Enforce no mixing from the diff itself:**
  - If a pull request does not touch `.factory/`, treat it as a product change (it may still touch shared files like `AGENTS.md`, `CLAUDE.md`, or `.github/`).
  - If a pull request touches `.factory/`, treat it as a factory change, and require that every changed file belongs to the factory area (`.factory/`, `.agents/`, `.claude/`, `.github/`, `AGENTS.md`, `CLAUDE.md`).
  - If a pull request mixes `.factory/` with product files, reject it and explain that a change can't alter both the factory and the product.
- **Review `.factory/` changes before merge:** Any pull request that touches `.factory/` should be reviewed before merging (using the `before_merge` review path), so a build agent working on an unrelated product issue can't slip a factory change through by editing only `.factory/`.
- **Stop relying on the title in records and trials:** Know whether a run changed the factory from what it actually touched rather than checking for a `Factory:` title prefix, so trials still skip factory runs.
- **Update skills and docs** (including `submit` and `DESIGN.md`) so they no longer ask for a `Factory:` title prefix, while still keeping product and factory requests separate.

## What was turned down and why

- **Keeping the `Factory:` title prefix:** adds friction and clutters titles for something the diff already makes obvious.
- **Adding a GitHub label (e.g. `factory`) instead:** didn't seem to add enough value over simply enforcing no mixing plus reviewing `.factory/` before merge.
