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

## The factory said

You no longer need to start a title with `Factory:`: the factory now tells from the files a change touches. It turns down a change that alters both the factory and the product, and reviews any factory change before merging it.

I left this project's own running factory and its copy of the submit instructions alone, so here the old title rule still applies until you update the factory to this version. In a setup with no review agent, factory changes merge without that review.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in c4ac5c89915242d7d6dfd0509b969ab0025eb2af.

---

The pull request for it:

# Infer factory vs. product changes from touched files instead of a Factory: title prefix (#47)

You no longer need to start a title with `Factory:`: the factory now tells from the files a change touches. It turns down a change that alters both the factory and the product, and reviews any factory change before merging it.

I left this project's own running factory and its copy of the submit instructions alone, so here the old title rule still applies until you update the factory to this version. In a setup with no review agent, factory changes merge without that review.

Closes #46.

## The factory said

The reviewer made a small repair itself, in b0753e60200fc4813660a70313989970a0d35fee.

## The factory said

Every check passed.