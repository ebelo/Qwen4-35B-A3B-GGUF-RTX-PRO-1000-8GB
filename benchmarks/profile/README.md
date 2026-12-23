# Where Qwen4 spends time on an 8 GB Blackwell laptop

[Issue #2](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/2) · [Sustained comparison](../sustained/) · [Trace counters](short-trace.json) · [Engine diagnostics](native.json)

The measurement used the [0.2.41 packages](../../strata/artifacts-0.2.41.sha256), Control and CUDA 0.1.93, driver 597.34, RTX PRO 1000 Blackwell Laptop GPU, Intel Core Ultra 7 265H, Windows and 64 GB RAM. The IQ3_XXS target, DFlash2 Q4 draft, width 6, confidence 0.35, Q4_0 KV and 16,384 resident positions follow the Pi launcher. The allocation was 278,528 tokens. The 8,192 and 272,000 numbers below are actual chat prompt tokens. The output was 1,024 tokens of predictable numbers per native diagnostic request. These results describe the timing of a high-acceptance workload. They cannot predict coding speed.

**Verification accounts for 95.6% of long decode time.** The long run sustained 76.5 tok/s after cold prefill, 75.2 on replay, at about 25 W. Achieving 120 tok/s with unchanged acceptance would require reducing the 77.82 ms window to 49.6 ms. Eliminating the entire 3.17 ms draft cost could not close that gap.

| Native diagnostic | 8K cold | 8K replay | 272K cold | 272K replay |
|---|---:|---:|---:|---:|
| Prefill tok/s, cold only | 1,060 | — | 1,307 | — |
| First output, seconds | 7.78 | 0.090 | 208.29 | 0.161 |
| Decode tok/s | 87.8 | 86.9 | 76.5 | 75.2 |
| ms per 5.95 emitted tokens | 67.83 | 68.51 | 77.82 | 79.22 |
| Verify / draft ms | 64.04 / 3.40 | 64.88 / 3.44 | 74.43 / 3.17 | 75.78 / 3.27 |
| Commit + emit ms | 0.14 | 0.16 | 0.15 | 0.14 |
| Remaining ms incl. adaptation | 0.25 | 0.03 | 0.07 | 0.03 |
| Expert cache hits | 92.3% | 92.6% | 87.3% | 89.9% |
| Decode CPU equivalents | 10.67 | 10.79 | 10.77 | 10.80 |
| Decode PCIe RX / TX, MB/s | 1,209 / 241 | 1,083 / 222 | 2,010 / 391 | 1,642 / 303 |
| Mean GPU busy during decode | 99.1% | 99.2% | 99.0% | 99.0% |

Cold means no reused prompt. The short run included parking the prior 273,023-token conversation (1.18 s) and averaged 26.7 W during prefill versus 36.2 W for long prefill. The 8K layer-major pass alone took 6.43 s. The initial 8K warm-up request reached 1,502 tok/s. Do not read the table as a prefill advantage from a longer prompt.

### Ranked follow-ups

1. **Reduce long-context verification work and improve useful tokens per verification.** The GPU timeline grew from 63.39 to 73.68 ms/window. The QSA intervals for K/V and norm/rope, append, scoring/top-k and resolve grew from 2.88 to 14.10 ms combined. These intervals may include stalls. Estimated cold KV payload from RAM grew from 47 to 903 MiB. The raw log in native.json uses 4,224 bytes per miss even for Q4_0. These estimates apply the [correct block size](../kv/#single-session-telemetry) of 2,304 bytes to the logged 86.2 and 1,655.2 MiB. Device PCIe samples are independent. During prefill, attention and selection accounted for 76.03 s (36.6%) at 272K, up from 24.0% of the short pass. Test KV layout and residency, and validate acceptance on less predictable code before changing draft width.
2. **Measure expert placement and projection scheduling.** Resident expert execution accounted for 14.56 ms/window at 272K. The CPU handled 5.14 distinct experts per layer-window versus 3.32 short. The host saw 6.97 ms of CPU expert work and 61.95 ms of GPU-reach waits inside verification. The GPU's explicit waitCPU stages totaled just 0.46 ms. Test placement against real workloads before assigning the CPU figure as a speedup opportunity. Gate/up was 19.5% of the long prefill GPU timeline.
3. **Deprioritize host metadata and Engram rewrites pending evidence.** The short trace below shows little uncovered copy time. The long prefill PLE stage was 0.5%. The inclusive layer-entry GPU interval containing PLE was 0.73 ms/window long and 0.77 short. This does not rule out page-fault costs on a different residency path.

## How to read the counters

For the cold long request the engine streamed 229,933 expert blobs (323,552 MB). It spent 197.95 seconds of the 207.93-second layer-major pass waiting for the attention halves on the host. That host time overlaps the 207.89-second GPU timeline. GPU-side copy waits were 1.12 seconds, and the PLE stage was 1.13 seconds. Neither the 323 GB volume nor the host wait is an independent delay to add. Draft acceptance was 852/855 on the long request. The GPU stage averages include one extra verification window in this run. The host timer divides by 172 decode windows.

CPU equivalents are process user plus kernel time divided by sampled wall time. Active polling contributes. NVML reports device-wide PCIe receive/transmit rates sampled about every 0.11 seconds, not total byte counters. The first and last second of each phase are excluded to limit alignment error. The long prefill has 189 seconds of PCIe coverage after starting the faster sampler partway through. The first 8K cold/warm pair warmed the engine and is excluded from the aggregate because it preceded that sampler. A second 8K pair used `--start 2 --reps 2` after the long pair. For this sequence use a second output folder and pass it to the summarizer with `--extra`. KV and expert hit rates come from Strata's own log and have different denominators. Expert lookups exclude direct GPU reads over PCIe. Treat warm KV counters as logged, since the engine may accumulate block reads across requests.

## What overlaps on the short request

Nsight Systems 2026.6.1 captured an 8,192-token prompt's 2,048-token reply after first output, with the native Windows engine already warm. The full request ran at 85.0 tok/s versus 88.0 in a preceding uncollected pilot with a different trial prefix. Neither figure isolates profiler overhead. We recorded CUDA and NVTX with graph node tracing, CPU sampling and context switching disabled. The export contained 52,639 kernel records. Cropping between the first and last observed verify launch starts retained **29 full windows, 50,170 kernels and 2,027.72 ms**. The analyzer identifies verify by routing, draft by the selection walk and commit by the GDN commit kernel. Graph IDs can change between engines.

| Exclusive state in the traced process | ms | % of span |
|---|---:|---:|
| Kernel only | 1,978.92 | 97.59 |
| Kernel and explicit copy | 6.84 | 0.34 |
| Explicit copy only | 0.15 | 0.01 |
| Neither recorded | 41.80 | 2.06 |

There were 67 gaps over 100 µs, the largest 1.32 ms. A running kernel can poll a flag or wait for memory. These figures measure recorded work, not SM occupancy or whole-device idleness. The following are overlapping views of that same span.

* Verify kernels covered 1,878.26 ms, draft 95.00 ms and commit 24.74 ms. Within verify, expert gate/up and down kernels covered 530.12 ms, mapped fetch kernels 87.08 ms and flag waits 48.15 ms. Each number merges overlapping intervals within its category.
* 87 graph launches took 13.84 ms of host API time and 29 ordinary launches took 3.94 ms. **248.27 of 254.71 ms** in 58 stream synchronizations coincided with GPU work. Only 6.44 ms of sync lay outside the recorded GPU union. Even that amount need not be removable. All traced host API calls together covered 272.97 ms, including 257.77 ms overlapping GPU work.
* 65 H2D copies moved 85,770,240 bytes in 6.78 ms. 58 D2H copies moved 400,896 bytes in 0.211 ms. The D2H records were in the draft graph, one 1,536-byte and one 12,288-byte copy per window. These counts omit mapped host reads. Separate device-wide NVML samples below include other traffic. Neither metric should be added to the GPU totals.

## Capture limits and reproduction

**Windows reset the GPU twice during the Nsight experiments.** The completed short trace preceded the first reset. Both attempts at 272K under Nsight failed with zero free memory reported and a CUDA unknown error. Windows recorded TDR recovery in both cases. The second failure happened under graph-level tracing before starting collection. The cause is unconfirmed. Those requests are excluded. No further injected profiling was attempted, no recovery settings were changed, and the long run instead used native CUDA event timers and PCIe samples. There is no long-context Nsight idle-gap measurement. This account lacks elevated CPU sampling privileges.

For an existing single-context SQLite export with the same CUDA schema, run `python trace.py capture.sqlite`. Run `python test_trace.py` for synthetic overlap and boundary tests. The analyzer uses only the standard library. It leaves reports read-only. Keep raw reports and logs private because they can contain full command lines and machine identifiers.

To reproduce the native measurements, use a separate loopback server with the [sustained setup](../sustained/). Set `STRATA_DECODE_TIMING=1`, `STRATA_VERIFY_PROFILE=1`, `STRATA_PREFILL_TIMING=1` and `STRATA_ROUTE_STATS=1` in the server process before startup. Ensure it is the only engine. Run `sample.py readings.csv 600` with bundled Python in parallel with `../sustained/run.py config.json requests --sizes 8192 272000 --lengths 1024 --reps 1`. Pass the resulting files to `summarize.py report.json requests readings.csv engine.log`. The sampler needs Windows, psutil, and NVIDIA's NVML on GPU 0. Check sample coverage if the laptop runs slowly.

Use the [public release source](https://github.com/Niko1221/Strata/tree/b931c30634583e5db46bb8ef95433b13d588c249/engine/src) for interpretation. The binary reports build ID `887a6b2f5343+cuda13.0`, which did not resolve as a public Git revision during this check. [Verifier profiling](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/verify.cpp#L2551-L2572) changes overlap on some branches. Compare instrumented stage times within this series only. The [first hyper-connection interval](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/verify.cpp#L6524-L6535) includes PLE work and other operations. The single-request verifier has no isolated host lookup timer. The prefill PLE interval and this inclusive GPU interval should not be interpreted as CPU lookup latency.
