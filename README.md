# Qwen4-35B-A3B on the RTX PRO 1000 8 GB

Native Windows CUDA llama.cpp profile and measured 98,304-token context recipe for a laptop with an Intel Core Ultra 7 265H, 64 GB system RAM, and an RTX PRO 1000 Blackwell laptop GPU (8,151 MiB reported). This repository contains scripts, synthetic benchmark input, and results. Download model weights and runtime binaries separately.

## Quick start

For the faster measured Windows backend with the same 98,304 context target, see the [Strata q4-lite setup](strata/README.md) and the [matched IQ4_XS results](BENCHMARKS.md#matched-strata-and-llamacpp-test). The Strata Pi profile completed the saved retrieval prompt in 99.9 seconds versus 230.6 seconds on matched llama.cpp. The alternate Strata MTP profile completed it in 78.3 seconds and had lower tool-call success in the small Pi trial.

1. Download the two Windows x64 CUDA 12.4 archives from [llama.cpp b12973](https://github.com/ggml-org/llama.cpp/releases/tag/b12973) and extract both into `runtime/`. The driver used for testing was NVIDIA 597.13.
2. Download the two `UD-Q4_K_M` GGUF shards from [Unsloth’s Qwen 4 GGUF repository](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-Q4_K_M) into `weights/`. Verify the archives and shards against [profile.json](profile.json).
3. From PowerShell in this repo, run:

   ```powershell
   .\Start-Model.ps1
   ```

Open [local chat](http://127.0.0.1:8094/) or use [the OpenAI-compatible API](http://127.0.0.1:8094/v1) with model ID `qwen4-local`. The server binds to loopback. Use `-RuntimeDir` and `-ModelDir` to point to an existing install. The model supports vision upstream. This profile serves text and does not load a projector.

## Serving profile

| Setting | Value |
|---|---|
| Weights | Two Unsloth UD-Q4_K_M GGUF shards, 35.2 GB total |
| Runtime | llama.cpp b12973, commit `59b716523`, Windows x64 CUDA 12.4 |
| Context and slots | 98,304 tokens, one slot |
| Expert placement | 36 of 40 main-model expert layers in host memory, four on the GPU |
| Attention | Flash Attention and Q8_0 K/V cache |
| Batch and microbatch | 1,024 / 512 |
| Loading | Memory-mapped weights and on-demand n-gram embedding reads |
| MTP | Up to two draft tokens by default. Set `-DraftTokens 0` for the uncached prefill comparison |

The separate RAM prompt cache is disabled. The active slot can still reuse matching prefixes across turns. Dynamic GPU expert caching stalled in testing with mapped weights, and a pinned-load trial put the host under memory pressure. The published launcher uses static expert placement.

## Measured at 98,304 context

| Setup | Input tokens | Prefill tok/s | Decode tok/s | Request time | Retrieval |
|---|---:|---:|---:|---:|---|
| Qwen 4 Windows, MTP on | 73,012 | 236.9 | 23.6 | 309.2 s | 3/3 in order |
| Qwen 4 Windows, MTP off | 73,012 | 317.1 | 14.7 | 231.9 s | 3/3 in order |
| Qwen 3.6 existing WSL 96K, MTP on | 73,000 | 331.5 | 24.9 | 221.2 s | 3/3 in order |

On this one uncached prompt, MTP raised Qwen 4's decode rate by about 61% and increased total request time by 77 seconds. A separate Pi smoke test exercised one tool call and showed 966 cached tokens on the follow-up. The warm-cache MTP speedup remains unmeasured. See [benchmark methodology](BENCHMARKS.md), [raw results](benchmarks/comparison-98k.json), and [Pi setup](pi/README.md).

Related laptop profiles are available for [Qwen 3.6](https://github.com/ebelo/Qwen3.6-35B-A3B-GGUF-RTX-PRO-1000-8GB), [LFM2.5](https://github.com/ebelo/LFM2.5-24B-A2B-GGUF-RTX-PRO-1000-8GB), and [Gemma 4](https://github.com/ebelo/Gemma-4-26B-A4B-GGUF-RTX-PRO-1000-8GB).
