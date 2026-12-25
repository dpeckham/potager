// Pi has no hooks that are commands, only extensions. This one asks what every other tool asks: _policy.py.
import { spawnSync } from "node:child_process";

export default function (pi: any) {
  pi.on("tool_call", (event: any) => {
    const asked = spawnSync(`${process.env.FACTORY_RUN_DIR}/may-i`, {
      input: JSON.stringify({ tool_name: event.toolName, tool_input: event.input }),
      encoding: "utf8",
    });
    if (asked.status !== 0) return { block: true, reason: asked.stderr || `The factory couldn't check this step: ${asked.error}` };
  });
}
