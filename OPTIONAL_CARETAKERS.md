# Optional caretakers

The factory ships with a small set of caretakers, all switched off, in [`factory/factory.toml`](factory/factory.toml): `update-dependencies`, `update-docs`, `find-security-holes`, `run-all-tests`, `tidy-up`, `speed-it-up`, and `optimize-external-api-use`. They cover the basics. To turn one on, take the comment marks off its block in `.factory/factory.toml`. `update-factory` looks after the factory itself: it brings in newer versions of it.

Below are more caretakers that apply to almost any software project. Paste any prompt into an agent in your project—the [`add-agent`](skills/add-agent/SKILL.md) skill handles the setup in `.factory`. Start light, and delete what stops pulling its weight.

## Brand and style guide

The first time, looks for a style guide the project already has and uses it, or writes one in `docs/style-guide/` from what the product already looks like. Afterwards, files an issue for the most important places where the product has drifted from it, one at a time. It comes with the factory, switched off like the others.

**Suggested schedule:** Weekly (`1w`), or `pull` to check every pull request against the guide.

```text
Turn on the `keep-it-on-brand` agent in the factory: take the comment marks off `[agents.keep-it-on-brand]` in `.factory/factory.toml`.
```

## Upgrades and backwards compatibility

Checks migrations, saved state, config files, public APIs, CLI flags, and file formats against the last release so upgrades don't break existing users.

**Suggested schedule:** Weekly (`1w`), or on `main` if you release often, gated on new commits.

```text
Add a weekly `compat` caretaker agent to the factory to catch changes since the last release that break upgrades, migrations, saved state, or public interfaces.
```

## Test quality and coverage gaps

Inspects newly landed work for untested critical paths, missing edge cases, and flaky or brittle tests—going beyond `run-all-tests`, which runs the whole suite and repairs what broke, including tests that are wrong.

**Suggested schedule:** Weekly (`1w`), gated on recent non-test changes.

```text
Add a weekly `coverage` caretaker agent to the factory to find untested critical paths and flaky tests in recently changed code and add the highest-value tests.
```

## Deprecations and end-of-life runtimes

Stays ahead of deprecation warnings and approaching end-of-life runtimes before they turn into a painful rewrite—going beyond `update-dependencies`, which brings in new versions of what the product depends on.

**Suggested schedule:** Weekly (`1w`), gated on deprecation warnings.

```text
Add a weekly `deprecations` caretaker agent to the factory to address deprecation warnings and keep runtimes supported in small, safe increments.
```

## License and supply-chain compliance

Verifies that direct and transitive dependency licenses are compatible with the project, keeps attribution files accurate, and checks lockfile hygiene.

**Suggested trigger:** Daily (`1d`) or on `main`, gated on changes to dependency manifests or lockfiles.

```text
Add a `licenses` caretaker agent to the factory (daily, gated on manifest or lockfile changes) to check dependency license compatibility, attribution files, and lockfile hygiene.
```

## Third-party terms of service

Tracks external APIs, data feeds, SDKs, and platforms the product uses, flagging changes that conflict with their Terms of Service (caching, attribution, rate limits, commercial use, redistribution) and remembering reviewed exceptions.

**Suggested schedule:** Weekly (`1w`), gated on new commits.

```text
Add a weekly `tos` caretaker agent to the factory to track third-party APIs and services we use, keep a short record of reviewed constraints, and flag usages that may conflict with their Terms of Service.
```

## Architectural drift and consolidation

Looks across modules for structural rot that local `tidy-up` passes miss: competing patterns for the same job, circular dependencies, boundary violations, and dead feature flags.

**Suggested schedule:** Every two weeks (`2w`), gated on enough landed changes to warrant a pass.

```text
Add a biweekly `architecture` caretaker agent to the factory to spot cross-module structural drift—competing patterns, circular dependencies, boundary violations, or dead feature flags—and consolidate one clear issue per run.
```
