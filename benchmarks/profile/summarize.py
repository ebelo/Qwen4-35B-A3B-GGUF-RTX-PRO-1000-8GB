"""Produce shareable counters from the isolated profile directory."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean


def samples(raw, start, end):
    data = [r for r in raw if start <= r['time'] < end]
    a, b = data[0], data[-1]
    span = b['time'] - a['time']
    if span < 1:
        raise ValueError('Insufficient observation time')
    cores = (b['user'] - a['user'] + b['system'] - a['system']) / span
    return dict(n=len(data), duration_s=round(span, 2), cpu_equivalents=round(cores, 2),
                **{key: round(mean(r[key] for r in data)) for key in ('rx_kbs', 'tx_kbs')})


def summarize(path, folders, csv_path, log):
    with csv_path.open(newline='') as f:
        raw = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]
    allowed = ('strata prefill: layer-major (layers ', 'strata prefill timing (layer-major): ',
               'strata decode timing: ', 'strata decode GPU stages (ms/window): ',
               'strata serve: prompt ', 'strata serve: decode expert cache hit rate: ',
               'strata serve: KV streaming: ')
    lines = [line for line in log.read_text(errors='replace').splitlines() if line.startswith(allowed)]
    report = {}
    files = [p for folder in folders for p in folder.glob('*.json')]
    for p in sorted(files, key=lambda p: p.stat().st_mtime):
        item = json.loads(p.read_text(encoding='utf-8'))
        if item['usage']['completion_tokens'] != item['requested']:
            raise ValueError('Truncated run')
        # Anchor at first GPU sample. Discard 1 s at each edge to avoid mixing phases.
        start = item['samples'][0][0]
        first = start + item['ttft_s']
        end = start + item['total_s']
        if first + 1 < raw[0]['time'] or end - 1 > raw[-1]['time']:
            print('No complete decode sample, skipping', p.name)
            continue
        events = [i for i, l in enumerate(lines) if l == item['events'][0]]
        if len(events) != 1:
            raise ValueError('Need unique engine log match')
        i = events[0]
        if not lines[i-2].startswith(allowed[2]) or not lines[i-1].startswith(allowed[3]):
            raise ValueError('Missing diagnostic timers')
        cold = item['kind'] == 'cold'
        row = {k: item[k] for k in ('prompt_sha256', 'ttft_s', 'timings', 'events')}
        row['phases'] = lines[i-4 if cold else i-2:i]
        if cold and not row['phases'][0].startswith(allowed[0]):
            raise ValueError('Expected layer-major prefill')
        row['decode'] = samples(raw, first + 1, end - 1)
        if cold:
            row['prefill'] = samples(raw, start + 1, first - 1)
        for label, lo, hi in (('prefill', start, first), ('decode', first, end)):
            if label in row:
                gpu = [s for s in item['samples'] if lo + 1 <= s[0] < hi - 1]
                row[label].update(mean_w=round(mean(s[7] for s in gpu), 2),
                                  mean_gpu_pct=round(mean(s[8] for s in gpu), 1),
                                  peak_mib=max(s[5] for s in gpu))
        report[p.stem] = row
    if not report:
        raise ValueError('No data')
    path.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for name in ('output', 'folder', 'csv', 'log'):
        ap.add_argument(name, type=Path)
    ap.add_argument('--extra', type=Path, action='append', default=[])
    a = ap.parse_args()
    summarize(a.output, [a.folder, *a.extra], a.csv, a.log)
