# The Control Branch

*Real repositories. Controlled experiments.*

Can a coding agent repair a real .NET bug within a fixed time budget? We plan to try the same task on two local machines, then repeat it on the Mac with cloud inference. Each published study will include its task, run settings, candidate patches and steps to verify the result.

| Study | Question | Status |
|---|---|---|
| [TCB-001 · Windows · Local](studies/001-windows-local/README.md) | Can a local model produce a verified fix on an RTX 4080? | Pilot preparation |
| [TCB-002 · macOS · Local](studies/002-macos-local/README.md) | Can a base M5 with 24 GB repeat the same workload? | After TCB-001 |
| [TCB-003 · macOS · GitHub Copilot](studies/003-macos-copilot/README.md) | Can a cloud model fix the same bug within the time budget? How many credits does it use? | Planned after TCB-002 |

## Scope and next step

The owner selects the cases. The [paired plan](studies/pair.json) covers the two local studies and currently has zero active cases or models. TCB-003 has a separate cloud plan.

Verify isolation for each study configuration on each host. Apply the [safety checks](PROTOCOL.md#safety-and-isolation) for the current stage. Link the evidence for each host to its study.

## Review a result

This checkout provides the [case replay command](#replay-a-case), a [TRX report checker](#check-the-first-net-regression) and an [offline planner](#plan-and-compare). No measured case has been released yet. The replay command has been tested with synthetic packages, and it has graded one real .NET case on a Windows host with Docker Desktop. That case is not released. The by-hand steps have not been run.

For a released case, start with the tagged study README. It should let you perform three checks.

1. **Reproduce the defect.** Inspect the pinned source, test changes and build recipe before execution. Confirm that the original suite is stable and that the added tests fail on the stated assertions.
2. **Check the fix.** Apply the reference fix and the submitted patch separately to fresh, isolated copies with the same tests. Compare individual outcomes, skips and process exits. Review the diff for unrelated edits, bypasses and hardcoded answers. This check should work without a model, GPU or access to the controller.
3. **Check the account of the run.** Compare the frozen instructions and attempt budget with the recorded actions, timings, failures and disclosed omissions. Replaying a patch alone cannot establish who wrote it, how long it took or whether the agent ran tests.

When reporting a discrepancy, include the release tag, case ID, command, expected and observed outcomes, and a redacted excerpt. See the [grading rules](PROTOCOL.md#grading) and [release policy](PROTOCOL.md#reporting-and-reproduction).

### Replay a case

You need Python 3.10+, Git and a local Docker engine. No model, GPU, agent or private file is involved.

A case is one folder.

| File | Contents | Where it comes from |
|---|---|---|
| `case.json` | Revisions, allowed paths, test target, expected failures, limits and the SHA-256 of every file below | Release |
| `Dockerfile` and files it copies | Digest-pinned SDK and offline dependencies | Release |
| `tests.patch` | Upstream test changes | Release |
| `reference.patch` | Upstream production fix | Release |
| `candidate.patch` | The agent's patch. A case without one carries an `attempt` record and its evidence file | Release |
| `base.tar`, `head.tar` | `git archive` of the base and the upstream fix head | You create them. Never commit them |

A minimal manifest follows. Replace the zeros with real commit IDs and file hashes.

```json
{
  "schema": 1,
  "case_id": "example",
  "repository": "https://example.invalid/example.git",
  "base": "0000000000000000000000000000000000000000",
  "head": "0000000000000000000000000000000000000000",
  "image": "tcb-case-example",
  "allowed": "src/Example/.+\\.cs",
  "test_paths": "tests/.+",
  "project": "tests/Example.Tests/Example.Tests.csproj",
  "framework": "net10.0",
  "new_tests": ["Example.Tests.AcceptsExactLimit"],
  "expected_failures": {"Example.Tests.AcceptsExactLimit": "Expected: True But was: False"},
  "add_hosts": [],
  "limits": {"timeout_s": 600, "cpus": 4, "memory": "6g", "pids": 512, "work": "2g"},
  "files": {
    "Dockerfile": "0000000000000000000000000000000000000000000000000000000000000000",
    "base.tar": "0000000000000000000000000000000000000000000000000000000000000000",
    "head.tar": "0000000000000000000000000000000000000000000000000000000000000000",
    "tests.patch": "0000000000000000000000000000000000000000000000000000000000000000",
    "reference.patch": "0000000000000000000000000000000000000000000000000000000000000000",
    "candidate.patch": "0000000000000000000000000000000000000000000000000000000000000000"
  }
}
```

A matching recipe restores dependencies while building the image. Test runs then work without a network.

```dockerfile
FROM mcr.microsoft.com/dotnet/sdk@sha256:<reviewed digest>
ENV NUGET_PACKAGES=/opt/nuget
ADD base.tar /tmp/src/
RUN dotnet restore /tmp/src/tests/Example.Tests/Example.Tests.csproj && rm -rf /tmp/src
RUN printf '<configuration><packageSources><clear /></packageSources></configuration>\n' > /NuGet.Config
USER 10001:10001
WORKDIR /work
```

**Prepare.** Restoring third-party dependencies runs third-party build logic and needs a network. Read the recipe first and follow [protocol B](PROTOCOL.md#safety-and-isolation). Clone the repository into `repo` beside the case folder, then create the two archives with these exact settings so their hashes match.

    git -C repo -c core.autocrlf=false -c core.eol=lf -c tar.umask=0002 archive --format=tar -o ../case/base.tar <base>
    git -C repo -c core.autocrlf=false -c core.eol=lf -c tar.umask=0002 archive --format=tar -o ../case/head.tar <head>
    docker build --tag tcb-case-example case

**Replay.** One command lists every input and the agent patch, then asks you to type the first 12 characters of the input digest. Without a terminal, review first and pass `--approve <digest>`.

    python verify.py case

It runs six fresh containers without network or host mounts. Files enter on stdin and reports leave on stdout.

| Copy | Source and patches | Required |
|---|---|---|
| `base-1`, `base-2` | base | Identical results, no failures |
| `red` | base + tests | The listed tests fail for the listed reasons. New tests that already pass are reported |
| `head` | upstream fix head | Original results kept, all new tests pass |
| `reference` | base + reference fix + tests | Same |
| `candidate` | base + agent patch + tests | Same |

Expected output of a matching case ends like this.

    running candidate
    technical: complete, tests: pass, review: pending
    Records: verify-out/example-<time>-<random>
    Automatic checks matched. A final pass still requires human review of the patch.

| Exit | Meaning |
|---|---|
| 0 | All expected automatic checks matched. A person still decides the final pass |
| 1 | The patch is outside its scope, does not apply, breaks the build or tests, or the attempt has no patch |
| 3 | Incomplete: not approved, changed or missing input, unstable control, unexpected failure reason, stale or missing report, timeout or infrastructure error |

`result.json` keeps the technical state, test verdict, process compliance and review separately. Replaying a patch cannot assess the agent's process, so this command always reports `not_assessed`. Reports are written by project code and remain untrusted input.

**By hand.** Use a POSIX shell (on Windows use Git Bash and `export MSYS_NO_PATHCONV=1`). Repeat this for each row above with a new container, skipping the patches the row does not name.

    docker run -d --name manual --network none --read-only --user 10001:10001 --cap-drop ALL --security-opt no-new-privileges --pids-limit 512 --cpus 4 --memory 6g --tmpfs /tmp:rw,size=1g,mode=1777 --tmpfs /work:rw,uid=10001,gid=10001,size=2g -e HOME=/tmp tcb-case-example sleep 600
    docker exec -i manual tar -xf - -C /work < case/base.tar
    docker exec -i -w /work manual git apply - < case/candidate.patch
    docker exec -i -w /work manual git apply - < case/tests.patch
    docker exec -w /work manual dotnet restore tests/Example.Tests/Example.Tests.csproj
    docker exec -w /work manual dotnet build tests/Example.Tests/Example.Tests.csproj -f net10.0 --no-restore
    docker exec -w /work manual dotnet test tests/Example.Tests/Example.Tests.csproj -f net10.0 --no-build --no-restore --logger trx --results-directory /tmp/trx
    docker exec manual tar -cf - -C /tmp/trx . > candidate-trx.tar
    docker rm -f manual

Then compare the reports with [the TRX checker](#check-the-first-net-regression).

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
2. Each case needs id, repository, base (40 hex), prompt, test_patch_sha256, test_command and preflight_evidence. Each model needs id, source, files_sha256 (ordered list of file digests) and settings. Use lowercase IDs. Keep evidence paths relative. The paired local plan uses two independent rounds per case and model with 30 minutes per round. Match the same round across hosts.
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
