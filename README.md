# Qwen4-35B-A3B on the RTX PRO 1000 8 GB

Native Windows CUDA profiles for Qwen 4 on an Intel Core Ultra 7 265H laptop with 64 GB RAM and an RTX PRO 1000 Blackwell laptop GPU. Strata was tested at 98,304, 131,072, and 278,528 context, with an actual 272,000-token prompt at the deepest setting.

## Quick start with Strata

Follow the [Strata q4-lite setup](strata/README.md) to download the Strata runtime and IQ4_XS weights and prepare the model. The launcher now defaults to `Pi272K`. The same server works with [Pi in WSL](strata/README.md#use-pi-in-wsl) and [OpenClaw](strata/OPENCLAW.md). **Running Strata does not require llama.cpp.**

## 272K agentic benchmark and Pi default

**The benchmark laptop currently uses Strata 0.1.77 with UD-IQ4_XS, `q4_0` KV, and suffix lookup as its Pi default.** The profile uses 278,528 configured tokens, a 4,096-token prefill chunk, automatic GPU expert caching, 16,384 GPU-resident KV cells per attention layer, and a two-token suffix lookup setting. The original Windows comparison below used 0.1.74 for the UD-IQ4_XS baseline.

### DFlash2 vs suffix lookup at 278,528 context

All three runs used the same UD-IQ4_XS weights, native Windows CUDA, Control 0.1.78, and the same Pi fixtures with thinking off. DFlash2 ran on engine 0.1.77 using the RadixArk Qwen4 drafter, the Q4 selector pack, a six-token draft window, 0.35 confidence, and no MTP fallback. [Strata v0.2.29 release](https://github.com/Niko1221/Strata/releases/tag/v0.2.29)

| Measurement | Suffix lookup 0.1.74 | Suffix lookup 0.1.77 | DFlash2 0.1.77 |
|---|---:|---:|---:|
| Pi coding time to first passing check | 53.2 s, 49.0 s | 83.9 s, 69.7 s | **40.0 s, 38.6 s** |
| Independently verified fixes | 2/2 | 2/2 | 2/2 |
| Unexpected coding tool errors | 0, 0 | 0, 1 | 0, 0 |
| Coding prompt cache reuse | 81.4%, 81.4% | 81.4%, 84.3% | 81.5%, 81.6% |
| Warm Pi follow-up median | **1.160 s** | 11.219 s | 3.568 s |
| Warm Pi correct code / exact code-only reply | 3/3 · 2/3 | 3/3 · 2/3 | 3/3 · 1/3 |
| Cached decode median (32-token output) | **17.2 tok/s** | 9.8 tok/s | 16.5 tok/s |

DFlash2 cut median coding time by 49% versus suffix lookup on 0.1.77 and 23% versus suffix lookup on 0.1.74 in these two-trial comparisons. Suffix lookup on 0.1.74 had the shortest warm follow-up and highest fixed-output decode rate. Warm replies varied in length. The fixed-output test used three warm requests per configuration, each with 9,725 cached input tokens and 32 output tokens. The Pi default remains UD-IQ4_XS with suffix lookup on 0.1.77. [Raw DFlash2 and suffix lookup results](benchmarks/strata-dflash2-vs-suffix-272k-pi.json)

### Original native Windows comparison

The four profiles below ran on native Windows CUDA with `q4_0` KV and retrieved all three values from the same uncached 272,000-token prompt.

| Configuration | Retrieval time | Prefill (tok/s) | Decode (tok/s) | Pi time to passing check | Unexpected tool errors | Warm Pi follow-up median |
|---|---:|---:|---:|---|---:|---:|
| **Strata 0.1.74 UD-IQ4_XS** | **381.2–389.7 s** | **700.6–716.1** | **19.5–22.0** | **31.5 s, 38.8 s** | **0, 0** | 4.216 s |
| llama.cpp `59b716523`, UD-IQ4_XS, 6 routed expert layers on GPU | 813.1 s | 336.0 | 6.9 | Timed out at 240 s | 30 | 0.663 s |
| Strata 0.1.75.1 Compact | 910.6 s | 299.2 | 17.5 | 54.2 s | 0 | 0.852 s |
| Strata 0.1.75.1 Compact + MTP | 1,062.4 s | 256.5 | 15.4 | 59.4 s | 0 | 1.209 s |

| Configuration | Peak GPU memory, device total | Peak engine working set |
|---|---:|---:|
| Strata UD-IQ4_XS, replay | 6,592 MiB | 31.68 GiB |
| Tuned llama.cpp | 7,896 MiB | 21.28 GiB |
| Compact | 6,592 MiB | 17.86 GiB |
| Compact + MTP | 6,752 MiB | 18.71 GiB |

Compact without MTP used about 14 GiB less engine RAM than the 0.1.74 baseline and handled the warm tool follow-up faster. The 0.1.74 baseline finished the full coding task sooner and cut the cold 272K wait by more than half. llama.cpp used lazy Engram reads and kept 34 routed expert layers in system RAM. Its warm tool follow-up was the fastest, but its coding session repeatedly retried a failing search and produced no verified fix.

The [Pi coding fixture](benchmarks/pi-coding/README.md) used thinking off, temperature zero, and requested seed 42. Coding time starts at the Pi user-message event. The expected initial failing check is counted separately from unexpected tool errors. All submitted fixes passed the independent 35-test suite and pre-tool invariant. Coding cache reuse was about 81% for the 0.1.74 baseline, 97.7% for llama.cpp, 84.7% for Compact, and 82.3% for Compact with MTP.

The warm test used about 10.5K input tokens. All four profiles returned the correct code in three of three trials. The exact code-only format passed once for the 0.1.74 baseline and twice for each other profile. Warm latency sums assistant turns after the first tool call. [Raw 272K retrieval, Pi trials, and memory measurements](benchmarks/agentic-272k-comparison.json)

### GSQ-RCO IQ3_S at 278,528 context

Both GSQ-RCO runs used Strata PR #8514 at `4d9ab4810185a86c109d3a58c857bbdd926c2f36`, ISTA-DASLab's IQ3_S weights, a 41 GB BF16 Engram table read directly from SSD, and native MTP at depth 2. All three configurations used `q4_0` KV and 16,384 GPU-resident KV cells on the same laptop. [Strata PR #8514](https://github.com/Niko1221/Strata/pull/8514) · [GSQ-RCO weights](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF)

| Measurement | UD-IQ4_XS (native Windows) | GSQ-RCO IQ3_S (WSL) | GSQ-RCO IQ3_S (native Windows) |
|---|---:|---:|---:|
| Pi coding time to first passing check | **31.5 s, 38.8 s** | 113.7 s, timed out at 240 s | 65.6 s, 51.1 s |
| Independently verified coding fixes | 2/2 | 1/2 | 2/2 |
| Unexpected coding tool errors | 0, 0 | 0, 0 | 3, 0 |
| Coding prompt cache reuse | 81.3%, 81.2% | 78.4%, 94.9% (timed-out trial) | 90.3%, 82.7% |
| Warm Pi tool follow-up median | 4.216 s | 14.499 s | **0.775 s** |
| Warm Pi correct code / exact code-only reply | 3/3 · 1/3 | 3/3 · 1/3 | **3/3 · 3/3** |
| Cached decode median (256-token output) | 20.9 tok/s | 5.0 tok/s | **23.2 tok/s** |
| Uncached 272,000-token prefill | 700.6–716.1 tok/s | **956.9 tok/s** | — |
| Full-context retrieval | 3/3 in 381.2–389.7 s | **3/3 in 288.4 s** | — |

The Pi coding trials used the same fixture commit, thinking off, temperature zero, and requested seed 42. The coding task ran with the 278,528-token limit. The separate retrieval test supplied 272,000 tokens and was run on the UD-IQ4_XS baseline and the WSL profile. Cached decode compares three requests per profile with 9,725 cached input tokens and 256 output tokens.

Native Windows increased GSQ-RCO cached decode from 5.0 to 23.2 tok/s. The direct Engram read probe rose from about 20K to 117K rows/s. The comparison includes differences in the CUDA build, host memory available to the engine and caching. The native Windows engine used a WSL share for the trunk file and read Engram directly from the Windows SSD. [Raw native Windows, WSL, and default results](benchmarks/gsq-rco-native-272k-comparison.json)

### Previous vs updated Unsloth MTP at 278,528 context

This separate native Windows A/B used the same Strata 0.1.74 executable, UD-IQ4_XS trunk, `q4_0` KV, and MTP depth 2. Both draft layers used native Q5_K experts. The updated draft came from the SHA-256-verified MTP region of Unsloth revision `400b9113d44de8dfb8541a690aebbeaf8f597d3b`. Unsloth's published test used llama.cpp on a B200 with three draft tokens. [Unsloth MTP update](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/discussions/66)

| Measurement | Previous draft | Updated draft |
|---|---:|---:|
| Pi coding time to first passing check | 44.0 s, 30.0 s | 45.5 s, 32.0 s |
| Independently verified coding fixes | 2/2 | 2/2 |
| Unexpected coding tool errors | 0, 0 | 0, 0 |
| Coding prompt cache reuse | 81.5%, 81.3% | 81.2%, 81.5% |
| Cached decode median (256-token output) | 18.2 tok/s | 16.8 tok/s |
| Warm Pi tool follow-up median | 2.069 s | 6.029 s |
| Warm Pi correct code / exact code-only reply | 3/3 · 2/3 | 3/3 · 0/3 |

**UD-IQ4_XS with suffix lookup stays the Pi default.** Native Windows GSQ-RCO gave the fastest cached decode and warm tool follow-up in its comparison, while the 0.1.74 baseline finished both full coding tasks sooner with zero unexpected tool errors. The updated MTP draft showed no speed gain over the previous draft in these trials. [Raw previous and updated MTP results](benchmarks/unsloth-mtp-272k-comparison.json)

### Engine-only A/B at 278,528 context

Both Windows CUDA builds used the same prepared UD-IQ4_XS pack, Engram sidecar, tokenizer, expert profile, HTTP host, and launch flags. The original pass ran 0.1.75.1 first. The retry ran 0.1.74 first. Each pass used three warm Pi tool trials and two coding trials per engine.

| Measurement | q4-lite 0.1.74 | q4-lite 0.1.75.1 |
|---|---:|---:|
| Original Pi follow-up median | **0.776 s** | 7.548 s |
| Retry Pi follow-up median | **2.768 s** | 4.785 s |
| Retry first Pi tool-call turn, median | 15.094 s | **9.825 s** |
| Original coding time to passing check | 27.5 s, 38.5 s | 47.6 s, 30.0 s |
| Retry coding time to passing check | 42.0 s, 30.3 s | 28.7 s, 28.0 s |
| Retry cached request, fixed 32-token output | **1.401 s** | 1.704 s |
| Retry cached decode, fixed 32-token output | **24.7 tok/s** | 20.6 tok/s |

The fixed-output retry used three warm requests per engine. Every request had 9,730 prompt tokens, 9,725 cached tokens, and 32 output tokens. The newer build took about 22% longer with the same cache reuse and output length. In Pi, it generally produced longer replies. Both engines returned the correct code in 6/6 tool trials, with exact code-only replies in 4/6 on 0.1.74 and 1/6 on 0.1.75.1.

This earlier A/B favored 0.1.74 for cached follow-ups. Both engines passed all four coding trials, and the faster coding build varied by pass. The 0.1.75.1 build reached the first tool call faster on the retry. [Strata issue #8478 and reproduction steps](https://github.com/Niko1221/Strata/issues/8478) · [Raw A/B and retry results](benchmarks/strata-engine-only-272k-pi.json)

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
