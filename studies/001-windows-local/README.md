# TCB-001 · Windows · Local

Can a local agent repair one real .NET regression on a Windows 11 PC with an RTX 4080 (16 GB VRAM), i7-10700 and 32 GB RAM within the agreed time limit?

The [local plan](../pair.json) schedules two independent scored rounds per case and model on each host. Each round starts from a clean workspace and has its own 30-minute budget. Keep both outcomes regardless of the first result. Rehearsals are separate.

## Windows setup record

**Study PC** — Windows 11 x64, RTX 4080 16 GB, NVIDIA driver 621.47, Node.js 24.19.0 and npm 11.17.0. The tools below are for local inference only. The [offline rehearsal](../../README.md#first-checkpoint-on-windows) needs neither.

### llama.cpp b13632 · commit 63cce872a · CUDA 12

Use the `llama-server` that LM Studio ships in its runtime `llama.cpp-win-x86_64-nvidia-cuda12-avx2` 2.90.0. LM Studio reports it as release b13632, commit [`63cce872a`](https://github.com/ggml-org/llama.cpp/commit/63cce872ae6c8e365c98fd04a39d48d7e88c8366). GitHub has no release with that tag. The server itself prints `build 1, commit 63cce87`, so compare the commit.

Why this build — the official b13580 and b13880 archives matched their published SHA-256 values, but Smart App Control blocked their unsigned files on the study PC. The LM Studio server is signed by Element Labs Inc. and starts with that protection on. Rehearsals up to 1 January 2027 used the official b13368 with CUDA 13.5. No scored run had started.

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

### OpenCode 2.7.0

The study PC was upgraded from 1.19.6. The fresh install below is untested. If migrating from the npm package `opencode-ai` 1.x, remove it first with `npm uninstall -g opencode-ai`.

```powershell
npm install -g @opencode/cli@2.7.0
opencode --version
```

Expect `opencode v2.7.0`. The installed CLI lists `stats`, `run -m` and `--format json`.

## Measurements

Follow the [shared protocol](../../PROTOCOL.md) and [timing rules](../../README.md#plan-and-compare). Record the Windows build, driver, GPU placement, launch commands, context, sampling tool and interval. Keep the PC plugged in. Record free memory before load, peak RAM and dedicated VRAM, and average CPU and GPU load. Preserve the frozen inputs for macOS.
