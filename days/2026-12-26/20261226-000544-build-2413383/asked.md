# The installed style agent is out of date (#58)

The three files in `.factory/agents/style/` copy an older version of `factory/agents/style/`. Change #36 had already removed the CSS scanner and switched audits to checking changed code directly against the guide. The installed agent still runs that scanner and requires CSS tokens. Compare the directories with `git diff HEAD:factory/agents/style HEAD:.factory/agents/style`. The weekly Claude schedule and edit restriction are correct, and `.factory/factory agents --names` confirms registration.



Found in the review of #39, which was merged as ea6fc546b2e90416ddcfe01623aac17b1eafeddd. That was for #39, Factory: Enable the style agent for this repository:

> Opt this repository into the `style` agent:
> 
> - Copy `factory/agents/style/` into `.factory/agents/style/`
> - Enable `[agents.style]` weekly (`when = "1w"`, `tool = "claude"`) in `.factory/factory.toml` with the standard `.factory/*` edit deny rule
> 
> Verified locally with `.factory/factory agents --names`.