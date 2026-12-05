# Qwen4-35B-A3B on the RTX PRO 1000 8 GB

Native Windows CUDA profiles for Qwen 4 on an Intel Core Ultra 7 265H laptop with 64 GB RAM and an RTX PRO 1000 Blackwell laptop GPU. Strata was tested at 98,304, 131,072, and 278,528 context, with an actual 272,000-token prompt at the deepest setting.

## Quick start with Strata

Follow the [Strata q4-lite setup](strata/README.md) to download the Strata runtime and IQ4_XS weights and prepare the model. The launcher now defaults to `Pi272K`. The same server works with [Pi in WSL](strata/README.md#use-pi-in-wsl) and [OpenClaw](strata/OPENCLAW.md). **Running Strata does not require llama.cpp.**

## Strata context scaling

| Context limit | Uncached input | Prefill (tok/s) | Generation (tok/s) | Request time | Retrieval |
|---|---:|---:|---:|---:|---|
| 98,304 (fresh control) | 73,012 | 798.2 | 21.2 | 92.7 s | 3/3 in order |
| 131,072 | 73,012 | 760.9 | 19.4 | 97.3 s | 3/3 in order |
| 131,072 | 120,000 | 727.5 | 23.2 | 166.1 s | 3/3 in order |
| 278,528 | 272,000 | 700.6 | 19.5 | 389.7 s | 3/3 in order |

All context profiles used `q4_0` KV, 16,384 GPU-resident KV cells per attention layer, and two-token suffix lookup. At the deepest setting, KV occupied 1.49 GiB of pinned system RAM. Both 98K and 128K succeeded in 3/3 warm Pi tool trials. The same 73K prompt took 104.4 s in the earlier 98K rerun, so the fresh 4.6-second gap to 128K is within the observed 98K variation. [Method and reproduction](BENCHMARKS.md#strata-context-scaling) · [Raw results](benchmarks/strata-context-98k-128k-272k.json)

## Matched benchmark at 98,304 context

Both engines ran natively on Windows on the same RTX PRO 1000 8 GB laptop, using the same UD-IQ4_XS source weights, `q4_0` KV, and a 73,012-token uncached retrieval prompt.

| Profile | Prefill (tok/s) | Generation (tok/s) | Request time | Retrieval | Warm Pi success | Warm Pi exact output | Median warm Pi reply |
|---|---:|---:|---:|---|---:|---:|---:|
| **Strata Pi (98K)** | 742.1 | 18.1 | 99.9 s | 3/3 in order | **3/3** | **2/3** | **0.90 s** |
| **Strata Long Prompt MTP** | **948.1** | **20.7** | **78.3 s** | 3/3 in order | 2/3 | 1/3 | 5.17 s |
| llama.cpp (drafting off) | 319.0 | 14.6 | 230.6 s | 3/3 in order | 2/3 | 1/3 | 1.06 s |

Warm Pi used three trials per profile with a real file-read tool call. Success means Pi returned the correct code after a successful tool call. Exact output means it returned the code alone. The median covers successful final replies after the tool result. Reply lengths varied. See the [methodology](BENCHMARKS.md#matched-strata-and-llamacpp-test) and [per-trial data](benchmarks/strata-vs-llama-iq4-98k.json).

## Real Pi coding benchmark

Pi fixed a historical Local Agent Bench regression where a plain final answer was rejected after a successful tool call. Both profiles ran two fresh sessions from the same fixture commit (`2d29709`) with the same prompt and tools, thinking off, and temperature zero. The benchmark timed the first passing tool-run check, excluding server startup. An independent run verified all 35 tests for every patch.

| Metric | Strata Pi (98K) | Strata Long Prompt MTP |
|---|---:|---:|
| Verified fixes | 2/2 | 2/2 |
| Time to first passing check, each run | 30.8 s, 36.4 s | 33.1 s, 34.7 s |
| Median time to first passing check | 33.6 s | 33.9 s |
| Unexpected tool execution errors / calls | 0/15 | 2/17 |
| Malformed tool syntax turns | 0 | 0 |
| Cached input tokens across both runs | 58,789 | 70,881 |
| Cache reads as a share of input tokens | 83.2% | 85.5% |

The two unexpected errors were `grep` commands that found no matches. The expected initial failing test in each session is counted separately. On this one bug, the profiles took about the same time to pass. MTP reused a larger share of input tokens without reducing time to a passing test. [Reproduction instructions and exact prompt](benchmarks/pi-coding/README.md) · [Raw per-trial results and cache counts](benchmarks/strata-pi-coding.json)

## Optional llama.cpp setup

Use the [llama.cpp setup](LLAMACPP.md) to run the original Q4_K_M profile or follow the [matched benchmark instructions](strata/README.md#reproduce-the-matched-comparison) to reproduce its IQ4_XS baseline.

## Earlier llama.cpp results at 98,304 context

| Setup | Input tokens | Prefill tok/s | Decode tok/s | Request time | Retrieval |
|---|---:|---:|---:|---:|---|
| Qwen 4 Windows, MTP on | 73,012 | 236.9 | 23.6 | 309.2 s | 3/3 in order |
| Qwen 4 Windows, MTP off | 73,012 | 317.1 | 14.7 | 231.9 s | 3/3 in order |
| Qwen 3.6 existing WSL 96K, MTP on | 73,000 | 331.5 | 24.9 | 221.2 s | 3/3 in order |

On this one uncached prompt, MTP raised Qwen 4's decode rate by about 61% and increased total request time by 77 seconds. A separate Pi smoke test exercised one tool call and showed 966 cached tokens on the follow-up. The effect of MTP on warm-cache speed in this earlier llama.cpp profile remains unmeasured. See [benchmark methodology](BENCHMARKS.md), [raw results](benchmarks/comparison-98k.json), and [Pi setup](pi/README.md).

Related laptop profiles are available for [Qwen 3.6](https://github.com/ebelo/Qwen3.6-35B-A3B-GGUF-RTX-PRO-1000-8GB), [LFM2.5](https://github.com/ebelo/LFM2.5-24B-A2B-GGUF-RTX-PRO-1000-8GB), and [Gemma 4](https://github.com/ebelo/Gemma-4-26B-A4B-GGUF-RTX-PRO-1000-8GB).
