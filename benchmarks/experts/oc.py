"""Run a disposable OpenClaw coding turn in WSL without channels or shell tools."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

base = Path.cwd()
home = base/'runs'/sys.argv[1]
home.mkdir(parents=True)
repo = home/'fixture'
subprocess.run(['git', 'clone', '-q', '--no-local', '--depth', '1', str(base/'fixture'), str(repo)], check=True)
oc = sys.argv[2]
env = {k: v for k, v in os.environ.items() if k in
       ('PATH', 'WSL_INTEROP', 'WSL_DISTRO_NAME', 'LANG', 'USER', 'LOGNAME', 'BENCH_PORT', 'BENCH_TIMES')}
env.update(HOME=str(home), OPENCLAW_HOME=str(home), OPENCLAW_STATE_DIR=str(home/'state'),
           OPENCLAW_CONFIG_PATH=str(home/'openclaw.json'), OPENCLAW_NO_RESPAWN='1', OPENCLAW_HIDE_BANNER='1')
provider = json.loads((base/'pi-agent/models.json').read_text())['providers']['qwen4-windows']
assert provider['baseUrl'] == 'http://127.0.0.1:18111/v1'
provider['models'][0]['compat'] = provider.pop('compat')
config = dict(models=dict(mode='replace', providers={'qwen4-windows': provider}),
              agents=dict(defaults=dict(workspace=str(repo), skipBootstrap=True, thinkingDefault='off',
                                        model=dict(primary='qwen4-windows/qwen4-local'))),
              tools=dict(allow=['read', 'edit'], fs=dict(workspaceOnly=True)),
              update=dict(checkOnStart=False))
(home/'openclaw.json').write_text(json.dumps(config))
prompt = ('Fix local_agent_bench/react.py. A plain-text final answer after a successful tool observation '
          'is wrongly marked INVALID_TOOL_SYNTAX. A plain-text answer before any tool call must still be invalid. '
          'Read local_agent_bench/react.py once. Edit its parse_action ValueError branch. Use the existing calls list. '
          'Do not inspect any other files or tests. The harness runs tests independently. Stop after the edit and summarize briefly.')
cmd = [sys.executable, str(base/'bridge.py'), oc, 'agent', '--local', '--agent', 'main',
       '--thinking', 'off', '--json', '--timeout', '120', '-m', prompt]
start = time.monotonic()
with (home/'output.json').open('w') as out, (home/'errors.txt').open('w') as err:
    child = subprocess.Popen(cmd, cwd=repo, env=env, stdout=out, stderr=err, start_new_session=True)
    times = Path(env['BENCH_TIMES'])
    while child.poll() is None:
        if time.monotonic()-start > 150 or (times.exists() and len(times.read_text().splitlines()) >= 9):
            os.killpg(child.pid, signal.SIGTERM)
            break
        time.sleep(.25)
    rc = child.wait(timeout=20)
seconds = time.monotonic()-start
diff = subprocess.check_output(['git', 'diff', 'HEAD', '--name-only'], cwd=repo, text=True).splitlines()
tests = subprocess.run(['python3', '-m', 'pytest', '-q'], cwd=repo, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
invariant = subprocess.run([sys.executable, str(base/'check-invariant.py')], cwd=repo,
                           capture_output=True, timeout=30)
result = dict(session_s=seconds, exit=rc, files_changed=diff, pytest=tests.stdout.strip().splitlines()[-1],
              verified=diff == ['local_agent_bench/react.py'] and tests.returncode == invariant.returncode == 0)
print(json.dumps(result), flush=True)
