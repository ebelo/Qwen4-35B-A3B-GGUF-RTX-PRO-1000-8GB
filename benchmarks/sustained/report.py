"""Summarize complete cold/warm pairs. Fail on missing, mixed or truncated rows."""
import argparse
from collections import defaultdict
from itertools import product
import json
from pathlib import Path
import re
from statistics import median

from quality import cases


def load_matrix(root, reps, lengths, sizes):
    groups = defaultdict(list)
    for size, count, rep in product(sizes, lengths, range(1, reps + 1)):
        pair = {}
        for kind in ("cold", "warm"):
            name = f"{size}-{count}-{rep}-{kind}"
            row = json.loads((root / "matrix" / (name + ".json")).read_text())
            t, u = row["timings"], row["usage"]
            if not (row["kind"] == kind and row["rep"] == rep and
                    u["prompt_tokens"] == row["size"] == size and
                    u["completion_tokens"] == row["requested"] == t["predicted_n"] == count and
                    row["finish"] == "length" and row["samples"] and
                    0 < row["ttft_s"] < row["total_s"] and row["stream_s"] > 0 and
                    t["cache_n"] == u["prompt_tokens_details"]["cached_tokens"] and
                    t["prompt_n"] + t["cache_n"] == size and
                    (t["cache_n"] <= 32 if kind == "cold" else t["cache_n"] >= size * .9)):
                raise ValueError(f"{name} invalid length, timing or cache state")
            pair[kind] = row["prompt_sha256"]
            groups[size, count, kind].append(row)
        if pair["cold"] != pair["warm"]:
            raise ValueError(f"{name} pair has different inputs")
    return groups


def spread(values):
    values = list(values)
    return f"{median(values):.2f} [{min(values):.2f}–{max(values):.2f}]"


def report(groups):
    print("| Input | Output | Cache | n | TTFT s | New input tok/s | Decode tok/s | Cached % | Accepted % |")
    print("|---:|---:|---|---:|---|---|---|---:|---:|")
    samples = []
    for (size, count, kind), rows in groups.items():
        t = [r["timings"] for r in rows]
        samples.extend(s for row in rows for s in row["samples"])
        drafts = sum(x.get("draft_n", 0) for x in t)
        accepted = sum(x.get("draft_n_accepted", 0) for x in t)
        acceptance = f"{100 * accepted / drafts:.2f}" if drafts else "n/a"
        share = 100 * median(x["cache_n"] for x in t) / size
        speed = spread(x["prompt_per_second"] for x in t) if kind == "cold" else "—"
        print(f"| {size} | {count} | {kind} | {len(t)} | {spread(r['ttft_s'] for r in rows)} "
              f"| {speed} | {spread(x['predicted_per_second'] for x in t)} | {share:.2f} | {acceptance} |")
    expected = " ".join(map(str, range(1000, 2000)))
    answers = [row["answer"] for rows in groups.values() for row in rows]
    exact = sum(bool(text) and expected.startswith(text) for text in answers)
    print(f"\n{exact}/{len(answers)} outputs exactly match a prefix of the requested sequence.\n")
    for i, name in enumerate(["Free system MiB", "Page file MiB", "Engine RSS MiB", "Engine page faults",
                              "GPU MiB", "GPU °C", "GPU watts", "GPU busy %", "SM MHz"], 1):
        if i != 4:
            print(f"- {name} {spread(s[i] for s in samples)}")
    print(f"- Power cap active in {sum(s[10] for s in samples)}/{len(samples)} samples")
    print(f"- Software thermal slowdown in {sum(s[11] for s in samples)}/{len(samples)} samples")
    if (272000, 4096, "cold") not in groups:
        return
    print("\n### Power and clock variation at 272K input and 4096 output\n")
    print("| Pass | Cache | Decode tok/s | Median GPU W | Median SM MHz |")
    print("|---:|---|---:|---:|---:|")
    for kind in ("cold", "warm"):
        for row in groups.get((272000, 4096, kind), []):
            start = row["samples"][0][0] + row["ttft_s"] + 1
            decode = [s for s in row["samples"] if s[0] > start]
            print(f"| {row['rep']} | {kind} | {row['timings']['predicted_per_second']} "
                  f"| {median(s[7] for s in decode):.2f} | {median(s[9] for s in decode):.0f} |")


def quality(root):
    import hashlib
    print("\n| Task | Exact | TTFT s | Total s | Cached tokens |")
    print("|---|---|---:|---:|---:|")
    for name, prompt, expected in cases():
        row = json.loads((root / "quality" / f"{name}.json").read_text())
        if (row["expected"] != expected or row["task"] != name or
                row["prompt_sha256"] != hashlib.sha256(prompt.encode()).hexdigest()):
            raise ValueError(f"{name} fixture mismatch")
        passed = re.sub(r"\s+", " ", row["answer"].strip()) == expected
        print(f"| {name} | {passed} | {row['ttft_s']} | {row['total_s']} | {row['timings']['cache_n']} |")


def coding(root, reps):
    print("\n### Pi trials\n")
    print("| Run | Pi | Session s | Tool calls | Timeout | Independent tests | Invariant | Verified |")
    print("|---:|---|---:|---:|---|---|---|---|")
    for rep in range(1, reps + 1):
        row = json.loads((root / "pi" / f"pi-{rep}.json").read_text())
        print(f"| {rep} | {row['pi_version']} | {row['session_s']:.2f} | {row['tool_calls']} "
              f"| {row['timed_out']} | {row['pytest']} | {row['before_any_tool_invariant']} "
              f"| {row['verified']} |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--sizes", type=int, nargs="+", default=[8192, 65536, 131072, 272000])
    ap.add_argument("--lengths", type=int, nargs="+", default=[256, 1024, 4096])
    ap.add_argument("--matrix-only", action="store_true")
    ap.add_argument("--pi-reps", type=int, default=0)
    args = ap.parse_args()
    report(load_matrix(args.root, args.reps, args.lengths, args.sizes))
    if not args.matrix_only:
        quality(args.root)
    if args.pi_reps:
        coding(args.root, args.pi_reps)
