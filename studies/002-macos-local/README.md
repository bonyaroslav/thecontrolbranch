# MacBook Pro · Apple M5

Can the same local models fix the same .NET bugs on a 14-inch MacBook Pro with 24 GB of unified memory?

**Planned comparison.** The M5 has 10 CPU cores and 10 GPU cores. The model and the builds share memory. We'll track memory pressure and swap while the agent works.

We'll match each [Windows attempt](../001-windows-local/README.md) by bug, model, settings and round. Each attempt gets 30 minutes. We'll report any smaller configuration separately and compare speed only when both machines pass.

<details>
<summary>What we'll record</summary>

Record macOS, power mode, Metal placement, Docker limits, container architecture and any emulation. Keep the Mac plugged in. Measure memory pressure and swap before and during the run, CPU and GPU load where available, and the sampling interval. Time model loading, agent work and grading separately.

</details>

[Study protocol](../../PROTOCOL.md) · [Comparison method](../../VERIFYING.md#plan-and-compare) · [Plan template](../pair.json)
