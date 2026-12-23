"""Publish compact metrics and output fingerprints from compare.py."""
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import sys


def analyze(root):
    log = (root / 'engine.log').read_text(errors='replace')
    slots = int(re.search(r'expert cache (\d+) slots', log)[1])
    timings = [dict(tokens=int(n), gpu_ms=int(ms), qsa_attn_ms=int(attn))
               for n, ms, attn in re.findall(
                   r'prefill timing \(layer-major\): (\d+) tokens, GPU timeline (\d+) ms:.*? qsa attn (\d+) ', log)]
    trials = {}
    for p in sorted([*(root/'speed').glob('*.json'), *(root/'quality').glob('*.json'), root/'code.json']):
        d = json.loads(p.read_text(encoding='utf-8'))
        t, s = d['timings'], d['samples']
        trials[p.stem] = row = dict(prompt_sha256=d['prompt_sha256'], prompt=t['prompt_n'],
                                    cached=t['cache_n'], generated=t['predicted_n'], finish=d['finish'],
                                    ttft_s=d['ttft_s'], prefill=t['prompt_per_second'],
                                    decode=t['predicted_per_second'], answer_sha256=hashlib.sha256(
                                        d['answer'].encode()).hexdigest(),
                                    watts=round(median(v[7] for v in s), 2), gpu_mib=max(v[5] for v in s),
                                    rss_mib=max(v[3] for v in s), free_mib=min(v[1] for v in s))
        if 'expected' in d:
            row.update(output=d['answer'], correct=' '.join(d['answer'].split()) == d['expected'])
    assert len(trials) == 13 and len(timings) >= 3
    # Record the first snapshot before subsequent requests accumulate in the counters.
    hits, reads, raw = re.search(
        r'strata serve: KV streaming: ([0-9.]+)% of (\d+) block reads hit VRAM, ([0-9.]+) MiB', log).groups()
    first = dict(hit_pct=float(hits), reads=int(reads), reported_mib=float(raw))
    return dict(slots=slots, first_snapshot=first, prefill=timings, trials=trials)


if __name__ == '__main__':
    data = {mode: analyze(Path(sys.argv[1])/mode) for mode in ('k8v4', 'q4_0')}
    for mode, entry in data.items():
        rows = entry['trials']
        print(mode, entry['slots'], entry['prefill'], sum(r.get('correct', False) for r in rows.values()),
              max(r['gpu_mib'] for r in rows.values()), max(r['rss_mib'] for r in rows.values()))
        for k in ('cold', 'warm', 'retrieval', 'correction', 'code'):
            print(k, *[round(median(v[m] for key, v in rows.items() if key.endswith(k)), 3)
                        for m in ('prompt', 'cached', 'generated', 'ttft_s', 'prefill', 'decode', 'watts')])
    for k, a in data['k8v4']['trials'].items():
        b = data['q4_0']['trials'][k]
        assert a['prompt_sha256'] == b['prompt_sha256']
        if a['answer_sha256'] != b['answer_sha256']:
            print('Different output', k)
    Path('results.json').write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8', newline='\n')
