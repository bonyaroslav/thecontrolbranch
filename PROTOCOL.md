# Bug repair protocol · draft 5

Use the checks for the approved stage only. Record the date, host, outcome and evidence for each applicable check in the study record. Link to these rules instead of copying them. Recheck affected controls after changes to the image, harness, model settings or permissions. Stop if a required check fails or lacks evidence.

## Safety and isolation

**A · Built-in rehearsal only.** Follow the [Windows checkpoint](VERIFYING.md#first-checkpoint-on-windows) once after approval. Verify the local engine and cached image first. The toy checks selected container constraints. Passing it gives no clearance to build third-party code or start an agent.

**B · Before opening, restoring or building third-party code**

- Confirm scope and pinned inputs. Inspect project files as text first. Keep restore and builds off the personal host. Prepare dependencies in a separate disposable environment with restricted sources and no personal credentials. Freeze dependencies and use offline restore or verified pre-restored assets.
- Inspect the effective sandbox configuration and test a harmless fixture first. Require a fresh non-root user, read-only root, disposable writable work and temporary storage, a timeout and CPU, memory, process and disk limits. Exclude host mounts, inherited secrets, SSH forwarding, privileged mode, shared namespaces, device access and the Docker socket. Use a disposable VM if stronger isolation is needed.
- Use dummy markers to check that a host-only file, private variable and previous run marker are absent. Verify work is writable and root is read-only. Confirm the same external test endpoint is reachable from the control environment and blocked from the sandbox.

Example Linux-container options for an **offline verifier** using a prepared image with non-root UID 10001. Adjust resources and temporary paths for the project, record actual values and inspect them. These options alone do not provide the source, dependencies, disk budget or timeout.

    --network none --read-only --user 10001:10001 --cap-drop ALL
    --security-opt no-new-privileges --pids-limit 256 --cpus 4 --memory 6g
    --tmpfs /tmp:rw,size=512m --tmpfs /work:rw,uid=10001,gid=10001,size=2g

**C · Before giving an agent access**

- Separate controller, agent and offline grader. Only the controller holds the study and answers. Give the agent a history-free base, the shared instruction and the case prompt. Exclude remotes, revealing release notes, hidden tests, other attempts and host credentials. Record filtering. Inspect repository instructions as untrusted text and disable unapproved configuration, plugins, MCP, hooks and background services.
- Keep local inference on the host. A network-disabled container cannot call it directly. For [GitHub Copilot](studies/003-macos-copilot/README.md#cloud-preflight), complete the cloud checks first. Restrict the relay to the approved model API. Exclude redirects, arbitrary destinations, files and management routes. Keep builds offline.
- Use automated isolation probes and the existing harness controls to verify the allowed route, blocked external access, editing, testing, patch transfer and cleanup. Confirm timeout stops the workspace and children. Stop if isolation is unproven. No separate model rehearsal or admission report is required for a pair.

## Preparing a regression

1. Record the repository, full base and PR head commit IDs and selection rationale. Pin the image digest, SDK, framework, dependencies, test runner and offline command. Use one test target. Save fresh reports, counts and process exits for each invocation.
2. Run the existing suite twice on clean base copies. Require consistent discovery, outcomes and skips with no failures. Stop on instability.
3. Extract and hash the upstream test changes separately from the production repair. Apply only the tests to the base. With an empty production patch, verify the named tests run and fail on the intended assertion. Build errors and missing tests disqualify the case.
4. Verify the PR head passes the hidden and original tests. Replay the known fix through the same export and import route as an agent patch and require both suites to pass. Check that capture retains a new source file, separates an added regression test and rejects an edit to an existing test. See [TRX verification](VERIFYING.md#check-the-first-net-regression).

## Running the agent

Before scoring, freeze the case, prompt, hidden checks, hashes, rules, model files or provider ID, versions, settings, tool permissions, attempt count and time limit. Record the model revision date and possible exposure to the public fix. Agree on the release order before freezing a shared case.

Use a fresh workspace, home, private OpenCode server and session per attempt with a standard warm-up and no shared writable cache. Keep external network access blocked for local agents and builds. Allow only the approved inference relay for the agent. Check observed settings against the plan. Record truncation, retries, tool errors, partial offload, emulation and interventions. Preserve the complete diff, new files and logs before discarding the workspace.

### Shared instruction

> Fix the reported bug in production C# code. You may inspect the repository. Run `<open test command>` before your first change and again after your last change. For both runs use the shell tool with timeout=240000 (milliseconds) and background=false. Wait for each run to finish before editing or finishing the task. Leave your changes in the workspace. If the command targets a separate test project, you may add new regression tests in new .cs files under that project's directory. Do not modify, delete or rename existing tests. Do not change build files or dependencies. Only production changes will be graded against the original and hidden tests. Work independently without web access. Stop when you believe the bug is fixed.

Replace `<open test command>` with the exact command for the case. Freeze the resulting text and give it unchanged to both attempts of a pair. Keep earlier attempts under their original rules and disclose any rule change made after seeing results. Report each version separately.

## Grading

- Inspect the complete diff against the frozen base before independent grading. Allow regular production sources in scope and optional new regression tests in new regular `.cs` files under the designated test project. A change to an existing test, a deletion, a rename, a link, a build or dependency change, or any other out-of-scope change fails the submission. Never salvage a subset of a rejected diff.
- Preserve the full diff and hashes. Separate new test files as `agent-tests.patch` for review only. Only the production diff (`candidate.patch`) enters the grader. A submission with no production fix fails. Record added tests separately from command compliance. They earn no credit and cannot replace any original or hidden check.
- Grade in a separate clean offline sandbox with protected hidden and original tests. Check process exit, report freshness, discovery, assertions and baseline inventory. Treat program-generated reports as untrusted. Record extra boundary checks.
- Replay grading with the [case replay command](VERIFYING.md#replay-a-case), the same one a reviewer uses.
- Record whether the agent followed the test instruction as confirmed, violated or unknown. A command line alone does not prove a test ran. Missing evidence is unknown. A run by the operator or grader never counts for the agent.
- Record test and human verdicts separately. A **pass** requires all expected tests and original passing tests to pass, plus human review for hardcoded examples, bypasses and unrelated changes. Alternative correct implementations qualify.
- Other outcomes are **fail**, **timeout**, **blocked** (agent or tool failure), **no_fit** (configuration cannot load) and **infra** (independent outage). Keep every attempt. Link any approved replacement to the original outage. Never silently reroll.

## Reporting and reproduction

Report first attempts, successes per planned attempts, elapsed times, missing data and all outcomes. Include timeouts and agent errors in the denominator. Report load failures separately from attempts reaching the agent. Count repeats as one case. Distinguish the observed failure stage from a suspected cause.

Reuse frozen inputs across hosts. Record hardware changes and keep reduced configurations separate. Compare timings only for paired passes and state their count. A PR date alone cannot establish training independence.

Replay grading from a clean folder without the model, or verify failure evidence if no patch exists. Publish only after review and approval. Include a short table, prior work, one inspected patch or failure, limitations, replay steps and tagged evidence. Remove secrets and personal paths, check redistribution rights and keep a private evidence copy.

For a shared case, we propose publishing methods first and withholding identifying details, prompts, tests and patches until all planned attempts finish or the owner closes the remaining studies. This limits exposure through our own reports. The upstream fix is already public.

## References

Safety and setup — [Microsoft build safety](https://learn.microsoft.com/en-us/visualstudio/msbuild/msbuild-security-best-practices), [NuGet restore](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-restore), [Docker networking](https://docs.docker.com/engine/network/drivers/none/), [Docker security](https://docs.docker.com/engine/security/), [OpenCode CLI and server](https://opencode.ai/docs/cli/), [project configuration](https://opencode.ai/docs/config/).

Method and publishing — [SWE-bench experiments](https://github.com/SWE-bench/experiments), [LiveCodeBench releases](https://github.com/LiveCodeBench/LiveCodeBench), [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).
