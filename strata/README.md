# Native Windows Strata q4-lite

**Default for 272K** · Strata 0.2.41 with Unsloth UD-IQ3_XXS and DFlash2. [Three-model benchmark and IQ4 rollback](../benchmarks/strata-0.2.41-272k/).

[December 18 update · Strata 0.2.34 Pi profile and llama.cpp b13408 at 272K](../benchmarks/2026-12-18/)

[Strata 0.2.34 model comparison at 272K](../benchmarks/2026-12-19/).

## Default Windows CUDA launch

Use Windows x64, a CUDA 13 compatible NVIDIA driver, Python 3.11+ and tar.exe. Allow roughly 33 GB of downloads and at least 85 GB free for archives, weights and derived files. From the repository root run:

```powershell
.\strata\Start-Strata.ps1
```

First launch runs [prepare-dflash2.py](prepare-dflash2.py), verifies [the pinned inputs](artifacts-0.2.41.sha256), extracts the Control and Qwen4 Lite CUDA components (both 0.1.93) pinned by Strata 0.2.41, and builds the native UD-IQ3_XXS pack and RadixArk DFlash2 Q4 selector. The bundled Python runs the server. Later launches reuse `.data/release-0.2.41/pi-272k-iq3-dflash2.json`. Use `-Profile Pi272KIQ4` to return to UD-IQ4_XS with DFlash2. Use `-Python` to specify the bootstrap interpreter or `-DataDir` for another volume. Keep the data directory in place because the generated profile uses absolute paths.

### IQ4 rollback

Stop the running server with Ctrl+C. From the repository root, run the first command to use IQ4 or the second to go back to IQ3. Each profile uses its own pack and configuration. Both share the same endpoint, second shard and DFlash2 selector.

```powershell
.\strata\Start-Strata.ps1 -Profile Pi272KIQ4
.\strata\Start-Strata.ps1
```

The benchmark sets `--conversation-cache-min-free-mib 8192` to keep 8 GiB of system RAM available when caching conversations. New 0.2.41 profiles include it. Existing JSON profiles are preserved. To refresh a standard profile, stop Strata, back up any custom settings and run `python strata/prepare-dflash2.py --quant UD-IQ3_XXS` or substitute `UD-IQ4_XS`. Use `--data-dir` for a nondefault installation.

### Diagnostics

For read-only diagnostics, run `.\strata\Start-Strata.ps1 -Doctor` with the same profile and data directory you would launch. It checks GPU 0, the driver, RAM, free disk, the local port, version metadata and required files. It works before installation and never downloads, starts a server or writes a 512K profile. It checks file presence and essential pack sizes. Setup verifies SHA-256. On a normal launch an occupied port stops startup, while resource estimates are warnings. They reflect the measured 8 GB laptop and do not guarantee a given context will fit.

For setup and validation, run `.\strata\Start-Strata.ps1 -ValidateOnly`. This prepares missing files and checks the engine version and paths without starting a server.

The local endpoint is `http://127.0.0.1:18099/v1`, alias `qwen4-local`. Stop other model servers before launch. The [tested settings](../benchmarks/strata-0.2.41-272k/) use six draft tokens, confidence 0.35, no MTP fallback and thinking off. The bundled vocabulary matches the older file by SHA-256. The engine may raise the configured 512 MiB display reserve to 640 MiB.

Use `-Release 0.2.40` to reproduce the [three-pass comparison](../benchmarks/sustained/). The default [0.2.41 release](https://github.com/Niko1221/Strata/releases/tag/v0.2.41) includes the layer-major fix. The default IQ3 profile completed 8K and 272K prompts with that optimization enabled. Each release stores its own config, engine, control package and selector while sharing verified weights.

The [0.2.40 feed](https://github.com/Niko1221/Strata/releases/download/v0.2.40/strata-feed.json) reuses [0.2.37's Qwen4 Lite engine](https://github.com/Niko1221/Strata/releases/tag/v0.2.37). General engine 0.1.91 is a different component. On this laptop the first 8K request with default layer-major prefill failed with an illegal memory access. Generated profiles set STRATA_PREFILL_LAYER_MAJOR=0 only for this engine. See [the upstream report](https://github.com/Niko1221/Strata/issues/11057). The engine can reduce the requested prefill chunk to fit its expert cache.

Existing suffix installs and the 0.2.34 profile files stay in place. A verified existing trunk avoids a new first-shard download. The updated IQ4 first shard lives under weights/3260a77d on fresh builds. Its changed MTP block is excluded from the trunk. Both profiles use the identical second shard. The draft pack is rebuilt under the new release directory with causal-attention metadata. To rebuild a moved profile, run `python strata/prepare-dflash2.py --data-dir PATH` while the server is stopped.

## Optional legacy profiles

Tested with Strata **v0.2.26**, engine **0.1.74** (`4b13772d7b0a`), CUDA 13.0, and NVIDIA driver 597.13. This recipe uses the `strata.exe` GGUF entry point inside the Qwen 4 release archive. Strata and llama.cpp share the original **UD-IQ4_XS** GGUF shards.

From the repository root in PowerShell, with Git, Python 3.12, and `tar.exe` available:

```powershell
New-Item -ItemType Directory -Force strata/.data/runtime,strata/.data/weights
git clone --depth 1 --branch v0.2.26 https://github.com/Niko1221/Strata.git strata/.data/source
python -m venv strata/.data/venv
$py = (Resolve-Path strata/.data/venv/Scripts/python.exe).Path
& $py -m pip install -r strata/.data/source/terminal/requirements.txt
```

Download the [Windows x64 CUDA 13 q4-lite archive](https://github.com/Niko1221/Strata/releases/tag/v0.2.26) and the two [UD-IQ4_XS GGUF shards](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/85a51187d937d87d799be9a10fa30732ee31432c/UD-IQ4_XS). Confirm their SHA-256 hashes using [artifacts.sha256](artifacts.sha256) before use. Extract the archive into `strata/.data/runtime` and place both shards in `strata/.data/weights`. Allow about 55 GB for the weights, derived files, and runtime.

```powershell
& $py strata/prepare.py
.\strata\Start-Strata.ps1 -Profile Pi272KSuffix -Python $py
# Stop the first server before switching profiles on the 8 GB GPU.
.\strata\Start-Strata.ps1 -Python $py -Profile Pi128K
```

The server binds to Windows loopback and accepts model alias `qwen4-local`. The preparation packer preserves the expert and embedding-table bytes and rounds selected small projections to BF16. Strata's `q4_0` cache uses a rotated representation, so the engines share a cache-format setting without requiring an identical implementation.

| Launcher profile | Context | Windows port | Prefill chunk | Drafting |
|---|---:|---:|---:|---|
| `Pi272K` (default) | 278,528 | 18099 | 4,096 | DFlash2, six draft tokens |
| `Pi272KSuffix` | 278,528 | 18099 | 4,096 | Two-token suffix lookup |
| `Pi128K` | 131,072 | 18097 | 4,096 | Two-token suffix lookup |
| `Pi` | 98,304 | 18094 | 4,096 | Two-token suffix lookup |
| `LongPromptMtp` | 98,304 | 18094 | 2,048 | Neural MTP, up to two tokens |

All profiles use `q4_0` KV, automatic GPU expert caching, 16,384 GPU-resident KV cells per QSA layer, a requested 512 MiB VRAM reserve, and the configured GGUF embedding table. Current DFlash2 profiles leave embedding residency to Strata. The legacy 272K suffix profile uses the Pi profile's settings with a higher context limit. See the [98K engine comparison](../BENCHMARKS.md#matched-strata-and-llamacpp-test) and [context-scaling results](../BENCHMARKS.md#strata-context-scaling).

## Use Pi in WSL

From the `strata/` directory in WSL, install the relay and extension for the default 272K profile:

```bash
mkdir -p ~/.local/bin ~/.pi/agent/extensions
cp qwen4-strata-272k-bridge.py ~/.local/bin/
cp qwen4-strata-272k.ts ~/.pi/agent/extensions/
```

Merge the provider from [provider-272k.json](provider-272k.json) into `~/.pi/agent/models.json`. In `~/.pi/agent/settings.json`, set `defaultProvider` to `qwen4-strata-272k` and `defaultModel` to `qwen4-local`. If you use `enabledModels`, add `qwen4-strata-272k/qwen4-local`. Open a fresh Pi session or reload and select that model. Pi starts the WSL loopback relay on port 18100 when needed. If OpenClaw also needs the endpoint, use the [shared relay setup](OPENCLAW.md).

For the optional 98K profile, use `-Profile Pi`, [provider.json](provider.json), [qwen4-strata-bridge.py](qwen4-strata-bridge.py), and [qwen4-strata-windows.ts](qwen4-strata-windows.ts). That relay listens on WSL loopback port 18096.

## Reproduce the matched comparison

Run one server at a time. Start Strata with `-Profile Pi` or `-Profile LongPromptMtp` for the historical 98K comparison. For the llama.cpp baseline, use the original intact IQ4_XS shards with b12973, static placement, batch/microbatch 1024/512, mmap and lazy reads, Flash Attention, no expert cache and no speculative decoding. The root launcher uses the original Q4_K_M filename, so use the explicit command:

```powershell
.\runtime\llama-server.exe --model .\strata\.data\weights\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf --alias qwen4-local --host 127.0.0.1 --port 18094 --parallel 1 --ctx-size 98304 --device CUDA0 --n-gpu-layers 99 --n-cpu-moe 36 --moe-cache-mib 0 --flash-attn on --cache-type-k q4_0 --cache-type-v q4_0 --load-mode mmap --lazy-mode on --batch-size 1024 --ubatch-size 512 --fit off --no-warmup --cache-ram 0
```

For each fresh server run `python strata/benchmark-chat.py LABEL` on Windows. From the same repository in WSL, run `python3 strata/warm-pi.py LABEL` for the isolated Pi fixture. The benchmark bridge uses WSL port 18096, so close interactive Strata Pi sessions during the measurement. Use distinct labels for each server or profile.
