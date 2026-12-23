"""Run sequential, fresh, single-engine experiments with dispatch reporting."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

import psutil

TOOLS = Path(__file__).resolve().parents[1] / 'sustained'
SERVER = """
import _thread, pathlib, runpy, sys, threading, time
def watch(stop):
    while not stop.exists():
        time.sleep(.2)
    _thread.interrupt_main()
threading.Thread(target=watch, args=(pathlib.Path(sys.argv.pop(1)),), daemon=True).start()
runpy.run_module('serve.server',run_name='__main__')
"""


@contextlib.contextmanager
def engine(base, root, overrides):
    if any(p.name() == 'strata.exe' for p in psutil.process_iter()):
        raise RuntimeError('Another Strata process is active')
    cfg = json.loads(base.read_text(encoding='utf-8-sig'))
    if cfg.get('host') != '127.0.0.1':
        raise ValueError('Use loopback')
    root.mkdir(parents=True, exist_ok=False)
    config = root / 'config.json'
    stop = root / 'stop'
    cfg.update(log=str(root / 'engine.log'), port=18391)
    config.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
    env = {k: v for k, v in os.environ.items() if not k.startswith('STRATA_')}
    env.update(overrides, STRATA_DISPATCH_REPORT=str(root / 'dispatch.json'))
    print(root.name, overrides, flush=True)
    with (root / 'server.log').open('w') as f:
        server = subprocess.Popen([sys.executable, '-u', '-c', SERVER, stop, '--engine', 'strata',
                                   '--config', config, '--port', str(cfg['port'])],
                                  cwd=cfg['cwd'], env=env, stdout=f, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 210
            while server.poll() is None and time.monotonic() < deadline:
                try:
                    with urllib.request.urlopen('http://127.0.0.1:18391/health', timeout=2) as r:
                        if json.load(r).get('loaded'):
                            p, = [p for p in psutil.process_iter() if p.name() == 'strata.exe']
                            if p.ppid() != server.pid or not Path(p.exe()).samefile(cfg['exe']):
                                raise RuntimeError('Unrelated engine')
                            break
                except OSError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('Startup failed')
            yield config
        finally:
            stop.touch()
            print('server exit', server.wait(timeout=90), flush=True)


def execute(tool, config, output, *args):
    subprocess.run([sys.executable, '-B', '-u', TOOLS / tool, config, output, *args], check=True)


if __name__ == '__main__':
    base, target = (Path(s).resolve() for s in sys.argv[1:3])
    options = {'stock': {}, 'q4off': {'STRATA_Q4_D_PDL': '0'},
               'off': {'STRATA_DF_PDL': '0'}, 'on': {'STRATA_DF_PDL': '1'}}
    for name in sys.argv[3:]:
        root = target / name
        with engine(base, root, options[name]) as config:
            execute('run.py', config, root / 'speed', '--sizes', '8192', '--lengths', '1024',
                    '--reps', '3')
            execute('quality.py', config, root / 'quality', '--short')
        if not (root / 'dispatch.json').exists():
            raise RuntimeError('Dispatch report missing')
