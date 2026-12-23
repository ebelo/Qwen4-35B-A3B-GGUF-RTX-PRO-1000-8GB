"""Compare cache policies on isolated Windows Strata and offline WSL clients."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import uuid

import psutil

BENCH = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BENCH/d) for d in ('pdl', 'sustained')]
from experiment import engine, execute
from run import Monitor

memory = runpy.run_path(str(BENCH/'sustained/windows-memory.py'))['read']


def trial(name, cfg, root, args, proc):
    label = 'cache-' + uuid.uuid4().hex[:10]
    dest = root/name
    dest.mkdir()
    exe = args.fixture + '/../node_modules/.bin/'
    wsl = ['wsl.exe', '-d', 'Ubuntu-24.04', '--cd', args.fixture, '--']
    times = args.fixture + '/runs/' + label + '.times'
    log, routes = root/'engine.log', root/'routes.bin'
    offset = log.stat().st_size
    start = routes.stat().st_size if not args.clean else 0
    before = memory(proc)
    monitor = Monitor(proc)
    try:
        if name == 'oc':
            cmd = wsl + ['env', 'BENCH_PORT=18391', 'BENCH_TIMES=' + times,
                         'python3', 'oc.py', label, exe+'openclaw']
            r = subprocess.run(cmd, timeout=270, stdout=subprocess.PIPE, check=True)
            result = json.loads(r.stdout)
        elif name == 'pi':
            os.environ['WSLENV'] = 'BENCH_TIMES:BENCH_CALL_LIMIT'
            os.environ['BENCH_CALL_LIMIT'] = '12'
            os.environ['BENCH_TIMES'] = times
            execute('pi-trials.py', cfg, dest, args.fixture, exe+'pi', '--label', label, '--reps', '1')
            result = json.loads((dest/'pi-1.json').read_text())
        else:
            execute('windows-memory.py', cfg, dest/'speed', '--sizes', '8192', '--lengths', '1024', '--reps', '1')
            result = {}
    finally:
        monitor.stop()
    after = memory(proc)
    end = routes.stat().st_size if not args.clean else 0
    with log.open('rb') as f:
        f.seek(offset)
        events = f.read().decode(errors='replace')
    (dest/'events.log').write_text(events, encoding='utf-8')
    if name != 'count':
        times_out = subprocess.run(wsl+['cat', times], capture_output=True, text=True)
        result['first_delta'] = [float(x) for x in times_out.stdout.splitlines()]
    result.update(label=label, samples=monitor.samples, before=before, after=after, span=[start, end])
    (dest/'trial.json').write_text(json.dumps(result), encoding='utf-8')
    print(name, label, result.get('session_s'), result.get('verified'), result.get('pytest'),
          'routes', end-start, 'requests', events.count('decode expert cache'), flush=True)
    if 'decode expert cache' not in events:
        raise RuntimeError('No agent traffic, inspect private logs')


def main(args, mode):
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    root = out/mode
    cfg = json.loads(args.config.read_text(encoding='utf-8-sig'))
    a = cfg['args']
    if not args.clean:
        a.extend(['--dump-routing', str(root/'routes.bin')])
    extra = {'STRATA_DECODE_TIMING': '1', 'STRATA_VERIFY_PROFILE': '1', 'STRATA_PREFILL_TIMING': '1'}
    if args.clean:
        extra.clear()
    if mode == 'static':
        a.extend(['--adapt-every', '0', '--adapt-swaps', '0'])
    elif mode in ('fixed1300', 'fixed1000'):
        a[a.index('--expert-cache')+1] = mode[5:]
    elif mode == 'nofetch':
        extra['STRATA_ADAPT_FETCH'] = '0'
    elif mode != 'auto':
        raise ValueError(mode)
    base = out/(mode+'.json')
    base.write_text(json.dumps(cfg), encoding='utf-8')
    with engine(base, root, extra) as path:
        proc, = [p for p in psutil.process_iter() if p.name() == 'strata.exe']
        sampler = subprocess.Popen([sys.executable, '-B', BENCH/'profile/sample.py', root/'nvml.csv', '900'])
        for task in (('oc', 'pi') if args.clean else ('oc', 'pi', 'count')):
            trial(task, path, root, args, proc)
    if sampler.wait(timeout=15):
        raise RuntimeError('NVML sample failed')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('config', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('fixture', help='WSL folder with oc.py, ../node_modules and prepared Pi fixture')
    ap.add_argument('--clean', action='store_true', help='Agent-only replication without engine diagnostics')
    ap.add_argument('modes', nargs='+')
    args = ap.parse_args()
    for mode in args.modes:
        main(args, mode)
