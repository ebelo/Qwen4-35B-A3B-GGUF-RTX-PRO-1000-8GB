"""Extract table mode, memory counters, timing and parity from the private trial directories."""
import csv
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import sys


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def server(root):
    def deltas(a, b):
        return {k: b[k]-a[k] for k in ('hard_faults', 'all_faults', 'read_bytes', 'page_file_mib')}

    rows = {}
    with (root.parent / 'process.csv').open(newline='') as f:
        points = [{k: float(v) for k, v in e.items() if k != 'mode'}
                  for e in csv.DictReader(f) if e['mode'] == root.name]
    for p in sorted([*(root / 'speed').glob('*.json'), *(root / 'quality').glob('*.json'),
                     *(root / 'pi').glob('*.json')]):
        item = read(p)
        samples = item['samples']
        result = dict(rss_mib=max(x[3] for x in samples), peak_gpu_mib=max(x[5] for x in samples),
                      min_free_mib=min(x[1] for x in samples), watt=round(median(x[7] for x in samples), 2),
                      page_file_mib=[min(x[2] for x in samples), max(x[2] for x in samples)])
        if 'timings' in item:
            t = item['timings']
            result.update(prompt=item['prompt_sha256'], answer=hashlib.sha256(item['answer'].encode()).hexdigest(),
                          prompt_n=t['prompt_n'], reused=t['cache_n'], prefill=t['prompt_per_second'],
                          ttft_s=item['ttft_s'], decode=t['predicted_per_second'])
            if 'expected' in item:
                result.update(output=item['answer'], correct=' '.join(item['answer'].split()) == item['expected'])
        else:
            result.update({k: item[k] for k in ('session_s', 'verified', 'completed', 'tool_calls',
                                                'pytest', 'loop_stopped')})
        memory = root / 'memory' / p.name
        if memory.exists():
            q = read(memory)
            result['process'] = deltas(q['before'], q['after'])
        else:
            seq = [row for row in points if samples[0][0] <= row['time'] <= samples[-1][0]]
            if len(seq) >= 2:
                result['in_flight'] = dict(span_s=round(seq[-1]['time'] - seq[0]['time'], 2),
                                           **deltas(seq[0], seq[-1]))
        rows[p.stem] = result
    logs = (root / 'engine.log').read_text(errors='replace')
    timers = [dict(tokens=int(n), timeline_ms=int(t), ple_ms=int(ple))
              for n, t, ple in re.findall(r'prefill timing \(layer-major\): (\d+) tokens, GPU timeline (\d+) ms:.*? ple (\d+) ', logs)]
    return dict(start_s=round(float((root / 'startup.txt').read_text()), 2),
                locked='PLE table locked in RAM' in logs, released='PLE table lock given back' in logs,
                layers=timers, trials=rows)


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        root = Path(arg)
        data = server(root)
        Path(root.name + '.json').write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
        cases = data['trials']
        m = [v for k, v in cases.items() if k.startswith('8192')]
        long = cases.get('retrieval', {})
        print(root.name, data['start_s'], data['locked'], data['released'], len(m),
              median(v['decode'] for v in m), sum(v['process']['hard_faults'] for v in m),
              max(v['rss_mib'] for v in m), cases['pi-1']['session_s'], cases['pi-1']['verified'],
              long.get('prefill'), long.get('in_flight'), data['layers'][-1:])
