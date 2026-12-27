---
name: attach-pictures
description: Use when a screenshot, picture or video should go on a GitHub issue, pull request or comment, and before saying that GitHub can't take one. It can, from the command line.
---

# Attach pictures

**GitHub takes pictures from the command line.** Don't say that it can't, and don't ask the person to drag them in. With `gh` 2.99 or newer:

```sh
gh pr comment 12 --body "How it looks now" --attach shot.png
```

- `--attach` works on `gh issue` and `gh pr`, for `create`, `edit` and `comment`. Repeat it for more files. It takes pictures and videos.
- To choose where one goes, put `![what it shows](shot.png)` in the text, and attach the same file. Otherwise it goes at the end.
- Look at each picture first. It must show what you say it does, and no passwords, keys or customers' details.

If it doesn't work:

- **`--attach` is an unknown flag:** `gh` is too old. In a project with a `mise.toml`, put a newer one under `[tools]`, such as `gh = "2.108.0"`, and run
  `mise exec -- gh ...`. The person stays signed in.
- **"attaching files requires write access to the repository":** it needs a person's login that may write there. `gh auth status` says whose it is. GitHub
  refuses the token of an app (`ghs_...`), also when the app may write, and gives this same message.
- **There is only an app's token:** commit the picture to a branch that is never merged, and link it:
  `![what it shows](https://github.com/OWNER/REPO/raw/BRANCH/shot.png)`. In a private repository only a browser that is signed in can open that link, so a 404
  for you doesn't mean that it is wrong.
