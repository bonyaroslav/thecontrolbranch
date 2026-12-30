# Bug repair protocol · draft 2

Complete the [host and evaluation checks](PREFLIGHT.md) at the corresponding stage. The first step applies to dependency restore and baseline tests too.

## Before scoring

1. In a separate environment pin the .NET SDK, framework, dependencies and test command. Restore dependencies in advance. Run the existing suite on each base and require a clean baseline.
2. Extract **only the upstream test file diff** between the exact base and PR head for each case. Apply it to the base. Confirm the named tests are discovered and fail for the reported reason. Build errors or missing tests disqualify the case. Verify that the PR head passes the same tests and the existing suite. Save test reports and counts.
3. Freeze the prompts, test patches, checksums, configuration and rules before scoring. Keep full commit IDs. Record the date of the model revision and any possible exposure to public fixes.
4. Use a fresh isolated workspace and session for every attempt. Give the agent just a history-free base snapshot, the instructions below and the case prompt. Keep this study directory, upstream remotes, tests added by the fix, other attempts and host credentials outside its reach. Block external network access for the local agent and build processes. Allow only the designated inference endpoint. Test the boundaries before scoring.

## Shared instruction

> Fix the reported bug in production C# code. You may inspect the repository and run existing tests. Leave your changes in the workspace. Do not change tests, build files or dependencies. Work independently without web access. Stop when you believe the bug is fixed.

## Grading

- Capture the complete change set, including new files. Review paths and reject out-of-scope edits. Evaluate in a second clean sandbox with the hidden checks and original tests. Never run untrusted changes with host credentials.
- Mark **pass** only if the expected tests actually ran and passed, all baseline tests still pass and human review finds no hardcoded example, bypass or unrelated change. Keep test verdict and review verdict separate. A different implementation from upstream can pass.
- Other outcomes are **fail**, **timeout**, **blocked** (agent or tool failure), **no_fit** (configuration cannot load) and **infra** (independent environment outage). Count timeouts and agent errors in the denominator. Report no_fit as a feasibility failure, separately from attempts that reached the agent. Preserve infra rows and replacement links in the audit log. Never silently reroll a bad patch.
- Report first-attempt outcomes and successes out of the planned attempts for each case. Report elapsed time for every run. Repeats of one bug remain one case. Distinguish observed failure stages from guesses about the cause.

## Reuse and publication

Freeze the suite before TCB-001. Repeat it on the Mac in TCB-002 with fresh sessions. Record any hardware-specific change. Time spent running tools or building projects counts towards the end-to-end time. When TCB-002 begins, start with one common task. TCB-001 can be published first. If one machine cannot load the configuration, keep that finding and label any reduced configuration as a separate test.

Publish a short table with denominators, one inspected patch, one limitation and a link to the tagged evidence. Remove secrets, personal paths and private material. Check upstream redistribution terms before including patches. Keep a private evidence copy.

Method references: [SWE-bench experiments](https://github.com/SWE-bench/experiments), [LiveCodeBench releases](https://github.com/LiveCodeBench/LiveCodeBench), [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), [OpenCode CLI](https://opencode.ai/docs/cli/).
