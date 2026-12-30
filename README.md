# The Control Branch

*Real repositories. Controlled experiments.*

Can a coding agent repair a real .NET bug within a fixed time budget? We plan to try the same task on two local machines, then repeat it on the Mac with cloud inference. Each published study will include its task, run settings, candidate patches and steps to verify the result.

| Study | Question | Status |
|---|---|---|
| [TCB-001 · Windows · Local](studies/001-windows-local/README.md) | Can a local model produce a verified fix on an RTX 4080? | Preparing the offline rehearsal |
| [TCB-002 · macOS · Local](studies/002-macos-local/README.md) | Can a base M5 with 24 GB repeat the same workload? | After TCB-001 |
| [TCB-003 · macOS · GitHub Copilot](studies/003-macos-copilot/README.md) | Can a cloud model fix the same bug within the time budget? How many credits does it use? | Planned after TCB-002 |

## Scope and next step

The owner selects the cases. The [paired plan](studies/pair.json) covers the two local studies and currently has zero active cases or models. TCB-003 has a separate cloud plan.

Isolation remains unverified on both hosts. Apply the [safety checks](PROTOCOL.md#safety-and-isolation) for the current stage. Link the evidence for each host to its study.

## Related work

[SWE-bench](https://openreview.net/forum?id=VTF8yNQM66) motivates issue repair with test-based grading. Our small case studies use different tasks and budgets. See [the audit of SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) for limits of public tasks and tests.

## First checkpoint on Windows

Use Python 3.10+, a local Docker engine and the cached [official .NET SDK 10 Linux image](https://github.com/dotnet/dotnet-docker/blob/main/README.sdk.md). Check Docker endpoint overrides and confirm the effective context is local before contacting the engine. The script pulls nothing and does not mount host files. Run once after approval. Record versions and image ID with the rehearsal evidence.

    docker image inspect mcr.microsoft.com/dotnet/sdk:10.0 --format "{{.Id}}"
    python smoke.py --run

The toy accepts parcels up to and including 20 kg. Four disposable containers check the original examples, the missed boundary, an overbroad fix and the reference fix. Expect OK, FAIL 20, FAIL 21 and OK, in order. A build error cannot count as a successful negative control.

Require controller exit 0 and `4/4 controls matched`. Stop after the rehearsal, including on failure. A pass checks basic offline execution and selected container constraints only. Agent access, model inference, patch transfer, actual test reports and full isolation require separate checks. No Mac or CUDA setup is required for this step.

## Offline tools

Of the Python tools, only `smoke.py` is needed for the rehearsal. Check the report reader and planner before using them for real regressions and measured runs. Run these offline checks from this directory with Python 3.10+ (use `python3` on macOS if needed).

    python bench.py status
    python -m unittest -v

The status command and unit tests only inspect local records or synthetic fixtures. They do not execute .NET, start an agent, collect telemetry, launch Docker or contact providers.

### Check the first .NET regression

Use the [regression controls](PROTOCOL.md#preparing-a-regression). Save the first clean report as `base.trx`, the base with hidden tests as `red.trx` and the upstream fix replay with hidden tests as `green.trx`.

    python check_trx.py base.trx red.trx green.trx "Full.NewTestName"

The check verifies test names, summary counters and outcomes. Supply every new test name, including any that already passed on the base plus tests. Inspect the error messages to confirm the cause. The helper supports simple flat reports with unique stable names and explicit counters. Review other formats separately. It cannot certify patch correctness or report provenance.

### Plan and compare

1. Complete [pair.json](studies/pair.json) after the applicable checks. Use the same file on both computers. Store the shared prompt, sampling parameters and tool permissions in shared_settings. Pin the sandbox image and limits. Keep CUDA or Metal settings and host metadata with each machine's evidence.
2. Each case needs id, repository, base (40 hex), prompt, test_patch_sha256, test_command and preflight_evidence. Each model needs id, source, files_sha256 (ordered list of file digests) and settings. Use lowercase IDs. Keep evidence paths relative. The initial one round and 30-minute cap are provisional.
3. Create empty tables and fill the actual outcomes and measurements after authorized runs. Store records locally until reviewed.

    python bench.py plan windows windows.csv
    python bench.py plan mac mac.csv
    python bench.py compare windows.csv mac.csv

A plan hash guards against mixing declared settings. Verify actual settings separately. The planner never overwrites tables. Keep one row per planned attempt. Use the [protocol outcomes](PROTOCOL.md#grading). Supply elapsed_s for pass, fail and timeout. Leave unavailable metrics blank.

Use the evidence column for a nonempty file beneath the CSV directory, e.g. evidence/run-01.md. Record test output, reviewed patch and reviewer decision there. Set tests and review separately to pass or fail, leaving unperformed checks blank. A pass requires both. The script checks the reference and labels only. The reviewer must inspect the evidence.

Start the agent timer when submitting the prompt with the model loaded. Stop at exit or timeout. Record model load and independent grading separately. Sample host load over the same interval on both systems, ideally every second. Use GiB, system-wide percentages and the same background workload. Leave dedicated VRAM blank on a Mac. Report memory pressure and swap separately. The report shows observed resource medians per host and configuration, and timing ratios for paired passes only. A single attempt checks feasibility. It cannot establish a stable speed advantage.

## Releasing a study

For the first Windows study a standalone table and redacted evidence are enough. The compare command needs a second host. Avoid shipping references to local files. Keep the dated plan, each result and the exact steps to replay grading in the same release.

Use `studies/NNN-platform-inference/` for each study. Follow the [release rules](PROTOCOL.md#reporting-and-reproduction) and tag each published version, e.g. `tcb-001-v1`.
