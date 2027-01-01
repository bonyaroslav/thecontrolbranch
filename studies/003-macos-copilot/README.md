# GitHub Copilot · macOS

**Planned after the [local M5 study](../002-macos-local/README.md).** What changes when OpenCode sends model requests to GitHub Copilot while builds and tests still run on the Mac?

We'll compare verified fixes, elapsed time and billed usage. The cloud model is still open. Moving inference off the Mac also changes network latency and the memory available for builds.

<details>
<summary>Comparison settings and usage records</summary>

Keep the same Mac, OpenCode version, permissions, source snapshots, prompts, tests, rounds and time budget. Select one supported [Copilot model](https://docs.github.com/en/copilot/reference/ai-models/supported-models) before scoring. Stop on fallback or a change of agent. Compare first attempts under the [same grading rules](../../PROTOCOL.md#grading).

The [local planner](../../bench.py) requires model file hashes. Use a separate reviewed row per cloud attempt linked to the frozen case and round. Record UTC date, OpenCode version, requested and observed model IDs, settings, elapsed time including network waits, usage or credits and evidence. Mark unavailable values explicitly. Keep setup and grading times separate.

</details>

## Cloud preflight

- Before any cloud request, obtain approval for the data sent to the provider and a usage limit. Verify the account's [training controls](https://docs.github.com/en/copilot/how-tos/manage-your-account/manage-policies), applicable retention terms and actual endpoints. Keep credentials outside the agent workspace and its tools.
- Apply the [isolation checks](../../PROTOCOL.md#safety-and-isolation) with the restricted cloud relay. Use a fresh profile without personal instructions, memory, web tools or MCP servers. Keep the grader offline.
- On the toy task, also verify that tools and builds cannot reach GitHub repositories, PRs or credentials. Stop on any leak.
