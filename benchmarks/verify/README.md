# DFlash2 synchronization on a partially resident Qwen4

**Decision for [#5](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/5) — keep the shipping verifier.** The explicit device-to-host copies consumed 0.0104% of the captured interval. Removing every part of the two host synchronizations outside recorded GPU work would recover at most 0.318% of that interval under otherwise unchanged scheduling. Neither figure supports a device-side rewrite. These are bounds on the measured operations, not on other algorithms or savings inside running GPU kernels.

## Where the host waits

The [existing 8K Nsight capture](../profile/) has 29 complete width-six windows, spanning 2,027.717 ms of sustained counting. Each has a verify graph launch, stream synchronization, commit graph launch, draft graph launch and another synchronization on the same issuing thread. The [analysis](waits.py) associates each call with that sequence and intersects it with the union of device kernels and explicit copies across streams. No extra profiler injection was needed. The [native 272K profile](../profile/native.json) supplies the long-context timing comparison, without claiming identical synchronization costs.

| Host call after | Calls | Host ms | Concurrent GPU ms | Outside GPU ms | Outside per window |
|---|---:|---:|---:|---:|---:|
| Verify | 29 | 155.518 | 152.402 | 3.116 | 107 µs |
| Draft | 29 | 99.194 | 95.867 | 3.327 | 115 µs |

[Measured counters](waits.json) show 400,896 bytes of explicit readback across 58 transfers in 0.211 ms. Every pair was in the draft graph. The 12,288 and 1,536 bytes exactly match the [ring log's codes and scales](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/dflash2.cpp#L1148-L1154) for six rows of width 2,048. Strata also logged rebuilding 1,006 context rows in 4.6 ms from that log on replay. This is size and execution-path evidence. The trace cannot identify the source pointer, or measure all mapped traffic. The copies overlap other work and must not be added to the uncovered waits.

## Active path and correctness constraints

* The low-memory [partial-residency graphs](../pdl/) involve host experts. The [Q4-specific conditional loop](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/q4lite/q4_dflash2_bw.cu#L1846) requires non-streaming execution and no PLE. The [tree and index readbacks](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/q4lite/q4_dflash2_bw.cu#L2005-L2134) cited in the issue have different sizes. This trace does not establish an active tree readback bottleneck.
* The core drafter [uses mapped output](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/dflash2.cpp#L661-L669) for picks and probabilities. [Completion](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/dflash2.cpp#L2872-L2885) synchronizes before host consumption. [Verification](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/core/verify.cpp#L7185-L7194) checks synchronization, stale handoffs and residency. Device-resident accepted lengths alone would still leave host routing, PLE lookup, streaming and cache ownership on the critical path.
* A future conditional graph would need the next draft and KV positions to follow only the accepted prefix plus replacement token. It must preserve [masking, tree commit, rollback and EOS](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/program/generate.cpp#L34897-L35209), cancellation, random sampling state, and checkpoint replay. A device-only index cache has no demonstrated target here. A new path would require separate parity checks for nonzero temperature, tree rejection, concurrent cancellation and resumed conversations before adoption.

## Existing controls and parity

[Stock](../draft/stock.json) and [no draft](../draft/none.json) used the same inputs. Stock count decode was 91.8 / 89.3 tok/s cold / cached versus 32.9 / 32.0. Python was 67.7 / 69.9 versus 32.8 / 33.0. The warm count response began after 91 versus 108 ms. Peak device use across those speed samples was 6,810 versus 6,402 MiB. Both count hashes matched. The Python outputs differed and five of six short answers were identical. Each scored 3/6 exact. These controls compare the full cost and benefit of drafting, without attributing the difference to synchronization.

[Trace consistency checks](parity.json) on the stock profile covered 609 timed rounds across ten requests, including 112 rejected proposals with a different replacement, three suffix rounds, two cached prefixes, four length stops and six EOS stops. All 3,094 recorded content IDs matched the streamed replies after excluding the untraced initial token and terminal EOS. Position increments and acceptance totals also matched. This validates those greedy runs only. No prototype was introduced, so there is no new sampler or engine binary to roll back. Keep the existing [launcher](../../strata/Start-Strata.ps1).

Run `python waits.py <existing-export.sqlite>` and, with Control Python, `python parity.py <private-sweep-folder>/stock` from this directory. Use normal assertion-enabled Python. Keep original traces local. See the [profile limitations](../profile/) before collecting new data.
