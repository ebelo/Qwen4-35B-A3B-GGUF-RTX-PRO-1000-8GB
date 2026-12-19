# Unsloth UD-IQ3_XXS at 272K

Strata 0.2.34 with CUDA engine 0.1.84 and the same DFlash2 settings on the same 8 GB ThinkPad. The context was 278,528 tokens and the retrieval prompt contained 272,000 tokens.

| Metric | UD-IQ4_XS | UD-IQ3_XXS |
|---|---:|---:|
| Prefill, tok/s | 788.0 | 854.6 |
| First token, seconds | 345.4 | 318.5 |
| Decode, tok/s (25 tokens) | 47.9 | 52.1 |
| Ordered retrieval | 3/3 | 3/3 |
| Late correction, exact | Passed | Passed |

The IQ3 run used Unsloth revision 3260a77d6f04ad2a5b227b1915b6a1d148140fad. It shared the byte-identical n-gram shard with the previous profile. Both used the same prompt SHA-256. These single runs measure simple retrieval and correction. General quality and sustained decode require a broader benchmark.

The default launcher uses IQ3_XXS. Run with -Profile Pi272KIQ4 to select the previous DFlash2 profile after stopping the active server.

[IQ4 baseline](../2026-12-18/strata-084.json) · [IQ3 full retrieval](retrieval-strata-ud-iq3-272k.json) · [IQ3 follow-up results](strata-ud-iq3-272k.json) · [IQ3 short screen](retrieval-strata-ud-iq3-screen.json)
