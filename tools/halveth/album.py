"""Private delta backup for an existing Album Cinema Git working tree.

A snapshot records changes against a local HEAD. It is not a clone, a backup
of ignored files, or approval to synchronize. Verification checks local byte
integrity, not authenticity. Keep this output private and outside repositories.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

SCHEMA = 'halveth.album.delta.v1'
CHUNK = 1024 * 1024
LABELS = {' ': 'unchanged', 'A': 'added', 'D': 'deleted', 'M': 'modified',
          'T': 'type_changed', 'R': 'renamed', 'C': 'copied', 'U': 'unmerged'}
CONFLICTS = {'DD', 'AU', 'UD', 'UA', 'DU', 'AA', 'UU'}


def _require(condition, detail):
    if not condition:
        raise ValueError(detail)


def _git(root, *args, check=True):
    env = os.environ.copy()
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR',
                'GIT_OBJECT_DIRECTORY', 'GIT_ALTERNATE_OBJECT_DIRECTORIES'):
        env.pop(key, None)
    env.update(GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0')
    cmd = ['git', '--no-pager', '-c', 'core.fsmonitor=false',
           '-c', 'core.untrackedCache=false', '-C', os.fspath(root), *args]
    p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       stdin=subprocess.DEVNULL, timeout=300)
    if p.returncode and check:
        raise ValueError('Local git operation failed: ' + args[0])
    return p.stdout if not p.returncode else None


def _path(raw):
    name = raw.decode('utf-8', 'surrogateescape')
    p = Path(name)
    _require(name and not p.drive and not p.root and '..' not in p.parts
             and '.git' not in p.parts, 'Unexpected Git path')
    return name


def _classify(data):
    entries = []
    fields = iter(data.split(b'\0'))
    for field in fields:
        if not field:
            break
        _require(field[2:3] == b' ', 'Unexpected Git status')
        code = field[:2].decode('ascii')
        entry = {'path': _path(field[3:]), 'xy': code,
                 'rationale': None, 'review_required': True}
        if code == '??':
            entry.update(index='untracked', worktree='untracked')
        elif code in CONFLICTS:
            entry.update(index='conflict', worktree='conflict')
        else:
            entry.update(index=LABELS[code[0]], worktree=LABELS[code[1]])
            if 'R' in code or 'C' in code:
                entry['from'] = _path(next(fields, b''))
        entries.append(entry)
    return entries


def _state(root):
    head = _git(root, 'rev-parse', '--verify', 'HEAD^{commit}').strip().decode()
    branch = _git(root, 'branch', '--show-current').rstrip(b'\n').decode('utf-8', 'surrogateescape')
    status = _git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all',
                  '--renames', '--ignore-submodules=none')
    opts = ('--binary', '--full-index', '--no-color', '--no-ext-diff',
            '--no-textconv', '--no-renames', '--ignore-submodules=none')
    files = {'status.z': status,
             'index.patch': _git(root, 'diff', '--cached', *opts, head, '--'),
             'worktree.patch': _git(root, 'diff', *opts, '--')}
    return head, branch, files, _git(root, 'ls-files', '--stage', '-z')


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, data):
    with path.open('xb') as f:
        f.write(data)
    return {'sha256': _digest(data), 'bytes': len(data)}


def _store(folder, data):
    blob = folder / _digest(data)
    if not blob.exists():
        _write(blob, data)
    return {'sha256': blob.name, 'bytes': len(data)}


def _file(path, folder=None):
    h = hashlib.sha256()
    size = 0
    target = folder / 'partial' if folder else None
    with path.open('rb') as src:
        dst = target.open('xb') if target else None
        try:
            while True:
                chunk = src.read(CHUNK)
                if not chunk:
                    break
                h.update(chunk)
                size += len(chunk)
                if dst:
                    dst.write(chunk)
        finally:
            if dst:
                dst.close()
    if target:
        blob = folder / h.hexdigest()
        if blob.exists():
            target.unlink()
        else:
            target.rename(blob)
    return {'sha256': h.hexdigest(), 'bytes': size}


def _working(root, rel, folder=None):
    path = root / rel
    for parent in path.parents:
        if parent == root:
            break
        _require(not parent.is_symlink() and not getattr(parent, 'is_junction', lambda: False)(),
                 'Link in parent path; incomplete backup')
    try:
        mode = path.lstat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return None
    if stat.S_ISLNK(mode):
        raw = os.fsencode(os.readlink(path))
        data = _store(folder, raw) if folder else {'sha256': _digest(raw), 'bytes': len(raw)}
        return dict(data, mode='120000')
    if stat.S_ISDIR(mode):
        return {'directory': True}
    _require(stat.S_ISREG(mode), 'Unsupported working tree file')
    return dict(_file(path, folder), mode='100755' if mode & 0o111 else '100644')


def _git_objects(root, head, index, paths, folder):
    cache = {}
    for layer, rows in [('base', _git(root, 'ls-tree', '-r', '-z', head)), ('index', index)]:
        for record in rows.split(b'\0'):
            if not record:
                continue
            fields, raw = record.split(b'\t', 1)
            name = _path(raw)
            if name not in paths:
                continue
            mode, middle, last = fields.decode('ascii').split()
            _require(mode in ('100644', '100755', '120000'), 'Changed gitlink needs separate backup')
            oid, stage = (last, '0') if layer == 'base' else (middle, last)
            if oid not in cache:
                cache[oid] = _store(folder, _git(root, 'cat-file', 'blob', oid))
            paths[name][layer][stage] = dict(cache[oid], mode=mode, oid=oid)


def snapshot(root, destination):
    """Create a new backup. Only a verified manifest denotes completion."""
    root = Path(root).resolve(strict=True)
    dest = Path(destination).resolve()
    top = os.fsdecode(_git(root, 'rev-parse', '--show-toplevel').rstrip(b'\r\n'))
    _require(Path(top).resolve() == root, 'Select the repository root')
    _require(not dest.is_relative_to(root), 'Destination inside source')
    ancestor = next(p for p in dest.parents if p.exists())
    _require(_git(ancestor, 'rev-parse', '--git-dir', check=False) is None,
             'Destination must be outside any Git repository')
    if dest.exists():
        raise FileExistsError(dest)
    state = _state(root)
    head, branch, files, index = state
    entries = _classify(files['status.z'])
    paths = {name: {'base': {}, 'index': {}} for row in entries
             for name in (row['path'], row.get('from')) if name}
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    blobs = dest / 'objects'
    blobs.mkdir(mode=0o700)
    artifacts = {name: _write(dest / name, data) for name, data in files.items()}
    _git_objects(root, head, index, paths, blobs)
    for name in paths:
        paths[name]['working'] = _working(root, name, blobs)
    for name in paths:
        _require(paths[name]['working'] == _working(root, name), 'Working bytes changed')
    _require(state == _state(root), 'Git state changed during backup')
    report = dict(schema=SCHEMA, status='VERIFIED', head=head, branch=branch,
                  count=len(entries), entries=entries, paths=paths, artifacts=artifacts,
                  review_required=bool(entries), sync_allowed=False,
                  scope='Local changes only; ignored files and history excluded')
    raw = json.dumps(report, sort_keys=True, ensure_ascii=True, indent=2).encode() + b'\n'
    _write(dest / 'manifest.json', raw)
    _write(dest / 'manifest.sha256', (_digest(raw) + '\n').encode())
    return verify(dest)


def verify(destination):
    """Recheck a finished private backup independently of the source tree."""
    dest = Path(destination)
    raw = (dest / 'manifest.json').read_bytes()
    _require(_digest(raw) == (dest / 'manifest.sha256').read_text('ascii').strip(),
             'Manifest checksum mismatch')
    report = json.loads(raw)
    _require(report['schema'] == SCHEMA and report['sync_allowed'] is False,
             'Unexpected manifest')
    _require(set(report['artifacts']) == {'status.z', 'index.patch', 'worktree.patch'},
             'Missing delta files')
    for name, meta in report['artifacts'].items():
        _require(not (dest / name).is_symlink() and _file(dest / name) == meta, 'Delta file changed')
    rows = _classify((dest / 'status.z').read_bytes())
    _require(rows == report['entries'] and len(rows) == report['count'], 'Status mismatch')
    required = {name for row in rows for name in (row['path'], row.get('from')) if name}
    _require(required == set(report['paths']), 'Missing path')
    folder = dest / 'objects'
    _require(folder.is_dir() and not folder.is_symlink(), 'Invalid objects directory')
    seen = {}
    for path in report['paths'].values():
        for item in [*path['base'].values(), *path['index'].values(), path['working']]:
            if item is None or item.get('directory'):
                continue
            key = item['sha256']
            _require(re.fullmatch('[0-9a-f]{64}', key), 'Invalid object key')
            blob = folder / key
            if key not in seen:
                _require(blob.is_file() and not blob.is_symlink(), 'Missing backup object')
                seen[key] = _file(blob)
            _require(seen[key] == {'bytes': item['bytes'], 'sha256': key}, 'Object changed')
    _require(set(seen) == {x.name for x in folder.iterdir()}, 'Unreferenced backup object')
    return report
