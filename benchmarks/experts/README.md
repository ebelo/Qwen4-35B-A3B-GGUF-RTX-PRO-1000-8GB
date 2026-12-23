# Expert placement on an 8 GB RTX PRO 1000 laptop

[Issue #8](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/8) · [All counters](results.json) · [Long-context profile](../profile/) · [Draft settings](../draft/)

**Keep automatic placement.** A smaller adaptive cache is a useful option when display headroom matters. Setting `--expert-cache 1000` saved 474 MiB in both comparisons. The apparent speedup narrowed to about 1% in the reverse-order check. Static placement drove much more PCIe traffic and lost sustained decode throughput. No launcher or live client settings changed for this experiment.

## Coding results

Each server saw one local OpenClaw 2026.12.18 session, then one Pi 1.11.0 session in WSL, then a count workload. Both coding clients used clean copies of the [same regression fixture](../pi-coding/), thinking off, temperature zero and requested seed 42. Each got a hint identifying the affected branch. [OpenClaw](oc.py) had workspace-only read and edit tools. [Pi](prompt.txt) also had bash to reproduce and rerun the regression. Compare policies **within** each client. Session time includes client startup and tool use. The timer excludes model loading and the independent tests. The first delta is measured at the WSL relay from the first HTTP request to a streamed tool, reasoning or text delta.

| Policy | Agent | Requests | Prefill tok/s | Decode tok/s | First delta s | Session s | Tests |
|---|---|---:|---:|---:|---:|---:|---|
| Auto | OpenClaw | 3 | 1020.2 | 42.5 | 4.29 | 27.28 | 35/35 |
| Auto | Pi | 4 | 854.5 | 56.7 | 1.70 | 12.93 | 35/35 |
| Static | OpenClaw | 3 | 969.9 | 36.9 | 4.30 | 27.28 | 35/35 |
| Static | Pi | 4 | 847.5 | 42.5 | 1.64 | 15.04 | 35/35 |
| Fixed 1300 | OpenClaw | 3 | 975.9 | 41.7 | 4.57 | 27.53 | 35/35 |
| Fixed 1300 | Pi | 4 | 853.5 | 48.2 | 1.56 | 13.19 | 35/35 |
| No fetch | OpenClaw | 3 | 990.5 | 42.7 | 4.27 | 25.78 | 35/35 |
| No fetch | Pi | 4 | 880.4 | 43.9 | 1.49 | 13.56 | 35/35 |
| Fixed 1000 | OpenClaw | 3 | 936.8 | 49.1 | 4.64 | 26.53 | 35/35 |
| Fixed 1000 | Pi | 4 | 897.3 | 62.5 | 1.54 | 11.45 | 35/35 |

All ten guided diagnostic sessions exited successfully. Each passed the 35-test suite and the separate check that plain text before the first tool call stays invalid. Passing patches differed. In this group only OpenClaw with the 1,000 budget explicitly checked that the last tool succeeded. The other patches checked whether any tool had been called. This suite does not distinguish those behaviors after a failed tool.

The pilot used less guidance. OpenClaw repeatedly searched for missing files and was stopped at request 27. Pi kept reading smaller slices and the repeat guard ended it after 25 requests. Both left one failed test. We excluded that pilot from the paired comparison and reran automatic placement under the same prompts and limits as every other arm. The final guard stops OpenClaw at nine streamed replies or 150 s and Pi above 12 tool calls or at eight identical consecutive calls. Shorter sessions can simply reflect shorter patches or explanations. This single regression exercise cannot establish general model quality.

## Expert routing, transfers and overlap

| Policy | Agent | VRAM % of all | Hits / misses / direct | RX / TX GB | Host / GPU wait ms per window |
|---|---|---:|---:|---:|---:|
| Auto | OpenClaw | 63.32 | 117716 / 36980 / 31224 | 93.5 / 15.4 | 11.88 / 3.87 |
| Auto | Pi | 62.79 | 134210 / 53722 / 25828 | 77.2 / 11.7 | 12.40 / 2.11 |
| Static | OpenClaw | 15.95 | 24251 / 62750 / 64999 | 173.2 / 25.9 | 23.63 / 12.41 |
| Static | Pi | 15.71 | 32380 / 35767 / 137933 | 226.3 / 38.0 | 8.47 / 0.95 |
| Fixed 1300 | OpenClaw | 62.56 | 101297 / 16603 / 44020 | 128.6 / 19.9 | 8.02 / 4.19 |
| Fixed 1300 | Pi | 63 | 118550 / 3663 / 65947 | 161.6 / 27.0 | 1.17 / 0.34 |
| No fetch | OpenClaw | 59.26 | 79840 / 27662 / 27218 | 108.8 / 17.8 | 14.65 / 7.71 |
| No fetch | Pi | 58.08 | 109845 / 4350 / 74925 | 167.2 / 29.4 | 1.10 / 0.29 |
| Fixed 1000 | OpenClaw | 56.91 | 93611 / 49543 / 21326 | 109.3 / 10.7 | 14.93 / 4.96 |
| Fixed 1000 | Pi | 57.54 | 113789 / 64954 / 19017 | 59.4 / 8.9 | 14.85 / 2.55 |

`--dump-routing` records eight IDs for each token-layer through the pool, including prompt-tail and speculative work. Counts are for (layer, expert) pairs out of 10,240. The raw route trace and the engine's decode counters cover different intervals. The table uses the decode counters for VRAM, misses and direct reads. Strata's displayed hit rate excludes the direct GPU reads from its denominator. We divide hits by **all** routed entries. Misses here are the remaining CPU-side lookups. See [the counter definitions](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/program/generate.cpp#L36268-L36281).

With automatic placement the most frequent 1,591 pairs covered 63.7% of the OpenClaw trace and 62.3% of Pi in hindsight. Freezing the OpenClaw ranking for Pi would cover only 56.0% of Pi's trace, even on this related task. That is an offline frequency calculation with no capacity constraints by layer. It provides little reason to implement another static ranking. The default already admits frequently selected misses. We also measured the existing adaptive policy with fetch admission disabled.

RX and TX are approximate device-wide GB integrated from NVML PCIe throughput samples around each trial, including prefill and client overhead. They include traffic other than expert weights. For the count prompt the engine also reports streamed expert payload separately. The two times in the last column are the host expert dispatch interval and the GPU's exposed waitCPU interval, weighted by their own window counts. The timers overlap and have different boundaries including graph warmup. Do not add them or infer a precise overlap percentage. OpenClaw with static placement spent 12.41 ms of a 69.31 ms GPU window waiting for CPU work, versus 3.87 of 54.08 ms with auto. Static Pi had a short CPU wait because many routes went directly over PCIe.

## Sustained count and memory

| Policy | Slots | Cold prefill tok/s | Cold / warm decode tok/s | Cold / warm TTFT s | Cold W | Peak VRAM / RSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| Auto | 1591 | 1402.4 | 88.9 / 87.8 | 5.905 / 0.092 | 24.9 | 6824 / 19624 |
| Static | 1591 | 1511.3 | 67.9 / skipped | 5.498 / skipped | 24.9 | 6824 / 19551 |
| Fixed 1300 | 1600 | 1477.1 | 110.7 / 111.6 | 5.616 / 0.121 | 34.7 | 6838 / 19619 |
| No fetch | 1591 | 1530 | 108.5 / 113.3 | 5.404 / 0.128 | 35.9 | 6824 / 19619 |
| Fixed 1000 | 1231 | 1483.1 | 90.6 / 89.5 | 5.577 / 0.090 | 25.0 | 6350 / 19619 |

Peak device usage and engine working set are sampled across the three workloads after startup. Fixed 1000 left 1,312 MiB free at load versus 838 for auto and cut sampled peak VRAM by 474 MiB. The cold count prefill streamed 11,842.5 MB of expert weights versus 11,401.4 MB for auto. In the diagnostic screen available host RAM stayed above 24,000 MiB. Page file use was unchanged across each trial's endpoints. There were seven process hard faults in auto OpenClaw and one in nofetch Pi, zero elsewhere. These can include file-backed pages. No OOM occurred. These samples cannot rule out driver memory migration.

The two fastest counts ran at 34.7 and 35.9 W versus 24.9 W for auto. The nofetch OpenClaw run produced 275 tokens versus 353 for auto. Its shorter wall time accompanied nearly equal decode speed. Do not attribute the high counting speeds to cache changes alone.

The count workload has 8,192 actual prompt tokens and 1,024 output tokens per request. Warm replay reuses 8,187 prompt tokens. The static arm fell to 67.7 tok/s after 628 generated tokens versus 88.9 for auto. We skipped its replay. No full 272K prefill was repeated for this placement screen. All arms allocated 278,528 tokens with 16,384 resident Q4_0 cells per QSA layer and DFlash2 Q4 width 6, confidence 0.35. The [separate KV tests](../kv/) exercise 272,000 actual tokens.

## Reverse-order check

We repeated only the two leading configurations in reverse order, without routing dumps or timing flags. Both clients completed both fixes, passed 35 tests and preserved the pre-tool behavior. The four trials recorded zero process hard faults and no net increase in page file use. [Replication counters](replication.json)

| Agent | Policy | Session s | Decode tok/s | Output tokens | First delta s | Peak VRAM MiB |
|---|---|---:|---:|---:|---:|---:|
| OpenClaw | Fixed 1000 | 25.53 | 41.4 | 273 | 4.56 | 5,884 |
| OpenClaw | Auto | 25.78 | 40.6 | 274 | 4.43 | 6,358 |
| Pi | Fixed 1000 | 13.63 | 46.5 | 423 | 1.81 | 5,884 |
| Pi | Auto | 13.80 | 48.1 | 451 | 1.57 | 6,358 |

Pi generated 28 fewer tokens on the smaller cache. Its decode rate was lower and first response later. Given the different response lengths, power variation and single repeat, these data support the memory saving only.

## Reproduction

Windows 11, Intel Core Ultra 7 265H, 64 GB RAM, driver 597.34, Strata 0.2.41 with CUDA engine 0.1.93 and Unsloth UD-IQ3_XXS. All arms use the same uniform initial profile, automatic PLE handling and the same three timing diagnostics. Each uses one fresh engine. The automatic and static arms both allocated 1,591 slots. Static sets `--adapt-every 0 --adapt-swaps 0`. Fixed budgets keep adaptation on. [Native cache budgets](https://github.com/Niko1221/Strata/blob/b931c30634583e5db46bb8ef95433b13d588c249/engine/src/program/generate.cpp#L1809-L1812) count largest-expert equivalents, so always check the reported slot count. The nofetch arm sets `STRATA_ADAPT_FETCH=0` and retains ordinary adaptive swaps.

In WSL Ubuntu 24.04 with Node, npm, Python, pytest, Git and Windows interop, start in this directory. Use a disposable user environment for agent benchmarks because Pi can issue shell commands. The setup verifies the fixture commit before running it.

```bash
root=$(mktemp -d)
npm install --prefix "$root" @earendil-works/pi-coding-agent@1.11.0 openclaw@2026.12.18
bash setup.sh "$root/work"
printf '%s\n' "$root/work"
```

From Windows in this directory use the printed Linux path as `$fixture`, a [prepared Strata config](../sustained/), the matching control Python and empty private directories for $out and $repeat. Leave Windows loopback port 18391 and WSL port 18111 free.

```powershell
& $python -B compare.py $config $out $fixture auto static fixed1300 nofetch fixed1000
& $python -B report.py "$out/auto" "$out/static" "$out/fixed1300" "$out/nofetch" "$out/fixed1000"
& $python -B compare.py $config $repeat $fixture --clean fixed1000 auto
& $python -B report.py "$repeat/fixed1000" "$repeat/auto"
```

To skip a clearly slow count replay, create an empty file named `stop-after-cold` inside that arm's `count/speed` folder while the cold request is running. The report writes results.json and replication.json locally. Keep raw configs, sessions, route dumps and process logs private.
