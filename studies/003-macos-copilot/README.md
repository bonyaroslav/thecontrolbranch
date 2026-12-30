# TCB-003 · macOS · GitHub Copilot

**Planned after [TCB-002](../002-macos-local/README.md).** Can OpenCode using GitHub Copilot produce a verified fix for the same .NET regression within the same time budget? How much time and billed usage does it take?

## Comparison with local inference

Keep the M5 Mac, OpenCode version, tool permissions, task snapshot, prompt, test command, hidden tests, attempt count and time limit from TCB-002. Run commands and builds on the Mac in an isolated workspace. Use [GitHub Copilot through OpenCode](https://opencode.ai/docs/providers/) for inference. [Claude Opus 5.5](https://docs.github.com/en/copilot/reference/ai-models/supported-models) is a candidate pending account and client availability. Select one explicit model before scoring. Stop on fallback or a change of agent.

Compare first-attempt outcomes using the [shared grading rules](../../PROTOCOL.md#grading). Interpret timing as an observation about the two configurations. Cloud execution changes the model, provider, network latency and memory available for local builds.

## Cloud preflight

- Before any cloud request, obtain approval for the data sent to the provider and a usage limit. Verify the account's [training controls](https://docs.github.com/en/copilot/how-tos/manage-your-account/manage-policies), applicable retention terms and actual endpoints. Keep credentials outside the agent workspace and its tools.
- Apply the [isolation checks](../../PROTOCOL.md#safety-and-isolation) with the restricted cloud relay. Use a fresh profile without personal instructions, memory, web tools or MCP servers. Keep the grader offline.
- On the toy task, also verify that tools and builds cannot reach GitHub repositories, PRs or credentials. Stop on any leak.

## Cloud measurements

The [local planner](../../bench.py) requires model file hashes. Use a separate reviewed row per cloud attempt linked to the frozen case and round. Record UTC date, OpenCode version, requested and observed model IDs, settings, elapsed time including network waits, usage or credits and evidence. Mark unavailable values explicitly. Keep setup and grading times separate.
