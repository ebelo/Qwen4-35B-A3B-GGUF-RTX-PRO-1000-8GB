# Native Windows Strata q4-lite

[December 18 update · Strata 0.2.34 Pi profile and llama.cpp b13408 at 272K](../benchmarks/2026-12-18/)

Tested with Strata **v0.2.26**, engine **0.1.74** (`4b13772d7b0a`), CUDA 13.0, and NVIDIA driver 597.13. This recipe uses the `strata.exe` GGUF entry point inside the Qwen 4 release archive. Strata and llama.cpp share the original **UD-IQ4_XS** GGUF shards.

This checked-in recipe uses suffix lookup. The benchmark laptop was later switched to a separate Strata 0.1.84 DFlash2 configuration; see the [272K engine retest](../benchmarks/2026-12-18/). This recipe does not install or configure its DFlash2 draft pack.

## Prepare

From the repository root in PowerShell, with Git, Python 3.12, and `tar.exe` available:

```powershell
New-Item -ItemType Directory -Force strata/.data/runtime,strata/.data/weights
git clone --depth 1 --branch v0.2.26 https://github.com/Niko1221/Strata.git strata/.data/source
python -m venv strata/.data/venv
$py = (Resolve-Path strata/.data/venv/Scripts/python.exe).Path
& $py -m pip install -r strata/.data/source/terminal/requirements.txt
```

Download the [Windows x64 CUDA 13 q4-lite archive](https://github.com/Niko1221/Strata/releases/tag/v0.2.26) and the two [UD-IQ4_XS GGUF shards](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ4_XS). Confirm their SHA-256 hashes using [artifacts.sha256](artifacts.sha256) before use. Extract the archive into `strata/.data/runtime` and place both shards in `strata/.data/weights`. Allow about 55 GB for the weights, derived files, and runtime.

```powershell
& $py strata/prepare.py
.\strata\Start-Strata.ps1 -Python $py
# Stop the first server before switching profiles on the 8 GB GPU.
.\strata\Start-Strata.ps1 -Python $py -Profile Pi128K
```

The server binds to Windows loopback and accepts model alias `qwen4-local`. The preparation packer preserves the expert and embedding-table bytes and rounds selected small projections to BF16. Strata's `q4_0` cache uses a rotated representation, so the engines share a cache-format setting without requiring an identical implementation.

| Launcher profile | Context | Windows port | Prefill chunk | Drafting |
|---|---:|---:|---:|---|
| `Pi272K` (default) | 278,528 | 18099 | 4,096 | Two-token suffix lookup |
| `Pi128K` | 131,072 | 18097 | 4,096 | Two-token suffix lookup |
| `Pi` | 98,304 | 18094 | 4,096 | Two-token suffix lookup |
| `LongPromptMtp` | 98,304 | 18094 | 2,048 | Neural MTP, up to two tokens |

All profiles use `q4_0` KV, automatic GPU expert caching, 16,384 GPU-resident KV cells per QSA layer, a 512 MiB VRAM reserve, and direct SSD embedding reads. The 272K profile uses the Pi profile's settings with a higher context limit. See the [98K engine comparison](../BENCHMARKS.md#matched-strata-and-llamacpp-test) and [context-scaling results](../BENCHMARKS.md#strata-context-scaling).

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
