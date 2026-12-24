# Qwen4-35B-A3B at 272K on the RTX PRO 1000 laptop

24 December 2026 · Windows · Strata release 0.2.41 · DFlash2 · NVIDIA 597.34 · 8 GB VRAM

**UD-IQ3_XXS is the launcher default.** It was fastest at reading the full prompt under comparable power and at completing a 512-token code response with the prompt cached. GSQ matched its accuracy on the checks here. IQ4 finished the shorter agent tasks slightly sooner.

## Closest power match

Each model ran twice in a fresh process, first IQ3, IQ4, GSQ, then GSQ, IQ4, IQ3. The second pass is the best comparison because all three GPU power limits averaged within 0.5 W of one another in each phase. The laptop stayed on AC and the Windows Balanced plan throughout. Firmware varied the GPU power limit automatically. The highest observed temperature was 63 °C. No thermal slowdown was recorded.

| Second pass | Prompt tok/s | Prompt draw / limit | First token | Code tok/s | Code draw / limit | Time for 512 code tokens¹ |
|---|---:|---:|---:|---:|---:|---:|
| Unsloth UD-IQ3_XXS | **1,345.2** | 37.15 / 37.44 W | **202.4 s** | **61.1** | 24.89 / 25.00 W | **11.96 s** |
| Unsloth UD-IQ4_XS | 1,316.0 | 36.75 / 36.94 W | 206.9 s | 55.5 | 23.92 / 25.25 W | 13.61 s |
| GSQ-RCO-IQ3_S | 1,318.4 | 37.22 / 37.42 W | 206.5 s | 58.2 | 25.01 / 25.03 W | 14.05 s |

¹ First-token latency is for a fresh 272,000-token prompt. The separate code request contained 272,081 tokens and reused 267,960–270,336 tokens, depending on the engine's checkpoints. The last column includes reading the remaining prompt and generating the response. Code generation speed excludes that initial delay. The task asked for a Python checkout module and cut output at 512 tokens for speed measurement. Correctness was evaluated separately.

## Repeatability

| First pass | Prompt tok/s | Prompt draw | Code tok/s | Code draw | Time for 512 code tokens | Peak VRAM over both runs |
|---|---:|---:|---:|---:|---:|---:|
| UD-IQ3_XXS | 1,132.6 | 30.80 W | 59.5 | 24.85 W | **12.29 s** | 6,962 MiB |
| UD-IQ4_XS | 1,175.1 | 32.41 W | **61.4** | 25.82 W | 12.73 s | 6,896 MiB |
| GSQ-RCO-IQ3_S | **1,313.1** | 36.95 W | 55.1 | 24.59 W | 14.57 s | 6,798 MiB |

GSQ had more power available for prompt processing in the first pass. Code throughput changed order between runs. The average end-to-end time for the cached code request was 12.13 s for IQ3, 13.17 s for IQ4 and 14.31 s for GSQ. Two runs provide limited evidence for small speed differences.

### Why IQ3 beat GSQ for this workload

Both runs used the same 272,081-token code prompt. IQ3 reused 270,336 tokens, leaving 1,745 to read. GSQ reused 267,960 and had to read 4,121. IQ3 averaged 3.66 s to the first code token and GSQ averaged 5.28 s. That explains about 1.62 s of the 2.18 s difference in total time. The cache advantage depends on where the prompt changes. GSQ finished the shorter Pi task about one second faster.

## Quality

| Model | Verification codes and late corrections | Shipment quantities | Strict short checks | Verified coding tasks | Mean Pi time | Mean OpenClaw time |
|---|---:|---:|---:|---:|---:|---:|
| UD-IQ3_XXS | 4/4 | 11/12 | 6/12 | 4/4 | 12.48 s | 26.53 s |
| UD-IQ4_XS | 4/4 | 11/12 | 5/12 | 4/4 | 11.37 s | 25.28 s |
| GSQ-RCO-IQ3_S | 4/4 | 11/12 | 6/12 | 4/4 | 11.44 s | 26.28 s |

- Both passes tested retrieval and changing the primary code at the end of the prompt. All six late corrections worked. In the second pass, four additional questions asked for three ordinary shipment quantities each, including three explicit quantity changes. All models applied every change. All missed shipment 02875, whose correct quantity was 743. IQ3 answered 541, IQ4 answered 454 and GSQ answered 294. One long document and some repeated records limit generalization.
- The six short questions ran twice with reasoning off. All models miscalculated a Python sum and added formatting to the requested raw operator and minified JSON. IQ4 also missed a sorting tie once. Treat raw model output as fallible. No model produced the required exact number-list prefix in a separate counting exercise, so that exercise is excluded from speed comparisons.
- Each model performed the same guided code repair twice in each of Pi 1.11.0 and OpenClaw 2026.12.18 in disposable workspaces. The harness checked the edited file, all 35 tests and an additional behavior invariant. These tasks used shorter prompts on the same 272K server. Times include client overhead and tool calls. The installed OpenClaw client was checked separately after deployment.
- All direct requests used temperature 0, seed 42 and thinking off. Outputs still varied across runs. These tests do not measure high-effort reasoning or broad coding ability.

## Tool calls per successful fix

| Model | Pi tool calls | Pi model requests | OpenClaw tool calls | OpenClaw model requests |
|---|---:|---:|---:|---:|
| UD-IQ3_XXS | 4 | 4 | 2 | 3 |
| UD-IQ4_XS | 4 | 4 | 2 | 3 |
| GSQ-RCO-IQ3_S | 4 | 5 | 2 | 3 |

The counts repeated in both passes. Pi execution events showed the same four calls every time. The first shell command reproduced the bug, then Pi read the file, edited it and ran the tests again. The first command failed as expected. The second passed. OpenClaw's tool summaries recorded one read and one edit with zero failures. External verification ran separately for both clients.

The [Pi instructions](../experts/prompt.txt) requested both test commands. The [OpenClaw instructions](../experts/oc.py) delegated tests to the harness. A model request can contain multiple tool calls or just a final answer. These guided trials do not establish which model uses fewer tools on an open-ended task.

## Configuration and verification

The Strata 0.2.41 release profile pins Windows Control and the Qwen4 Lite CUDA 13 engine at component version 0.1.93. SHA-256 checks passed for both archives, the engine executable (commit `887a6b2f5343`) and the DFlash2 pack. The server used Q4_0 KV, 16,384 resident tokens, automatic expert caching, a 4,096 prefill setting and DFlash2 with six draft tokens and a 0.35 confidence threshold. Windows Control raised the display reserve to 640 MiB for each model.

## Run the default or roll back

From the repository root, run `.\strata\Start-Strata.ps1` for IQ3. To switch to IQ4, stop the server and run `.\strata\Start-Strata.ps1 -Profile Pi272KIQ4`. Both use the 278,528-token profile. See the [Windows setup and rollback guide](../../strata/README.md#iq4-rollback). GSQ used a separately prepared native trunk, pack and Q8_0 n-gram table. It is a comparison model here.

## Reproduce the comparison

[Per-run results](results.json) include prompt hashes, power and temperature measurements, exact responses, and tool counts. The keys `iq3`, `iq4` and `gsq` identify the three rows above. Suffix `a` is the first pass and `b` the reverse pass.

Stop the server first. In Windows PowerShell, use a new output directory for every run. The [replay script](replay.py) reuses the [streaming benchmark](../sustained/run.py) and the [isolated server harness](../pdl/experiment.py). To include client trials, follow the [disposable WSL fixture setup](../experts/) and append `--fixture $fixture` with the absolute Linux fixture path. The agent benchmark can run shell commands. Keep local profiles, logs and transcripts private.

```powershell
.\strata\Start-Strata.ps1 -ValidateOnly
.\strata\Start-Strata.ps1 -Profile Pi272KIQ4 -ValidateOnly
$release = '.\strata\.data\release-0.2.41'
$python = "$release\control\python\python.exe"
$replay = '.\benchmarks\strata-0.2.41-272k\replay.py'
$out = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
& $python -B $replay "$release\pi-272k-iq3-dflash2.json" "$out\iq3-a"
& $python -B $replay "$release\pi-272k-dflash2.json" "$out\iq4-a"
# With a prepared GSQ profile, run it here and again with --second-pass.
& $python -B $replay "$release\pi-272k-dflash2.json" "$out\iq4-b" --second-pass
& $python -B $replay "$release\pi-272k-iq3-dflash2.json" "$out\iq3-b" --second-pass
```

The replay saves raw timings and GPU samples. For the published runs we also sampled AC status every two seconds and logged the enforced GPU limit with `nvidia-smi` every second. The draw averages use 500 ms samples, excluding the first three and last two samples of the cold request and the interval through 250 ms after the first code token on the cached request. Keep the power plan and background load consistent and compare the actual power readings before ranking models.
