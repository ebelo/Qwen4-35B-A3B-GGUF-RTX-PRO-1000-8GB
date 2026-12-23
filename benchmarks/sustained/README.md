# Sustained Windows CUDA regression suite

[Issue #1](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/1) asks how performance changes beyond the [historical 25-token retrieval](../ud-iq3-272k/). The current series uses Strata 0.2.40, Control 0.1.92 and Windows CUDA 13 Qwen4 Lite engine 0.1.89. Keep the two series separate.

## Reproduction

Start [one local server](../../strata/README.md) on GPU 0 using `Pi272K` for IQ3 or `Pi272KIQ4` for IQ4. Use the bundle's Python, which includes psutil, and a driver with nvidia-smi on PATH. Wait for readiness. Run the following in a second Windows PowerShell window from the repository root. Write each model's raw data to its own fresh directory.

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

## Telemetry

Each sample records Unix seconds, available physical MiB, system page-file usage MiB, engine working set MiB, cumulative engine page faults, GPU memory MiB, GPU °C, watts, GPU utilization %, SM MHz, software power-cap flag and software thermal-slowdown flag. Sampling is approximately every 500 ms, including one pre-request reading. GPU values cover the whole device. CPU memory covers the native process and excludes the server wrapper. Sampled peaks can miss brief spikes. Page faults include soft faults, and system page-file usage includes other applications. Neither counter alone establishes engine paging. There is no CPU package temperature sensor in these measurements.

## Runtime provenance

- Control commit [715c2c3](https://github.com/Niko1221/Strata/commit/715c2c3b1d19d4b87b1a930e20a3286d25765d11), engine commit [eeafb7e](https://github.com/Niko1221/Strata/commit/eeafb7efee3c04d9770dccb5f8368bdc30bccd63), [pinned hashes](../../strata/artifacts-0.2.40.sha256), [profile generator](../../strata/prepare-dflash2.py). The Unsloth source revision is `3260a77d6f04ad2a5b227b1915b6a1d148140fad`. The RadixArk revision is `162f0a55c9d0649a91eaf7d4514df15f6c5c95c8`.
- Windows build 26300, Balanced plan on AC, Intel Core Ultra 7 265H, 16 cores and 16 logical processors, 66,507,580 KiB visible RAM, RTX PRO 1000 Blackwell Generation Laptop GPU with 8 GiB and 20 SMs, driver 597.34. The driver and system power plan are unchanged.
- Both profiles request q4_0 KV, 16,384 resident cells, a uniform expert profile, automatic expert cache, prefill chunk 4,096, reserve 512 MiB, DFlash2 Q4 weights and Q4 selector, spec 6, confidence 0.35, block-input tap and no fallback. Control raises the display reserve to 640 MiB and sets a conversation-cache minimum free space of 8,192 MiB. Engine-selected buffer sizes can differ.
- The initial stock 0.1.89 request failed at 8,192 input tokens before any decode. The engine reported a null expert address followed by a CUDA illegal access at PLE upload. The measured configuration disables layer-major prefill, as described in [upstream #10928](https://github.com/Niko1221/Strata/issues/10928). An early pilot asking for 3,000 Python rows produced a refusal and another pilot with an instruction appended to the archive stopped after 57 tokens. These exploratory requests are excluded from the fixed-length matrix. The final prompt states the label task before the delimited records and repeats it afterward.
