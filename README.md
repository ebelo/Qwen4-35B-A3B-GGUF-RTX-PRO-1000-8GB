# Qwen4-35B-A3B on the RTX PRO 1000 8 GB

Native Windows CUDA profiles for Qwen 4 at 98,304 context on an Intel Core Ultra 7 265H laptop with 64 GB RAM and an RTX PRO 1000 Blackwell laptop GPU. The repository contains setup scripts, synthetic benchmark inputs, and measured results.

## Quick start with Strata

Follow the [Strata q4-lite setup](strata/README.md) to download the Strata runtime and IQ4_XS weights, prepare the model, and launch the Pi or Long Prompt MTP profile. **Running Strata does not require llama.cpp.**

In the [matched IQ4_XS benchmark](BENCHMARKS.md#matched-strata-and-llamacpp-test), Strata completed the saved retrieval prompt in 99.9 seconds with the Pi profile and 78.3 seconds with the Long Prompt MTP profile. The Pi profile had higher tool-call success in the small trial.

## Optional llama.cpp setup

Use the [llama.cpp setup](LLAMACPP.md) to run the original Q4_K_M profile or follow the [matched benchmark instructions](strata/README.md#reproduce-the-matched-comparison) to reproduce its IQ4_XS baseline.

## Earlier llama.cpp results at 98,304 context

| Setup | Input tokens | Prefill tok/s | Decode tok/s | Request time | Retrieval |
|---|---:|---:|---:|---:|---|
| Qwen 4 Windows, MTP on | 73,012 | 236.9 | 23.6 | 309.2 s | 3/3 in order |
| Qwen 4 Windows, MTP off | 73,012 | 317.1 | 14.7 | 231.9 s | 3/3 in order |
| Qwen 3.6 existing WSL 96K, MTP on | 73,000 | 331.5 | 24.9 | 221.2 s | 3/3 in order |

On this one uncached prompt, MTP raised Qwen 4's decode rate by about 61% and increased total request time by 77 seconds. A separate Pi smoke test exercised one tool call and showed 966 cached tokens on the follow-up. The warm-cache MTP speedup remains unmeasured. See [benchmark methodology](BENCHMARKS.md), [raw results](benchmarks/comparison-98k.json), and [Pi setup](pi/README.md).

Related laptop profiles are available for [Qwen 3.6](https://github.com/ebelo/Qwen3.6-35B-A3B-GGUF-RTX-PRO-1000-8GB), [LFM2.5](https://github.com/ebelo/LFM2.5-24B-A2B-GGUF-RTX-PRO-1000-8GB), and [Gemma 4](https://github.com/ebelo/Gemma-4-26B-A4B-GGUF-RTX-PRO-1000-8GB).
