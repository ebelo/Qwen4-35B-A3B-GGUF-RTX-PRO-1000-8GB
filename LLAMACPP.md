# Optional llama.cpp setup

[December 18 update · Strata 0.2.34 Pi profile and llama.cpp b13408 at 272K](benchmarks/2026-12-18/)

This is the original Q4_K_M profile and is only needed if you want to run llama.cpp. The [Strata quick start](strata/README.md) uses the Strata runtime. The [matched IQ4_XS comparison](strata/README.md#reproduce-the-matched-comparison) has its own llama.cpp command.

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
