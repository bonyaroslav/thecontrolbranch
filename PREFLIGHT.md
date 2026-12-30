# Before running a study

**Current state: unverified.** Copy this checklist into the study once per host. Record a date and evidence file for each check. Recheck after changes to the image, harness, model settings or permissions. Blank or failed safety checks stop live work. This document does not enforce Docker settings.

## 1. Before opening or building third-party code

- [ ] Record the approved scope and pinned inputs. Use only a disposable environment. Inspect project files as text first. Keep restore and build steps off the personal host. Prepare dependencies in a separate clean environment with restricted sources and no personal credentials. Freeze the dependency set and use offline restore or verified pre-restored assets during the study.
- [ ] Check the actual container configuration and run a harmless fixture first. Use a fresh non-root user, read-only root, disposable writable work and temporary storage, a time limit and CPU, memory, process and disk limits. No host paths, inherited secrets, SSH forwarding, privileged mode, shared namespaces, device access or Docker socket. Use a disposable VM if stronger isolation is needed.
- [ ] With dummy markers, verify the host-only file, private variable and previous run marker are absent. Verify a fresh work file is writable and the root filesystem is read-only. Confirm the external test endpoint is reachable from the control environment and blocked from the sandbox. Never use real secrets for probes.

Example Linux-container options for an **offline verifier** using a prepared image with non-root UID 10001. Adjust resources and temporary paths for the project, record actual values and inspect them. These options alone do not provide the source, dependencies, disk budget or timeout.

    --network none --read-only --user 10001:10001 --cap-drop ALL
    --security-opt no-new-privileges --pids-limit 256 --cpus 4 --memory 6g
    --tmpfs /tmp:rw,size=512m --tmpfs /work:rw,uid=10001,gid=10001,size=2g

## 2. Before letting an agent work

- [ ] Separate the controller, agent and grader. The controller alone holds the study and answer keys. Copy a history-free base into the agent sandbox. Exclude remotes, release notes revealing the fix, other patches and hidden tests. Record any filtering. Inspect repository instructions and disable unapproved project configuration, plugins, MCP, hooks and background services. Use a fresh home and private OpenCode server for each run. Treat repository text as untrusted.
- [ ] Keep local inference on the host. A container with network disabled cannot directly call the host model. Use a restricted relay only to the pinned model API, with no arbitrary destinations, redirects, file access or management routes. Test an allowed request and blocked requests to a harmless second service, the internet and host services. If this path is unavailable, stop. Do not enable unrestricted networking to make a run work.
- [ ] Confirm timeout stops the entire disposable workspace and its children. Start the next attempt with an empty session, standard warm-up and no shared writable cache. Preserve the final diff and logs before discarding the workspace.

## 3. Before scoring or publishing

- [ ] Run the original suite twice on a clean base to detect instability. Add the hidden tests and inspect the expected failure. Replay the known upstream fix through the same export and import route as an agent patch. It must pass. An empty patch must fail. Confirm a fixture with a new source file survives capture and a fixture editing tests is rejected.
- [ ] Freeze the exact prompt, test command, model files, versions, settings and budgets. Check actual run metadata against the plan. Record truncation, retries, tool errors, partial offload, emulation and any manual intervention. Pause on flaky controls. Keep invalid attempts in the audit log.
- [ ] Inspect each patch before execution. Allow only reviewed regular source files within scope. Reject symlinks, out-of-tree paths, dependency changes and test edits. Apply the patch to a separate clean offline grader with protected tests. Check process exit, fresh report, discovered tests and assertions. Treat reports produced by the tested program as untrusted. Record independent review and any extra boundary check.
- [ ] Publish counts for every outcome. State the denominator and number of paired passes for timing. Redact logs, prompts and paths. Write a short report with relevant prior work, results and limitations. Do not claim training independence from a PR date alone.

References: [Microsoft build safety](https://learn.microsoft.com/en-us/visualstudio/msbuild/msbuild-security-best-practices), [NuGet restore](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-restore), [Docker networking](https://docs.docker.com/engine/network/drivers/none/), [Docker security](https://docs.docker.com/engine/security/), [OpenCode server](https://opencode.ai/docs/cli/), [project configuration](https://opencode.ai/docs/config/).
