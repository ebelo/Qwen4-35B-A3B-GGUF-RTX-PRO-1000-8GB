"""Run the repository's short coding fixture in WSL against a Windows server."""
import argparse
import json
from pathlib import Path
import subprocess
import time

import psutil

from run import Monitor


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("bench", help="Absolute Linux path to a prepared pi-coding directory")
    ap.add_argument("pi", help="Absolute Linux path to the isolated Pi executable")
    ap.add_argument("--distro", default="Ubuntu-24.04")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--label", required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    engine, = [p for p in psutil.process_iter(["name"]) if p.info["name"] == "strata.exe"]
    log = Path(cfg["log"])
    wsl = ["wsl.exe", "-d", args.distro, "--cd", args.bench, "--"]

    def read(*cmd):
        return subprocess.check_output(wsl + list(cmd), encoding="utf-8").strip()

    version = read(args.pi, "--version")
    commit = read("git", "-C", "fixture", "rev-parse", "HEAD")
    if commit != "2d297096700d3c0e09951b12d5b4d30f2cc3ac6a":
        raise ValueError(f"Unexpected Pi fixture: {commit}")
    for i in range(1, args.reps + 1):
        label = f"{args.label}-{i}"
        path = args.output / f"pi-{i}.json"
        if path.exists():
            continue
        offset = log.stat().st_size
        monitor = Monitor(engine)
        try:
            trial = subprocess.run(wsl + ["env", f"PI_BIN={args.pi}", f"BENCH_PORT={cfg['port']}",
                                         "python3", "run.py", label], capture_output=True, timeout=420)
        finally:
            monitor.stop()
        result = json.loads(read("cat", f"runs/{label}.json"))
        if result["commit"] != commit or result["label"] != label or not monitor.samples:
            raise ValueError("Incomplete Pi trial")
        with log.open("rb") as f:
            f.seek(offset)
            events = [line for line in f.read().decode(errors="replace").splitlines()
                      if line.startswith(("strata serve: prompt ", "strata serve: decode expert cache",
                                          "strata serve: KV streaming", "strata serve: PCIe share"))]
        result.update(pi_version=version, runner_exit=trial.returncode, samples=monitor.samples,
                      events=events)
        # The full local logs can contain checkout paths and model-generated text.
        result.pop("final_text", None)
        result["pytest"] = result["pytest"].strip().splitlines()[-1]
        path.write_text(json.dumps(result), encoding="utf-8")
        print(label, result["session_s"], result["verified"], result["pytest"],
              "events", len(events), flush=True)
        if not events:
            raise RuntimeError("No engine activity during Pi trial")
        time.sleep(1)


if __name__ == "__main__":
    main()
