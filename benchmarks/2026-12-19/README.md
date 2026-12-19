# Strata model comparison at 272K · 19 December 2026

These are single cold retrieval runs on the RTX PRO 1000 8 GB laptop. Each used the same [272,000-token prompt](../long-context-prompt-272k.txt) with 278,528 tokens of configured context. The prompt hashes and 25-token answers match across all five runs. Each answer returned all three markers in order.

| Qwen4-35B-A3B profile | Strata / CUDA engine | Prefill (tok/s) | First token (s) | Decode (tok/s) | Total (s) | Retrieval |
|---|---|---:|---:|---:|---:|---:|
| [Compact v3 baseline](../compact-v3-dflash2-272k.json) | 0.2.30 / 0.1.79 | 651.3 | 417.91 | 18.7 | 419.19 | 3/3 |
| [Compact v3 retest](compact-v3-084-272k.json) | 0.2.34 / 0.1.84 | 740.3 | 367.64 | 22.0 | 368.73 | 3/3 |
| [UD-IQ4_XS reference](../2026-12-18/strata-084.json) | 0.2.34 / 0.1.84 | 788.0 | 345.39 | 47.9 | 345.88 | 3/3 |
| [UD-IQ3_XXS](ud-iq3-xxs-272k.json) | 0.2.34 / 0.1.84 | 854.6 | 318.45 | 52.1 | 318.92 | 3/3 |
| [GSQ-RCO-IQ3_XXS](gsq-rco-iq3-xxs-272k.json) | 0.2.34 / 0.1.84 | 1171.1 | 232.45 | 59.2 | 232.84 | 3/3 |

Compact v3 finished 50.5 seconds sooner on the newer engine, with 13.7% faster prefill. On 0.2.34, the UD-IQ4_XS reference still finished 22.9 seconds ahead of Compact v3. Relative to UD-IQ4_XS, UD-IQ3_XXS saved 27.0 seconds and GSQ-RCO-IQ3_XXS saved 113.0 seconds.

The repository now defaults to UD-IQ3_XXS. The [default profile notes](../ud-iq3-272k/) document the switch from UD-IQ4_XS. GSQ-RCO-IQ3_XXS was the fastest tested profile.

The runs used DFlash2, a 4,096-token prefill chunk, `q4_0` KV, and 16,384 GPU-resident KV cells. The profiles use different model packs, expert profiles, and memory settings. The results compare those profiles as run. The first-token and total times describe this cold request, and decode measures its 25-token answer. During the Compact retest the OpenClaw gateway briefly restarted. No active agent lock was observed when checked. The gateway was then stopped and autostart disabled.

## XXS screening at 11,266 tokens

| Profile on Strata 0.2.34 | Prefill (tok/s) | Decode (tok/s) | Total (s) | Retrieval |
|---|---:|---:|---:|---:|
| [UD-IQ3_XXS](ud-iq3-xxs-screen.json) | 996.6 | 98.6 | 11.59 | 3/3 |
| [GSQ-RCO-IQ3_XXS](gsq-rco-iq3-xxs-screen.json) | 1346.6 | 98.4 | 8.66 | 3/3 |

## Pi 1.10.0 coding comparison

**We kept UD-IQ3_XXS as the default for Pi.** It was the only profile to produce a verified fix on the long-context scoring task. GSQ-RCO-IQ3_XXS passed both short trials and remains an option for shorter work. The earlier retrieval lead did not consistently reproduce. A later cold 272K GSQ-RCO run took 357.33 s and its exact cached correction passed in 15.86 s with 263,900 cached tokens.

| Fixture | UD-IQ3_XXS | GSQ-RCO-IQ3_XXS |
|---|---|---|
| Short ReAct regression | 1/2 verified. 23.10 s pass, 240.01 s timeout | 2/2 verified. 73.51 s and 37.37 s passes |
| Long-context scoring regression | 1/1 verified. 530.19 s, all 35 tests passed | 0/1 verified. 417.91 s, regression still failing |

Times are full Pi session durations and include tool calls. Verification ran the full test suite independently and checked that only production files changed and that the pre-tool invariant held. Each model used the same starting commit per fixture, with thinking off, temperature zero, and a requested seed of 42. Strata 0.2.34 ran one model at a time with OpenClaw stopped. GSQ-RCO ran first, then UD. With two short trials and one long trial per profile, these results support a local default choice for long-context coding but provide limited evidence about general coding reliability.

The later UD run included Windows thermal-zone and GPU telemetry. HWiNFO did not produce a CPU package log. The measured Windows thermal zone ranged from about 73 to 82 °C. GPU power limiting was reported frequently, while GPU thermal slowdown was not reported in the recorded samples. CPU throttling and the effect of run order on speed remain unverified.

[Six Pi trial summaries](pi-1.10-model-comparison.json) · [Short coding fixture and scoring](../pi-coding/)
