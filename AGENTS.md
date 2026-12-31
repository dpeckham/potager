# Working on the potager

`potager/` and `skills/` are the product: what a project gets when it installs the potager. `.factory/` is this repository's own copy, which builds it (until migrated to `.potager/`).
One change can't alter both.

## Images on GitHub

**GitHub accepts images from the command line. Never say that it can't, and don't ask a person to drag them in.** With `gh` 2.99 or newer:

```sh
gh pr comment 12 --body "How it looks now" --attach shot.png
```

- `--attach` works on `gh issue` and `gh pr`, for `create`, `edit` and `comment`. Repeat it for more files. It takes images and videos.
- If the body has `![what it shows](shot.png)` and the same file is attached, the picture goes there. Otherwise it goes at the end.
- If `--attach` is an unknown flag, `gh` is too old. Pin a newer one in the repo's `mise.toml` and run `mise exec -- gh ...`. The login stays the same.
- **It needs a person's login** with write access. The token of a GitHub App (`ghs_...`) is refused, and `gh` then says "attaching files requires write access to the
  repository", also when the app has that. Tried on 2026-12-27 with `gh` 2.108.0 in a private repo: a person's login worked, and the picture came back unchanged. An app
  with write access got a 404. [cli/cli#14309](https://github.com/cli/cli/issues/14309) says if that changes.
- **As an app,** commit the picture to a branch that is never merged, and link it: `![what it shows](https://github.com/OWNER/REPO/raw/BRANCH/shot.png)`.
  In a private repo only a browser that is signed in gets it. A token gets a 404, which doesn't mean that the link is wrong. The potager works as an app, so it does this,
  with the branch `potager-records`: see `pictures` in `potager/core/run.py`.
