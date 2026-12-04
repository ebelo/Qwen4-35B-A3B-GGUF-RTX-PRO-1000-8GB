import argparse
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EXPECTED = ["ORCHID-7281", "MAPLE-4196", "SABLE-3572"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--output", type=Path)
    parser.add_argument("port", type=int)
    args = parser.parse_args()

    def request(route, payload=None, timeout=60):
        req = urllib.request.Request(
            f"http://127.0.0.1:{args.port}{route}",
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.load(response)

    models = request("/v1/models")["data"]
    model = models[0]
    if model["meta"]["n_ctx"] != 98304:
        raise SystemExit(f"Expected 98,304 context, received {model['meta']}")
    source = (ROOT / "benchmarks" / "long-context-prompt.txt").read_bytes()
    rendered = request("/apply-template", {
        "messages": [{"role": "user", "content": source.decode("utf-8")}],
        "chat_template_kwargs": {"reasoning_effort": "off", "enable_thinking": False},
    })["prompt"]
    tokens = request("/tokenize", {
        "content": rendered, "add_special": True, "parse_special": True
    })["tokens"]
    if len(tokens) + 64 > 98304:
        raise SystemExit(f"Rendered prompt would exceed the context: {len(tokens)}")
    print(f"{args.label}: sending {len(tokens):,} tokens in a 98,304-token context", flush=True)
    start = time.monotonic()
    response = request("/completion", {
        "prompt": tokens, "n_predict": 64, "temperature": 0, "cache_prompt": False
    }, timeout=7200)
    elapsed = time.monotonic() - start
    timings = response["timings"]
    if response.get("truncated") or timings["prompt_n"] != len(tokens) or timings.get("cache_n", 0):
        raise SystemExit(f"Prompt was truncated, reused, or not fully processed: {timings}")
    text = response["content"]
    found = [code for code in EXPECTED if code in text]
    exact_order = re.findall(r"[A-Z]+-[0-9]+", text) == EXPECTED
    result = {
        "label": args.label, "served_model": model["id"], "context": 98304,
        "prompt_sha256": hashlib.sha256(source).hexdigest(),
        "input_tokens": len(tokens), "output": text, "expected_codes": EXPECTED,
        "codes_found": found, "exact_code_order": exact_order,
        "timings": timings, "request_seconds": elapsed,
    }
    (args.output or ROOT / f"run-{args.label}.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
