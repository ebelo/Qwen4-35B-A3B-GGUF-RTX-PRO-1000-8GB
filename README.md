# Qwen4-35B-A3B on the RTX PRO 1000 8 GB

**Default for 272K** · Strata 0.2.41 with Unsloth UD-IQ3_XXS and DFlash2. [Three-model benchmark and IQ4 rollback](benchmarks/strata-0.2.41-272k/).

With a 272,000-token input, IQ3 read **1,345 tokens/s** in the pass with comparable GPU power. It generated **61.1 tokens/s** on a separate 512-token coding response with most of that input cached. All three models retrieved 11 of 12 shipment quantities. IQ4 finished the shorter agent tasks slightly sooner.

Native Windows CUDA profiles for Qwen 4 on an Intel Core Ultra 7 265H laptop with 64 GB RAM and an RTX PRO 1000 Blackwell laptop GPU. Strata was tested at 98,304, 131,072, and 278,528 context, with an actual 272,000-token prompt at the deepest setting.

See the [Strata 0.2.41 validation and 0.2.40 sustained benchmark](benchmarks/sustained/).

## Quick start with Strata

Follow the [Strata q4-lite setup](strata/README.md) to download the Strata runtime and UD-IQ3_XXS weights and prepare the model. Run `.\strata\Start-Strata.ps1` from the repository root. First launch downloads and builds the pinned Strata 0.2.41 profile with DFlash2 and a 278,528-token window. The same server works with [Pi in WSL](strata/README.md#use-pi-in-wsl) and [OpenClaw](strata/OPENCLAW.md). **Running Strata does not require llama.cpp.**

## Windows tuning results

The tested 0.2.41 profile uses automatic expert placement, automatic Engram storage, Q4_0 KV with 16,384 resident cells and DFlash2 width 6 at confidence 0.35. With 272,000 actual prompt tokens it retrieved three codes and applied a late correction. The [isolated agent tests](benchmarks/experts/) use a shorter coding task inside the same allocated context.

| Study | Finding |
|---|---|
| [1. Sustained generation and release validation](benchmarks/sustained/) | 0.2.41 passed the Windows layer-major prefill retest. |
| [2. CPU and GPU timeline](benchmarks/profile/) | Verification occupied 95.6% of long counting decode time. |
| [3. CUDA graph and PDL diagnostics](benchmarks/pdl/) | Forcing verifier PDL gave no repeatable advantage. |
| [4. Draft settings](benchmarks/draft/) | Width six completed the coding task. Wider speculation triggered repeated calls. |
| [5. Verification and synchronization](benchmarks/verify/) | The measured synchronization cost was too small to justify a rewrite. |
| [6. Engram storage](benchmarks/ple/) | Locking the table used more RAM. Mapping it introduced page faults. |
| [7. Sparse attention and KV formats](benchmarks/kv/) | Both tested formats passed the long tasks. The stock engine cannot use NVFP4 KV. |
| [8. Expert placement](benchmarks/experts/) | Adaptive placement saved PCIe traffic on real Pi and OpenClaw tasks. |

## Historical Pi configuration · 18 December 2026

**Strata 0.2.34 (engine 0.1.84) with DFlash2** processed 272,000 uncached tokens at **788 tok/s** and generated the 25-token answer at **47.9 tok/s**. Time to first token fell from 363.5 to 345.4 seconds versus the previous Pi profile. Tuned llama.cpp b13408 took 493.5 seconds but answered the cached correction in 4.1 seconds versus Strata’s 16.0. Both retrieved all three codes and applied the correction.

[Configuration template, results, limitations and raw data](benchmarks/2026-12-18/)

## Strata model comparison · 19 December 2026

[Compact v3, UD-IQ4_XS, and both IQ3_XXS variants on the same 272K prompt](benchmarks/2026-12-19/).

## Earlier 272K agentic benchmark

**The benchmark laptop used Strata 0.1.77 with UD-IQ4_XS, `q4_0` KV, and DFlash2 as its Pi and OpenClaw default.** Its profile uses 278,528 configured tokens, a 4,096-token prefill chunk, automatic GPU expert caching, and 16,384 GPU-resident KV cells per attention layer. Suffix lookup remains available for rollback. The original suffix profile is available as `Pi272KSuffix` after legacy preparation.

### December 13: Strata 0.1.79 and Compact v3

[Strata 0.2.30](https://github.com/Niko1221/Strata/releases/tag/v0.2.30) introduced the 0.1.79 Qwen4 engine and Compact v3. On the same laptop, native Windows CUDA servers ran sequentially with 278,528-token capacity. The UD-IQ4_XS A/B retained the same model pack, DFlash2 draft pack, Control, and launch settings; only the engine executable changed. Compact v3 used 0.1.79's main `strata` engine, its converted dense pack and in-place `.strata` experts, with the Q4 Engram sidecar. All profiles used `q4_0` KV. The Compact main route and its model differ from the UD profiles, so that comparison is not engine-only.

| Measurement | UD-IQ4_XS 0.1.77 + DFlash2 | UD-IQ4_XS 0.1.79 + DFlash2 | Compact v3 0.1.79 + DFlash2 | Compact v3 0.1.79 + suffix |
|---|---:|---:|---:|---:|
| Uncached 272,000-token prefill | **787.0 tok/s** | 776.0 tok/s | 651.3 tok/s | Not tested |
| Full-prompt retrieval | 3/3 | 3/3 | 3/3 | Not tested |
| Cached decode, median of three 32-token requests | 38.5 tok/s | **41.1 tok/s** | 5.3 tok/s | 21.3 tok/s |
| Warm Pi follow-up median | 0.444 s | **0.430 s** | 0.701 s | 0.811 s |
| Warm Pi correct code / exact-only | 3/3 · 2/3 | 3/3 · 2/3 | 3/3 · 3/3 | 3/3 · 3/3 |
| Pi time to first passing check, two runs | **16.5 s, 19.2 s** | 30.8 s, 16.3 s | 56.7 s, timed out | Timed out, timed out |
| Independently verified fixes | 2/2 | 2/2 | 1/2 | 0/2 |
| Unexpected coding tool errors | 0, 0 | 0, 0 | 0, 0 | 2, 0 |
| Coding prompt cache reuse | 81.9%, 83.9% | 87.6%, 81.9% | 82.2%, 98.5% | 99.0%, 99.0% |

The retrieval test used the same uncached 272,000-token prompt and three markers as the earlier engine retest. The [Pi coding fixture](benchmarks/pi-coding/README.md) used the same starting commit, thinking off, temperature zero, and requested seed 42. Pi coding and warm prompts were shorter than 272K. The coding time is measured from the Pi user-message event to the first successful designated check in the event trace; each submitted patch also received an independent 35-test verification. Unexpected errors exclude the expected initial failing fixture check. Warm latency sums assistant turns after the tool response, and reply lengths vary.

The Compact + DFlash2 first run passed the designated check in 56.7 s and its patch passed independent verification. Its original `first_agent_pass_s` is null because the agent prefixed the check command with `cd … &&`, which the original timer did not recognize; the trace-based timer recognizes it. Its second run timed out at 240 s after 85 tool calls without a verified fix. Both suffix-only coding runs timed out after 240 s with 140 and 141 calls. The high cache reuse in timed-out looping runs does not indicate task success. The suffix-only run was a Pi and decode screen; it did not repeat full-context retrieval.

**The December 13 comparison retained 0.1.77 with UD-IQ4_XS and DFlash2 as the laptop's Pi default.** In these two coding trials both engine versions passed, but 0.1.79 was slower on one trial and showed only a modest fixed-output decode gain; the single full-prompt prefill was slightly slower. Compact v3 improved prefill compared with the earlier Compact v2 standalone test, but its coding reliability and DFlash2 cached decode were worse in this fixture. Suffix lookup improved Compact's cached decode without completing either coding task. These are small samples on one bug, not a general model-quality ranking.

[Raw 0.1.77 vs 0.1.79 results](benchmarks/strata-0179-ab-272k.json) · [Compact v3 + DFlash2 raw results](benchmarks/compact-v3-dflash2-272k.json) · [Compact v3 suffix raw results](benchmarks/compact-v3-suffix-272k.json) · [Anonymized Pi event traces](benchmarks/dec13-pi-traces/)

### December 11–12 engine retest at 278,528 context

The same laptop ran one native Windows CUDA server at a time. Each profile processed the same **272,000-token prompt** and retrieved three markers. Pi coding used the same [fixture and prompt](benchmarks/pi-coding/README.md), starting commit, thinking off, temperature zero, and requested seed 42. Pi prompts were shorter than the retrieval prompt; 278,528 is the configured context capacity. Each coding profile ran twice; the warm Pi test ran three times.

| Engine and model | 272K prefill (tok/s) | Cached decode (tok/s) | Pi time to passing tests (s) | Coding cache reuse | Unexpected coding tool errors | Warm follow-up median | Warm success / exact-only | Retrieval |
|---|---:|---:|---|---|---|---:|---|---|
| **Strata 0.1.77, UD-IQ4_XS + DFlash2** | **776.1** | 37.5 | **23.2, 24.0** | 81.4%, 86.4% | 0, 1 | **0.455 s** | 3/3 · 2/3 | 3/3 |
| Atomic Engine r5, UD-IQ4_XS | 673.3 | **39.1** | 34.9, 26.5 | 82.7%, 81.4% | 0, 0 | 0.606 s | 2/3 · 2/3 | 3/3 |
| llama.cpp b13171, UD-IQ4_XS | 356.4 | 27.7 | 44.1, 38.2 | 81.6%, 84.2% | 0, 0 | 0.639 s | 3/3 · 3/3 | 3/3 |
| Strata Compact + DFlash2 | 294.3 | 16.6 | 132.4, 104.8 | 40.8%, 40.6% | 0, 0 | 45.397 s | 3/3 · 3/3 | 3/3 |
| Atomic TurboQuant b13047, UD-IQ4_XS, `q4_0` KV | 241.3 | 25.1 | 54.7, 40.7 | 81.4%, 84.2% | 0, 0 | 2.193 s | 3/3 · 1/3 | 3/3 |

Prefill is the engine-reported cold prompt rate. Cached decode is the median of three requests with a fixed 32-token output; unlike the other rows, Compact reported zero cached tokens for these requests, so its number is not a cached-decode measurement. Coding times are the harness's `first_agent_pass_s`; all ten fixes passed the independent 35-test suite and pre-tool invariant. Unexpected tool errors exclude the expected failing initial fixture check. Warm latency is the median sum of assistant turns after the tool response for successful trials; output lengths vary. Warm success requires the file-read tool and the correct code; exact-only also requires no additional text. Atomic's median covers two successful trials.

The comparison uses UD-IQ4_XS except for the different Compact pack. Strata and the llama.cpp variants used `q4_0` KV; Atomic Engine used its int8 BasinKV and automatic MTP. The Strata DFlash2 run used a six-token draft window; Compact used a five-token window and a different confidence setting. llama.cpp used 34 CPU expert layers, while the completed TurboQuant run used 36. TurboQuant's initial 34-layer Pi run slowed substantially and was stopped; errors after the server was stopped are not counted. These placement, cache, draft and model differences make this a practical engine comparison, not an engine-only A/B.

The current DFlash2 profile had the fastest cold prefill and both fastest coding runs here, though Atomic had the highest fixed-output decode median. Compact's lower Pi cache reuse coincided with substantially slower follow-ups. The sample is two coding runs on one bug, so results are directional rather than a broad coding-quality ranking. [Strata and llama.cpp raw results](benchmarks/release-retest-272k.json) · [Atomic raw results](benchmarks/atomic-r5-retest-272k.json) · [Compact + DFlash2 raw results](benchmarks/compact-dflash2-retest-272k.json) · [TurboQuant raw results](benchmarks/turboquant-q4-retest-272k.json)

TurboQuant's `turbo4` KV mode was screened separately with 40 CPU expert layers at 278,528 capacity. It retrieved 3/3 markers from a shorter 33,438-token prompt at 221.7 tok/s, completed 3/3 warm tool trials with exact-only answers and a 0.759 s median follow-up, and produced 22.6 tok/s median on the cached 32-token test. It was **not** tested on the full 272K retrieval prompt or the coding fixture. Its first 36-layer attempt was interrupted after severe slowdown; the resulting connection errors were caused by stopping the test server. [Raw turbo4 screen](benchmarks/turboquant-turbo4-screen.json)

The JSON files preserve per-trial outcomes and settings, with local user and workspace paths anonymized. vLLM was not benchmarked in this retest.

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

DFlash2 cut median coding time by 49% versus suffix lookup on 0.1.77 and 23% versus suffix lookup on 0.1.74 in these two-trial comparisons. Suffix lookup on 0.1.74 had the shortest warm follow-up and highest fixed-output decode rate. Warm replies varied in length. The fixed-output test used three warm requests per configuration, each with 9,725 cached input tokens and 32 output tokens. [Raw DFlash2 and suffix lookup results](benchmarks/strata-dflash2-vs-suffix-272k-pi.json)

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

In that earlier comparison, native Windows GSQ-RCO gave the fastest cached decode and warm tool follow-up, while the 0.1.74 suffix baseline finished both full coding tasks sooner with zero unexpected tool errors. The updated MTP draft showed no speed gain over the previous draft in these trials. [Raw previous and updated MTP results](benchmarks/unsloth-mtp-272k-comparison.json)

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
