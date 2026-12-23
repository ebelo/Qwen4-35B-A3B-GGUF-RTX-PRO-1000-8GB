"""Test shipped Windows cache formats under the same allocated and actual context."""
import json
from pathlib import Path
import sys
import psutil

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE / d) for d in ('pdl', 'sustained', 'draft')]
from experiment import engine, execute
from run import run_one
from quality import cases
from sweep import TASK


def compare(base, out, mode):
    root = out / mode
    cfg = json.loads(base.read_text(encoding='utf-8-sig'))
    cfg['args'][cfg['args'].index('--kv')+1] = mode
    path = out / (mode + '.json')
    path.write_text(json.dumps(cfg), encoding='utf-8')
    with engine(path, root, {'STRATA_PREFILL_TIMING': '1', 'STRATA_DECODE_TIMING': '1'}) as config:
        cfg = json.loads(config.read_text(encoding='utf-8'))
        proc, = [p for p in psutil.process_iter() if p.name() == 'strata.exe']
        execute('windows-memory.py', config, root / 'speed', '--sizes', '8192', '--lengths',
                '512', '--reps', '2')
        qual = root / 'quality'
        qual.mkdir()
        for name, prompt, expected in cases():
            row = run_one(cfg, proc, qual / (name + '.json'), prompt, 64, task=name, expected=expected)
            print(name, ' '.join(row['answer'].split()) == expected, flush=True)
            if name == 'correction':
                text = prompt[:prompt.rindex('\nCopy the primary')] + '\nIgnore the records above.\n' + TASK
                run_one(cfg, proc, root / 'code.json', text, 512, task='code')


if __name__ == '__main__':
    base, out = [Path(s).resolve() for s in sys.argv[1:3]]
    out.mkdir(exist_ok=True, parents=True)
    for mode in sys.argv[3:]:
        if mode not in ('q4_0', 'k8v4'):
            raise ValueError(mode)
        compare(base, out, mode)
