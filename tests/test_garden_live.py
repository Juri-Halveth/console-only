import contextlib
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

source = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(source))
def load(name):
    spec = importlib.util.spec_from_file_location(name, source / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

garden = load('garden')
live = load('garden_live')


class GardenLiveTests(unittest.TestCase):
    def seed(self, root):
        with contextlib.redirect_stdout(io.StringIO()):
            garden.init(root)
            garden.append(root, 'seed', 'Konsole')
            garden.append(root, 'branch', 'Welten', 'Konsole')

    def test_explicit_process_logs_start_exit_and_utf8_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.seed(root)
            with contextlib.redirect_stdout(io.StringIO()):
                result = live.run_command(root, 'Welten',
                    [sys.executable, '-c', 'print("Grün ✦")'], garden.read, garden.store)
            self.assertEqual(result, 0)
            data = live.state(root, garden.read, garden.store)
            self.assertEqual([e['kind'] for e in data['runs']], ['run-start', 'run-end'])
            self.assertEqual(data['runs'][1]['output'].strip(), 'Grün ✦')
            self.assertEqual(data['runs'][1]['result'], 'EXITED')
            self.assertEqual(data['runs'][1]['exitCode'], 0)
            self.assertEqual(data['runs'][0]['runId'], data['runs'][1]['runId'])
            self.assertEqual(len(data['garden']), 2)

    def test_failed_and_unknown_node_preserve_distinct_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.seed(root)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(live.run_command(root, 'Welten',
                    [sys.executable, '-c', 'raise SystemExit(7)'], garden.read, garden.store), 1)
            self.assertEqual(live.read_runs(root, garden.store)[-1]['exitCode'], 7)
            before = live.path(root, garden.store).read_bytes()
            with self.assertRaises(ValueError):
                live.run_command(root, 'Unbekannt', [sys.executable, '-c', 'print("x")'],
                                 garden.read, garden.store)
            self.assertEqual(live.path(root, garden.store).read_bytes(), before)
            live.path(root, garden.store).write_bytes(before.replace(b'EXITED', b'ALTERED'))
            with self.assertRaisesRegex(ValueError, 'Kette beschädigt'):
                live.state(root, garden.read, garden.store)

    def test_end_receipt_space_is_reserved_before_starting_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.seed(root)
            with patch.object(live, 'capture', return_value=('EXITED', 0, 'Grün')):
                live.run_command(root, 'Welten', ['demo'], garden.read, garden.store)
            target = live.path(root, garden.store)
            before = target.read_bytes()
            start_size = len(before.splitlines(keepends=True)[0])
            available = len(before) + start_size + 1
            with patch.object(live, 'MAX_LEDGER_BYTES', available), patch.object(live, 'capture') as capture:
                with self.assertRaisesRegex(ValueError, 'zu wenig Platz'):
                    live.run_command(root, 'Welten', ['demo'], garden.read, garden.store)
                capture.assert_not_called()
                self.assertEqual(len(live.read_runs(root, garden.store)), 2)
            with patch.object(live, 'LIMIT', 3), patch.object(live, 'capture') as capture:
                with self.assertRaisesRegex(ValueError, 'Ereignislimit'):
                    live.run_command(root, 'Welten', ['demo'], garden.read, garden.store)
                capture.assert_not_called()
            self.assertEqual(target.read_bytes(), before)

    def test_overlapping_commands_keep_two_complete_chained_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.seed(root)
            overlap = threading.Barrier(2, timeout=7)
            def capture(command, root):
                overlap.wait()
                return 'EXITED', 0, '\0' * live.MAX_OUTPUT
            with contextlib.redirect_stdout(io.StringIO()), patch.object(live, 'capture', side_effect=capture), ThreadPoolExecutor(2) as pool:
                runs = [pool.submit(live.run_command, root, 'Welten', ['demo'], garden.read,
                                    garden.store) for _ in range(2)]
                self.assertEqual([run.result(timeout=12) for run in runs], [0, 0])
            events = live.read_runs(root, garden.store)
            self.assertEqual([row['kind'] for row in events], ['run-start'] * 2 + ['run-end'] * 2)
            self.assertEqual({row['runId'] for row in events[:2]}, {row['runId'] for row in events[2:]})

    def test_loopback_serves_fresh_state_and_rejects_other_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.seed(root)
            copied = root / 'src'
            copied.mkdir()
            for file in ('garden.py', 'garden_live.py', 'garden_live.html', 'garden_live.js',
                         'garden_jobs.py', 'garden_process.py'):
                shutil.copy2(source / file, copied / file)
            cmd = [sys.executable, '-B', str(copied / 'garden.py'), 'live']
            env = {**os.environ, 'CONSOLE_ZERO_NO_BROWSER': '1'}
            proc = subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, env=env)
            try:
                url = proc.stdout.readline().split()[2]
                self.assertTrue(url.startswith('http://127.0.0.1:'))
                with urlopen(url + 'state', timeout=3) as response:
                    self.assertEqual(json.load(response)['gardenHead'],
                                     garden.read(root)[-1]['hash'])
                with urlopen(url + 'garden_live.js', timeout=3) as response:
                    self.assertIn(b'setInterval(poll,2000)', response.read())
                with self.assertRaises(HTTPError) as caught:
                    urlopen(Request(url + 'state', headers={'Host': 'other.example'}), timeout=3)
                self.assertEqual(caught.exception.code, 403)
                garden.append(root, 'note', 'Welten', text='Ein neuer Punkt')
                with urlopen(url + 'state', timeout=3) as response:
                    self.assertEqual(len(json.load(response)['garden']), 3)
            finally:
                proc.terminate()
                try:
                    proc.communicate(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate()


class GardenTracebackTests(unittest.TestCase):
    def test_python_trace_masks_message_and_path(self):
        output = ('Traceback (most recent call last):\n'
                  '  File "C:\\private\\outer.py", line 12, in main\n'
                  '    token = "SECRET"\n'
                  '  File "C:\\private\\pathlib.py", line 788, in read_text\n'
                  '    return f.read()\n           ~~~~~~^^\n'
                  'UnicodeDecodeError: SECRET_MESSAGE\n')
        report = live.analyze_traceback(output)
        trace = report['traces'][0]
        self.assertEqual(trace['exception'], 'UnicodeDecodeError')
        self.assertEqual(trace['family'], 'ENCODING')
        self.assertEqual(trace['leaf'], {'file': 'pathlib.py', 'line': 788, 'function': 'read_text'})
        self.assertEqual(trace['frame_count'], 2)
        self.assertTrue(trace['pattern_complete'])
        self.assertNotIn('SECRET', json.dumps(report))
        self.assertNotIn('private', json.dumps(report))

    def test_v8_order_and_column(self):
        report = live.analyze_traceback('TypeError: hidden\n'
            '    at parse (C:\\work\\module.mjs:5:9)\n'
            '    at main (file:///tmp/app.mjs:10:2)\n')
        trace = report['traces'][0]
        self.assertEqual(trace['runtime'], 'NODE_V8')
        self.assertEqual(trace['leaf'], {'file': 'module.mjs', 'line': 5,
                                        'function': 'parse', 'column': 9})
        self.assertNotIn('hidden', json.dumps(report))

    def test_multiple_and_incomplete_patterns(self):
        trace = 'Traceback (most recent call last):\n  File "a.py", line 1\n'
        output = trace + 'ValueError: x\n\nDuring handling of the above exception:\n\n' + trace
        report = live.analyze_traceback(output)
        self.assertEqual(len(report['traces']), 2)
        self.assertTrue(report['traces'][0]['pattern_complete'])
        self.assertFalse(report['traces'][1]['pattern_complete'])
        self.assertEqual(live.analyze_traceback('ValueError: just a log line')['status'], 'NO_TRACE_PATTERN')

    def test_bounded_frames_and_trace_count(self):
        trace = ('Traceback (most recent call last):\n' +
                 ''.join('  File "p.py", line %d\n' % i for i in range(1, 41)) + 'ValueError\n')
        report = live.analyze_traceback(trace * 20)
        self.assertEqual(len(report['traces']), 16)
        self.assertEqual(report['traces_omitted'], 4)
        self.assertEqual(report['traces'][0]['frames_omitted'], 8)
        self.assertEqual(report['traces'][0]['leaf']['line'], 40)

    def test_real_run_verified_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            GardenLiveTests.seed(self, root)
            with contextlib.redirect_stdout(io.StringIO()):
                result = live.run_command(root, 'Welten',
                    [sys.executable, '-X', 'utf8', '-c', 'raise ValueError("SECRET_MESSAGE")'],
                    garden.read, garden.store)
            self.assertEqual(result, 1)
            ledger = live.path(root, garden.store)
            before = ledger.read_bytes()
            rows = live.read_runs(root, garden.store)
            report = live.traceback_report(root, garden.read, garden.store, rows[0]['runId'][:12])
            record = report['reports'][0]
            self.assertEqual(record['exit_code'], 1)
            self.assertEqual(record['end_receipt_sha256'], rows[-1]['hash'])
            self.assertEqual(record['traces'][0]['exception'], 'ValueError')
            self.assertEqual(record['state_effect'], 'NOT_MEASURED')
            self.assertNotIn('SECRET_MESSAGE', json.dumps(report))
            self.assertEqual(ledger.read_bytes(), before)
            with contextlib.redirect_stdout(io.StringIO()) as buffer:
                self.assertEqual(garden.main(['traceback', rows[0]['runId']], root=root), 0)
            self.assertEqual(json.loads(buffer.getvalue()), report)
            ledger.write_bytes(before.replace(b'SECRET_MESSAGE', b'ALTERED_MESSAGE'))
            with self.assertRaises(ValueError):
                live.traceback_report(root, garden.read, garden.store)

    def test_open_run_and_capture_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            GardenLiveTests.seed(self, root)
            with contextlib.redirect_stdout(io.StringIO()), patch.object(live, 'capture', return_value=('EXITED', 1, 'x' * live.MAX_OUTPUT)):
                live.run_command(root, 'Welten', ['demo'], garden.read, garden.store)
            records = live.read_runs(root, garden.store)
            closed = live.traceback_report(root, garden.read, garden.store)['reports'][0]
            self.assertEqual(closed['status'], 'UNKNOWN_INCOMPLETE_CAPTURE')
            ledger = live.path(root, garden.store)
            ledger.write_bytes(ledger.read_bytes().splitlines(keepends=True)[0])
            opened = live.traceback_report(root, garden.read, garden.store, records[0]['runId'])['reports'][0]
            self.assertEqual(opened['result'], 'OPEN')
            self.assertEqual(opened['status'], 'UNKNOWN')
            self.assertIsNone(opened['exit_code'])

    def test_job_log_hash_and_tamper(self):
        import garden_jobs as jobs
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            GardenLiveTests.seed(self, root)
            identifier = 'a' * 32
            _, _, _, logdir = jobs._paths(root, garden.store)
            logdir.mkdir()
            logpath = logdir / (identifier + '.log')
            log = b'TypeError: private\n    at main (app.mjs:7:2)\n'
            logpath.write_bytes(log)
            jobs._append(root, garden.store, {'kind': 'job-start', 'jobId': identifier,
                'node': 'Welten', 'program': 'node', 'timeoutSeconds': 30})
            jobs._append(root, garden.store, {'kind': 'job-end', 'jobId': identifier,
                'node': 'Welten', 'elapsedSeconds': 1, 'result': 'EXITED', 'exitCode': 1,
                'logHash': live.sha(log), 'truncated': False})
            record = live.traceback_report(root, garden.read, garden.store, identifier)['reports'][0]
            self.assertEqual(record['output_binding'], 'JOB_LOG_SHA256')
            self.assertEqual(record['traces'][0]['leaf']['line'], 7)
            self.assertEqual(logpath.read_bytes(), log)
            logpath.write_bytes(log + b'tamper')
            with self.assertRaisesRegex(ValueError, 'Auftragslog stimmt nicht'):
                live.traceback_report(root, garden.read, garden.store, identifier)


if __name__ == '__main__':
    unittest.main()
