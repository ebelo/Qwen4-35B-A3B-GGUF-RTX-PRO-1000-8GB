"""Run the same cold/warm requests, coding trial and correction test for each PLE reader."""
import argparse
import json
from pathlib import Path
import sys
import time
import psutil

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS / 'pdl'))
from experiment import engine, execute


def compare(a, mode):
    root = a.directory / mode
    cfg = json.loads(a.config.read_text(encoding='utf-8-sig'))
    if '--ple-io' in cfg['args']:
        raise ValueError('Start with the automatic profile')
    if mode != 'auto':
        cfg['args'] += ['--ple-io', mode]
    base = a.directory / (mode + '.json')
    base.write_text(json.dumps(cfg), encoding='utf-8')
    if psutil.virtual_memory().available < 38 * 2**30:
        raise RuntimeError('Low free memory before launch')
    start = time.perf_counter()
    opts = dict(STRATA_PREFILL_TIMING='1', STRATA_DECODE_TIMING='1', STRATA_ADAPT_FETCH='0')
    with engine(base, root, opts) as config:
        (root / 'startup.txt').write_text(str(time.perf_counter()-start))
        if psutil.virtual_memory().available < 8 * 2**30:
            raise RuntimeError('Low free memory after launch')
        execute('windows-memory.py', config, root / 'speed', '--sizes', '8192',
                '--lengths', '512', '--reps', '2')
        execute('pi-trials.py', config, root / 'pi', a.fixture, a.pi,
                '--label', a.label + '-' + mode, '--reps', '1')
        def speed(folder):
            return sum(json.loads(path.read_text())['timings']['predicted_per_second']
                       for path in (folder / 'speed').glob('*.json')) / 4
        if (a.directory / 'auto' / 'speed').exists() and speed(root) < 0.80 * speed(a.directory / 'auto'):
            print('Skipping long pass after slow screen', mode)
            execute('quality.py', config, root / 'quality', '--short')
        else:
            execute('quality.py', config, root / 'quality')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('config', type=Path)
    ap.add_argument('directory', type=Path)
    ap.add_argument('fixture')
    ap.add_argument('pi')
    ap.add_argument('label')
    ap.add_argument('modes', nargs='+', choices=['auto', 'mmap', 'ram', 'direct', 'anon'])
    a = ap.parse_args()
    a.directory = a.directory.resolve()
    a.directory.mkdir(parents=True, exist_ok=True)
    for mode in a.modes:
        compare(a, mode)
