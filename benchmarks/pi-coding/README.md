# Reproduce the real Pi coding benchmark

The task uses a historical ReAct scoring regression in [Local Agent Bench](https://github.com/ebelo/local-agent-bench). The [fixture script](setup.sh) checks out the parent of the [upstream fix](https://github.com/ebelo/local-agent-bench/commit/9c1c65003972dd4e3f01dd356156d7ac8d2d7904), adds the regression test and a test command, and verifies that it recreates the measured fixture commit `2d297096700d3c0e09951b12d5b4d30f2cc3ac6a`. The production fix stays outside the trial checkout.

The [exact prompt](prompt.txt) is sent as one user message. The runner uses Pi with the read, edit, and bash tools, thinking off, and a fresh session each time. The local bridge sets temperature to zero and requests seed 42. It forwards requests from WSL loopback port 18111 to the Windows Strata API on loopback.

## Run

Use the [Windows Strata setup](../../strata/README.md) and a WSL shell with Git, Python 3.11 or newer, pytest, Pi on PATH, and Windows interop enabled. From the repository root in WSL:

```bash
cd benchmarks/pi-coding
bash setup.sh
```

The expected baseline is one failing regression test and four passing focused tests. Start the Windows launcher with `-Profile Pi` for the measured 98K profile on port 18094, then run:

```bash
python3 run.py pi-1
python3 run.py pi-2
```

Stop the first server and start the Windows launcher with `-Profile LongPromptMtp`. Wait for the server to report that it is ready:

```bash
python3 run.py mtp-1
python3 run.py mtp-2
```

Run one model server and one trial at a time. Set `PI_BIN` if Pi lives outside PATH or `BENCH_PORT` if the Windows server uses a different port. Use a new label for each rerun. The runner creates a separate shallow checkout per trial under `runs/` and saves the Pi JSONL events, patch, independent pytest output, and trial summary there.

Time to pass is measured at the first successful `bash check-bug.sh` tool result. It excludes server startup and independent verification. Each patch is independently checked with the full pytest suite and the [pre-tool invariant](check-invariant.py). The initial expected test failure is counted separately from other tool errors. Cache reuse is the sum of Pi's cached input tokens divided by the sum of cached and newly processed input tokens. See the [published per-trial results](../strata-pi-coding.json).

### Repeated tool calls

The isolated runner stops the trial's process group after eight consecutive calls with identical tool names and arguments. Set BENCH_REPEAT_LIMIT to a positive integer for another limit or 0 to disable it in the fixture. The previous 240-second timeout still applies. A verified edit and a completed session are separate outcomes. Check both flags and the process exit code before counting a trial as a successful completion. Historical trials without these fields need their original exit status and timeout checked. Run python3 test_repeat.py under WSL to test without starting a model.

For the [expert cache study](../experts/), set BENCH_CALL_LIMIT to cap the number of tool calls even if the arguments vary. The first call above the limit triggers termination. The default of zero keeps this additional limit disabled. Setting BENCH_TIMES to a private file records the elapsed seconds to the first content, reasoning or tool-call delta of each streamed request at the WSL relay.
