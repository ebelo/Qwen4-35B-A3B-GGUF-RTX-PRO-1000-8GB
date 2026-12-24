"""Replay one Windows 272K comparison run using a prepared Strata profile."""
import argparse
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

BENCH = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BENCH / sub) for sub in ("sustained", "draft", "pdl", "experts")]
from quality import cases
from sweep import TASK


def requests(second_pass):
    tasks = list(cases())
    for name, text, expected in tasks[:2]:
        yield name, text, 64, expected
    prompt = tasks[0][1]
    stem = prompt[:prompt.rindex("\nCopy the primary")]
    yield "code", stem + "\nIgnore the records above.\n" + TASK, 512, None
    count = (stem + "\nIgnore the records above. Print all label numbers from 1000 through "
             "1999 in ascending order with a single space separating them. Only the numbers, "
             "no extra text or ellipsis. Start with 1000 1001 1002 and continue.")
    yield "count", count, 1024, None
    if second_pass:
        quantities = dict(re.findall(r"(?m)^Shipment (\d{5}): (\d+) ", stem))
        assert len(quantities) == 9795
        for name, ids, edits in [
            ("spaced", ["00618", "04318", "08191"], {}),
            ("shuffled", ["09652", "02875", "06203"], {}),
            ("revised", ["05388", "07411", "09104"], {"07411": "495"}),
            ("revised2", ["08191", "00618", "04318"], {"08191": "506", "04318": "935"}),
        ]:
            changes = "".join(
                f"\nFinal correction: the quantity for shipment {i} is now {q}. "
                "This replaces its previous quantity." for i, q in edits.items()
            )
            question = (stem + changes + "\nLook up the final item quantities for shipments "
                        + ", ".join(ids) + ", in this order. Output only the three integer "
                        "quantities separated by spaces. No labels or explanation.")
            yield name, question, 64, " ".join(edits.get(i, quantities[i]) for i in ids)
    for name, text, expected in tasks[2:]:
        yield name, text, 64, expected


def main():
    import psutil
    from compare import trial
    from experiment import engine
    from run import run_one

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path, help="New private directory for this run")
    parser.add_argument("--second-pass", action="store_true")
    parser.add_argument("--fixture", help="Optional disposable WSL agent fixture from benchmarks/experts")
    args = parser.parse_args()
    root = args.output.resolve()
    results = json.loads(Path(__file__).with_name("results.json").read_text())
    reference = results["iq3-b"]
    with engine(args.config.resolve(), root, {}) as config:
        cfg = json.loads(config.read_text())
        proc, = [p for p in psutil.process_iter() if p.name() == "strata.exe"]
        for name, text, limit, expected in requests(args.second_pass):
            row = run_one(cfg, proc, root / (name + ".json"), text, limit,
                          task=name, expected=expected)
            ref = reference[name]
            if row["prompt_sha256"] != ref["prompt_sha256"] or row["usage"]["prompt_tokens"] != ref["input"]:
                raise ValueError(f"{name} prompt has changed")
            cached = row["timings"]["cache_n"]
            if (name == "retrieval" and cached) or (ref["input"] > 272000 and cached < 260000):
                raise ValueError(f"Unexpected cache reuse for {name}: {cached}")
            if expected is not None:
                print(name, "exact", " ".join(row["answer"].split()) == expected)
        if args.fixture:
            for client in ("oc", "pi"):
                trial(client, config, root, SimpleNamespace(clean=True, fixture=args.fixture), proc)


if __name__ == "__main__":
    main()
