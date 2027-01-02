# Windows · RTX 4080

The initial Windows pair used draft 4. We changed the test policy after seeing that pair. Both attempts remain in the draft 4 record, separate from the main comparison under draft 5. Each attempt checks the case environment directly. A separate practice run is optional.

We give each model two independent attempts per bug. Each starts in a fresh workspace with 30 minutes for the agent, including its tests. We keep both outcomes. Model loading and independent grading are timed separately.

| Rehearsal setup | Configuration |
|---|---|
| PC | Windows 11, Core i7-10700, 32 GB RAM |
| GPU | RTX 4080, 16 GB VRAM, driver 621.47 |
| Agent | OpenCode 2.7.0 |
| Inference | llama.cpp b13632, CUDA 12, 32,768-token context |

[Grading rules](../../PROTOCOL.md#grading) · [Timing and comparison](../../VERIFYING.md#plan-and-compare) · [Mac study](../002-macos-local/README.md)

<details>
<summary>Windows runtime and file hashes</summary>

### llama.cpp b13632 · commit 63cce872a · CUDA 12

Use the `llama-server` that LM Studio ships in its runtime `llama.cpp-win-x86_64-nvidia-cuda12-avx2` 2.90.0. LM Studio reports it as release b13632, commit [`63cce872a`](https://github.com/ggml-org/llama.cpp/commit/63cce872ae6c8e365c98fd04a39d48d7e88c8366). GitHub has no release with that tag. The server itself prints `build 1, commit 63cce87`, so compare the commit.

The first rehearsal used b13368. The 32K rehearsal used the signed LM Studio build above. These setup notes are for running inference. [Replaying a released patch](../../VERIFYING.md#replay-a-case) requires neither the agent nor the model.

Install the runtime in LM Studio, then copy it with its CUDA libraries into a separate folder so that an LM Studio update cannot change it.

```powershell
$backends = "$env:USERPROFILE\.lmstudio\extensions\backends"
$llamaDir = 'C:\Tools\llama-b13632-63cce872a'
New-Item -ItemType Directory -Path $llamaDir
Copy-Item "$backends\llama.cpp-win-x86_64-nvidia-cuda12-avx2-2.90.0\*" $llamaDir
Copy-Item "$backends\vendor\win-llama-cuda12-vendor-v2\*.dll" $llamaDir
Get-FileHash -Algorithm SHA256 "$llamaDir\llama-server.exe", "$llamaDir\llama-server-impl.dll", "$llamaDir\llama.dll", "$llamaDir\ggml-cuda.dll"
& "$llamaDir\llama-server.exe" --version
& "$llamaDir\llama-server.exe" --list-devices
```

The device list should show the RTX 4080 as `CUDA0`. Expected SHA-256 values:

| File | SHA-256 |
|---|---|
| `llama-server.exe` | `6a97fc6ba80fd02805b7ee2e9501a19ca26f5cc3088da7f4d12e2eb93aa6f532` |
| `llama-server-impl.dll` | `71de0e54db84b8b82bab378a40281df257d528b14adbcf4013739a395516ba53` |
| `llama.dll` | `9abd95801e68706fce24fba19b07e79e24f6ff898635443172419644c6920a23` |
| `ggml-cuda.dll` | `fb56d0c2c783433f27ca12ee8b0fbe1090bc4ce3c640880dc4461ca5e709fc69` |

</details>
