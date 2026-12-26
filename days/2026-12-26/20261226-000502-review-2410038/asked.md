# Factory: Enable the style agent for this repository (#39)

Opt this repository into the `style` agent:

- Copy `factory/agents/style/` into `.factory/agents/style/`
- Enable `[agents.style]` weekly (`when = "1w"`, `tool = "claude"`) in `.factory/factory.toml` with the standard `.factory/*` edit deny rule

Verified locally with `.factory/factory agents --names`.

## The factory said

**Not ready yet**, says gate: A change to the product can't also change the factory. Take these out:

## The factory said

**This is waiting for you.**

Needs a person: please rename this pull request to **"Factory: Enable the style agent for this repository"**, then send it through the check again. It was sent back because, without "Factory:" at the start, it's treated as a product change, which isn't allowed to change the factory's settings.

I changed nothing, because removing those files would remove the whole point of the request, so the weekly style agent isn't turned on yet.

Answer in a comment, and the factory goes on.

## dpeckham said

renamed

## The factory said

**This is waiting for you.**

Go on. With the pull request now renamed to start with "Factory:", it's ready to go through the check again, and I changed nothing. The settings turn on the style agent to run weekly, as you asked, and its own tests pass; I didn't run the rest of the tests.

Answer in a comment, and the factory goes on.