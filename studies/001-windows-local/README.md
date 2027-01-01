# TCB-001 · Windows · Local

Can a local agent repair one real .NET regression on a Windows 11 PC with an RTX 4080 (16 GB VRAM), i7-10700 and 32 GB RAM within the agreed time limit?

The [local plan](../pair.json) schedules two independent scored rounds per case and model on each host. Each round starts from a clean workspace and has its own 30-minute budget. Keep both outcomes regardless of the first result. Rehearsals are separate.

## Windows setup record

**Study PC** — Windows 11 x64, RTX 4080 16 GB, NVIDIA driver 621.47, Node.js 24.19.0 and npm 11.17.0. The tools below are for local inference only. The [offline rehearsal](../../README.md#first-checkpoint-on-windows) needs neither.

### llama.cpp b13368 · CUDA 13.5

Use a CUDA 13.5-compatible NVIDIA driver and the Visual C++ x64 runtime. The two prebuilt archives include the CUDA runtime, so the CUDA Toolkit is optional. The original installation script checked both archive hashes. To repeat the setup in PowerShell, download both files and compare their SHA-256 values with the [b13368 release](https://github.com/ggml-org/llama.cpp/releases/tag/b13368).

```powershell
$release = 'https://github.com/ggml-org/llama.cpp/releases/download/b13368'
curl.exe -fL -o "$env:TEMP\llama.zip" "$release/llama-b13368-bin-win-cuda-13.5-x64.zip"
curl.exe -fL -o "$env:TEMP\cudart.zip" "$release/cudart-llama-bin-win-cuda-13.5-x64.zip"
Get-FileHash -Algorithm SHA256 -LiteralPath "$env:TEMP\llama.zip", "$env:TEMP\cudart.zip"
```

Once both hashes match, extract into the same folder. The device list should show the RTX 4080 as `CUDA0`.

```powershell
$llamaDir = 'C:\Tools\llama-b13368'
New-Item -ItemType Directory -Force -Path $llamaDir
Expand-Archive "$env:TEMP\llama.zip" -DestinationPath $llamaDir -Force
Expand-Archive "$env:TEMP\cudart.zip" -DestinationPath $llamaDir -Force
& "$llamaDir\llama-server.exe" --list-devices
```

### OpenCode 2.7.0

The study PC was upgraded from 1.19.6. The fresh install below is untested. If migrating from the npm package `opencode-ai` 1.x, remove it first with `npm uninstall -g opencode-ai`.

```powershell
npm install -g @opencode/cli@2.7.0
opencode --version
```

Expect `opencode v2.7.0`. The installed CLI lists `stats`, `run -m` and `--format json`.

## Measurements

Follow the [shared protocol](../../PROTOCOL.md) and [timing rules](../../README.md#plan-and-compare). Record the Windows build, driver, GPU placement, launch commands, context, sampling tool and interval. Keep the PC plugged in. Record free memory before load, peak RAM and dedicated VRAM, and average CPU and GPU load. Preserve the frozen inputs for macOS.
