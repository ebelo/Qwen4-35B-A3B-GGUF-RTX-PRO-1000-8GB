# Can an 8 GB Windows laptop use FlashInfer NVFP4 for Qwen4 attention?

[Issue #7](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/7) · [Measured trials](results.json) · [Bottleneck profile](../profile/)

**Keep Q4_0.** The RTX PRO 1000 Blackwell Laptop has a matching compute capability, but the published FlashInfer backend needs a new Strata cache writer, a hybrid residency adapter and a Windows build. The same 4-bit storage budget buys no additional resident tokens here. The measurements below establish a baseline for a future port. No NVFP4 attention kernel ran on this machine.

## Measured comparison

Windows Strata 0.2.41, CUDA engine 0.1.93, UD-IQ3_XXS, DFlash2 Q4 width 6 at 0.35. K8V4 ran first. Both used 278,528 allocated tokens, 16,384 resident, the same prompt hashes and automatic expert placement. Each had a fresh process with prefill and decode timing enabled.

| Measurement | Q4_0 | K8V4 |
|---|---:|---:|
| Expert slots | 1,591 | 1,562 |
| 8K cold prefill tok/s, median of two | 1,456 | 1,383 |
| 8K count decode tok/s, cold / warm | 93.6 / 89.3 | 95.5 / 91.5 |
| 272,000 actual cold prefill tok/s | 1,202.1 | 1,269.6 |
| Cold time to first token, seconds | 226.45 | 214.41 |
| QSA attention interval / GPU timeline, seconds | 52.77 / 226.07 | 52.09 / 214.02 |
| Late correction time to first token, seconds | 3.36 | 3.74 |
| Code continuation, 512 tokens, tok/s | 57.5 | 60.7 |
| Retrieval and correction | 2/2 | 2/2 |
| Strict short tasks | 3/6 | 3/6 |
| Peak device use / engine RSS, MiB | 6,816 / 21,530 | 6,818 / 22,833 |

Long prompts ran once each. The correction and code requests reused 270,336 tokens. The code answer is a truncated throughput sample, with different output hashes. No functional score is implied. The long cold median GPU draw differed (35.1 vs 36.7 W). The QSA interval was only 0.68 s shorter out of a 12 s timeline difference. Timing includes stalls and is no substitute for an isolated kernel test.

Whitespace-normalized exact scoring penalizes Markdown. Q4_0 missed sorting, fenced a correct JSON payload and got the Python sum wrong. K8V4 sorted correctly but wrapped the division operator in backticks, omitted doubling the JSON values and missed the Python sum. Both returned the same long answers byte for byte. These prompts cannot prove general quality equivalence.

## Single-session telemetry

The two cold 8K runs logged almost identical RAM volumes despite the different payload sizes. In the first pair the engine reported 99.28% VRAM hits on 2,675,330 lookups in both arms, 77.4 MiB for Q4_0 and 77.3 MiB for K8V4. The [single-session print statement](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/program/generate.cpp#L36409-L36423) multiplies misses by 4,224 bytes unconditionally. The [batch calculation](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/program/generate.cpp#L22753-L22758) already knows the active [format and geometry](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/include/strata/program/kv_stream_telemetry.hpp#L67-L84).

For this shape, scale the raw log by 2,304/4,224 or 3,264/4,224 respectively to estimate 42.2 and 59.7 MiB. These counters can accumulate across requests until reset and measure nominal block payload. The API throughput, timing, hit fraction and device PCIe counters do not use this conversion. A CPU probe with 8,192 misses and 16,384 lookups compiled the single-session print call with the upstream size helper. Replacing the literal with the existing block size changed the reported MiB from 33 in every case to 18 Q4_0, 25.5 K8V4, 33 INT8 and 64 FP16. All 84 upstream CPU telemetry checks passed. This is a source-level fix tested separately from the unmodified Windows binary.

## What would have to change

* [vLLM's Qwen4 article](https://vllm.ai/blog/2026-12-04-qwen4-35b-a3b) motivated this check. [FlashInfer v0.7.8 CAKE](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.8/flashinfer/experimental/cake_qsa_nvfp4/README.md) explicitly supports SM120a through `mma.sync`. The cited RTX PRO 6000 is a different GPU. GB200's `tcgen05` path cannot run here. This experimental decode backend takes a query per row. Its existence says nothing about accelerating the layer-major prefill measured here.
* The [build manifest](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.8/flashinfer/experimental/cake_qsa_nvfp4/build.json) targets shared objects with Unix compiler options and CUDA 12.8+. The native Windows Strata release lacks this integration. Neither a Windows CUDA compiler and MSVC toolchain nor the Torch/TVM FFI/FlashInfer stack were found in the benchmark environment. A Linux or WSL proof of concept would still require the native Windows integration. For a port, preserve [Apache-2.0](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.8/LICENSE) licensing, attribution, any applicable notices and change markings alongside Strata's MIT code. No code was vendored.
* The [native CLI](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/program/generate.cpp#L6011-L6036) and [q4lite path](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/q4lite/q4_attn.cu#L352-L372) have no NVFP4 KV mode. The Windows executable rejected `strata.exe --serve --kv nvfp4` with exit code 2 and listed fp16, bf16, int8, fp8, q4_0 and k8v4. The startup switch `PREFILL_NVFP4` concerns a different operation. This source snapshot is the public 0.2.41 tag. The Windows engine reports a different build revision.
* This GGUF has 40 layers, one full attention layer every four, 16 query heads, two KV heads and 256 channels per head. The query-to-KV ratio of eight fits CAKE. [Strata Q4_0](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/include/strata/kernels/kv_q4.hpp) rotates vectors with a Hadamard transform and stores integer codes with one FP16 scale per 32 values. The [FlashInfer writer](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.8/flashinfer/page.py) needs packed E2M1 values, separate E4M3 scales per 16 and global K and V scales. Even a zero in the offset integer codebook uses nibble 8, which means negative zero in E2M1, while integer code 9 (+1) becomes a negative value. Reinterpreting storage would corrupt the computation.
* Both use 144 bytes per head per K or V, or 576 bytes per token per layer including block scales. Across ten layers that is 90 MiB for 16,384 resident tokens and 1.49 GiB for a complete 278,528-token host copy. K8V4 costs 816 bytes per cell, 127.5 MiB resident and 2.12 GiB on the host. These are payload sizes. The indexer, graph buffers, staging, page tables and draft model cost extra. Avoid a second full cache. Use the [workspace planner](https://github.com/flashinfer-ai/flashinfer/blob/v0.7.8/flashinfer/experimental/cake_qsa_nvfp4/cake_backend.py) for each captured width and reserve a reusable buffer before capture.
* Preserve [Strata's selection](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/include/strata/kernels/qsa.hpp) including the 2,048-cell budget, four-token pooling, causal tail and ties. Pass logical IDs plus valid count, request ID and page map. CAKE skips unmapped pages, so selected host pages and scales must be staged first and stay valid through replay. Update the host and resident copies together during append, speculative rollback and prefix restoration. Supply BF16 queries and apply the sigmoid output gate exactly once.

## Test plan for a compatible build

Freeze selected IDs, logits inputs, gates and page maps from prefill and verification. Require exact ID/count and page matching, including missing, permuted, partial and evicted pages. Compare CUDA against a reference that dequantizes the **same** NVFP4 bytes and computes gated attention in FP32. Record max error, relative L2 and nonfinite counts. Start with a proposed relative L2 threshold of 0.01 for nonzero outputs and check zero-output rows separately. Calibrate it with the upstream tests before accepting a port. Compare quantization loss separately against FP16 and Q4_0 on matching inputs.

Measure warm and cold GPU events at one and six rows on the 20-SM card, including staging and graph replay. Then repeat long retrieval, late correction, code and agent tests at matched power. Require no quality or paging regression and a repeatable end-to-end gain. Neither numerical parity nor a speedup for NVFP4 is established.

## Reproduction

From this folder with a [prepared benchmark config](../sustained/), the matching Strata control Python, psutil, nvidia-smi, an unused port 18391 and no running engine, use a new private output directory.

```powershell
& $python -B compare.py $config $out k8v4 q4_0
& $python -B report.py $out
```

The second command checks matching prompt hashes and writes results.json. Keep configs, model paths, process logs and generated code private.
