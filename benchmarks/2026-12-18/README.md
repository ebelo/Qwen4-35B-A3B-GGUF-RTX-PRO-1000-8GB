# Qwen4 at 272K · 18 December 2026

Pi 1.10.0 now uses [Strata 0.2.34](https://github.com/Niko1221/Strata/releases/tag/v0.2.34), CUDA engine and Control 0.1.84. Compared with the previously deployed 0.1.77, the first answer started 18.1 seconds earlier. The cached correction was fastest on llama.cpp.

| Single run per profile | [Strata 0.1.77](strata-077.json) | [Strata 0.1.84](strata-084.json) | [llama.cpp b13408 CUDA 13.5](llama-b13408.json) |
|---|---:|---:|---:|
| Uncached prefill, tok/s | 748.6 | 788.0 | 551.3 |
| First token, seconds | 363.53 | 345.39 | 493.47 |
| Decode, tok/s (25 tokens) | 48.3 | 47.9 | 21.7 |
| Ordered retrieval | 3/3 | 3/3 | 3/3 |
| Corrected response, seconds | 17.38 | 16.03 | 4.06 |
| Corrected codes | 3/3 | 3/3 | 3/3 |

Each engine ran alone on the RTX PRO 1000 laptop using the same December 4 UD-IQ4_XS weights. The [prompt](../long-context-prompt-272k.txt) used 272,000 tokens out of 278,528. The codes occur near 10%, 50% and 80%. The follow-up replaced the final instruction with a correction to the first code and retained the other two (272,014 tokens). This tests a late edit, not recall at every position. Strata 0.1.84 warned about positions beyond 262,144 without RoPE scaling. We kept the deployed settings.

**47.9 tok/s describes a short retrieval answer.** The three predictable 180-token number sequences all passed. On three short reasoning questions each engine gave one substantively correct answer (arrival time) and zero exact format matches. All missed the Python sum and tie-breaking order. The JSON uses whitespace-normalized exact scoring. These small samples do not establish equal general quality or sustained coding speed. No Pi coding trials were repeated. The older 0.1.77 run used Control 0.1.78, so the comparison includes Control changes.

## Reproduce the settings

The [Pi profile template](strata-084.template.json) records the deployed paths relative to the prepared Strata directory. Replace every <STRATA_ROOT> placeholder with its absolute forward-slash path. Supply the native pack, trunk, expert profile, DFlash2 Q4 selector pack and the retained 0.1.78 draft vocabulary shown there. The [default launcher](../../strata/README.md) now prepares these artifacts automatically and uses the byte-identical vocabulary bundled with Control 0.1.84. Run from the 0.2.34 Control directory using its bundled Python and an absolute config path.

```powershell
.\python\python.exe -u -m serve.server --engine strata --config $ConfigPath --port 18099
```

The isolated tests used port 18284. Run the existing strata/benchmark-chat.py with --port 18284 --model qwen4-local --prompt-file benchmarks/long-context-prompt-272k.txt and a unique positional label. Use temperature zero, thinking off and 64 output tokens. Follow with the [additional checks](followup.py) on the same server.

## llama.cpp screening

All three profiles retrieved all codes with --screening-lines 400 (11,266 tokens). Only cache ran the full comparison. Use the first GGUF shard as $Shard with the [b13408 CUDA build](https://github.com/ggml-org/llama.cpp/releases/tag/b13408).

```powershell
.\llama-server.exe -m $Shard --host 127.0.0.1 --port 18284 --alias qwen4-local -c 278528 -np 1 -ngl 99 --device CUDA0 -fa on -ctk q4_0 -ctv q4_0 --no-warmup --fit off --cache-ram 0 --reasoning off -cmoe --moe-cache-mib 2560 -b 2048 -ub 1024 -t 8
```

| Profile | Options after --reasoning off | Prefill tok/s |
|---|---|---:|
| stock | `-ncmoe 34 --load-mode mmap -b 1024 -ub 512` | 358.9 |
| cache | As above in the command | 685.3 |
| hybrid | Cache plus `--moe-cache-cpu-share 0.5` | 685.8 |

Several settings changed together. The 91% screening gain cannot be attributed to caching alone or extrapolated to the full context.
Run python benchmarks/2026-12-18/followup.py RUN_NAME to write RUN_NAME-followup.json in the working directory.
