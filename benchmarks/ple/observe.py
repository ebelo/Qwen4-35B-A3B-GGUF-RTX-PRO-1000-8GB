"""Supplement the speed trials' process counters with in-flight long-phase samples."""
import csv
import importlib.util
from pathlib import Path
import sys
import time

import psutil

tools = Path(__file__).resolve().parents[1] / 'sustained'
sys.path.insert(0, str(tools))
spec = importlib.util.spec_from_file_location('memory', tools / 'windows-memory.py')
memory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(memory)
base = Path(sys.argv[1]).resolve()
deadline = time.monotonic() + 3600
with (base / 'process.csv').open('x', newline='', buffering=1) as out:
    writer = None
    while time.monotonic() < deadline:
        if (base / 'ram' / 'dispatch.json').exists():
            break
        for p in psutil.process_iter(['name']):
            if p.info['name'] != 'strata.exe':
                continue
            try:
                args = p.parent().cmdline()
                cfg = Path(args[args.index('--config')+1])
                if cfg.parent.parent.resolve() != base:
                    continue
                row = dict(mode=cfg.parent.name, rss=p.memory_info().rss >> 20, **memory.read(p))
                if writer is None:
                    writer = csv.DictWriter(out, fieldnames=row.keys())
                    writer.writeheader()
                writer.writerow(row)
            except (ValueError, ProcessLookupError, psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        time.sleep(.5)
