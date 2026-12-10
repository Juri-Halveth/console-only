"""Explicit local command receipts and a read-only loopback view of the garden."""
from datetime import datetime, timezone
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import uuid
import webbrowser

ZERO = '0' * 64
LIMIT = 128
MAX_LEDGER_BYTES = 250_000
MAX_OUTPUT = 4096
MAX_SECONDS = 30


def packed(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')


def sha(value):
    return hashlib.sha256(value).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def path(root, store):
    folder, _ = store(root)
    target = folder / 'runs.jsonl'
    if target.is_symlink():
        raise ValueError('Ausführungsbeleg ist eine Verknüpfung')
    return target


def read_runs(root, store):
    return decode_runs(read_run_bytes(path(root, store)))


def read_run_bytes(target):
    if not target.exists():
        return b''
    with target.open('rb') as stream:
        blob = stream.read(MAX_LEDGER_BYTES + 1)
    if len(blob) > MAX_LEDGER_BYTES or blob and not blob.endswith(b'\n'):
        raise ValueError('Ausführungsbeleg zu groß oder abgeschnitten')
    return blob


def decode_runs(blob):
    previous, events, starts, ended = ZERO, [], {}, set()
    for sequence, line in enumerate(blob.splitlines(), 1):
        entry = json.loads(line)
        if type(entry) is not dict or entry.get('kind') not in ('run-start', 'run-end'):
            raise ValueError('Ausführungsbeleg: ungültiges Schema')
        fields = ({'seq', 'prev', 'kind', 'node', 'at', 'runId', 'argv', 'hash'}
                  if entry['kind'] == 'run-start' else
                  {'seq', 'prev', 'kind', 'node', 'at', 'runId', 'result', 'exitCode', 'output', 'hash'})
        if set(entry) != fields:
            raise ValueError('Ausführungsbeleg: ungültige Felder')
        claimed = entry.pop('hash')
        if (type(entry['seq']) is not int or entry['seq'] != sequence or
                entry['prev'] != previous or claimed != sha(packed(entry)) or
                type(entry['node']) is not str or type(entry['at']) is not str or
                not entry['at'].endswith('+00:00') or
                type(entry['runId']) is not str or
                not re.fullmatch(r'[0-9a-f]{32}', entry['runId'])):
            raise ValueError('Ausführungsbeleg: Kette beschädigt')
        if entry['kind'] == 'run-start':
            if (entry['runId'] in starts or type(entry['argv']) is not list or
                    not 1 <= len(entry['argv']) <= 64 or
                    any(type(arg) is not str or not arg or len(arg) > 1024 for arg in entry['argv'])):
                raise ValueError('Ausführungsbeleg: Start ungültig')
            starts[entry['runId']] = entry['node']
        else:
            if (entry['runId'] not in starts or entry['runId'] in ended or
                    starts[entry['runId']] != entry['node'] or
                    entry['result'] not in ('EXITED', 'TIMEOUT', 'SPAWN_ERROR') or
                    (entry['exitCode'] is not None and type(entry['exitCode']) is not int) or
                    type(entry['output']) is not str or len(entry['output']) > MAX_OUTPUT):
                raise ValueError('Ausführungsbeleg: Ergebnis ungültig')
            ended.add(entry['runId'])
        entry['hash'] = claimed
        events.append(entry)
        previous = claimed
        if sequence > LIMIT:
            raise ValueError('Ausführungsbeleg: Ereignislimit erreicht')
    return events


@contextmanager
def run_writer(target):
    guard = target.with_suffix('.writer.lock')
    if guard.is_symlink():
        raise ValueError('Belegsperre ist eine Verknüpfung')
    with guard.open('a+b') as handle:
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        # Closing the handle also releases the lock after a writer fails.
        yield


def end_budget(start):
    # A control character can occupy six bytes in UTF-8 JSON (Unicode escape).
    end = {'seq': LIMIT, 'prev': ZERO, 'kind': 'run-end', 'node': start['node'],
           'runId': start['runId'], 'at': now(), 'result': 'SPAWN_ERROR',
           'exitCode': -2147483648, 'output': '', 'hash': ZERO}
    return len(packed(end)) + 1 + 6 * MAX_OUTPUT


def append_run(root, store, entry):
    target = path(root, store)
    with run_writer(target):
        previous = read_run_bytes(target)
        events = decode_runs(previous)
        entry.update(seq=len(events) + 1, prev=events[-1]['hash'] if events else ZERO, at=now())
        entry['hash'] = sha(packed(entry))
        line = packed(entry) + b'\n'
        # Reserve both the slot and the bytes for every command still running.
        pending = {}
        for event in [*events, entry]:
            if event['kind'] == 'run-start':
                pending[event['runId']] = event
            else:
                del pending[event['runId']]
        if len(events) + 1 + len(pending) > LIMIT:
            raise ValueError('Ausführungsbeleg: Ereignislimit erreicht')
        if len(previous) + len(line) + sum(map(end_budget, pending.values())) > MAX_LEDGER_BYTES:
            raise ValueError('Ausführungsbeleg: zu wenig Platz für vollständigen Lauf')
        # Readers see a complete old or new ledger even when a write fails.
        fd, name = tempfile.mkstemp(dir=target.parent)
        temp = Path(name)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(previous)
                stream.write(line)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)


def capture(command, root):
    from garden_process import OutputReader, start
    output = bytearray()
    deadline = time.monotonic() + MAX_SECONDS
    try:
        process = start(command, root)
    except OSError as exc:
        return 'SPAWN_ERROR', None, str(exc)[:MAX_OUTPUT]

    def capture_chunk(chunk):
        output.extend(chunk[:MAX_OUTPUT - len(output)])

    reader = OutputReader(process.stdout, capture_chunk)
    result = 'EXITED'
    try:
        reader.start()
        while True:
            code = process.poll()
            if code is not None and not reader.is_alive():
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                process.stop()
                result, code = 'TIMEOUT', None
                break
            time.sleep(min(.02, remaining))
        reader.finish()
    except BaseException:
        process.stop()
        if reader.ident is None:
            process.stdout.close()
        raise
    finally:
        process.close()
    text = output.decode('utf-8', 'replace')
    if len(output) >= MAX_OUTPUT:
        text += '\n[Ausgabe auf 4096 Bytes begrenzt]'
    return result, code, text[:MAX_OUTPUT]


def run_command(root, node, command, read, store):
    nodes = {e['name'] for e in read(root) if e['kind'] in ('seed', 'branch')}
    if node not in nodes or not command or len(command) > 64 or any(not x for x in command):
        raise ValueError('Knoten oder Befehl fehlt: ./garden run NAME -- PROGRAMM ARGUMENTE')
    if any(len(x) > 1024 or '\x00' in x for x in command):
        raise ValueError('Befehlsargument zu lang oder ungültig')
    run_id = uuid.uuid4().hex
    append_run(root, store, {'kind': 'run-start', 'node': node, 'runId': run_id, 'argv': command})
    print(f'START: {node} · {run_id[:12]} · {command[0]}', flush=True)
    outcome, code, output = capture(command, root)
    append_run(root, store, {'kind': 'run-end', 'node': node, 'runId': run_id,
                             'result': outcome, 'exitCode': code, 'output': output})
    print(f'ENDE: {outcome} · Exit {code} · {run_id[:12]}')
    if output:
        print(output)
    return 0 if outcome == 'EXITED' and code == 0 else 1


# Traceback observer: derived, read-only view over existing execution receipts.
_PY_HEADER = 'Traceback (most recent call last):'
_PY_FRAME = re.compile(r'^\s*File "([^"\r\n]+)", line ([0-9]{1,9})(?:, in ([^\r\n]+))?\s*$')
_ERROR_NAME = re.compile(r'^([A-Za-z_$][A-Za-z0-9_.$]{0,127})(?::.*)?$')
_JS_FRAME = re.compile(r'^\s+at\s+(.+)$')
_LOCATION = re.compile(r'^(.+):([0-9]{1,9}):([0-9]{1,9})$')
_TRACE_LIMIT = 16
_FRAME_LIMIT = 32


def _trace_label(value):
    # No raw messages, source snippets, credentials, or directory paths in reports.
    return re.sub(r'[^A-Za-z0-9_.<>$-]', '_', value)[:120]


def _trace_frame(pathname, line, function='', column=None):
    # Query strings / fragments can carry secrets; strip before taking basename.
    leaf = re.split(r'[?#]', pathname, maxsplit=1)[0].replace('\\', '/').rsplit('/', 1)[-1]
    frame = {'file': _trace_label(leaf), 'line': int(line),
             'function': _trace_label(function)}
    if column is not None:
        frame['column'] = int(column)
    return frame


def _error_family(error):
    leaf = (error or '').rsplit('.', 1)[-1]
    if leaf in {'UnicodeError', 'UnicodeDecodeError', 'UnicodeEncodeError', 'UnicodeTranslateError'}:
        return 'ENCODING'
    if leaf in {'PermissionError', 'UnauthorizedError', 'ForbiddenError'}:
        return 'PERMISSION_REPORTED'
    if leaf in {'FileNotFoundError', 'FileExistsError', 'NotADirectoryError', 'IsADirectoryError'}:
        return 'FILESYSTEM'
    if leaf in {'TypeError', 'ValueError', 'SyntaxError', 'RangeError', 'AssertionError'}:
        return 'VALIDATION_OR_LOGIC'
    if leaf in {'TimeoutError', 'ConnectionError', 'ConnectionRefusedError', 'ConnectionResetError'}:
        return 'IO_OR_TIMEOUT'
    return 'UNCLASSIFIED'


def analyze_traceback(output):
    """Recognize text patterns, not trusted runtime metadata or proof of a bug."""
    lines = output.splitlines()
    traces, active, omitted = [], None, 0

    def finish():
        nonlocal active, omitted
        if active is None:
            return
        if active['runtime'] == 'NODE_V8' and not active['frame_count']:
            active = None
            return
        active['pattern_complete'] = bool(active['exception'] and active['frame_count'])
        active['family'] = _error_family(active['exception'])
        # Python prints caller -> leaf; V8 prints leaf -> caller.
        active['leaf'] = active.pop('_leaf', None)
        if len(traces) < _TRACE_LIMIT:
            traces.append(active)
        else:
            omitted += 1
        active = None

    def begin(runtime, error=None):
        return {'runtime': runtime, 'exception': error, 'frames': [],
                'frame_count': 0, 'frames_omitted': 0, '_leaf': None}

    def add_frame(frame):
        active['frame_count'] += 1
        if active['runtime'] == 'PYTHON' or active['_leaf'] is None:
            active['_leaf'] = frame
        if len(active['frames']) < _FRAME_LIMIT:
            active['frames'].append(frame)
        else:
            active['frames_omitted'] += 1

    for line in lines:
        if line.strip() == _PY_HEADER:
            finish()
            active = begin('PYTHON')
            continue
        if active is not None and active['runtime'] == 'PYTHON':
            frame = _PY_FRAME.fullmatch(line)
            if frame:
                add_frame(_trace_frame(frame[1], frame[2], frame[3] or ''))
                continue
            if line and not line[0].isspace():
                error = _ERROR_NAME.fullmatch(line)
                if error and active['frame_count']:
                    active['exception'] = error[1]
                finish()
            continue
        if active is not None and active['runtime'] == 'NODE_V8':
            match = _JS_FRAME.fullmatch(line)
            if match:
                body = match[1]
                function, location = '', body
                if body.endswith(')') and ' (' in body:
                    function, location = body[:-1].rsplit(' (', 1)
                point = _LOCATION.fullmatch(location)
                if point:
                    add_frame(_trace_frame(point[1], point[2], function, point[3]))
                continue
            finish()
        error = _ERROR_NAME.fullmatch(line)
        if error and (error[1].endswith('Error') or error[1] == 'DOMException'):
            active = begin('NODE_V8', error[1])
    finish()
    return {'status': 'TRACE_PATTERN' if traces else 'NO_TRACE_PATTERN',
            'traces': traces, 'traces_omitted': omitted,
            'interpretation': 'UNTRUSTED_OUTPUT_PATTERN_NOT_SECURITY_FINDING'}


def traceback_report(root, read, store, receipt_id=None, limit=10):
    """Re-read existing verified ledgers; no subprocess, browser, write, or network."""
    from garden_jobs import read_jobs, _paths, LOG_CAP_BYTES
    if not 1 <= limit <= 100:
        raise ValueError('Traceback-Limit: 1 bis 100')
    if receipt_id is not None and not re.fullmatch(r'[0-9a-f]{12,32}', receipt_id):
        raise ValueError('Traceback-ID: 12 bis 32 kleine Hexzeichen')
    events = read(root)
    runs = read_runs(root, store)
    jobs = read_jobs(root, store)
    nodes = {e['name'] for e in events if e['kind'] in ('seed', 'branch')}
    records = {}
    for kind, entries, key in [('RUN', runs, 'runId'), ('JOB', jobs, 'jobId')]:
        for entry in entries:
            if entry['node'] not in nodes:
                raise ValueError('Traceback-Beleg verweist auf fehlenden Knoten')
            identifier = entry[key]
            index = (kind, identifier)
            if entry['kind'].endswith('-start'):
                records[index] = {'start': entry, 'end': None}
            elif entry['kind'].endswith('-end'):
                records[index]['end'] = entry
    selected = sorted(records.items(), key=lambda item: (
        (item[1]['end'] or item[1]['start'])['at'], item[0]), reverse=True)
    if receipt_id is not None:
        selected = [item for item in selected if item[0][1].startswith(receipt_id)]
        if len(selected) != 1:
            raise ValueError('Traceback-ID fehlt oder ist mehrdeutig')
    total = len(selected)
    reports = []
    for (kind, identifier), record in selected[:limit]:
        start, end = record['start'], record['end']
        report = {'kind': kind, 'id': identifier, 'started_at': start['at'],
                  'start_receipt_sha256': start['hash'],
                  'result': end['result'] if end else 'OPEN',
                  'exit_code': end['exitCode'] if end else None,
                  'end_receipt_sha256': end['hash'] if end else None,
                  'state_effect': 'NOT_MEASURED', 'source_revision': 'NOT_RECORDED'}
        if end is None:
            report.update({'capture': 'OPEN_NO_FINAL_OUTPUT', 'status': 'UNKNOWN', 'traces': []})
            reports.append(report)
            continue
        if kind == 'RUN':
            output = end['output']
            captured = output.encode('utf-8')
            possible = len(captured) >= MAX_OUTPUT or '[Ausgabe auf 4096 Bytes begrenzt]' in output
            report.update({'capture': 'LIMIT_POSSIBLE' if possible else 'NOT_AT_RECORDED_LIMIT',
                           'output_binding': 'RUN_END_RECEIPT_TEXT',
                           'output_sha256': sha(captured), 'output_bytes': len(captured),
                           'decoding_replacement_present': '\ufffd' in output})
        else:
            _, _, _, logdir = _paths(root, store)
            logpath = logdir / (identifier + '.log')
            if logpath.is_symlink() or not logpath.is_file():
                raise ValueError('Traceback: Auftragslog fehlt oder ist eine Verknuepfung')
            with logpath.open('rb') as stream:
                captured = stream.read(LOG_CAP_BYTES + 1)
            if len(captured) > LOG_CAP_BYTES or sha(captured) != end['logHash']:
                raise ValueError('Traceback: Auftragslog stimmt nicht mit dem Beleg ueberein')
            output = captured.decode('utf-8', 'replace')
            report.update({'capture': 'TRUNCATED' if end['truncated'] else 'NOT_TRUNCATED_RECORDED',
                           'output_binding': 'JOB_LOG_SHA256',
                           'output_sha256': end['logHash'], 'output_bytes': len(captured),
                           'decoding_replacement_present': '\ufffd' in output})
        report.update(analyze_traceback(output))
        if report['status'] == 'NO_TRACE_PATTERN' and (report['capture'] in {'LIMIT_POSSIBLE', 'TRUNCATED'} or report['decoding_replacement_present']):
            report['status'] = 'UNKNOWN_INCOMPLETE_CAPTURE'
        reports.append(report)
    return {'schema': 'console-zero.traceback-observer.v1',
            'garden_head': events[-1]['hash'] if events else ZERO,
            'run_head': runs[-1]['hash'] if runs else ZERO,
            'job_head': jobs[-1]['hash'] if jobs else ZERO,
            'matched': total, 'returned': len(reports), 'reports': reports,
            'scope': 'LOCAL_EXPLICIT_RUNS_AND_JOBS_ONLY',
            'limits': 'PATTERN_ONLY; NO_STATE_OR_AUTHORIZATION_PROOF; NO_RAW_MESSAGES'}


def state(root, read, store):
    from garden_jobs import read_jobs
    events = read(root)
    runs = read_runs(root, store)
    jobs = read_jobs(root, store)
    nodes = {e['name'] for e in events if e['kind'] in ('seed', 'branch')}
    if any(e['node'] not in nodes for e in runs):
        raise ValueError('Ausführungsbeleg verweist auf fehlenden Knoten')
    return {'schema': 'console-zero.garden-live.v1', 'garden': events, 'runs': runs,
            'jobs': jobs, 'at': now(), 'gardenHead': events[-1]['hash'] if events else ZERO,
            'runHead': runs[-1]['hash'] if runs else ZERO,
            'jobHead': jobs[-1]['hash'] if jobs else ZERO}


def serve(root, read, store, open_browser=True, *, flight_preview=False, port=0):
    if not flight_preview:
        state(root, read, store)
    asset_dir = root / 'docs' if flight_preview else Path(__file__).parent
    page = (asset_dir / ('index.html' if flight_preview else 'garden_live.html')).read_bytes()
    main_script = 'preview.js' if flight_preview else 'garden_live.js'
    assets = {f'/{name}': asset_dir / name for name in (
        main_script, 'airlock.css', 'airlock.js', 'field_physics.mjs', 'openspace_dna.mjs',
        'drift_field.mjs', 'drift_art.mjs', 'drift_celestial.mjs',
        'btc_time_rail.mjs', 'cosmos_renderer.mjs', 'space_optics.mjs', 'gg24-funding.mjs',
        'horizon_space.mjs', 'simulation_models.mjs', 'particle-dynamics.js', 'reference-physics.js',
        'models.js', 'material-engine.js', 'material-model.js', 'material-view.js',
        'doppelacht-source.js', 'doppelacht.js', 'doppelacht-view.js')}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            resource = self.path.partition('?')[0]
            if resource == '/' or resource in assets:
                self.path = resource

            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
                self.send_error(403)
                return
            live_state = self.path == '/state' and not flight_preview
            if self.path != '/' and not live_state and self.path not in assets:
                self.send_error(404)
                return
            try:
                if live_state:
                    content = packed(state(root, read, store))
                elif self.path == '/':
                    content = page
                else:
                    content = assets[self.path].read_bytes()
            except (ValueError, OSError, json.JSONDecodeError) as exc:
                content = packed({'error': str(exc)})
                self.send_response(409)
            else:
                self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8' if self.path == '/state'
                             else 'text/css; charset=utf-8' if self.path.endswith('.css')
                             else 'text/javascript; charset=utf-8' if self.path.endswith(('.js', '.mjs'))
                             else 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    url = f'http://127.0.0.1:{server.server_port}/'
    if flight_preview:
        url += '#horizon'
        print(f'KORRIDOT FLUGTOR: {url} · Strg+C stoppt', flush=True)
    else:
        print(f'GARTEN LIVE: {url} · lokale Zeitspur · Strg+C stoppt', flush=True)
    if open_browser and os.environ.get('CONSOLE_ZERO_NO_BROWSER') != '1':
        webbrowser.open(url)
    try:
        server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:
        print('\nGARTEN LIVE beendet')
    finally:
        server.server_close()
