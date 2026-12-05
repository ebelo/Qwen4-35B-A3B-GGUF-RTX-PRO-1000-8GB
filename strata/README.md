# Native Windows Strata q4-lite

Tested with Strata **v0.2.26**, engine **0.1.74** (`4b13772d7b0a`), CUDA 13.0, and NVIDIA driver 597.13. This recipe uses the `strata.exe` GGUF entry point inside the Qwen 4 release archive. Strata and llama.cpp share the original **UD-IQ4_XS** GGUF shards.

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
# Stop the first server before trying the alternate profile.
.\strata\Start-Strata.ps1 -Python $py -Profile LongPromptMtp
```

The server listens at `127.0.0.1:18094`. Use model alias `qwen4-local`. The preparation packer preserves the expert and embedding-table bytes and rounds selected small projections to BF16. Strata's `q4_0` cache uses a rotated representation, so the engines share a cache-format setting without requiring an identical implementation.

| Setting | Pi (default) | LongPromptMtp |
|---|---|---|
| Context / KV | 98,304 / q4_0 | 98,304 / q4_0 |
| Prefill chunk | 4,096 | 2,048 |
| Drafting | Two-token suffix lookup | Neural MTP from embedded draft block, up to two tokens |
| Placement | Auto expert cache, 16,384 resident KV cells per QSA layer, 512 MiB VRAM reserve | Same |
| Embeddings | Direct SSD reads | Direct SSD reads |

The Pi profile was selected for tool-call consistency. The MTP profile had the best full-prompt speed in the measured comparison. See [matched results](../BENCHMARKS.md#matched-strata-and-llamacpp-test).

## Use Pi in WSL

Copy the supplied relay and extension into the matching directories, and merge `qwen4-strata-windows` from [provider.json](provider.json) into your existing Pi model config.

```bash
mkdir -p ~/.local/bin ~/.pi/agent/extensions
cp qwen4-strata-bridge.py ~/.local/bin/
cp qwen4-strata-windows.ts ~/.pi/agent/extensions/
```

Run those commands from the `strata/` directory. If using `enabledModels`, add `qwen4-strata-windows/qwen4-local`. In an open Pi session, use `/reload`, then select this provider in `/model`. The session starts a WSL-loopback bridge on port 18096 as required. The Windows API stays on loopback.

## Reproduce the matched comparison

Run one server at a time. For the llama.cpp baseline, use the original intact IQ4_XS shards with b12973, static placement, batch/microbatch 1024/512, mmap and lazy reads, Flash Attention, no expert cache and no speculative decoding. The root launcher uses the original Q4_K_M filename, so use the explicit command:

```powershell
.\runtime\llama-server.exe --model .\strata\.data\weights\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf --alias qwen4-local --host 127.0.0.1 --port 18094 --parallel 1 --ctx-size 98304 --device CUDA0 --n-gpu-layers 99 --n-cpu-moe 36 --moe-cache-mib 0 --flash-attn on --cache-type-k q4_0 --cache-type-v q4_0 --load-mode mmap --lazy-mode on --batch-size 1024 --ubatch-size 512 --fit off --no-warmup --cache-ram 0
```

For each fresh server run `python strata/benchmark-chat.py LABEL` on Windows. From the same repository in WSL, run `python3 strata/warm-pi.py LABEL` for the isolated Pi fixture. The benchmark bridge uses WSL port 18096, so close interactive Strata Pi sessions during the measurement. Use distinct labels for each server or profile.
