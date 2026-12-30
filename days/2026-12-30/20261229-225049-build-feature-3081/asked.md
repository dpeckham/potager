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