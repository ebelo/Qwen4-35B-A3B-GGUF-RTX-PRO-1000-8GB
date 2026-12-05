# Benchmark methodology

The comparison uses the same [synthetic warehouse-audit prompt](benchmarks/long-context-prompt.txt) and three planted codes. Each server applies its own chat template and tokenizer with thinking disabled. The two Qwen 4 profiles evaluate exactly 73,012 tokens. The Qwen 3.6 setup evaluates 73,000. Each runs alone on the same GPU with one slot at 98,304 context, temperature zero, prompt reuse disabled, and a cap of 64 generated tokens. Each generated 25 tokens. Retrieval succeeds when all three codes are present in the correct order.

The runner treats prompt truncation, a token-count mismatch during prefill, or a reported prefix-cache hit as an error. Prefill and decode rates are server timings. Request time is wall time around the completion call, excluding startup, templating, and tokenization. The Qwen 3.6 baseline uses the installed WSL b11515 96K service with locally composed Q4_K_M MTP weights, Q8 KV, a 2,048 batch, a 3,072 MiB dynamic expert cache, and two MTP draft tokens. These are results for the installed serving stacks, with one run per comparison row.

## Reproduce

Start the desired profile in a separate terminal, then run the client with Python 3. Use a distinct output label for each run. Restart between Qwen 4 profiles and run dependent GPU workloads sequentially.

```powershell
.\Benchmark.ps1 -Label qwen4-mtp
# Restart the server with .\Start-Model.ps1 -DraftTokens 0, then run:
.\Benchmark.ps1 -Label qwen4-no-mtp
```

To use a different Python executable, pass `-Python`. To measure the existing WSL Qwen 3.6 stack in WSL, run `python3 benchmark.py qwen36 11438` from this repo while the Qwen 3.6 96K service is healthy and Qwen 4 is stopped.

[The tuning record](benchmarks/tuning.json) contains the short profile comparisons and initial long verification run. [The comparison record](benchmarks/comparison-98k.json) contains prompt hashes, token counts, decoded answers, timings, and the draft acceptance counts for the three final runs. SGLang, vLLM, and TokenSpeed were outside this benchmark.

## Matched Strata and llama.cpp test

Windows-native Strata q4-lite 0.1.74 and llama.cpp b12973 ran separately on the same RTX PRO 1000 8 GB laptop, using the same verified Unsloth UD-IQ4_XS source shards, q4_0 K/V, and 98,304 context. Both engines used the same saved synthetic prompt and evaluated 73,012 uncached input tokens. Each result below is one retrieval run with 25 generated tokens. Both engines retrieved all three codes in the correct order.

| Profile | Prefill tok/s | Decode tok/s | Request time | Retrieval |
|---|---:|---:|---:|---|
| llama.cpp, no drafting | 319.0 | 14.6 | 230.6 s | 3/3 |
| Strata Pi, suffix lookup, 4096 prefill chunk | 742.1 | 18.1 | 99.9 s | 3/3 |
| Strata lookup, 2048 prefill chunk | 728.4 | 16.5 | 101.8 s | 3/3 |
| Strata LongPromptMtp, native neural MTP, 2048 prefill chunk | 948.1 | 20.7 | 78.3 s | 3/3 |

The llama.cpp baseline uses the previously selected static placement with four GPU expert layers and batch/microbatch 1024/512. Strata uses its automatic expert cache and its native pack from the same GGUF inputs. That pack retains the expert and embedding table bytes and rounds some smaller projections to BF16. The two q4_0 implementations differ, and the engine profiles use different drafting strategies. The speed figures describe the measured serving configurations. Repeat runs would be needed to isolate the effect of any one tuning change.

### Warm Pi tool calls

Each profile ran three isolated Pi sessions with around 10.5K tokens of synthetic context. Pi was asked to use its real read tool on a fixture and output the returned code. Success requires a successful tool call and the correct code in the final answer. Exact output additionally requires the code alone. Warm time is the median final assistant API turn among successful trials, measured by Pi after the tool result. It excludes earlier model turns and any repeated tool call. Reply lengths varied, so these latencies are workload observations with a small sample.

| Profile | Successful code | Exact output | Median successful warm reply |
|---|---:|---:|---:|
| llama.cpp | 2/3 | 1/3 | 1.06 s |
| Strata Pi | 3/3 | 2/3 | 0.90 s |
| Strata lookup 2048 | 3/3 | 2/3 | 1.09 s |
| Strata LongPromptMtp | 2/3 | 1/3 | 5.17 s |

The default Strata Pi profile had more successful tool trials and a shorter median warm reply in this sample. A separate live smoke test also succeeded, though an earlier attempt emitted raw tool syntax. The MTP profile was fastest for the full cold retrieval and showed more variable tool behavior.

[Strata setup and reproduction](strata/README.md) · [Raw results, including tuning screens and cache counts](benchmarks/strata-vs-llama-iq4-98k.json)
