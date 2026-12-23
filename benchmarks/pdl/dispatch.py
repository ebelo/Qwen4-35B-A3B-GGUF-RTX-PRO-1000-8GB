"""Read Strata's STRATA_DISPATCH_REPORT without printing paths or arbitrary keys."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re


def summarize(raw):
    """Keep eager notes separate from capture notes and actual graph launch counts."""
    groups = defaultdict(Counter)
    for item in raw['counts']:
        width, kind = item['scope']
        name = 'eager' if [width, kind] == [-1, -1] else f'T{int(width)}/k{int(kind)}'
        key = item.get('key', '')
        if key.startswith('pdl: launch with a programmatic edge'):
            groups[name]['programmatic'] += int(item['n'])
        elif key.startswith('pdl: ordinary launch inside a PDL window'):
            groups[name]['ordinary'] += int(item['n'])
        elif key.startswith(('win pdl=0 ', 'win pdl=1 ')):
            groups[name][key.split()[1]] += int(item['n'])
    for name, n in raw['launches'].items():
        if not re.fullmatch(r'T\d+/k\d+', name):
            raise ValueError('Unrecognized launch scope')
        groups[name]['launches'] += int(n)
    rows = {}
    for name, notes in groups.items():
        if name == 'eager':
            rows[name] = dict(notes)
            continue
        states = [key for key in ('pdl=0', 'pdl=1') if notes[key]]
        state = {0: 'unknown', 2: 'mixed'}.get(len(states))
        if state is None:
            state = states[0]
        rows[name] = dict(window=state, launches=notes['launches'],
                          programmatic=notes['programmatic'], ordinary=notes['ordinary'])
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(json.loads(args.path.read_text(encoding='utf-8-sig'))),
                     indent=2, sort_keys=True))


if __name__ == '__main__':
    main()