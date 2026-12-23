"""Exercise the process-group stop against a fake bridge with no model or network."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(os.name == 'posix', 'WSL fixture')
class RepetitionTest(unittest.TestCase):
    def test_repeat_and_reset(self):
        self.check_limit(0, 15)

    def test_total_calls(self):
        self.check_limit(8, 9)

    def check_limit(self, limit, expected):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(Path(__file__).with_name('run.py'), root / 'run.py')
            (root / 'prompt.txt').write_text('test')
            (root / 'check-invariant.py').write_text('')
            fixture = root / 'fixture'
            subprocess.run(['git', 'init', '-q', fixture], check=True)
            subprocess.run(['git', '-c', 'user.name=fixture', '-c', 'user.email=f@example.org',
                            'commit', '-qm', 'fixture', '--allow-empty'], cwd=fixture, check=True)
            (root / 'bridge.py').write_text("""import json, time
for i, v in enumerate([1]*7 + [2]*8):
    print(json.dumps(dict(type='tool_execution_start', toolName='read',
                          toolCallId=str(i), args={'file': v})), flush=True)
time.sleep(3)
""")
            subprocess.run([sys.executable, root / 'run.py', 'guard'], cwd=root, timeout=15,
                           env=dict(os.environ, PI_BIN='unused', BENCH_REPEAT_LIMIT='8',
                                    BENCH_CALL_LIMIT=str(limit)),
                           capture_output=True)
            result = json.loads((root / 'runs' / 'guard.json').read_text())
            self.assertEqual(result['tool_calls'], expected)
            self.assertTrue(result['loop_stopped'])
            self.assertFalse(result['completed'])
            self.assertFalse(result['timed_out'])


if __name__ == '__main__':
    unittest.main()