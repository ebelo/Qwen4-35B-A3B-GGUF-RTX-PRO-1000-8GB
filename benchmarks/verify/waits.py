"""Assign blocking host calls to completed verification windows in a single-context trace."""
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'profile'))
from trace import duration, union


def waits(path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    kernels = list(db.execute('''SELECT start,end,graphId,correlationId,value
        FROM CUPTI_ACTIVITY_KIND_KERNEL JOIN StringIds ON shortName=id'''))
    copies = list(db.execute('SELECT start,end,copyKind,bytes,graphId FROM CUPTI_ACTIVITY_KIND_MEMCPY'))
    api = list(db.execute('''SELECT start,end,correlationId,value,globalTid
        FROM CUPTI_ACTIVITY_KIND_RUNTIME JOIN StringIds ON nameId=id ORDER BY start'''))
    db.close()
    graph = {corr: g for _, _, g, corr, _ in kernels if g is not None}
    verify, = {g for _, _, g, _, k in kernels if k == 'route_topk_logits'}
    draft, = {g for _, _, g, _, k in kernels if k == 'select_walk_kernel'}
    commit, = {g for _, _, g, _, k in kernels if k == 'gdn_step_commit_layers_kernel'}
    stream = [(a, b, graph.get(i), name, thread) for a, b, i, name, thread in api
              if name.startswith(('cudaGraphLaunch', 'cudaStreamSynchronize'))]
    starts = [i for i, (_, _, g, _, _) in enumerate(stream) if g == verify]
    lo, hi = stream[starts[0]][0], stream[starts[-1]][0]
    gpu = union([(a, b) for a, b, *_ in kernels] + [(a, b) for a, b, *_ in copies])
    active = [(max(a, lo), min(b, hi)) for a, b in gpu if b > lo and a < hi]
    d2h = [(a, b, n, g) for a, b, k, n, g in copies if k == 2 and lo <= a < hi]
    assert all(g == draft for a, b, n, g in d2h)
    phases = {'verify': [], 'draft': []}
    for i, j in zip(starts, starts[1:]):
        batch = stream[i:j]
        assert len({s[4] for s in batch}) == 1
        assert [s[2] for s in batch] == [verify, None, commit, draft, None]
        for key, pos in [('verify', 1), ('draft', 4)]:
            a, b, _, call, _ = batch[pos]
            assert call.startswith('cudaStreamSynchronize')
            phases[key].append((a, b))
        subset = [(a, b, size) for a, b, size, _ in d2h if batch[0][0] <= a < stream[j][0]]
        assert sorted(n for a, b, n in subset) == [1536, 12288]
    result = dict(windows=len(starts)-1, wall_ns=hi-lo,
                  d2h_ns=duration((a, b) for a, b, *_ in d2h),
                  d2h_bytes=sum(x[2] for x in d2h))
    for name, spans in phases.items():
        exposed = duration(active + spans) - duration(active)
        result[name] = dict(calls=len(spans), wait_ns=duration(spans), outside_gpu_ns=exposed,
                            overlapping_gpu_ns=duration(spans)-exposed)
    return result


if __name__ == '__main__':
    print(json.dumps(waits(Path(sys.argv[1])), indent=2))
