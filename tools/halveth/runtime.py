"""Read-only local HALVETH routing inventory. Operates on 'declare -f', never sources it."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid

HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get("HALVETH_LOCAL_STATE", Path.home()/".halveth-local-runs"))
DEC = re.compile(r'^        ((?:[\w-]+)(?: *\| *[\w-]+)*)\) *$', re.M)
# Recognise only the observed, literal dispatch forms. No shell substitution.
LITERAL = r"""(?:"([^"\n]+)"|'([^'\n]+)'|([^\s;]+))"""
CALL = re.compile(r"(?:_halveth_router_run\s+(?:bash|python|node)\s+|command bash --noprofile --norc +|_halveth_router_need file +)"+LITERAL)
ASSIGN = re.compile(r'\b(dir404|bio_cli|hv_proposal_entry|module|hv_review_adapter|HALVETH_NOVA_CATALOG|HALVETH_NOVA_SOURCE|HALVETH_PROPOSAL_ADAPTER)='+LITERAL)
TAGS = re.compile(r'(?:HALVETH_(?:REVIEW|RESEARCH_CATALOG|ADAPTER)_SHA256=[\x27"]?|== ")([a-f0-9]{64})')
PUBLISH = ["LUCINETA-FTPS.cmd", "lucineta-ftps.py", "LUCINETA-KAS.cmd", "lucineta_kas.py", "lucineta-upload-ui.py"]


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, sort_keys=True, ensure_ascii=True)
        stream.write('\n')


def measure(p):
    p = Path(p)
    try:
        if not p.is_file():
            return {"status": "MISSING" if not p.exists() else "UNKNOWN"}
        h = hashlib.sha256()
        with p.open('rb') as f:
            before = os.fstat(f.fileno())
            while chunk := f.read(1024*1024):
                h.update(chunk)
        after = p.stat()
        if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
            return {"status":"UNKNOWN"}
        return {"sha256":h.hexdigest(), "bytes":after.st_size}
    except OSError:
        return {"status":"UNKNOWN"}


def git(root, *args):
    env = {k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0')
    try:
        return subprocess.check_output(['git','--no-pager','-c','core.fsmonitor=false','-C',str(root),*args],
            env=env, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30).decode('utf-8','surrogateescape').rstrip('\r\n')
    except (OSError,subprocess.SubprocessError):
        return None


def repository(root, expected="main", ref=None):
    """Only local tracking information. No implicit GitHub freshness."""
    if root is None:
        return {'status': 'UNKNOWN', 'path': None, 'live_remote': False}
    root=Path(root)
    out={"path":str(root),"status":"UNKNOWN","target":ref or "origin/"+expected,"live_remote":False}
    if not root.is_dir():
        return dict(out,status="MISSING")
    top=git(root,'rev-parse','--show-toplevel')
    if not top or Path(top).resolve()!=root.resolve():
        return out
    head=git(root,'rev-parse','--verify','HEAD')
    branch=git(root,'branch','--show-current')
    dirty=git(root,'status','--porcelain=v1','--untracked-files=normal')
    target=git(root,'rev-parse','--verify',out['target']+'^{commit}')
    out.update(head=head,branch=branch,target_revision=target,dirty=None if dirty is None else bool(dirty))
    if dirty:
        return dict(out,status='DIRTY')
    if not head or not target or dirty is None or branch is None:
        return out
    if head==target:
        return dict(out,status='CURRENT' if branch==expected else 'UNKNOWN')
    if git(root,'rev-parse','--is-shallow-repository')!='false':
        return out
    base=git(root,'merge-base',head,target)
    if base:
        out.update(status='AHEAD' if base==target else 'BEHIND' if base==head else 'DIVERGED')
    return out


def projects():
    """Never infer a user's home, drive, owner or review branch in source."""
    raw = os.environ.get('HALVETH_PROJECTS')
    lab = os.environ.get('HALVETH_LAB_PATH')
    base = Path(raw) if raw else None
    if (base and not base.is_absolute()) or (lab and not Path(lab).is_absolute()):
        raise ValueError('Project paths must be absolute')
    if not lab and base:
        candidates = [p for p in (base/'GITHUB_RESEARCH').glob('*/halveth-forschungslabor')
                      if (p/'.git').exists()]
        if len(candidates) == 1:
            lab = candidates[0]
    return (base/'HALVETH_ALBUM_CINEMA' if base else None, Path(lab) if lab else None)


def history(root):
    """Compare two local tips by patch and tree, without fetching or merging."""
    branch = os.environ.get('HALVETH_REVIEW_BRANCH')
    out = {'state':'UNKNOWN', 'branch':branch, 'main':None, 'merge_performed':False,
           'semantics':'REVIEW_REQUIRED', 'live_remote':False}
    if not root or not branch or branch == 'main':
        return out
    top = git(root, 'rev-parse', '--show-toplevel')
    ref = 'refs/heads/' + branch
    if (not top or Path(top).resolve() != Path(root).resolve()
            or git(root, 'check-ref-format', ref) != ''
            or git(root, 'rev-parse', '--is-shallow-repository') != 'false'):
        return out
    main = git(root, 'rev-parse', '--verify', 'refs/heads/main^{commit}')
    tip = git(root, 'rev-parse', '--verify', ref+'^{commit}')
    out.update(main=main, tip=tip)
    if not main or not tip or not git(root, 'merge-base', main, tip):
        return out
    result = git(root, 'cherry', main, tip)
    commits = git(root, 'rev-list', '--first-parent', '--max-count=2', main+'..'+tip)
    if result is None or commits is None:
        return out
    flags = {s[2:]:s[0] for s in result.splitlines() if s[:2] in ('+ ', '- ')}
    findings = []
    for commit in reversed(commits.splitlines()):
        # NUL-delimited names preserve whitespace, renames, and unusual paths.
        changed = git(root, 'diff-tree', '--root', '--no-commit-id', '--no-renames',
                      '--name-only', '-r', '-z', commit)
        if changed is None or commit not in flags:
            return out
        checks = {}
        for name in filter(None, changed.split('\0')):
            versions = []
            for revision in (commit, main):
                entry = git(root, '--literal-pathspecs', 'ls-tree', '-z', revision, '--', name)
                if entry is None:
                    return out
                versions.append(entry.partition('\t')[0])
            old, current = versions
            checks[name] = ('DELETED_BOTH' if not old and not current else
                            'DELETED_IN_REVIEW' if not old else 'PATH_ABSENT' if not current else
                            'IDENTICAL' if old == current else 'DIFFERENT')
        findings.append(dict(commit=commit, patch=flags[commit], files=checks))
    if (git(root,'rev-parse','--verify',ref) != tip
            or git(root,'rev-parse','--verify','refs/heads/main') != main):
        return dict(out, reason='local refs changed')
    return dict(out, state='COMPARED', experiments=findings, cherry_count=len(flags),
                scope='up to two first-parent commits unique to the local review branch')


def literal(groups):
    return next(x for x in groups if x is not None)


def bindings(source):
    """Only the outer case is registered. Aliases share one branch identity."""
    text=source.replace('\r\n','\n')
    outer=re.search(r'^    case "\$1" in[ \t]*$', text, re.M)
    if not outer:
        raise ValueError('HALVETH case not recognized')
    text=text[outer.start():]
    cases=list(DEC.finditer(text))
    rows={}
    for i,match in enumerate(cases):
        names=[x.strip() for x in match[1].split('|')]
        body=text[match.end():cases[i+1].start() if i+1<len(cases) else len(text)]
        nameset=set(names)
        if len(nameset)!=len(names) or nameset.intersection(rows):
            raise ValueError("duplicate router branch")
        values={}
        paths=[]
        for m in ASSIGN.finditer(body):
            key=m[1]
            val=literal(m.groups()[1:])
            values[key]=val
            if key in ('module','hv_proposal_entry','hv_review_adapter','HALVETH_PROPOSAL_ADAPTER'):
                paths.append(val)
        for m in CALL.finditer(body):
            val=literal(m.groups())
            for key,sub in values.items():
                val=val.replace('$'+key,sub)
            paths.append(val)
        # Never invent a path for a helper that is only called on a remote host.
        if names[0]=='v':
            for m in re.finditer(r'^ +_v_check_host +'+LITERAL, body, re.M):
                paths.append(literal(m.groups()) + '/V.sh')
        # Inline policies and dispatch are observable without reading any secrets.
        row={'branch':names[0], 'route_sha256':sha(body.encode()),
             'paths':sorted(set(p for p in paths if known_path(p))),
             'pins':sorted(set(TAGS.findall(body)))}
        for name in names:
            rows[name]=row
    if not {'status','pruefen','ai','quantus','studio'} <= rows.keys():
        raise ValueError('incomplete router')
    return rows


def known_path(name):
    if not name or not re.match(r'^(?:\$HOME/|/|[A-Za-z]:/)',name):
        return False
    return not any(x in name.removeprefix('$HOME/') for x in ('$', '`', '*', '?', '\n'))


def expand(name):
    return Path(name.replace('$HOME/',Path.home().as_posix()+'/'))


def expected(raw):
    paths={p for item in raw.values() for p in item['paths']}
    return {'schema':'halveth.bindings.v1','enrolled_at':now(),'routes':raw,
            'extension':extension(),
            'files':{p:measure(expand(p)).get('sha256') for p in sorted(paths)}}


def extension():
    result = {}
    for folder in ('', 'studio', 'station', 'fegefeuer'):
        for p in sorted((HERE/folder).glob('*')):
            if p.suffix in ('.bash', '.py') and not p.name.startswith('test_'):
                result[p.relative_to(HERE).as_posix()] = measure(p).get('sha256')
    return result


def compare(raw, baseline):
    result={}
    if baseline.get('schema')!='halveth.bindings.v1':
        raise ValueError('unknown binding schema')
    for key in sorted(set(raw)|set(baseline['routes'])):
        item=raw.get(key)
        if item is None or item!=baseline['routes'].get(key):
            result[key]={'status':'DIVERGED','reason':'router/manifest'}
            continue
        files={}
        for name in item['paths']:
            d=measure(expand(name))
            old=baseline['files'].get(name)
            actual=d.get('sha256')
            if actual and old and actual!=old:
                d['status']='DIVERGED'
            elif actual and old:
                d['status']='PINNED_HISTORICAL'
            else:
                d.setdefault('status','UNKNOWN')
            files[name]=d
        states={f['status'] for f in files.values()}
        inline = key in ('status', 'pruefen', 'help', '-h', '--help')
        overall = next((x for x in ('DIVERGED','MISSING','UNKNOWN') if x in states),
                       'PINNED_HISTORICAL' if files or inline else 'UNKNOWN')
        result[key]={'status':overall,'files':files,'branch':item['branch'],
                     'binding':'dispatcher_and_entries' if files else 'dispatcher_only',
                     'route_sha256':item['route_sha256']}
    return result


def _pin(body, key):
    values = set(re.findall(r"\b" + key + r"""=['"]?([a-f0-9]{64})\b""", body))
    return next(iter(values)) if len(values) == 1 else None


def _guard(body, key):
    found = re.findall(r'\$\{' + key + r'%% \*\}"\s*==\s*"([a-f0-9]{64})"', body)
    return found[0] if len(found) == 1 else None


def _grade(observed, expected):
    if not observed or not expected:
        return 'UNKNOWN'
    return 'PINNED_HISTORICAL' if observed == expected else 'DIVERGED'


def profile(source, action):
    """Report separate adapter, catalog and operator review evidence domains."""
    if action not in ('qwen', 'review-status', 'frage', 'vorschlag', 'matheurteil'):
        return {'profile':'legacy', 'catalog_digest':None, 'status':'UNKNOWN',
                'purpose':'legacy delegated AI', 'live_research':False}
    text = source.replace('\r\n', '\n')
    case = next((m for m in DEC.finditer(text) if m[1] == 'ai'), None)
    if not case:
        return {'profile':'unresolved','catalog_digest':None,'status':'UNKNOWN'}
    end = DEC.search(text, case.end())
    body = text[case.end():end.start() if end else len(text)]
    pairs = [(m[1], literal(m.groups()[1:])) for m in ASSIGN.finditer(body)]
    def path(key):
        names = {v for k,v in pairs if k == key and known_path(v)}
        return expand(names.pop()) if len(names) == 1 else None

    review = action != 'qwen'
    proposal = action in ('vorschlag', 'matheurteil')
    # Research is the default assignment in the qwen branch. Review-status
    # overrides it. Each other review invocation has its own inline arguments.
    catalogs = [v for k,v in pairs if k == 'HALVETH_NOVA_CATALOG']
    selected = None
    if action in ('qwen','review-status'):
        index = int(review)
        if len(catalogs) > index:
            selected = catalogs[index]
    else:
        marker = 'HALVETH_PROPOSAL_ADAPTER=' if proposal else '$hv_review_adapter'
        matches = [literal(m.groups()[1:]) for line in body.splitlines() if marker in line
                   for m in ASSIGN.finditer(line) if m[1]=='HALVETH_NOVA_CATALOG']
        if len(matches) == 1:
            selected = matches[0]
    cat = expand(selected) if known_path(selected) else None
    cat_digest = measure(cat/'komponenten/catalog.json').get('sha256') if cat else None
    catalog_pin = None if review else _pin(body,'HALVETH_RESEARCH_CATALOG_SHA256')
    catalog_status = _grade(cat_digest, catalog_pin)
    adapter = path('HALVETH_PROPOSAL_ADAPTER' if proposal else
                   'hv_review_adapter' if action == 'frage' else 'module')
    observed = measure(adapter).get('sha256') if adapter else None
    pin = _pin(body, 'HALVETH_ADAPTER_SHA256')
    guard = _guard(body, 'hv_review_digest' if action == 'frage' else 'checked')
    entry_status = None
    if proposal:
        entry = path('hv_proposal_entry')
        data = entry.read_bytes() if entry and entry.is_file() else None
        entry_status = _grade(sha(data) if data else None, _guard(body, 'hv_proposal_digest'))
        guard = None
        if entry_status == 'PINNED_HISTORICAL':
            # Read the literal adapter pin of the bound proposal entry. No imports.
            values = re.findall(rb"""(?m)^PROPOSAL_REVIEW_ADAPTER_SHA\s*=\s*['"]([a-f0-9]{64})['"]""", data)
            if len(values) == 1:
                guard = values[0].decode('ascii')
    adapter_status = _grade(observed, guard or pin)
    if pin and guard and pin != guard:
        adapter_status = 'DIVERGED'
    elif proposal and not guard:
        adapter_status = 'UNKNOWN'
    # Review pins authenticate an accepted NOVA object, never catalog.json.
    # This static inventory deliberately does not launch NOVA or read its records.
    statuses = [catalog_status, adapter_status]
    if proposal:
        statuses.append(entry_status)
    status = next((s for s in ('DIVERGED', 'UNKNOWN') if s in statuses), 'PINNED_HISTORICAL')
    return dict(action=action, profile='review' if review else 'research',
                catalog_path=str(cat) if cat else None, catalog_digest=cat_digest,
                digest_scope='komponenten/catalog.json', expected_digest=catalog_pin,
                catalog_status=catalog_status, adapter_sha256=observed, adapter_pin=guard or pin,
                adapter_status=adapter_status, proposal_entry_status=entry_status,
                source_revision=git(cat,'rev-parse','HEAD') if cat else None,
                review_pin=_pin(body,'HALVETH_REVIEW_SHA256') if review else None,
                review_status='NOT_TESTED' if review else None, live_research=False,
                purpose='historical review' if review else 'pinned research', status=status)


def studio(raw):
    files=[expand(p) for p in raw['studio']['paths'] if p.endswith('/film.sh')]
    if len(files)!=1:
        return {'CANONICAL':'UNKNOWN','SOURCE_PATH':'UNKNOWN'}
    entry=files[0]
    top=git(entry.parent,'rev-parse','--show-toplevel')
    repo=repository(top) if top else {}
    return {'SOURCE_PATH':str(entry),'SOURCE_DIGEST':measure(entry).get('sha256'),
            'SOURCE_GIT_REPO':top,'SOURCE_COMMIT':repo.get('head'),'SOURCE_DIRTY':repo.get('dirty'),
            'CANONICAL':'UNKNOWN','DIGEST_SCOPE':'entry only'}


def publishers(raw):
    controls=[expand(p) for p in raw['quantus']['paths'] if p.endswith('/quantus.sh')]
    if len(controls)!=1:
        return {}
    if len(controls[0].parents) < 3:
        return {}
    folder=controls[0].parents[2]/'work'
    return {f:{'path':str(folder/f),**measure(folder/f),'access':'NOT_TESTED'} for f in PUBLISH}


def receipt(kind):
    return STATE/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+kind+'-'+uuid.uuid4().hex[:8])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['init','status','pruefen','studio','ai','sichern','szene','historie'])
    parser.add_argument('action',nargs='?',default='')
    args=parser.parse_args()
    film, lab = projects()
    if args.mode in ('sichern','szene'):
        sys.path.insert(0,str(HERE))
        if args.mode=='sichern':
            if not film:
                raise ValueError("HALVETH_PROJECTS fehlt")
            import album
            dest=receipt('album')
            result=album.snapshot(film,dest)
            album.verify(dest)
            print('Album: VERIFIED',result['count'],'Pfade. Kein Sync.',dest)
        else:
            import scene
            print(json.dumps(scene.demo(),indent=2))
        return 0
    if args.mode == 'historie':
        result = history(lab)
        outcome = 0 if result['state'] == 'COMPARED' else 2
        archive = os.environ.get('HALVETH_HISTORY_ARCHIVE')
        if archive and lab and result.get('tip'):
            tip = os.environ.get('HALVETH_HISTORY_TIP') or result['tip']
            cmd = [sys.executable, '-I', '-B', str(HERE/'history_check.py'),
                   '--archive', archive, '--repo', str(lab), '--tip', tip]
            probe = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=100)
            if probe.returncode in (0,1,2) and probe.stdout:
                check=json.loads(probe.stdout)
                result['archive'] = check
                result['archive_tip'] = tip
                if probe.returncode:
                    outcome=probe.returncode
                print('Nachhall-ZIP',check['status'],'| Funktionsgleichheit ungeprüft')
            else:
                outcome=2
        output=receipt('history')/'comparison.json'
        write(output,result)
        print('Lokaler Patchvergleich',result['state'],'| kein Merge')
        for entry in result.get('experiments', []):
            print(entry['commit'][:10], entry['patch'], entry['files'])
        print('Beleg',output)
        return outcome
    source=sys.stdin.buffer.read().decode('utf8')
    raw=bindings(source)
    path=STATE/'bindings-v1.json'
    if args.mode=='init':
        if not path.exists():
            write(path,expected(raw))
            print('Erstbeobachtung lokaler Bindungen, keine Freigabe:',path)
        return 0
    if args.mode=='studio':
        report=studio(raw)
        for k,v in report.items():
            print(k+'='+str(v if v is not None else 'UNKNOWN'))
        return 0 if report.get('SOURCE_DIGEST') else 2
    if args.mode=='ai':
        ai = profile(source,args.action)
        print('HALVETH AI',json.dumps(ai,ensure_ascii=True),file=sys.stderr)
        return {'DIVERGED':1,'UNKNOWN':2}.get(ai['status'],0)
    data = path.read_bytes()
    manifest=json.loads(data)
    views=compare(raw,manifest)
    active = extension()
    bundle_state = 'DIVERGED' if active != manifest.get('extension') else (
        'UNKNOWN' if not active or not all(active.values()) else 'PINNED_HISTORICAL')
    info={'schema':'halveth.runtime.v1','observed':now(),'routes':views,'bindings_sha256':sha(data),
          'extension':{'files':active, 'status':bundle_state},
          'profiles':[profile(source,x) for x in ('qwen','review-status','frage','vorschlag','matheurteil')],'studio':studio(raw),
          'publishers':publishers(raw),'repositories':{'album':repository(film),'labor':repository(lab)},
          'history':history(lab),'scope':'local only; no fetch, no live publication or account checks'}
    output=receipt('runtime')/'audit.json'
    write(output,info)
    print('HALVETH-Erweiterung',bundle_state,'| Vergleich mit lokaler Erstbeobachtung')
    for k,d in views.items():
        if d.get('branch',k)==k:
            print(f"{k:16} {d['status']:18} {d.get('binding',d.get('reason',''))}")
    for k,d in info['repositories'].items():
        print(k,d['status'],d.get('head',''),'(lokaler Vergleich)')
    for p in info['profiles'][:2]:
        print('AI',p['profile'],p['status'],'| Katalog',p.get('catalog_digest') or 'UNKNOWN')
    print('Publisher-Dateien',sum('sha256' in x for x in info['publishers'].values()),'von',len(PUBLISH),'| Zugang ungeprüft')
    print('Beleg',output)
    statuses = {v['status'] for v in list(views.values())+info['profiles']+list(info['repositories'].values())}
    statuses.add(bundle_state)
    if 'DIVERGED' in statuses:
        print('Abweichung festgestellt. Beleg vor einer Änderung prüfen.', file=sys.stderr)
        return 1
    if args.mode=='pruefen':
        if statuses.intersection({'MISSING','UNKNOWN','DIRTY','AHEAD','BEHIND'}):
            print('Offene Prüfungen:', ', '.join(sorted(statuses-{'CURRENT','PINNED_HISTORICAL'})),file=sys.stderr)
            return 2
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as err:
        print('HALVETH Prüfung unvollständig:', err, file=sys.stderr)
        sys.exit(2)
