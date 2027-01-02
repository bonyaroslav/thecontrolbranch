# The Control Branch

**Can a local AI agent fix a real .NET bug in 30 minutes?**

OpenCode gets a bug description, the source code and the project's tests. We keep the original fix and new regression tests hidden. To pass, a patch must clear both test suites and human review.

**Draft 5** allows agents to add regression tests. We grade the production changes independently. Earlier attempts stay under their original rules and are reported separately.

| Study | What we're testing |
|---|---|
| [Windows · RTX 4080](studies/001-windows-local/README.md) | Which bugs can a local model fix with 16 GB of VRAM? |
| [MacBook Pro · M5](studies/002-macos-local/README.md) | Can the same models tackle the same bugs with 24 GB of unified memory? |
| [GitHub Copilot · planned](studies/003-macos-copilot/README.md) | On the same Mac, what changes with cloud inference, and what does it cost? |

We'll publish every outcome, including failures, with instructions to **verify patches without a model or GPU**.

[How we grade fixes](PROTOCOL.md#grading) · [Verification guide](VERIFYING.md)

<details>
<summary>Try the tools before the first release</summary>

With Python 3.10+ and Git, run `python -m unittest -v` from the repository root. These checks use synthetic examples. They need no Docker or model.

<a name="review-a-result"></a>
<a name="replay-a-case"></a>
[Review a result](VERIFYING.md#review-a-result) · [Replay a case](VERIFYING.md#replay-a-case)

<a name="first-checkpoint-on-windows"></a>
<a name="check-the-first-net-regression"></a>
<a name="plan-and-compare"></a>
[Windows smoke check](VERIFYING.md#first-checkpoint-on-windows) · [Check test reports](VERIFYING.md#check-the-first-net-regression) · [Compare runs](VERIFYING.md#plan-and-compare)

</details>
