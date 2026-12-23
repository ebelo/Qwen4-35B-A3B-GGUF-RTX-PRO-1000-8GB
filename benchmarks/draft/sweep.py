"""Screen Windows Qwen4 drafter settings in a private output directory."""
import argparse
import json
from pathlib import Path
import sys
import psutil

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / name) for name in ('pdl', 'sustained')]
from experiment import engine, execute
from run import run_one, tokenizer, workload

TASK = """Write a Python 3 module for a checkout system using only the standard library.
Implement a frozen Line dataclass and a Receipt with discount codes, fixed-point currency parsing,
tax calculation with ROUND_HALF_EVEN, cancellation, immutable snapshots and JSON serialization.
Reject invalid quantities and currencies. Preserve line order. Include type hints, brief docstrings,
and a unittest suite with 10 tests including boundary values. Return the complete runnable module
as plain Python with no Markdown or comments outside the code."""
PROFILES = {'stock': (6, .35), 'w4': (4, .35), 'w8': (8, .35),
            'low': (6, .15), 'high': (6, .60), 'mtp': (4, None), 'none': (2, None)}


def configure(base, name, directory):
    cfg = json.loads(base.read_text(encoding='utf-8-sig'))
    width, conf = PROFILES[name]
    args = cfg['args']
    if conf is None:
        args = args[:args.index('--draft')] + ['--spec', str(width), '--suffix-draft', '0']
        if name == 'mtp':
            args += ['--draft', 'mtp', '--mtp', str(directory / 'mtp-rt')]
    else:
        args[args.index('--spec')+1] = str(width)
        args[args.index('--draft-conf')+1] = str(conf)
        if width > 6:
            args += ['--draft-cap', str(width)]
    cfg['args'] = args
    dest = directory / (name + '.json')
    dest.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
    return dest


def screen(args, name):
    root = args.directory / name
    base = configure(args.base, name, args.directory)
    options = {'STRATA_DECODE_TIMING': '1', 'STRATA_SPEC_TRACE': str(root / 'rounds.txt')}
    with engine(base, root, options) as config:
        cfg = json.loads(config.read_text(encoding='utf-8'))
        proc, = [p for p in psutil.process_iter() if p.name() == 'strata.exe']
        tok = tokenizer(cfg)
        text = workload(tok, 8192, '181921024')
        speed = root / 'speed'
        speed.mkdir()
        for kind, prompt, count in [('cold', text, 1024), ('warm', text, 1024),
                                    ('code', TASK, 512), ('code-repeat', TASK, 512)]:
            result = run_one(cfg, proc, speed / (kind + '.json'), prompt, count, kind=kind)
            if result['usage']['completion_tokens'] != count:
                raise RuntimeError('Unexpected completion length')
            if kind in ('cold', 'warm') and result['usage']['prompt_tokens'] != 8192:
                raise RuntimeError('Wrong prompt size')
            if name == 'none' and result['timings'].get('draft_n', 0):
                raise RuntimeError('Unexpected drafting')
            if result['timings']['predicted_per_second'] < 15:
                raise RuntimeError('Stop slow run')
        execute('quality.py', config, root / 'quality', '--short')
        execute('pi-trials.py', config, root / 'pi', args.fixture, args.pi, '--label',
                args.label + '-' + name, '--reps', '1')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('base', type=Path)
    ap.add_argument('directory', type=Path)
    ap.add_argument('fixture')
    ap.add_argument('pi')
    ap.add_argument('label')
    ap.add_argument('profiles', nargs='+', choices=PROFILES)
    opts = ap.parse_args()
    opts.directory = opts.directory.resolve()
    opts.directory.mkdir(parents=True, exist_ok=True)
    for profile in opts.profiles:
        screen(opts, profile)
