# Engram storage on a 64 GB Windows laptop

[Issue #6](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/6) · [Lookup microbenchmark](latency.csv) · [Stock timing study](../profile/)

**Keep the automatic policy on this laptop.** It preloaded the quantized table, released the initial lock to make room for conversation caching and passed the coding, retrieval and late-correction checks. Explicit RAM locking gave consistently fast first lookups but used 10.3 GiB more peak working memory, without a faster correction. Direct I/O is a reasonable lower-startup-time fallback. A bare file mapping was vulnerable to page faults on the coding workload.

### End-to-end measurements

Strata 0.2.41, Windows CUDA engine 0.1.93, RTX PRO 1000 Blackwell Laptop 8 GB, Qwen4-35B-A3B UD-IQ3_XXS, DFlash2 width 6 at 0.35, 278,528 allocated, Q4_0 KV, 16,384 resident. All arms used `STRATA_ADAPT_FETCH=0` to reduce variation in expert placement and enabled the same timing diagnostics. This is a separate comparison from launcher defaults.

| PLE policy | Start s | 8K prefill / decode tok/s | Peak RSS MiB | Min available MiB | Pi s / tests | 272K prefill tok/s | Correction s |
|---|---:|---:|---:|---:|---|---:|---:|
| [Auto](auto.json) | 24.6 | 1,461 / 115.3 | 22,317 | 23,610 | 23.8 / 35 | 1,230 | 3.38 |
| [Direct](direct.json) | 12.6 | 1,475 / 89.6 | 22,031 | 24,795 | 24.2 / 35 | 1,312 | 3.38 |
| [Mapped](mmap.json) | 10.6 | 1,436 / 88.3 | 19,709 | 24,251 | stopped 35.5 / 34 | skipped | skipped |
| [Locked](ram.json) | 21.1 | 1,270 / 88.8 | 32,886 | 14,442 | stopped 27.4 / 34 | 1,293 | 3.44 |

Prefill is the median of two fresh 8,192-token prompts. Decode combines two cold and two reused 512-token generations. RSS and available RAM cover the sampled requests, excluding engine initialization. Median request power was 32.6 W automatic versus 24.9–25.3 W otherwise. The 122.3 tok/s automatic sample was predictable counting at higher power. The table does not establish a storage-related decode gain. The 8K prompts were deliberately repetitive. The mean mapped speed was 86.9 versus 109.75 automatic, triggering the early-stop rule for the long pass. Pi was one isolated trial per mode. The repeat guard stopped both mapped and locked sessions. A causal connection to storage is unproven.

* **Parity.** All four count answer hashes matched across modes. All three completed 272,000-token requests retrieved all three codes, reused 270,336 positions and returned the corrected codes. The automatic and locked arms matched on all recorded fixed responses. A short Python answer differed with direct I/O. Mapped mode differed on JSON and sorting. Exact short scores were 3, 3, 2 and 3 out of 6 in table order.
* **Paging.** The four short trials per mode added zero engine hard faults except one in direct mode. During Pi, the observer saw 49,892 hard faults with plain mapping, 36 with explicit locking and zero with direct reads. No process-level observer covered automatic Pi. During the sampled portions of all three long passes it saw zero hard faults and no net page-file growth. These counters cannot rule out unrelated OS paging.
* **Traffic and overlap.** Direct mode recorded 276.8 MB of process reads during Pi versus roughly 0.54 MB each with mmap and RAM. Mapped page-ins may bypass that read counter. The GPU-side PLE stage was 1.21 / 1.12 / 1.15 s in the automatic / direct / locked long passes, about 0.55% of each GPU timeline. In direct mode the engine reported a probe rate of 128,584 rows/s. The NVMe was not artificially slowed or flushed.

### Isolated gathers on the same real GGUF

[reader.cpp](reader.cpp) calls the release source's CPU `PleTable::gather_batch` with identical reproducible uniformly sampled row indices on the 160,003,584-row IQ4_NL table. That is 72 bytes per row and about 10.73 GiB. Each width uses a fresh set of indices and repeats the same requests once. No token hashing or GPU computation is included. Direct mode has its own bounded row cache. This is a stress test of lookup and dequantization latency, not an estimate of a prompt's row distribution.

| Batch width | Direct first / repeat µs | Mapped first / repeat µs | Locked first / repeat µs |
|---|---:|---:|---:|
| 1 | 158.9 / 2.1 | 232.5 / 11.0 | 6.9 / 6.2 |
| 6 | 444.5 / 10.0 | 1,039.3 / 71.5 | 39.8 / 39.7 |
| 256 | 15,214.5 / 664.0 | 47,162.8 / 2,423.9 | 655.2 / 565.1 |

These are medians of 512 batches at widths one and six and 32 at width 256. [The CSV](latency.csv) also includes p95 and a rolling checksum of all decoded floats. Every mode and repetition produced the same checksum at each width. The probe uses normal CPU buffers and no CUDA memory. In the locked test the engine or probe locks only the quantized table for the duration of its process.

### What the reader does

The [pinned 0.1.84 reader](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/src/kernels/ngram.cpp#L701) already supported gather batches, [row prefetch](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/src/kernels/ngram.cpp#L566) and [async double buffering](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/src/prefill/prefill.cpp#L5128-L5185). The 0.2.41 package's [release source](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/kernels/ngram.cpp#L867-L909) checks whether speculative prefetches cover an entire batch and can collect them directly. In direct mode the [reader](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/ngram/ple_reader.cpp#L497-L585) groups rows that share pages and orders pending reads by offset. It uses a bounded row cache, by default 1,048,576 rows, and up to 256 outstanding reads. This does not mean that every mapped lookup hits a separate row cache.

In [layer-major prefill](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/prefill/prefill.cpp#L12167-L12209), a worker gathers the next group while the current buffer transfers to the GPU. The device copy uses a stream or a staging ring. Two 2,816 × 2,048 float buffers would total 44 MiB. Actual staging depends on the selected chunk and allocation path. [Verification](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/verify.cpp#L7126-L7137) can gather rows during layer zero, before layer one consumes them. A GPU phase named PLE includes device work. It does not separately time blocked CPU lookups. See [the timeline study](../profile/) for the distinction between simultaneous host and device activity. There is no measured case here for replacing the existing deduplication or pipelining.

### Reproduction

Use the [same private Windows configuration and WSL fixture](../sustained/) in a fresh private directory on a dedicated machine. Run `observe.py <directory>` in parallel with `compare.py <config> <directory> <fixture> <pi> <label> auto direct mmap ram` using Control Python. The observer exits after the last report or one hour. The production launcher remains unchanged. The screen skips the long check below 80% of the automatic mode's arithmetic mean short decode speed. Run `report.py` on the four mode folders from this directory. Sampled I/O refers to the engine process and can include non-table reads. File-backed hard faults and system page-file allocation are distinct. The automatic arm's extra observer started partway through its long prefill. All four modes have before/after counters on the short matrix. No system caches were forcibly cleared.

For the isolated CPU reader test, build from the [public source tag](https://github.com/Niko1221/Strata/tree/b931c30634583e5db46bb8ef95433b13d588c249) using `python3 build-reader.py <strata-source> <output.exe>` on Linux with MinGW-w64 x64 POSIX (GCC 13, AVX2/FMA). With inference stopped, run the resulting Windows binary once per explicit mode, passing the same second GGUF shard followed by `direct`, `mmap` or `ram`. The reader refuses a requested lock that failed. Explicit RAM mode requests a lock only on the mapped table. Do not test on a memory-constrained machine. The engine and probe were run serially. No OS paging policy or user model setting changed.
