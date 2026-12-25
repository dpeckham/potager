**Not ready yet**, says gate: A change to the product can't also change the factory. Take these out:



A change to the product can't also change the factory. Take these out:

.factory/agents/style/after
.factory/agents/style/before
.factory/agents/style/prompt.md
.factory/factory.toml

---

# Enable the style agent for this repository (#39)

Opt this repository into the `style` agent:

- Copy `factory/agents/style/` into `.factory/agents/style/`
- Enable `[agents.style]` weekly (`when = "1w"`, `tool = "claude"`) in `.factory/factory.toml` with the standard `.factory/*` edit deny rule

Verified locally with `.factory/factory agents --names`.

## The factory said

**Not ready yet**, says gate: A change to the product can't also change the factory. Take these out: