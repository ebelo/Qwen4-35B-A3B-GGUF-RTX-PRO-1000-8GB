"""Aggregate issued-window evidence without saving paths, token IDs, or Pi content."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import sys


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def round_counts(root):
    requests = []
    path = root / 'rounds.txt'
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith('# request prompt '):
                requests.append([])
            elif line.startswith('R '):
                requests[-1].append(tuple(map(int, line.split()[2:5])))
    return requests


def histogram(groups):
    cases = [r for req in groups for r in req]
    return dict(rounds=len(cases), width=dict(Counter(t for t, a, s in cases)),
                accepted=dict(Counter(a for t, a, s in cases)),
                suffix=sum(s for t, a, s in cases))


def telemetry(r):
    samples = r['samples']
    return dict(peak_gpu_mib=max(s[5] for s in samples), peak_rss_mib=max(s[3] for s in samples),
                watt=round(median(s[7] for s in samples), 2),
                clock=median(s[9] for s in samples), thermal=any(s[11] for s in samples))


def report(root):
    raw = (root / 'engine.log').read_text(errors='replace').splitlines()
    timers = [line for line in raw if line.startswith('strata decode timing:')]
    rounds = round_counts(root)
    samples = {}
    for i, key in enumerate(['cold', 'warm', 'code', 'code-repeat']):
        r = read(root / 'speed' / (key + '.json'))
        info = dict(prompt=r['prompt_sha256'], answer=hashlib.sha256(r['answer'].encode()).hexdigest(),
                    usage=r['usage']['prompt_tokens'], ttft=r['ttft_s'], timing=r['timings'],
                    **telemetry(r))
        if timers:
            line = timers[i]
            for label, pattern in [('windows', r'timing: (\d+) windows'),
                                   ('tokens_per_window', r'([\d.]+) tokens/window'),
                                   ('verify_ms', r'verify ([\d.]+)'), ('draft_ms', r'draft ([\d.]+)')]:
                info[label] = float(re.search(pattern, line).group(1))
        if rounds:
            info['histogram'] = histogram([rounds[i]])
            if sum(a for t, a, s in rounds[i]) != r['timings'].get('draft_n_accepted', 0):
                raise ValueError(f'Acceptance mismatch {key}')
        samples[key] = info
    quality = {}
    for path in sorted((root / 'quality').glob('*.json')):
        r = read(path)
        quality[path.stem] = dict(answer=r['answer'], expected=r['expected'],
                                  exact=' '.join(r['answer'].split()) == r['expected'])
    pi = read(root / 'pi' / 'pi-1.json')
    trial = {key: pi[key] for key in ('session_s', 'verified', 'pytest', 'tool_calls', 'timed_out',
                                      'assistant_turns', 'commit', 'pi_version', 'cache_fraction')}
    trial.update(exit_code=pi['pi_exit_code'], first_pass=pi['first_agent_pass_s'],
                 completed=pi.get('completed', pi['pi_exit_code'] == 0 and not pi['timed_out']),
                 loop_stopped=pi.get('loop_stopped'))
    trial.update(tool_errors=len(pi['tool_errors']), **telemetry(pi))
    if rounds:
        trial['histogram'] = histogram(rounds[10:])
    totals = [re.search(r'(\d+) generated in (\d+) ms.*drafts accepted (\d+) of (\d+)', e)
              for e in pi['events'] if e.startswith('strata serve: prompt ')]
    if totals and all(totals):
        n, ms, accepted, drafted = [sum(int(m[i]) for m in totals) for i in range(1, 5)]
        trial.update(tokens=n, generated_ms=ms, decode=round(n*1000/ms, 2), accepted=accepted,
                     drafted=drafted)
    if len(quality) != 6:
        raise ValueError('Missing quality cases')
    return dict(samples=samples, quality=quality, pi=trial)


if __name__ == '__main__':
    for path in sys.argv[1:]:
        root = Path(path)
        data = report(root)
        Path(root.name + '.json').write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
        print(root.name, [r['timing']['predicted_per_second'] for r in data['samples'].values()],
              sum(q['exact'] for q in data['quality'].values()), data['pi']['verified'],
              round(data['pi']['session_s'], 1), data['pi'].get('decode'))
