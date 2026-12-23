"""Measure the pinned Strata Windows server. Run with the control bundle's Python."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.request

import psutil

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "long-context-prompt-272k.txt"
GPU = ("memory.used,temperature.gpu,power.draw,utilization.gpu,clocks.sm,"
       "clocks_event_reasons.sw_power_cap,clocks_event_reasons.sw_thermal_slowdown")


def tokenizer(cfg):
    sys.path.insert(0, str(Path(cfg["cwd"]) / "tools"))
    from strata_tokenizer import Tokenizer
    folder = Path(cfg["tokenizer"])

    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    vocab = read("vocab.json")
    meta = read("tokenizer.json")
    return Tokenizer(sorted(vocab, key=vocab.get),
                     (folder / "merges.txt").read_text(encoding="utf-8").split("\n"),
                     read("token_type.json"), meta["pre"], meta.get("special_ids"),
                     normalizer=meta.get("normalizer"))


def workload(tok, size, trial):
    # Use a distinct first word, since the OpenAI route can reuse KV automatically.
    begin = (f"Batch {trial}. Please create a list of shipment labels numbered "
             "1000 through 1999 inclusive. The following sample records show the "
             "business context only.\n<records>\n")
    end = ("\n</records>\nPlease print all label numbers from 1000 through 1999 in "
           "ascending order with a single space separating them. Only the numbers, "
           "no extra text or ellipsis. Start with 1000 1001 1002 and continue.")
    # Measure wrapper against the known 272000-token chat request.
    source = SOURCE.read_bytes().decode()
    wrapper = 272000 - len(tok.encode(source))
    ids = tok.encode(source)[:size - wrapper - len(tok.encode(begin + end)) - 16]
    base = begin + tok.decode(ids)
    pad = size - wrapper - len(tok.encode(base + end))
    for _ in range(3):
        text = base + " audit" * pad + end
        delta = size - wrapper - len(tok.encode(text))
        if not delta:
            return text
        pad += delta
    raise ValueError("Unable to pad prompt exactly")


def stream(port, prompt, count):
    payload = dict(model="qwen4-local", messages=[dict(role="user", content=prompt)],
                   temperature=0, seed=42, max_tokens=count, stream=True,
                   stream_options={"include_usage": True}, timings_per_token=True,
                   chat_template_kwargs={"reasoning_effort": "off", "enable_thinking": False})
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                                 json.dumps(payload).encode(), {"Content-Type": "application/json"})
    start = time.perf_counter()
    first = last = usage = timings = finish = None
    chunks = []
    with urllib.request.urlopen(req, timeout=1800) as response:
        for line in response:
            if not line.startswith(b"data: "):
                continue
            if line[6:].strip() == b"[DONE]":
                break
            event = json.loads(line[6:])
            if "error" in event:
                raise RuntimeError(event["error"])
            usage = event.get("usage") or usage
            timings = event.get("timings") or timings
            for choice in event.get("choices", []):
                finish = choice.get("finish_reason") or finish
                text = choice.get("delta", {}).get("content")
                if text:
                    last = time.perf_counter()
                    first = first or last
                    chunks.append(text)
    if not (first and usage and timings and finish):
        raise RuntimeError("incomplete response")
    return dict(prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                ttft_s=round(first-start, 4), stream_s=round(last-first, 4),
                total_s=round(time.perf_counter()-start, 4), finish=finish,
                usage=usage, timings=timings, answer="".join(chunks))


class Monitor:
    def __init__(self, engine):
        self.engine = engine
        self.samples = []
        self.proc = subprocess.Popen(["nvidia-smi", "-i", "0", "--query-gpu=" + GPU,
                                      "--format=csv,noheader,nounits", "-lms", "500"],
                                     stdout=subprocess.PIPE, text=True)
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        for line in self.proc.stdout:
            gpu = [v.strip() for v in line.split(",")]
            if len(gpu) == 7:
                mem = self.engine.memory_info()
                self.samples.append([round(time.time(), 3), psutil.virtual_memory().available >> 20,
                                     psutil.swap_memory().used >> 20, mem.rss >> 20, mem.num_page_faults,
                                     *map(int, gpu[:2]), float(gpu[2]), *map(int, gpu[3:5]),
                                     *[int(v == "Active") for v in gpu[5:]]])

    def stop(self):
        self.proc.terminate()
        self.proc.wait()
        self.thread.join()


def run_one(cfg, engine, path, prompt, count, **info):
    log = Path(cfg["log"])
    offset = log.stat().st_size
    monitor = Monitor(engine)
    try:
        deadline = time.monotonic() + 10
        while not monitor.samples and time.monotonic() < deadline:
            time.sleep(0.02)
        if not monitor.samples:
            raise RuntimeError("NVIDIA telemetry unavailable")
        result = stream(cfg["port"], prompt, count)
    finally:
        monitor.stop()
    if not monitor.samples:
        raise RuntimeError("no telemetry")
    with log.open("rb") as f:
        f.seek(offset)
        events = [line for line in f.read().decode(errors="replace").splitlines()
                  if line.startswith(("strata serve: prompt ", "strata serve: decode expert cache",
                                      "strata serve: KV streaming", "strata serve: PCIe share"))]
    row = dict(**info, requested=count, **result, samples=monitor.samples, events=events)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row, ensure_ascii=True), encoding="utf-8")
    tmp.replace(path)
    print(path.stem, row["usage"]["prompt_tokens"], row["usage"]["completion_tokens"],
          row["timings"], row["ttft_s"], flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--sizes", type=int, nargs="+", default=[8192, 65536, 131072, 272000])
    ap.add_argument("--lengths", type=int, nargs="+", default=[256, 1024, 4096])
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--start", type=int, default=1)
    args = ap.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    args.output.mkdir(parents=True, exist_ok=True)
    engine, = [p for p in psutil.process_iter(["name"]) if p.info["name"] == "strata.exe"]
    tok = tokenizer(cfg)
    for rep in range(args.start, args.reps + 1):
        for size in args.sizes:
            for count in args.lengths:
                pair = [args.output / f"{size}-{count}-{rep}-{kind}.json" for kind in ("cold", "warm")]
                if all(path.exists() for path in pair):
                    continue
                if any(path.exists() for path in pair):
                    raise RuntimeError("Move incomplete pair aside before restarting")
                prompt = workload(tok, size, f"{rep}{size}{count}")
                for kind, path in zip(("cold", "warm"), pair):
                    if kind == "warm" and (args.output / "stop-after-cold").exists():
                        print("Skipping replay at operator request", flush=True)
                        return
                    if psutil.virtual_memory().available < 6 * 2**30:
                        raise RuntimeError("Less than 6 GiB available")
                    row = run_one(cfg, engine, path, prompt, count, size=size, rep=rep, kind=kind)
                    if row["usage"]["completion_tokens"] != count:
                        raise RuntimeError("Model stopped before target length")
                    if row["usage"]["prompt_tokens"] != size:
                        raise RuntimeError("chat template length mismatch")
                    if (row["timings"]["cache_n"] > size / 2) != (kind == "warm"):
                        raise RuntimeError("cache state mismatch")


if __name__ == "__main__":
    main()
