# Sustained Windows CUDA regression suite

[Issue #1](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/1) asks how performance changes beyond the [historical 25-token retrieval](../ud-iq3-272k/). The current series uses Strata 0.2.40, Control 0.1.92 and Windows CUDA 13 Qwen4 Lite engine 0.1.89. Keep the two series separate.

## Strata 0.2.41 follow-up

**0.2.41 passed the crash check with layer-major prefill enabled.** The new release arrived during the comparison, so both 72-request matrices below stayed on the original 0.2.40 stack. A separate [IQ3 validation](results/iq3-041/summary.md) used Control and CUDA engine 0.1.93 from [v0.2.41](https://github.com/Niko1221/Strata/releases/tag/v0.2.41) (engine build ID `887a6b2f5343+cuda13.0`) and the [new manifest](../../strata/artifacts-0.2.41.sha256). See the [CPU and GPU profile](../profile/) for separate diagnostic runs. The previous 0.2.34 measurement remains a historical reference. The baseline was updated before testing at the owner's request.

With 272,000 input tokens the new engine achieved 1,325.9 input tok/s and 79.7 output tok/s in a single 256-token counting request. The independent retrieval took 207.25 s to first content and decoded 25 tokens at 56.7 tok/s. Retrieval and correction passed. The correction reused 270,336 tokens and finished in 3.76 s. The six short answers scored 3/6 exact. All three fresh Pi fixes passed 35 tests and the invariant. They took 72.36, 22.02 and 22.32 seconds. The Pi runner labels have a historical `sustain-040` prefix and a distinct `iq3-041` suffix. This validation cannot establish a speedup across the full matrix.

For the four fixed-length checks, Windows reported **zero additional hard faults in the native engine**. See the [per-request snapshots](results/iq3-041/memory/) and [layer-major log](results/iq3-041/layer-major.txt). Reproduce using Windows x64 Python and `windows-memory.py` in place of `run.py`, with `--sizes 8192 272000 --lengths 256 --reps 1` and the 0.2.41 IQ3 config. This wrapper samples SYSTEM_PROCESS_INFORMATION.HardFaultCount for strata.exe before and after each request. It excludes startup. Ordinary soft page faults occurred. These observations apply to the four checks only. They cannot measure driver-internal VRAM migration or establish zero hard faults retrospectively for 0.2.40.

## 272K comparison on 23 December 2026

| Workload | UD-IQ3_XXS | UD-IQ4_XS |
|---|---:|---:|
| Cold prefill, 4,096 output budget, median tok/s | 1,131.0 | 1,391.4 |
| Cold time to first token, median s | 240.69 | 195.69 |
| Counting decode, cold median tok/s | 70.0 | 104.1 |
| Counting decode, warm median tok/s | 78.8 | 108.2 |
| Ordered retrieval, one cold request | 3/3 | 3/3 |
| Retrieval decode, 25 tokens, tok/s | 26.4 | 45.8 |
| Late correction, exact, total s | 10.01 | 7.54 |
| Short answers, exact | 3/6 | 3/6 |
| Verified Pi coding fixes | 2/3 | 3/3 |

**IQ4 was faster in this series and completed all three coding trials.** The size of the gain is uncertain. IQ3 ran first. Two of its 4,096-token cold decodes ran at about 25 W and all three IQ4 decodes at about 35 W. Comparing only the third IQ3 run (34.29 W) with the three IQ4 runs (34.48–34.61 W) narrows the gap to 94.6 versus 104.1 tok/s. That is one IQ3 observation at comparable power. The profile also changes the number of expert slots and the effective prefill chunk. Keep the existing default pending a controlled comparison on the replacement engine.

[IQ4 measurements and trial summaries](results/iq4/summary.md) · [Raw IQ4 data](results/iq4/)

The IQ4 engine selected 1,366 slots and a 3,328-token prefill chunk. Available physical memory stayed above 15,845 MiB, sampled VRAM reached 6,368 MiB and the engine working set reached 27,846 MiB. There was no OOM. System page-file usage ranged from 309 to 339 MiB. Its three Pi sessions took 28.09, 47.65 and 25.05 seconds. All three passed the independent suite and the pre-tool invariant. Both models miscalculated the Python expression. IQ4 supplied the right JSON and operator with extra formatting. Exact scoring counts those as failures. The 272K retrieval, cached correction, short checks and coding trials are separate tasks. The Pi fixture itself does not fill the 272K window.

One initial IQ4 272K/1,024 pair overlapped an accidental second server startup during launcher diagnostics. The cold request saw GPU use reach 7,861 MiB. Both measurements are [retained separately](results/excluded/iq4-interference/) and excluded. The pair was repeated after the Pi trials with the same first-pass prompt. The report checks that the replacement prefill was cold and the replay used the cache. [IQ3 pilot requests](results/excluded/) are also separate. One additional pilot was cancelled after the model refused the task.

### IQ3 details

[All 72 measurements, eight quality answers and three Pi trials](results/iq3/summary.md) · [Raw IQ3 data](results/iq3/)

With 272,000 input and 4,096 generated tokens, the three cold runs had a median of 1,131 input tok/s and 70.0 output tok/s. Every counting response matched the reference sequence up to the token limit. The third pass ran at higher GPU power and clocks. During cold decode, median sampled power moved from 24.88 and 24.90 W to 34.29 W and median SM clock rose from 1,080 to 1,702 MHz. Decode reached 94.6 tok/s on that pass. The table excludes the first second after the first token from these power and clock medians. This variation limits comparisons across runs.

The separate [retrieval](results/iq3/quality/retrieval.json) took 218.15 seconds to first token (1,248.1 input tok/s), returned all three codes and generated its 25 tokens at 26.4 tok/s. The [correction](results/iq3/quality/correction.json) was exact in 10.01 seconds with 264,704 cached tokens. Three of six short quality tasks passed. Python evaluation and the JSON transformation were incorrect. The operator repair returned the correct operator with Markdown formatting, which fails exact scoring.

Pi 1.11.0 produced two verified fixes in 29.92 and 32.78 seconds. One session repeated a search and timed out at 240 seconds with the regression unfixed. The first two patches passed 35 tests and the invariant check. The second session had a tool error despite the verified patch. These are repeated attempts at one bug.

The engine reduced prefill to 2,816 tokens and allocated 1,591 GPU expert slots. The stock pilot crashed. With the workaround the matrix completed without OOM, with at least 17,052 MiB available and no sampled software thermal slowdown. System page-file usage varied between 226 and 293 MiB. These samples cannot exclude individual page-ins.

## Reproduction

Start [one local server](../../strata/README.md) on GPU 0 with `-Release 0.2.40` using `Pi272K` for IQ3 or `Pi272KIQ4` for IQ4. Use the bundle's Python, which includes psutil, and a driver with nvidia-smi on PATH. Wait for readiness. Run the following in a second Windows PowerShell window from the repository root. Write each model's raw data to its own fresh directory.

```powershell
$release = (Resolve-Path strata/.data/release-0.2.40).Path
$python = Join-Path $release 'control/python/python.exe'
$config = Join-Path $release 'pi-272k-iq3-dflash2.json'
$dest = Join-Path $env:TEMP 'qwen4-iq3'
$env:PYTHONUTF8 = '1'
& $python -m unittest discover -s benchmarks/sustained
& $python benchmarks/sustained/run.py $config "$dest/matrix" --lengths 4096 256 1024
& $python benchmarks/sustained/quality.py $config "$dest/quality"
& $python benchmarks/sustained/report.py $dest
```

For IQ4 use `pi-272k-dflash2.json` and change the output directory. The benchmark client reads the port and engine log from the JSON. If running on a dedicated port, use the same edited copy of the config for both server and client. The laptop run uses Windows loopback port 18391. No other clients should use the server during the run.

- The full matrix has three passes over 8,192, 65,536, 131,072 and 272,000 input tokens. The last size matches the existing long retrieval. The configured limit is 278,528. Each output budget has its own uncached prefill and immediate identical warm replay. The server stays loaded. Cold means a cold prompt cache, with at most 32 template tokens reused. Warm requires at least 90% reported reuse.
- The input uses a unique batch identifier, shipment records from the [shared fixture](../long-context-prompt-272k.txt) and tokenizer-checked padding. The model prints consecutive shipment label numbers. This predictable workload measures sustained speculative throughput and can yield unusually high acceptance. It cannot estimate agent performance. The generation limit truncates this sequence by design.
- Sampling uses temperature zero, requested seed 42 and thinking off. The runner times the first nonempty content delta from the client and records native input, decode, draft and cache counters. Native decode includes the engine's own timing convention. Output includes raw text, the prompt SHA-256, event summaries and first-to-last content time.
- Results use median [minimum–maximum] per cell. Acceptance divides total accepted by total proposed drafts. New-input throughput on a warm replay can be dominated by overhead and is omitted from the table. Do not combine short EOS completions with fixed-length results. Completed pairs can be resumed. Move an incomplete pair to a separate audit directory and use a fresh server before retrying. Use `--sizes`, `--lengths` and `--reps` consistently on both runner and report. `--matrix-only` omits quality scoring.
- The quality suite measures retrieval, an explicit late correction, time arithmetic, Python evaluation, stable tie ordering, operator repair, JSON transformation and entailment. Scoring normalizes whitespace only. Run [Pi coding](../pi-coding/) separately with a fresh checkout per trial and `BENCH_PORT` set to the measured server. Validate the patch independently.

### Pi driver

In WSL, copy the [Pi fixture directory](../pi-coding) to a Linux directory, run its setup script, and set the agent model's contextWindow to 278528 in pi-agent/models.json. Keep the 8,192 per-call output limit. Install Pi with `npm install --prefix ~/qwen4-bench --save-exact @earendil-works/pi-coding-agent@1.11.0`. Supply the Linux paths in Windows PowerShell. Change the label for each new set of trials.

```powershell
& $python benchmarks/sustained/pi-trials.py $config "$dest/pi" /home/USER/pi-coding /home/USER/qwen4-bench/node_modules/.bin/pi --label iq3-040
& $python benchmarks/sustained/report.py $dest --pi-reps 3
```

The runner retains the original Pi events, patches and full pytest output locally. Published trial summaries omit the final free-form message and retain the final pytest status line, engine counters and samples. Use the same WSL distribution for fixture setup and execution. Override the default Ubuntu-24.04 with `--distro` if needed.

## Telemetry

Each sample records Unix seconds, available physical MiB, system page-file usage MiB, engine working set MiB, cumulative engine page faults, GPU memory MiB, GPU °C, watts, GPU utilization %, SM MHz, software power-cap flag and software thermal-slowdown flag. Sampling is approximately every 500 ms, including one pre-request reading. GPU values cover the whole device. CPU memory covers the native process and excludes the server wrapper. Sampled peaks can miss brief spikes. Page faults include soft faults, and system page-file usage includes other applications. Neither counter alone establishes engine paging. There is no CPU package temperature sensor in these measurements.

## Runtime provenance

[IQ3 profile](results/iq3/profile.json) · [IQ3 startup excerpts](results/iq3/startup.txt) · [Stock crash](results/iq3/failed-prefill.txt) · [IQ4 profile](results/iq4/profile.json) · [IQ4 startup excerpts](results/iq4/startup.txt)

The profiles replace local filesystem roots with `<DATA>` and `<LOG>`. Set them to the prepared data directory and a writable log directory. IQ3 received the workaround from the parent environment. The sanitized config expresses it in the profile as it is set on IQ4. For both, launch from the profile's Control directory using the bundled Python and a separate port.

```powershell
.\python\python.exe -u -m serve.server --engine strata --config PATH_TO_PROFILE --port 18391
```


- Control commit [715c2c3](https://github.com/Niko1221/Strata/commit/715c2c3b1d19d4b87b1a930e20a3286d25765d11), engine commit [eeafb7e](https://github.com/Niko1221/Strata/commit/eeafb7efee3c04d9770dccb5f8368bdc30bccd63), [pinned hashes](../../strata/artifacts-0.2.40.sha256), [profile generator](../../strata/prepare-dflash2.py). The Unsloth source revision is `3260a77d6f04ad2a5b227b1915b6a1d148140fad`. The RadixArk revision is `162f0a55c9d0649a91eaf7d4514df15f6c5c95c8`.
- Windows build 26300, Balanced plan on AC, Intel Core Ultra 7 265H, 16 cores and 16 logical processors, 66,507,580 KiB visible RAM, RTX PRO 1000 Blackwell Generation Laptop GPU with 8 GiB and 20 SMs, driver 597.34. The driver and system power plan are unchanged.
- Both profiles request q4_0 KV, 16,384 resident cells, a uniform expert profile, automatic expert cache, prefill chunk 4,096, reserve 512 MiB, DFlash2 Q4 weights and Q4 selector, spec 6, confidence 0.35, block-input tap and no fallback. Control raises the display reserve to 640 MiB and sets a conversation-cache minimum free space of 8,192 MiB. Engine-selected buffer sizes can differ.
- The initial stock 0.1.89 request failed at 8,192 input tokens before any decode. The engine reported a null expert address followed by a CUDA illegal access at PLE upload. The measured configuration disables layer-major prefill, as described in [upstream #10928](https://github.com/Niko1221/Strata/issues/10928). An early pilot asking for 3,000 Python rows produced a refusal and another pilot with an instruction appended to the archive stopped after 57 tokens. These exploratory requests are excluded from the fixed-length matrix. The final prompt states the label task before the delimited records and repeats it afterward.

## Additional comparisons

[Mia's ExLlamaV3 launcher](https://github.com/MiaAI-Lab/Qwen4-35B-NVIDIA-GPUs-one-click-install) checks available resources and reports time spent waiting separately from generation. Its [planner](https://github.com/MiaAI-Lab/Qwen4-35B-NVIDIA-GPUs-one-click-install/blob/main/tools/profiles.py) lists 10.15 GiB for the smallest stock text weights, already above this GPU's capacity. We retain the Strata GGUF runtime and loopback binding. The Windows launcher now includes read-only diagnostics. Timed requests are serialized to avoid queue contention.

- In [#4](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/4), include native MTP with the updated model head alongside DFlash2 and no drafting. Measure suffix reuse separately where the engine exposes it. Include the same Pi task and a less predictable output workload so high acceptance during counting cannot determine a winner.
- In [#7](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/7), include the engine's existing k8v4 mode as an accuracy and memory comparison alongside q4_0. It stores keys at eight bits and values at four. Record the actual KV allocations, full-prompt and correction accuracy, and any reduction in expert slots. This is separate from the NVFP4 feasibility investigation.
- Compare measured GPU clocks and power during each timing window. When a power shift separates the runs, use matched repeats before attributing a speed difference to a model or engine setting.
