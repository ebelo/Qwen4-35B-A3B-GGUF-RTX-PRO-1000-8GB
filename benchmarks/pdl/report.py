"""Keep prompt hashes, performance and dispatch evidence. No paths or client data."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def metrics(r):
    s = r['samples']
    mid = s[0][0] + r['ttft_s']
    decode = [x for x in s if x[0] >= mid]
    t = r['timings']
    return dict(prompt=r['prompt_sha256'], answer=sha256(r['answer'].encode()).hexdigest(),
                prefill=t['prompt_per_second'], decode=t['predicted_per_second'],
                reused=t['cache_n'], accepted=t['draft_n_accepted'], drafted=t['draft_n'],
                wall=r['total_s'], ttft=r['ttft_s'], peak_gpu_mib=max(x[5] for x in s),
                peak_rss_mib=max(x[3] for x in s), min_free_mib=min(x[1] for x in s),
                power_w=median(x[7] for x in decode), clock_mhz=median(x[9] for x in decode),
                thermal=any(x[11] for x in s))


def results(root):
    dispatch = read(root / 'dispatch.json')
    data = {}
    for item in dispatch['counts']:
        if item.get('key', '').startswith(('pdl:', 'win pdl=', 'win groups=', 'capture T', 'win layer_ar=')):
            width, kind = item['scope']
            data.setdefault(f'T{width}/k{kind}', {})[item['key']] = item['n']
    answer = {}
    for p in sorted((root / 'quality').glob('*.json')):
        r = read(p)
        answer[p.stem] = dict(output=r['answer'], expected=r['expected'],
                              correct=' '.join(r['answer'].split()) == r['expected'])
    speed = {p.stem: metrics(read(p)) for p in sorted((root / 'speed').glob('*.json'))}
    lines = (root / 'engine.log').read_text(errors='replace').splitlines()
    startup = [s for s in lines if s.startswith(('strata: sm_120 ', 'strata verify: captured the ',
                                               'strata generate: token graph hit path:'))]
    if len(speed) != 6 or len(answer) != 6 or len(startup) < 8:
        raise ValueError('Incomplete run')
    return dict(launches=dispatch['launches'], counts=data, speed=speed, quality=answer, startup=startup)


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        root = Path(arg)
        report = results(root)
        Path(root.name + '.json').write_text(json.dumps(report, indent=2, sort_keys=True)+'\n',
                                              encoding='utf-8')
        speed = report['speed']
        print(root.name, report['launches'], report['counts'].get('T6/k1'))
        for k in ('prefill', 'decode', 'power_w', 'clock_mhz', 'peak_gpu_mib', 'peak_rss_mib'):
            values = [v[k] for key, v in speed.items() if k != 'prefill' or key.endswith('cold')]
            print(k, median(values), min(values), max(values))
        print('exact', sum(r['correct'] for r in report['quality'].values()))