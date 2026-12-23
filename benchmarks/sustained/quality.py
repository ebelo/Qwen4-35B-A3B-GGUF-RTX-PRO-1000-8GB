"""Score a long retrieval, a changed record and short deterministic tasks."""
import argparse
import json
from pathlib import Path
import re

import psutil
from run import SOURCE, run_one

TASKS = [
    ("rollover", "It is 23:48. What is the time 97 minutes later? Output only HH:MM.", "01:25"),
    ("python", "Python 3: print(sum(i*i for i in range(10) if i % 3 == 0)). "
     "Give only the printed number.", "126"),
    ("sort", "Sort by score descending, then name alphabetically ascending. "
     "Leo 7, Max 3, Bea 7, Ada 5. Output only names separated by spaces.", "Bea Leo Ada Max"),
    ("patch", "A bug: def average(a): return sum(a) // len(a). For a nonempty list "
     "of ints we want true division. Output only the replacement Python operator.", "/"),
    ("json", 'Emit only minified JSON. From [4,5,6,7,8] keep evens, double each, '
     'and return them in input order under key "out".', '{"out":[8,12,16]}'),
    ("scope", "All kites are red. Some red objects are wet. Does it logically follow that "
     "some kites are wet? Reply only YES or NO.", "NO"),
]


def cases():
    prompt = SOURCE.read_bytes().decode()
    yield "retrieval", prompt, "ORCHID-7281 MAPLE-4196 SABLE-3572"
    pos = prompt.rindex("\nCopy the primary")
    yield ("correction", prompt[:pos] + "\nCorrection: replace the primary verification "
           "code with TOPAZ-6802." + prompt[pos:], "TOPAZ-6802 MAPLE-4196 SABLE-3572")
    yield from TASKS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--short", action="store_true")
    args = ap.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    args.output.mkdir(parents=True, exist_ok=True)
    engine, = [p for p in psutil.process_iter(["name"]) if p.info["name"] == "strata.exe"]
    for name, prompt, expected in cases():
        path = args.output / f"{name}.json"
        if args.short and name in ("retrieval", "correction"):
            continue
        if path.exists():
            raise FileExistsError(path)
        row = run_one(cfg, engine, path, prompt, 64, task=name, expected=expected)
        exact = re.sub(r"\s+", " ", row["answer"].strip()) == expected
        print(name, exact, repr(row["answer"]), flush=True)


if __name__ == "__main__":
    main()
