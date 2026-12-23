"""Summarize an Nsight Systems SQLite export from one Strata CUDA context.

Do not distribute the export. Names, paths and command lines can be sensitive.
"""
import argparse
from collections import Counter, defaultdict
import json
import sqlite3
from pathlib import Path


def union(ranges):
    merged = []
    for start, end in sorted(ranges):
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = merged[-1][0], max(end, merged[-1][1])
        else:
            merged.append((start, end))
    return merged


def duration(ranges):
    return sum(b - a for a, b in union(ranges))


def analyze(db):
    c = sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)
    kernels = list(c.execute('''SELECT start,end,graphId,correlationId,value
        FROM CUPTI_ACTIVITY_KIND_KERNEL JOIN StringIds ON shortName=id'''))
    if len(list(c.execute('SELECT DISTINCT globalPid,contextId FROM CUPTI_ACTIVITY_KIND_KERNEL'))) != 1:
        raise ValueError('Require one process and context')
    # Select complete verify-to-verify intervals. A partial initial graph may be in flight.
    verify, = {g for _, _, g, _, k in kernels if k == 'route_topk_logits'}
    draft, = {g for _, _, g, _, k in kernels if k == 'select_walk_kernel'}
    commit, = {g for _, _, g, _, k in kernels if k == 'gdn_step_commit_layers_kernel'}
    launches = {i: a for a, i, n in c.execute('''SELECT start,correlationId,value
        FROM CUPTI_ACTIVITY_KIND_RUNTIME JOIN StringIds ON nameId=id''')
                if n.startswith('cudaGraphLaunch')}
    starts = sorted({launches[i] for _, _, g, i, _ in kernels if g == verify and i in launches})
    lo, hi = starts[0], starts[-1]
    total = hi - lo
    if total <= 0 or len({draft, verify, commit}) != 3:
        raise ValueError('Expected distinct graphs and complete verification windows')
    ranges = defaultdict(list)
    counts, volumes = Counter(), Counter()

    def add(label, a, b):
        if a < hi and b > lo:
            ranges[label].append((max(a, lo), min(b, hi)))
            counts[label] += 1

    for a, b, g, _, kernel in kernels:
        add('kernels', a, b)
        add({verify: 'verify', draft: 'draft', commit: 'commit'}.get(g, 'other'), a, b)
        if kernel in ('fetch_blobs_kernel', 'wait_flag_ge_kernel', 'gdn_out_norm_pdl_kernel'):
            add(kernel, a, b)
        if kernel.startswith(('native_gu_', 'native_down_')):
            add('expert_gu_down', a, b)
    for a, b, n in c.execute('''SELECT start,end,value FROM CUPTI_ACTIVITY_KIND_RUNTIME
                                  JOIN StringIds ON id=nameId'''):
        add('api', a, b)
        if 'Synchronize' in n:
            add('sync', a, b)
        elif 'Launch' in n:
            add('graph_launch' if 'Graph' in n else 'kernel_launch', a, b)
    for a, b, kind, size in c.execute('SELECT start,end,copyKind,bytes FROM CUPTI_ACTIVITY_KIND_MEMCPY'):
        label = {1: 'H2D', 2: 'D2H'}[kind]
        add(label, a, b)
        add('copies', a, b)
        if lo <= a < hi:
            volumes[label] += size
    c.close()
    gpu = union(ranges['kernels'] + ranges['copies'])
    spans = {k: duration(v) for k, v in ranges.items()}
    busy = duration(gpu)
    gaps = [b - a for a, b in zip([lo] + [y for _, y in gpu], [x for x, _ in gpu] + [hi])]
    assert sum(gaps) == total - busy
    split = dict(kernel_only=busy-spans['copies'], copy_only=busy-spans['kernels'],
                 both=spans['kernels'] + spans['copies'] - busy, neither=total-busy)
    assert sum(split.values()) == total and min(split.values()) >= 0
    overlaps = {k: busy + spans[k] - duration(gpu + ranges[k]) for k in ('api', 'sync')}
    return dict(windows=len(starts)-1, span_ns=total, exclusive_ns=split, largest_gap_ns=max(gaps),
                gaps_over_100us=sum(g > 100000 for g in gaps), union_ns=spans, counts=dict(counts),
                gpu_overlap_ns=overlaps, bytes_by_copy_start=dict(volumes))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('export', type=Path)
    print(json.dumps(analyze(parser.parse_args().export), indent=2))
