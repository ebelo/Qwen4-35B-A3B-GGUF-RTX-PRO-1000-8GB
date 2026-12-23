# DFlash2 window and confidence sweep

[Issue #4](https://github.com/ebelo/Qwen4-35B-A3B-GGUF-RTX-PRO-1000-8GB/issues/4) · [CPU and GPU profile](../profile/) · [Long-context baseline](../sustained/results/iq3-041/summary.md)

**Retain DFlash2, width 6, confidence 0.35.** This was the fastest setting on both fixed-length generation tasks. Other settings had lower latency for individual repeats or finished a single Pi run sooner. None demonstrated a reliable improvement across code quality, throughput and completion. No launcher, Pi or OpenClaw change is warranted. Returning to the [stock launcher](../../strata/Start-Strata.ps1) restores the baseline if experimenting in a separate process.

### Results on the same IQ3_XXS target

Each speed cell shows first / repeated prompt generation in tok/s. The latency measures time to first content on the repeat. Pi speed divides total generated tokens by total generation time, excluding prefill and tool time. Session time includes the tools. Each row represents one screen, with one Pi trial and six short answer checks. Open any profile to see its timings, prompt and output hashes, acceptance histograms, short answers and aggregate Pi data.

| Draft | Count | Python | Warm ms, count / Python | Exact | Pi tok/s | Pi seconds |
|---|---:|---:|---:|---:|---:|---:|
| [6 at 0.35](stock.json) | 91.8 / 89.3 | 67.7 / 69.9 | 91 / 85 | 3/6 | 48.5 | 23.0 |
| [4 at 0.35](w4.json) | 71.2 / 70.2 | 59.9 / 61.0 | 98 / 79 | 3/6 | 49.3 | 20.5 |
| [6 at 0.15](low.json) | 89.2 / 88.7 | 66.9 / 65.9 | 86 / 77 | 3/6 | 48.1 | 20.9 |
| [6 at 0.60](high.json) | 88.9 / 88.0 | 67.6 / 65.5 | 92 / 67 | 3/6 | 49.8 | 21.7 |
| [8 at 0.35](w8.json) | 77.4 / 77.3 | 60.4 / 59.5 | 95 / 65 | 2/6 | 69.4 during loop | stopped at 88.9 |
| [Native MTP, 4](mtp.json) | 68.9 / 67.6 | 57.3 / 53.8 | 82 / 67 | 3/6 | 57.0 | 39.7 |
| [No draft](none.json) | 32.9 / 32.0 | 32.8 / 33.0 | 108 / 93 | 3/6 | 31.6 | guard stopped at 35.0 |

Stock, width four, both alternative confidence settings and MTP all completed Pi with 35/35 tests passing. The no-draft trial stopped on the new repeat guard and failed one test. Its recorded 646 timed Pi rounds were all width one with zero proposals. Width eight and no draft are excluded from the clean Pi completion comparison.

Stock accepted 852/855 proposals while counting, 380/538 on the first Python request and 390/706 in Pi. In the 220 traced Pi rounds there were 64 zero-accept rounds and 25 rounds with five accepted. The Python request emitted 3.88 tokens per verification, with 53.71 ms spent verifying and 3.28 ms drafting per window. Width eight emitted 4.27 per check but verification rose to 66.94 ms. At confidence 0.60 the corresponding values were 3.51 and 48.31 ms. Per-round histograms cover timed rounds, excluding the initial window. The Python example is a speed workload truncated at 512 tokens. The Pi fixture tests executable code separately.

**An edit can pass while its agent loops.** Width eight passed the fixture after 17.64 s but made 51 identical consecutive tool calls. We manually terminated that isolated Pi process group (exit −15). External verification still reported 35 passing tests. Exclude that session from successful completions. Its high decode speed includes repeated text. The [fixture](../pi-coding/) now separates completion from verified edits and stops after eight consecutive identical calls. The guard was added after the width-eight trial. Earlier results have a null loop-guard field. The MTP and no-draft trials used the guard.

### Conditions and limits

* Native Windows Strata 0.2.41, Control and CUDA 0.1.93, NVIDIA RTX PRO 1000 Blackwell Laptop 8 GB. Each fresh engine had a 278,528-token allocation, 16,384 resident positions, Q4_0 KV, automatic expert cache and the same UD-IQ3_XXS trunk. Inputs are 8,192 tokens for the 1,024-token count and 126 tokens for Python. Seed 42, temperature zero and thinking disabled. Neither input fills the allocation. The previous [272,000-token test](../profile/) measured stock with a different diagnostic setup. Lower-performing candidates were screened out before repeating that long pass.
* Window sizes 4, 6 and 8 denote requested DFlash2 spec sizes. The trace header records the request. Suffix lookup can extend short windows and is included in acceptance figures. The engine's automatic 8 GB cap is six, so the width-eight run explicitly passed `--draft-cap 8`. Other DFlash2 options stayed at launcher values. Native MTP used the current first shard's block 40 with native Q4_K experts and the English draft vocabulary. Both controls disabled suffix lookup. The no-draft control uses the native pack's minimum legal `--spec 2`, with no MTP folder or DFlash2 options. Check the actual width histogram and zero draft counts before interpreting that row.
* Individual Pi tasks took different trajectories. For example, width four generated 548 tokens versus stock's 620. MTP generated 1,620. Six short exact-match checks penalize extra markup. They are too few to infer broad quality differences. Stock remains a tradeoff on the observed frontier because no other point matches its two fixed-output speeds. This is a screening decision, without evidence of a statistically significant ranking for small differences.

### Reproduce

Use the [sustained preparation](../sustained/) and the isolated [Pi coding fixture](../pi-coding/) under WSL. Use an unused private directory outside Git. The Windows engine logs and speculative trace may include token IDs, local paths and tool content. Share only reviewed summaries. Run these commands from this directory with the packaged Control Python. The last two input paths for the benchmark are Linux paths. Use a fresh trial label on each run.

```powershell
& $python "$control/tools/qwen4_mtp_rt.py" --gguf $firstShard --out "$work/mtp-rt" --experts native
Copy-Item "$control/data/draft_vocab_en.bin" "$work/mtp-rt/draft_vocab.bin"
& $python -B sweep.py $config $work $fixture $pi $label stock w4 low high w8 mtp none
& $python -B report.py "$work/stock" "$work/w4" "$work/low" "$work/high" "$work/w8" "$work/mtp" "$work/none"
```
