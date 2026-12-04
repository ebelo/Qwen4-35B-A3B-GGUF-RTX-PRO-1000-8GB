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

[The tuning record](benchmarks/tuning.json) contains the short profile comparisons and initial long verification run. [The comparison record](benchmarks/comparison-98k.json) contains prompt hashes, token counts, decoded answers, timings, and the draft acceptance counts for the three final runs. SGLang, vLLM, TokenSpeed, and other runtimes were outside this benchmark.
