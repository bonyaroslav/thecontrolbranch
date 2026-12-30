# TCB-002 · macOS · Local

Can a 14-inch MacBook Pro with a base Apple M5 (10 CPU cores, 10 GPU cores, 24 GB unified memory) complete the [Windows workload](../001-windows-local/README.md) with the same model and budget?

After TCB-001, repeat the [local plan](../pair.json) under the [shared protocol](../../PROTOCOL.md) using Metal on the host. Keep the Mac plugged in. Record macOS, power mode, layer placement, memory pressure and swap before and during the run, CPU and GPU load if available, sampling tool and interval, Docker limits, container architecture and any emulation.

Compare load, agent and grading times separately. Report sustained swapping or inability to load. Keep any adjusted settings in a new plan.
