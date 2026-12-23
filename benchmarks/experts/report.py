"""Summarize private trial logs without publishing paths, prompts, replies or route traces."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
from statistics import median
import struct
import sys


def load(p):
    return json.loads(p.read_text(encoding='utf-8'))


def routes(root, span, slots):
    # fstat before the first request may see a partially buffered warmup.
    # Each complete Qwen4 row has 40 layer records of 72 bytes.
    first, last = span
    first = (first + 2879) // 2880 * 2880
    assert last % 2880 == 0
    counts = Counter()
    with (root/'routes.bin').open('rb') as f:
        f.seek(first)
        for layer, k, *ids in struct.iter_unpack('<10i32x', f.read(last-first)):
            if not (k == 8 and 0 <= layer < 40 and min(ids) >= 0 and max(ids) < 256):
                raise ValueError('Unexpected Qwen4 route record')
            counts.update((layer, i) for i in ids)
    n = sum(counts.values())
    hot = counts.most_common(slots)
    summary = dict(entries=n, unique=len(counts), top_share=round(sum(v for _, v in hot)/n, 5),
                   top10=[[l, i, v] for (l, i), v in hot[:10]])
    return summary, dict(hot), counts


def traffic(folder, a, b):
    with (folder/'nvml.csv').open(newline='') as f:
        data = [[float(row[k]) for k in ('time', 'rx_kbs', 'tx_kbs', 'user', 'system')]
                for row in csv.DictReader(f) if a <= float(row['time']) <= b]
    duration = data[-1][0]-data[0][0]
    def integral(i):
        return round(sum((q[0]-p[0])*(p[i]+q[i])/2 for p, q in zip(data, data[1:])) / 1000, 1)
    return dict(rx_MB=integral(1), tx_MB=integral(2), sampled_s=round(duration, 2),
                cpu_s=round(sum(data[-1][3:])-sum(data[0][3:]), 3))


def summary(root, task, slots):
    folder = root/task
    d = load(folder/'trial.json')
    log = (folder/'events.log').read_text(encoding='utf-8')
    requests = re.findall(r'prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms .*?, (\d+) generated in (\d+) ms', log)
    cache = re.findall(r'cache hit rate: [\d.]+% \((\d+) hits / (\d+) lookups\)(?:; (\d+) more read)?', log)
    assert len(requests) == len(cache) and requests
    timing = re.findall(r'decode timing: (\d+) windows, .*?CPU ([\d.]+)\].*?; ([\d.]+) swaps/window', log)
    gpu = [line for line in log.splitlines() if line.startswith('strata decode GPU stages')]
    stages = []
    for line in gpu:
        total, n = re.search(r'total ([\d.]+) ms/window over (\d+) windows', line).groups()
        stages.append((int(n), float(total), sum(map(float, re.findall(r'waitCPU ([\d.]+)', line))),
                       sum(map(float, re.findall(r'PCIe grp ([\d.]+)', line)))))
    def weighted(data, i):
        return round(sum(float(x[0])*float(x[i]) for x in data)/sum(float(x[0]) for x in data), 3)
    hits, look, direct = (sum(int(row[i] or 0) for row in cache) for i in range(3))
    _, reused, read, pre_ms, tokens, gen_ms = (sum(int(row[i]) for row in requests) for i in range(6))
    before, after = d['before'], d['after']
    samples = d['samples']
    hot = counts = None
    out = dict(requests=len(requests), read=read, reused=reused, generated=tokens,
               prefill=round(read*1000/pre_ms, 1), decode=round(tokens*1000/gen_ms, 1),
               hits=hits, misses=look-hits, direct=direct,
               all_hit_pct=round(100*hits/(look+direct), 2), lookup_hit_pct=round(100*hits/look, 2),
               device=traffic(root, before['time'], after['time']),
               peak_gpu_mib=max(x[5] for x in samples), peak_rss_mib=max(x[3] for x in samples),
               median_W=round(median(x[7] for x in samples), 2), free_mib=min(x[1] for x in samples),
               hard_faults=after['hard_faults']-before['hard_faults'],
               page_file_delta_mib=after['page_file_mib']-before['page_file_mib'])
    if d['span'][1]:
        route, hot, counts = routes(root, d['span'], slots)
        out.update(route=route, swaps_per_window=weighted(timing, 2), host_pool_ms=weighted(timing, 1),
                   gpu_ms=weighted(stages, 1), waitCPU_ms=weighted(stages, 2), pcie_ms=weighted(stages, 3))
    if task != 'count':
        out.update(session_s=round(d['session_s'], 2), verified=d['verified'], completed=d.get('completed',d.get('exit')==0),
                   pytest=d['pytest'], first_delta_s=d['first_delta'][0],
                   median_delta_s=round(median(d['first_delta']), 3), observed_deltas=len(d['first_delta']),
                   tokens_per_wall_s=round(tokens/d['session_s'], 2))
    else:
        stream = re.search(r'(\d+) expert blobs streamed \(([\d.]+) MB\)', log)
        if stream:
            out.update(prefill_streamed_experts=int(stream[1]), prefill_streamed_MB=float(stream[2]))
        for f in (folder/'speed').glob('*.json'):
            x = load(f)
            out[x['kind']] = dict(ttft=x['ttft_s'], prefill=x['timings']['prompt_per_second'], decode=x['timings']['predicted_per_second'],
                                  median_W=median(s[7] for s in x['samples']))
    return out, hot, counts


def analyze(root):
    log = (root/'engine.log').read_text(errors='replace')
    slots = int(re.search(r'expert cache (\d+) slots', log)[1])
    free = int(re.search(r'(\d+) MiB of VRAM free with everything loaded', log)[1])
    assert '16384 of 278528 cells per QSA layer' in log
    if root.name == 'static':
        assert 'the adaptive tier is off' in log
    data = dict(slots=slots, free_after_load_mib=free)
    for task in (('oc','pi','count') if (root/'routes.bin').exists() else ('oc','pi')):
        data[task], hot, counts = summary(root, task, slots)
        if task == 'oc':
            oc_hot = hot
        if task == 'pi' and counts:
            data['pi_covered_by_oc_top'] = round(sum(counts[k] for k in oc_hot)/sum(counts.values()), 5)
    return data


if __name__ == '__main__':
    results = {Path(d).name: analyze(Path(d)) for d in sys.argv[1:]}
    target = 'results.json' if all('count' in x for x in results.values()) else 'replication.json'
    Path(target).write_text(json.dumps(results, indent=2)+'\n', encoding='utf-8', newline='\n')
