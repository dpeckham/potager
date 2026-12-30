**Not ready yet**, says review-changes: A new test fails now and then because it pushes while the factory is still merging



A new test fails now and then because it pushes while the factory is still merging

`test_an_update_that_needs_more_is_warned_about_after_the_reload` in tests/slow/test_outdated.py waits for the log line `finished build-feature 7`, then pulls `main` in a second clone, commits and pushes. That line only means the build is done. check-pr and merge-pr can still be running, so the factory's merge can move `main` between the test's pull and push. In a full `python3 tests/run.py` this failed with `remote rejected ... cannot lock ref 'refs/heads/main': is at dca4db5... but expected 2f903d6...`. It passed four times when run alone, so it is a timing race that can fail the checks for unrelated changes. To repair it, wait until the build's pull request has been merged into `main` before the `git pull` and `self.land(...)`.

---

# Warn when the factory's GitHub Apps lack a permission it needs (#105)

When a new version of the factory needs a permission that its GitHub Apps don't have, nobody is told. Only `factory check` compares them, and a person has to think of running it.

## What goes wrong now

What the apps need can change with an update, as it did in https://github.com/dpeckham/factory/pull/93, which added *Actions*, read, for the builder. Apps that were made before that don't have it. The factory goes on until something needs the permission, and then stops with an error from GitHub such as `Resource not accessible by integration`.

## What we want

**The factory compares its apps with what it needs when it starts and when it reloads after an update, and warns if something is missing.**

- The warning names the app, the permission, and whether it is read or write.
- It says who can fix it and where, with links: the app's owner adds the permission on the app's page, and it then has to be accepted on the installation's page. The factory can't do this itself, because a manifest only counts when an app is made.
- It is printed where the factory runs, shown on the dashboard under what needs a person, and sent once with `notify`.
- **It is a warning, and the factory goes on.** A missing permission may not matter in this project yet.
- It goes away by itself once the permission is there, without a restart.
- A permission that was added but not accepted yet still counts as missing.

The builder and the approver are both looked at. A builder that is alone needs what the approver would.

## Where it is in the code

- `needs()` in `factory/core/basics.py` is the list, and `App.lacks()` in `factory/core/github.py` compares.
- `signs_in()` in `factory/core/commands.py` already words the problem, but only `check` calls it.
- `serve`, `newest` and `become_new` in `factory/core/loop.py` are where it starts and reloads. The new version has to do the comparing, since the old one doesn't know the new list.
- `factory/core/dashboard.py`, for the page.

## Done when

- With an app that lacks a permission, starting the factory warns in all three places, and it still builds.
- An update that adds to `needs()` leads to the warning after the reload, without a person doing anything.
- Granting the permission makes the warning go away.
- When nothing is missing, nothing is said. When GitHub can't be reached, it doesn't say that permissions are missing.

This is about the product, in `factory/`.

## The factory said

When one of the factory's GitHub Apps lacks a permission, you'll now be warned where the factory runs, on the dashboard under what needs you, and once through `notify`, with links for adding and accepting it. The factory now starts anyway (before, it refused to), and the warning disappears by itself once the permission is accepted; `factory check` still fails until then.

I assumed the dashboard only needs to show this while the factory is running, and that noticing a permission taken away mid-run can take up to an hour. There is a picture of the warning in `.git/show`.

It is built. It goes into `main` once it has passed the checks.



![dashboard warning missing permission](https://github.com/dpeckham/factory/raw/factory-records/days/2026-12-30/20261229-225049-build-feature-3081/shown-1.png)

---

The pull request for it:

# Warn when the factory's GitHub Apps lack a permission it needs (#140)

When one of the factory's GitHub Apps lacks a permission, you'll now be warned where the factory runs, on the dashboard under what needs you, and once through `notify`, with links for adding and accepting it. The factory now starts anyway (before, it refused to), and the warning disappears by itself once the permission is accepted; `factory check` still fails until then.

I assumed the dashboard only needs to show this while the factory is running, and that noticing a permission taken away mid-run can take up to an hour. There is a picture of the warning in `.git/show`.

Closes #105.

![dashboard warning missing permission](https://github.com/dpeckham/factory/raw/factory-records/days/2026-12-30/20261229-225049-build-feature-3081/shown-1.png)

## The factory said

**Not ready yet**, says review-changes: A new test fails now and then because it pushes while the factory is still merging