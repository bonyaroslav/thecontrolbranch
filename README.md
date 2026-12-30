# The Control Branch

*Real repositories. Controlled experiments.*

Independent studies of AI coding agents on real software projects. Each published study will include its task, run settings, candidate patches and steps to verify the result. The first two studies share a set of .NET bugs.

| Study | Question | Status |
|---|---|---|
| [TCB-001 · Windows](studies/001-windows/README.md) | Can a local model produce a verified fix on an RTX 4080? | Preparing the offline rehearsal |
| [TCB-002 · Mac](studies/002-mac/README.md) | Can a base M5 with 24 GB repeat the same workload? | After TCB-001 |

Later options include GitHub Copilot, OpenRouter and changes of agent harness. Keep any provider, agent or model change in a separate study. A post can cover a single useful finding with one small table.

## Scope and next step

The owner supplies cases selected elsewhere. This repository maintains the format, verification and evidence. Brainstorming is optional and by request. The [paired plan](studies/pair.json) intentionally has zero active cases or models.

Start with the [preflight checklist](PREFLIGHT.md) before any untrusted build. Isolation remains unverified on both hosts. Each study links to related work and records outcomes, limitations and the evidence needed to repeat the checks.

## Related work

[SWE-bench](https://openreview.net/forum?id=VTF8yNQM66) motivates issue repair with test-based grading. Our small case studies use different tasks and budgets. See [the audit of SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) for limits of public tasks and tests.

## First checkpoint on Windows

Only the local Docker engine and the [official .NET SDK 10 Linux image](https://github.com/dotnet/dotnet-docker/blob/main/README.sdk.md) are needed for this rehearsal. Check the active Docker context points to your local machine. The script pulls nothing and does not mount host files. Run it only after approval.

    docker image inspect mcr.microsoft.com/dotnet/sdk:10.0 --format "{{.Id}}"
    python smoke.py --run

The toy accepts parcels up to and including 20 kg. Four disposable containers check the original examples, the missed boundary, an overbroad fix and the reference fix. Expect OK, FAIL 20, FAIL 21 and OK, in order. A build error cannot count as a successful negative control.

Stop here if any result differs. A pass checks basic offline execution and selected container constraints only. Agent access, model inference, patch transfer, actual test reports and full isolation require separate checks. No Mac or CUDA setup is required for this step.

## Offline tools

Use Python 3.10+ and the standard library. Run from this directory. Use python3 on macOS if needed.

    python bench.py status
    python -m unittest -v

The status command and unit tests only inspect local records or synthetic fixtures. They do not execute .NET, start an agent, collect telemetry, launch Docker or contact providers.

### Check the first .NET regression

Use the [protocol](PROTOCOL.md) to prepare three full test runs in isolated copies, each for the same target. Base = original tests. Red = base plus the hidden test patch. Green = upstream fix with the same tests. Save one TRX per run, then use the exact new testName values, including namespaces when present.

    python check_trx.py base.trx red.trx green.trx "Full.NewTestName"

The check verifies test names, summary counters and outcomes. Supply every new test name, including any that already passed on the base plus tests. Inspect the error messages to confirm the cause. The helper supports simple flat reports with unique stable names and explicit counters. Review other formats separately. It cannot certify patch correctness or report provenance.

### Plan and compare

1. Complete pair.json after preflight. Use the same file on both computers. Store the shared prompt, sampling parameters and tool permissions in shared_settings. Pin the sandbox image and limits. Keep CUDA or Metal settings and host metadata with each machine's evidence.
2. Each case needs id, repository, base (40 hex), prompt, test_patch_sha256, test_command and preflight_evidence. Each model needs id, source, files_sha256 (ordered list of file digests) and settings. Use lowercase IDs. Keep evidence paths relative. The initial one round and 30-minute cap are provisional.
3. Create empty tables and fill the actual outcomes and measurements after authorized runs. Store records locally until reviewed.

    python bench.py plan windows windows.csv
    python bench.py plan mac mac.csv
    python bench.py compare windows.csv mac.csv

A plan hash guards against mixing declared settings. Verify actual settings separately. The planner never overwrites tables. Keep one row per planned attempt. Use pass, fail, timeout, blocked, no_fit or infra. Preserve all attempts in the audit log. Supply elapsed_s for pass, fail and timeout. Leave unavailable metrics blank.

Use the evidence column for a nonempty file beneath the CSV directory, e.g. evidence/run-01.md. Record test output, reviewed patch and reviewer decision there. Set tests and review separately to pass or fail, leaving unperformed checks blank. A pass requires both. The script checks the reference and labels only. The reviewer must inspect the evidence.

Start the agent timer when submitting the prompt with the model loaded. Stop at exit or timeout. Record model load and independent grading separately. Sample host load over the same interval on both systems, ideally every second. Use GiB, system-wide percentages and the same background workload. Leave dedicated VRAM blank on a Mac. Report memory pressure and swap separately. The report shows observed resource medians per host and configuration, and timing ratios for paired passes only. A single attempt checks feasibility. It cannot establish a stable speed advantage.

## Releasing a study

For the first Windows study a standalone table and redacted evidence are enough. The compare command needs a second host. Avoid shipping references to local files. Keep the dated plan, each result and the exact steps to replay grading in the same release.

Use one numbered directory per study and one release tag per published version, such as tcb-001-v1. Keep raw logs private. Publish only reviewed patches, redacted results and limitations. No public remote or scheduled publishing is required for local work.
