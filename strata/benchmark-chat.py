import argparse
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--port", type=int, default=18094)
    parser.add_argument("--model", default="qwen4-local")
    parser.add_argument("--screening-lines", type=int)
    parser.add_argument("--prompt-file", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source = (args.prompt_file or root.parent / "benchmarks/long-context-prompt.txt").read_bytes()
    expected = ["ORCHID-7281", "MAPLE-4196", "SABLE-3572"]
    prompt_text = source.decode()
    if args.screening_lines:
        lines = prompt_text.splitlines(keepends=True)
        prompt_text = "".join(line for index, line in enumerate(lines)
                              if index < args.screening_lines or index >= len(lines) - 2
                              or any(code in line for code in expected))
    payload = {
        "model": args.model, "messages": [{"role": "user", "content": prompt_text}],
        "temperature": 0, "max_tokens": 64, "stream": True,
        "stream_options": {"include_usage": True}, "cache_prompt": False,
        "timings_per_token": True,
        "chat_template_kwargs": {"reasoning_effort": "off", "enable_thinking": False},
    }
    request = urllib.request.Request(
        f"http://127.0.0.1:{args.port}/v1/chat/completions",
        json.dumps(payload).encode(), {"Content-Type": "application/json"},
    )
    begin = time.monotonic()
    first = last = None
    answer = ""
    usage = timings = None
    with urllib.request.urlopen(request, timeout=3600) as response:
        for raw in response:
            if not raw.startswith(b"data: "):
                continue
            data = raw[6:].strip()
            if data == b"[DONE]":
                break
            event = json.loads(data)
            if "error" in event:
                raise RuntimeError(event["error"])
            usage = event.get("usage") or usage
            timings = event.get("timings") or timings
            for choice in event.get("choices", []):
                text = choice.get("delta", {}).get("content") or ""
                if text:
                    last = time.monotonic()
                    first = first or last
                    answer += text
    result = {
        "label": args.label, "prompt_sha256": hashlib.sha256(prompt_text.encode()).hexdigest(),
        "screening": bool(args.screening_lines),
        "expected": expected, "answer": answer,
        "retrieved": re.findall(r"[A-Z]+-[0-9]+", answer) == expected,
        "ttft_seconds": first - begin if first else None,
        "stream_seconds": last - first if last else None,
        "request_seconds": time.monotonic() - begin, "usage": usage, "timings": timings,
    }
    (root / f"retrieval-{args.label}.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
