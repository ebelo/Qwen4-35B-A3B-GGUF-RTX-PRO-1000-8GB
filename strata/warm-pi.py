import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PI = Path.home() / ".local/bin/pi"


def main():
    label = sys.argv[1]
    runs = []
    for run in range(int(sys.argv[2]) if len(sys.argv) > 2 else 3):
        prompt = (
            f"Trial {run + 1}. The attached inventory records are context. "
            "Call the read tool on pi-test.txt, then output only the code from that file."
        )
        command = [
            sys.executable, str(ROOT / "qwen4-strata-bridge.py"), str(PI),
            "--agent-dir", str(ROOT / "pi-agent"), "--offline", "--no-session",
            "--no-extensions", "--no-skills", "--no-mcp", "--no-context-files",
            "--provider", "qwen4-strata-windows", "--model", "qwen4-local", "--thinking", "off",
            "--tools", "read", "--mode", "json", "-p", "@pi-context.txt", prompt,
        ]
        result = subprocess.run(command, cwd=ROOT, env=os.environ, text=True,
                                stdout=subprocess.PIPE, timeout=420, check=True)
        (ROOT / f"pi-{label}-{run+1}.jsonl").write_text(result.stdout)
        events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        end = next(event for event in reversed(events) if event["type"] == "agent_end")
        assistants = [m for m in end["messages"] if m["role"] == "assistant"]
        reads = [m for m in end["messages"] if m["role"] == "toolResult" and m["toolName"] == "read"]
        answer = "".join(p.get("text", "") for p in assistants[-1]["content"] if p["type"] == "text")
        runs.append({
            "ok": bool(reads) and not reads[-1].get("isError") and "VIOLET-6024" in answer,
            "answer": answer,
            "turns": [{k: m.get(k) for k in ("durationMs", "usage", "stopReason")} for m in assistants],
        })
        (ROOT / f"pi-{label}.json").write_text(json.dumps(runs, indent=2))
        print(json.dumps(runs[-1]), flush=True)


if __name__ == "__main__":
    main()
