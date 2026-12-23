# Blackwell dependent launches and CUDA graphs

[Issue #3](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/3) · [Short Nsight trace](../profile/short-trace.json) · [Benchmark setup](../sustained/)

**Keep stock.** Forcing verifier PDL on changed dispatch, yet median decode was 88.40 tok/s versus 88.55 off (−0.17%). The individual ranges overlap. Disabling the Q4-specific switch left the verifier unchanged. There is no demonstrated win for changing the launcher or extending this comparison to a second full 272K prefill.

| Override on 0.2.41 | Verifier PDL | Graph launches, all widths | Median prefill | Median decode (range) | Exact short | Peak GPU / RSS MiB |
|---|---|---:|---:|---:|---:|---:|
| [Stock](stock.json) | Off | 1,070 | 1,399 | 89.10 (87.0–91.8) | 2/6 | 6,816 / 18,889 |
| [Q4_D_PDL=0](q4off.json) | Off | 1,070 | 1,434 | 88.45 (87.2–90.8) | 3/6 | 6,816 / 18,891 |
| [DF_PDL=0](off.json) | Off | 1,074 | 1,449 | 88.55 (86.4–90.0) | 3/6 | 6,816 / 18,889 |
| [DF_PDL=1](on.json) | On | 1,069 | 1,439 | 88.40 (87.1–91.2) | 3/6 | 6,816 / 18,890 |

Each override has the `STRATA_` prefix. The counts include short tasks. All four fresh servers on the RTX PRO 1000 Blackwell Laptop captured widths 1–6, used partial-residency (kind 1) graphs and exited cleanly. Stock recorded 1,032 six-token launches, `win pdl=0` across all widths, **807 eager programmatic decisions and 8 ordinary fallbacks**. Q4_D_PDL=0 removed the switch from the banner and preserved those dispatch counts. DF_PDL=0 removed the eager PDL notes too. DF_PDL=1 retained the eager notes and recorded **542 programmatic decisions inside the six-token capture**. The stock run's visible PDL activity outside verification explains why counting named CUDA kernels can be misleading.

These are short screens with the 278,528-token allocation and UD-IQ3_XXS plus DFlash2 at width six. Each median combines three cold prefills at 8,192 actual tokens or six 1,024-token generations (three cold, three cached). Median request power was 24.9 W in all arms and no thermal slowdown sample was active. Stock median clock was 932 MHz against 896–907 MHz in the overrides. The same six speed prompts and all six output hashes matched across settings. The six separate quality questions were asked once per setting. All settings missed the Python sum, wrapped the division operator in backticks and failed strict JSON. Only stock missed the sort. The changed replies, adaptive expert routing and sequential order limit causal conclusions. This screen establishes neither answer parity on general tasks nor a long-context speed advantage.

Two switches address different code. A kernel named `gdn_out_norm_pdl_kernel` appeared 870 times in 29 complete verification windows. Its name alone cannot prove programmatic dependent launch (PDL). [The launch helper](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/include/strata/kernels/pdl.hpp#L79-L100) can launch the same kernel with ordinary scheduling. Strata's dispatch report distinguishes those cases and records which graphs were replayed.

## Which binary and which path?

* Historical Strata 0.2.34 used CUDA engine 0.1.84, build `debef41f5c88+cuda13.0`, executable SHA-256 `b6fbe2e44c80c2b28be9595b6bfc3db6f8c1b83df78c30d022189690604d4a03`. Its build metadata includes SM120 and PTX. [The exact source](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/src/q4lite/q4_engine.cu#L464-L469) recognizes `STRATA_Q4_D_PDL` on compute capability 9 and up. [The SM120 default](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/src/core/nv_defaults.cpp#L260-L263) required the [opt-in Q4 architecture switch](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/include/strata/core/q4_arch_switch.hpp#L27-L30). The archived IQ3 startup printed 12 switches without Q4_D_PDL. It captured DFlash2 graphs and the six-token verification graph. That log cannot prove the scheduling of each historical edge.
* Tests used updated Strata 0.2.41 and engine 0.1.93 as requested, CUDA 13, SM120, executable SHA-256 `2043d72b155ee2f9a4bb25dac73121908d442e19dc36956f9d2a84fca21bffd1`. The [public release tag](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/nv_defaults.cpp#L307-L315) sets Q4_D_PDL automatically. The current stock engine printed 23 switches including Q4_D_PDL. Its build ID is distinct from the public source tag, as [documented in the profile](../profile/).
* The actual `--serve --pack` verifier checks **STRATA_DF_PDL** in [0.1.84](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/src/core/verify.cpp#L2029-L2035) and in the [updated source](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/verify.cpp#L2532-L2550). Without an explicit override, eligibility depends on residency and device planning. The [CUDA capability check](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/kernels/cuda/verify_kernels.cu#L5593-L5611) also inspects compiled kernel capabilities. Setting 0 explicitly disables verifier PDL.
* Ordinary graph replay works. The [separate Q4 conditional WHILE path](https://github.com/Niko1221/Strata/blob/debef41f5c880242a28513416abe90e713f329a3/engine/src/q4lite/q4_dflash2_bw.cu#L1846) requires a non-streaming request, no PLE and an opt-in switch. This streaming Qwen4 workload has PLE. The short trace independently showed three distinct graphs per full window (commit, draft, verify), plus one ordinary kernel launch. No evidence supports claiming a single device-side decoding loop here.

## Reproduction and a standalone diagnostic

Run `experiment.py` from this directory with the 0.2.41 Windows Control Python, the prepared IQ3 config, a new private results directory and the four options below. The runner starts a fresh process per option on loopback port 18391, removes inherited Strata overrides for that process, uses three identical cold/warm pairs across profiles, runs six strict short tasks, then requests clean shutdown to flush the engine's counters. Never use an occupied port. The benchmark preserves the launcher defaults on disk.

```powershell
& $python -B experiment.py $config $results stock q4off off on
& $python -B report.py "$results/stock" "$results/q4off" "$results/off" "$results/on"
& $python -B test_dispatch.py
```

For an independent diagnostic, set `STRATA_DISPATCH_REPORT` to a new absolute writable JSON path in the engine's environment. Launch your normal server, send representative requests and quit cleanly. From this directory, run `python dispatch.py path/to/dispatch.json`. It needs only Python's standard library, works offline and omits unrelated free-text keys. It does not inject code or need administrator rights.

* `T6/k1` means width six using the partial-residency graph. `k0` denotes all-resident and `k2` denotes a different graph kind such as batch. The [counter definitions](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/include/strata/core/dispatch_stats.hpp#L1-L12) distinguish launch counts from notes recorded during capture.
* `window` gives the recorded PDL state for that scope. An unknown state indicates missing evidence. Mixed means conflicting notes across captures. `programmatic` and `ordinary` count recorded launch decisions within a PDL scope. The ordinary count includes fallbacks for unsupported kernels or non-kernel dependencies. They do not count every kernel replay.
* `eager` is a separate scope outside the verifier bins. The [DFlash2 implementation](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/dflash2.cpp#L1343-L1348) can use PDL there even with verifier PDL off. Do not attribute those counters to a specific verifier window or assume that the verifier override changes only one part of the engine.
