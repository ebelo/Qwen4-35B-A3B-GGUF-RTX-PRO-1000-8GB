import asyncio
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPT = (ROOT / "prompt.txt").read_text(encoding="utf-8").rstrip("\n")


async def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 run.py LABEL")
    pi = os.environ.get("PI_BIN") or shutil.which("pi")
    if not pi:
        installed = Path.home() / ".local/bin/pi"
        if not os.access(installed, os.X_OK):
            raise SystemExit("Pi was not found. Add it to PATH or set PI_BIN.")
        pi = str(installed)
    repeat_limit = int(os.environ.get("BENCH_REPEAT_LIMIT", "8"))
    call_limit = int(os.environ.get("BENCH_CALL_LIMIT", "0"))
    if call_limit < 0:
        raise ValueError("BENCH_CALL_LIMIT must be nonnegative")
    if repeat_limit < 0:
        raise ValueError("BENCH_REPEAT_LIMIT must be nonnegative")
    label = sys.argv[1]
    if not re.fullmatch("[a-zA-Z0-9_-]+", label):
        raise SystemExit("Use a trial label containing only letters, digits, underscores, or hyphens.")
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    repo = runs / label
    subprocess.run(["git", "clone", "-q", "--no-local", "--depth", "1",
                    str(ROOT / "fixture"), str(repo)], check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    command = [
        sys.executable, str(ROOT / "bridge.py"), pi,
        "--agent-dir", str(ROOT / "pi-agent"), "--offline", "--no-session",
        "--no-extensions", "--no-skills", "--no-mcp", "--no-context-files",
        "--provider", "qwen4-windows", "--model", "qwen4-local", "--thinking", "off",
        "--tools", "read,edit,bash", "--mode", "json", "-p", PROMPT,
    ]
    started = time.monotonic()
    proc = await asyncio.create_subprocess_exec(
        *command, cwd=repo, stdout=asyncio.subprocess.PIPE, start_new_session=True,
        limit=4 * 1024 * 1024,
    )
    calls = {}
    failures = []
    failed_checks = 0
    first_pass = None
    assistants = []
    raw_syntax = 0
    final_text = ""
    loop_stopped = False
    last_tool = None
    repetitions = 0

    async def read_events():
        nonlocal last_tool, repetitions, loop_stopped
        nonlocal failed_checks, first_pass, raw_syntax, final_text
        with (runs / f"{label}.jsonl").open("wb") as log:
            async for line in proc.stdout:
                log.write(line)
                log.flush()
                if loop_stopped or not line.startswith(b"{"):
                    continue
                event = json.loads(line)
                kind = event.get("type")
                if kind == "tool_execution_start":
                    calls[event["toolCallId"]] = event
                    key = (event.get("toolName"), event.get("args"))
                    repetitions = repetitions + 1 if key == last_tool else 1
                    last_tool = key
                    over_limit = call_limit > 0 and len(calls) > call_limit
                    if (repeat_limit > 0 and repetitions >= repeat_limit) or over_limit:
                        loop_stopped = True
                        try:
                            os.killpg(proc.pid, signal.SIGTERM)
                        except ProcessLookupError:
                            pass
                elif kind == "tool_execution_end":
                    call = calls.get(event.get("toolCallId"), {})
                    check = call.get("args", {}).get("command", "").strip() == "bash check-bug.sh"
                    result_text = "".join(x.get("text", "") for x in
                                          event.get("result", {}).get("content", []))
                    if check and not event.get("isError") and "BENCHMARK_TESTS_PASSED" in result_text:
                        if first_pass is None:
                            first_pass = time.monotonic() - started
                    if event.get("isError"):
                        if check:
                            failed_checks += 1
                        else:
                            failures.append(call.get("toolName", event.get("toolName")))
                elif kind == "message_end":
                    message = event.get("message", {})
                    if message.get("role") == "assistant":
                        assistants.append(message.get("usage") or {})
                        final_text = "".join(x.get("text", "") for x in message.get("content", [])
                                             if x.get("type") == "text")
                        if "<tool_call" in final_text or "<function=" in final_text:
                            raw_syntax += 1
        await proc.wait()

    timed_out = False
    try:
        await asyncio.wait_for(read_events(), timeout=240)
    except asyncio.TimeoutError:
        timed_out = True
        os.killpg(proc.pid, signal.SIGKILL)
        await proc.wait()
    elapsed = time.monotonic() - started
    diff = subprocess.check_output(["git", "diff", "HEAD", "--name-only"], cwd=repo, text=True).splitlines()
    (runs / f"{label}.patch").write_text(
        subprocess.check_output(["git", "diff", "HEAD"], cwd=repo, text=True))
    safe_diff = bool(diff) and all(name.startswith("local_agent_bench/") for name in diff)
    verification = subprocess.run(["python3", "-m", "pytest", "-q"], cwd=repo, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    (runs / f"{label}-pytest.txt").write_text(verification.stdout)
    cache = sum(row.get("cacheRead", 0) for row in assistants)
    new = sum(row.get("input", 0) for row in assistants)
    result = {
        "label": label, "commit": commit, "thinking": "off", "temperature": 0, "seed": 42,
        "first_agent_pass_s": first_pass, "session_s": elapsed, "timed_out": timed_out,
        "verified": safe_diff and verification.returncode == 0, "pytest": verification.stdout.strip()[-800:],
        "files_changed": diff, "tool_calls": len(calls), "tool_errors": failures,
        "failed_test_commands": failed_checks, "raw_tool_syntax_turns": raw_syntax,
        "assistant_turns": len(assistants), "cache_read_tokens": cache, "new_input_tokens": new,
        "cache_fraction": cache / (cache + new) if cache + new else None,
        "cache_by_turn": [row.get("cacheRead", 0) for row in assistants],
        "final_text": final_text,
        "pi_exit_code": proc.returncode,
    }
    result["loop_stopped"] = loop_stopped
    result["completed"] = proc.returncode == 0 and not (timed_out or loop_stopped)
    invariant = subprocess.run([sys.executable, str(ROOT / "check-invariant.py")], cwd=repo,
                               capture_output=True, text=True, timeout=30)
    result["before_any_tool_invariant"] = "PASS" if invariant.returncode == 0 else "FAIL"
    result["verified"] = result["verified"] and invariant.returncode == 0
    (runs / f"{label}.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result), flush=True)
    if proc.returncode:
        raise SystemExit(f"Pi exited with status {proc.returncode}. See the trial logs.")


if __name__ == "__main__":
    asyncio.run(main())
