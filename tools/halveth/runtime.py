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
STATE = Path(os.environ.get("HALVETH_LOCAL_STATE") or Path.home()/".halveth-local-runs")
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


def _windows_path(value):
    """Expand a Git Bash drive-root path for native Windows Python only."""
    return re.sub(r'^/([A-Za-z])/', r'\1:/', value)


def _local_path(value):
    name = os.fspath(value).rstrip('\r\n')
    return Path(_windows_path(name) if os.name == 'nt' else name)


def git(root, *args):
    env = {k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0',
               GIT_ALLOW_PROTOCOL='', GIT_NO_REPLACE_OBJECTS='1')
    try:
        output = subprocess.check_output(
            ['git','--no-pager','-c','core.fsmonitor=false','-c','color.ui=false',
             '-C',str(root),*args], env=env, stdin=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=90 if 'cherry' in args else 30)
        return output.decode('utf-8','surrogateescape').rstrip('\r\n')
    except (OSError,subprocess.SubprocessError,ValueError):
        return None


def _root_reason(root):
    if not root.is_dir():
        return 'DIRECTORY_MISSING'
    top = git(root,'rev-parse','--show-toplevel')
    if not top:
        return 'GIT_TOPLEVEL_UNAVAILABLE'
    try:
        if not root.samefile(_local_path(top)):
            return 'NOT_REPOSITORY_ROOT'
    except OSError:
        return 'GIT_TOPLEVEL_INACCESSIBLE'
    return None


def repository(root, expected="main", ref=None):
    """Compare local objects only. A tracking ref can lag behind the remote."""
    out = dict(path=None, status='UNKNOWN', live_remote=False,
               target=ref or 'origin/'+expected, remote_freshness='UNKNOWN',
               target_source='local_revision' if ref else 'local_tracking_ref',
               target_ref=ref or 'refs/remotes/origin/'+expected)
    if not root:
        return dict(out, reason='PROJECT_UNRESOLVED')
    root = _local_path(root)
    out['path'] = str(root)
    problem = _root_reason(root)
    if problem:
        return dict(out, status='MISSING' if problem=='DIRECTORY_MISSING' else 'UNKNOWN',
                    reason=problem)
    head = git(root,'rev-parse','--verify','HEAD')
    branch = git(root,'branch','--show-current')
    dirty = git(root,'status','--porcelain=v1','--untracked-files=normal')
    target = git(root,'rev-parse','--verify','--end-of-options',out['target_ref']+'^{commit}')
    out.update(head=head,branch=branch,target_revision=target,dirty=None if dirty is None else bool(dirty))
    if dirty:
        return dict(out,status='DIRTY')
    if not head or not target or dirty is None or branch is None:
        return dict(out,reason='LOCAL_TARGET_UNAVAILABLE' if not target else 'GIT_STATE_UNAVAILABLE')
    if head==target:
        return dict(out,status='CURRENT') if branch==expected else dict(out,reason='BRANCH_MISMATCH')
    shallow = git(root,'rev-parse','--is-shallow-repository')
    if shallow!='false':
        return dict(out, reason='SHALLOW_HISTORY' if shallow=='true' else 'GIT_DEPTH_UNKNOWN')
    base = git(root,'merge-base',head,target)
    if not base:
        return dict(out,reason='NO_LOCAL_MERGE_BASE')
    return dict(out,status='AHEAD' if base==target else 'BEHIND' if base==head else 'DIVERGED')


def album_repository(root):
    """Use the declared album branch or local origin/HEAD, never guess main."""
    prefix = 'refs/remotes/origin/'
    name = os.environ.get('HALVETH_ALBUM_BRANCH')
    source = 'configured_album_branch'
    if not name and root:
        link = git(root, 'symbolic-ref', '-q', prefix+'HEAD')
        name = link[len(prefix):] if link and link.startswith(prefix) else None
        source = 'local_origin_head'
    if not root or not name or name == 'HEAD' or name.startswith('-') or git(
            root, 'check-ref-format', prefix+name) is None:
        # Keep a dirty tree visible even if no target could be resolved.
        data = repository(root, expected='HEAD', ref=prefix+'HEAD')
        data.update(target_ref='unbestimmt', target=None, target_source='unresolved',
                    target_revision=None, reason='ALBUM_TARGET_UNAVAILABLE')
        if data['status'] not in ('DIRTY','MISSING'):
            data['status']='UNKNOWN'
        return data
    data = repository(root, expected=name)
    data['target_source'] = source
    head, target = data.get('head'), data.get('target_revision')
    if not target:
        data['reason']='LOCAL_TARGET_UNAVAILABLE'
    if (head and target and git(root, 'rev-parse', '--is-shallow-repository') == 'false'
            and git(root, 'merge-base', head, target)):
        counts = git(root, 'rev-list', '--left-right', '--count', head+'...'+target)
        if counts and re.fullmatch(r'[0-9]+[ \t]+[0-9]+', counts):
            data['local_only'],data['target_only']=map(int,counts.split())
    return data


def comparison_label(data):
    target = data.get('target_ref', 'unbestimmt')
    if 'local_only' in data:
        return f"{target} · nur lokal {data['local_only']} · nur Ziel {data['target_only']}"
    return target if data.get('target_revision') else target+' · Vergleich offen'


def projects():
    """Never infer a user's home, drive, owner or review branch in source."""
    raw = os.environ.get('HALVETH_PROJECTS')
    lab = os.environ.get('HALVETH_LAB_PATH')
    base = _local_path(raw) if raw else None
    if (base and not base.is_absolute()) or (lab and not _local_path(lab).is_absolute()):
        raise ValueError('Project paths must be absolute')
    if not lab and base:
        candidates = [p for p in (base/'GITHUB_RESEARCH').glob('*/halveth-forschungslabor')
                      if (p/'.git').exists()]
        if len(candidates) == 1:
            lab = candidates[0]
    return (base/'HALVETH_ALBUM_CINEMA' if base else None, _local_path(lab) if lab else None)


def _patch_flags(root, main, tip):
    # Request full IDs. Old Git versions or fixtures may still abbreviate:
    # never join rows by an ambiguous prefix. The fallback emits full IDs.
    width = len(main)
    for method, args, pattern in (
        ('git_cherry', ('cherry', '--abbrev='+str(width), main, tip), r'([+-])\s+([0-9a-f]+)'),
        ('rev_list_cherry_mark', ('rev-list', '--no-abbrev-commit', '--cherry-mark',
          '--right-only', '--no-merges', main+'...'+tip), r'([+=])([0-9a-f]+)')):
        text = git(root, *args)
        if text is None:
            continue
        flags = {}
        for line in text.splitlines():
            match = re.fullmatch(pattern, line.strip())
            if not match or len(match[2]) != width or match[2] in flags:
                break
            flags[match[2]] = '+' if match[1]=='+' else '-'
        else:
            return flags, method
    return None, None


def history(root):
    """Read two fixed local tips. No upstream lookup and no merge decision."""
    branch = (os.environ.get('HALVETH_REVIEW_BRANCH') or '').strip().removeprefix('refs/heads/')
    out = dict(state='UNKNOWN', branch=branch or None, main=None, merge_performed=False,
               semantics='REVIEW_REQUIRED', live_remote=False, main_source='refs/heads/main',
               remote_freshness='UNKNOWN')
    if not root:
        return dict(out, reason='PROJECT_UNRESOLVED')
    if not branch:
        return dict(out, reason='REVIEW_BRANCH_UNSET')
    if branch=='main':
        return dict(out, reason='REVIEW_BRANCH_IS_MAIN')
    root = _local_path(root)
    problem = _root_reason(root)
    if problem:
        return dict(out, reason=problem)
    ref = 'refs/heads/' + branch
    if git(root, 'check-ref-format', ref) != '':
        return dict(out, reason='INVALID_REVIEW_REF')
    main = git(root, 'rev-parse', '--verify', 'refs/heads/main^{commit}')
    tip = git(root, 'rev-parse', '--verify', ref+'^{commit}')
    out.update(main=main, tip=tip)
    if not main or not tip:
        return dict(out, reason='LOCAL_MAIN_UNAVAILABLE' if not main else 'REVIEW_REF_UNAVAILABLE')
    shallow = git(root, 'rev-parse', '--is-shallow-repository')
    if shallow != 'false':
        return dict(out, reason='SHALLOW_HISTORY' if shallow=='true' else 'GIT_DEPTH_UNKNOWN')
    if not git(root, 'merge-base', main, tip):
        return dict(out, reason='NO_LOCAL_MERGE_BASE')
    flags, out['patch_method'] = _patch_flags(root, main, tip)
    if flags is None:
        return dict(out, reason='PATCH_COMPARISON_UNAVAILABLE')
    # git cherry omits merge commits. Match that contract in the tree comparison.
    commits = git(root, 'rev-list', '--no-abbrev-commit', '--first-parent', '--no-merges',
                  '--max-count=2', main+'..'+tip)
    if commits is None:
        return dict(out, reason='REV_LIST_FAILED')
    findings = []
    for commit in reversed(commits.splitlines()):
        if commit not in flags:
            return dict(out, reason='PATCH_ID_JOIN_FAILED')
        changed = git(root, 'diff-tree', '--root', '--no-commit-id', '--no-renames',
                      '--name-only', '-r', '-z', commit)
        if changed is None:
            return dict(out, reason='DIFF_TREE_FAILED')
        checks = {}
        for name in filter(None, changed.split('\0')):
            versions = []
            for revision in (commit, main):
                entry = git(root, '--literal-pathspecs', 'ls-tree', '-z', revision, '--', name)
                if entry is None:
                    return dict(out, reason='LS_TREE_FAILED')
                versions.append(entry.partition('\t')[0])
            old, current = versions
            checks[name] = ('DELETED_BOTH' if not old and not current else
                            'DELETED_IN_REVIEW' if not old else 'PATH_ABSENT' if not current else
                            'IDENTICAL' if old == current else 'DIFFERENT')
        findings.append(dict(commit=commit, patch=flags[commit], files=checks))
    if (git(root,'rev-parse','--verify',ref) != tip
            or git(root,'rev-parse','--verify','refs/heads/main') != main):
        return dict(out, reason='LOCAL_REFS_CHANGED')
    return dict(out, state='COMPARED', experiments=findings, cherry_count=len(flags),
                scope='up to two first-parent non-merge commits unique to the local review branch')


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
    if name.startswith('$HOME/'):
        return Path.home()/name[6:]
    return _local_path(name)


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


def extension_reference(baseline):
    """Keep the original dispatcher's enrollment immutable across side-by-side upgrades."""
    manifest = HERE/'release.json'
    if not manifest.is_file():
        return baseline.get('extension')
    expected = {}
    for file in (manifest, HERE/'station'/'release.json'):
        if not file.exists():
            continue
        data=json.loads(file.read_bytes())
        for name,value in data['files'].items():
            if name.endswith(('.py','.bash')):
                if name in expected:
                    raise ValueError('duplicate release path')
                expected[name]=value
    return expected


def v_difference(source, original):
    """Diagnose one literal carriage return only. Never change the comparison or code."""
    for before, after in (("log=${log//''/};", "log=${log//'\r'/};"),
                          ("log=${log//'\r'/};", "log=${log//''/};")):
        if source.count(before)==1 and bindings(source.replace(before,after,1)).get('v')==original:
            return 'CR_LITERAL_CHANGED'
    return 'DECLARATION_DIVERGED'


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


def _ai_file(path):
    """Observe a prerequisite, without opening NOVA configuration or records."""
    import stat
    if path is None:
        return 'UNRESOLVED'
    try:
        return 'PRESENT' if stat.S_ISREG(path.stat().st_mode) else 'NOT_FILE'
    except (FileNotFoundError, NotADirectoryError):
        return 'MISSING'
    except OSError:
        return 'INACCESSIBLE'


def _review_requirements(cat, assignments, pin):
    """Match the adapter's Nova.__init__ layout. Presence is not verification."""
    paths = {v for k, v in assignments if k == 'HALVETH_NOVA_SOURCE'}
    src = None
    if len(paths) == 1 and known_path(next(iter(paths))):
        src = expand(next(iter(paths)))
    elif not paths and cat:
        src = cat/'nova_seedspace'/'nova'
    checks = {
        'workspace_config': _ai_file(cat/'knowledge'/'.nova'/'config.json' if cat else None),
        'launcher': _ai_file(src/'nova.py' if src else None),
        'engine': _ai_file(src/'src'/'halveth_nova'/'engine.py' if src else None),
        'review_pin': 'PRESENT' if pin else 'UNRESOLVED',
    }
    return dict(checks=checks, source_path=str(src) if src else None,
                workspace_path=str(cat/'knowledge') if cat else None,
                scope='prerequisites only', readback_command='halveth ai review-status')


def _ai_status_line(p):
    head = f"AI {p['profile']} {p['status']}"
    if p.get('profile') != 'review':
        return head + ' | Katalog ' + (p.get('catalog_digest') or p.get('catalog_file', 'UNKNOWN'))
    probe = p['review_requirements']
    checks = probe['checks']
    if p['status']=='UNKNOWN' and p['adapter_status']=='PINNED_HISTORICAL' and checks and set(checks.values())=={'PRESENT'}:
        head = 'AI review · statische Voraussetzungen vorhanden'
    return (head + f" | Adapter {p['adapter_status']} | NOVA-Konfiguration {checks['workspace_config']}"
            f" | Launcher {checks['launcher']} | Engine {checks['engine']}"
            f" | Review-Pin {checks['review_pin']} | Objekt ungeprüft"
            f" | Rücklesen mit {probe['readback_command']}")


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
    inline = ('HALVETH_PROPOSAL_ADAPTER=', '$hv_review_adapter')
    selected = None
    if action in ('qwen','review-status'):
        # A missing override must never be filled by the next inline command.
        lines = [line for line in body.splitlines() if not any(t in line for t in inline)]
        scope = '\n'.join(lines)
        bindings = [(m[1], literal(m.groups()[1:])) for m in ASSIGN.finditer(scope)]
        catalogs = [v for k,v in bindings if k == 'HALVETH_NOVA_CATALOG']
        index = int(review)
        if len(catalogs) > index and (not review or len(catalogs) == 2):
            selected = catalogs[index]
    else:
        marker = inline[0] if proposal else inline[1]
        scope = '\n'.join(line for line in body.splitlines() if marker in line)
        bindings = [(m[1], literal(m.groups()[1:])) for m in ASSIGN.finditer(scope)]
        matches = [v for k,v in bindings if k == 'HALVETH_NOVA_CATALOG']
        if len(matches) == 1:
            selected = matches[0]
    cat = expand(selected) if known_path(selected) else None
    catalog_file = cat/'komponenten/catalog.json' if cat else None
    cat_digest = measure(catalog_file).get('sha256') if catalog_file else None
    catalog_pin = None if review else _pin(body,'HALVETH_RESEARCH_CATALOG_SHA256')
    catalog_status = 'NOT_REQUIRED' if review else _grade(cat_digest, catalog_pin)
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
    bound_pin = _pin(scope, 'HALVETH_REVIEW_SHA256') if review else None
    pin_hint = bound_pin
    if review and action != 'review-status' and not bound_pin:
        # Legacy inline routes may have only the dispatcher's common hint.
        # This is not evidence that the route actually passes it to NOVA.
        pin_hint = _pin(body, 'HALVETH_REVIEW_SHA256')
    requirements = _review_requirements(cat, bindings, bound_pin) if review else None
    # Even all prerequisites present cannot prove an active source, its tag,
    # operator approval, schema, or a successful NOVA verify + accepted_review.
    statuses = ['UNKNOWN' if review else catalog_status, adapter_status]
    if proposal:
        statuses.append(entry_status)
    status = next((s for s in ('DIVERGED', 'UNKNOWN') if s in statuses), 'PINNED_HISTORICAL')
    return dict(action=action, profile='review' if review else 'research',
                catalog_path=str(cat) if cat else None, catalog_digest=cat_digest,
                catalog_file=_ai_file(catalog_file), review_requirements=requirements,
                digest_scope='komponenten/catalog.json', expected_digest=catalog_pin,
                catalog_status=catalog_status, adapter_sha256=observed, adapter_pin=guard or pin,
                adapter_status=adapter_status, proposal_entry_status=entry_status,
                source_revision=git(cat,'rev-parse','HEAD') if cat else None,
                review_pin=pin_hint,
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


def latest_album():
    """Order by receipt second and, for ties only, by the final checksum write."""
    candidates = [p for p in STATE.glob('*-album-*')
                  if re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-album-[a-f0-9]{8}', p.name)]
    stamp = max((p.name[:16] for p in candidates), default=None)
    group = [p for p in candidates if p.name[:16] == stamp]
    if not group:
        return None
    finished = []
    for p in group:
        marker = p/'manifest.sha256'
        if p.is_symlink() or marker.is_symlink() or not marker.is_file():
            return None
        finished.append((marker.stat().st_mtime_ns, p))
    last = max(t for t, _ in finished)
    newest = [p for t, p in finished if t == last]
    return newest[0] if len(newest) == 1 else None


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['init','status','pruefen','studio','ai','sichern','sichten','szene','historie','review-check','v-recover','arbeitscheck'])
    parser.add_argument('action',nargs='?',default='')
    args=parser.parse_args()
    film, lab = projects()
    if args.mode == 'sichten':
        sys.path.insert(0,str(HERE))
        import album
        selected = latest_album()
        if selected is None or selected.is_symlink() or not (selected/'manifest.json').is_file():
            print('OFFEN Keine eindeutige vollständige letzte Sicherung. Mit halveth vier-filme sichern anlegen.')
            return 2
        report = album.review(selected)
        report['backup'] = selected.name
        output=receipt('sichtung')/'review.json'
        write(output,report)
        print('Album-Sicherung', selected.name, report['count'], 'Pfade', report['scope_counts'])
        print('Technische Sichtung · keine Freigabe und kein Sync · Beleg',output)
        return 0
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
            tip = (os.environ.get('HALVETH_HISTORY_TIP') or result['tip']).strip()
            cmd = [sys.executable, '-I', '-B', str(HERE/'history_check.py'),
                   '--archive', str(_local_path(archive)), '--repo', str(lab), '--tip', tip]
            try:
                probe = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=100)
                check = json.loads(probe.stdout)
                if (not isinstance(check, dict) or probe.returncode not in (0,1,2)
                        or check.get('status') != ('MATCH','MISMATCH','INCOMPLETE')[probe.returncode]):
                    raise ValueError('invalid archive result')
            except subprocess.TimeoutExpired:
                check = dict(status='INCOMPLETE', reason='ARCHIVE_CHECK_TIMEOUT')
            except (OSError, ValueError, subprocess.SubprocessError):
                check = dict(status='INCOMPLETE', reason='ARCHIVE_CHECK_FAILED')
            result['archive'] = check
            result['archive_tip'] = tip
            if check['status']=='MISMATCH':
                outcome=1
            elif check['status']=='INCOMPLETE':
                outcome=2
            print('Nachhall-ZIP',check['status'],check.get('reason',''),'| Funktionsgleichheit ungeprüft')
        output=receipt('history')/'comparison.json'
        write(output,result)
        print('Lokaler Patchvergleich',result['state'],result.get('reason', ''),'| lokales main, kein Merge')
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
    if args.mode=='v-recover':
        # No shell code leaves this verifier. Only a missing CR may be restored.
        bad, good = "log=${log//''/};", "log=${log//'\r'/};"
        if (manifest.get('schema') != 'halveth.bindings.v1' or source.count(bad) != 1
                or good in source or 'v' not in raw or source.count('log=${log//') != 1):
            return 1
        fixed = bindings(source.replace(bad,good,1))
        if fixed['v'] == raw['v'] or fixed != manifest['routes']:
            return 1
        return 0
    views=compare(raw,manifest)
    if views.get('v',{}).get('reason')=='router/manifest' and 'v' in raw and 'v' in manifest['routes']:
        previous=manifest['routes']['v']
        row=views['v']
        row['reason']=v_difference(source,previous)
        row['expected_route_sha256']=previous['route_sha256']
        row['observed_route_sha256']=raw['v']['route_sha256']
        row['same_paths']=previous['paths']==raw['v']['paths']
        row['same_pins']=previous['pins']==raw['v']['pins']
    active = extension()
    bundle_state = 'DIVERGED' if active != extension_reference(manifest) else (
        'UNKNOWN' if not active or not all(active.values()) else 'PINNED_HISTORICAL')
    if args.mode=='arbeitscheck':
        # Verify the original Quantus control entry before any miner switch.
        route=views['quantus']
        states=(route['status'],bundle_state)
        if set(states)!={'PINNED_HISTORICAL'} or len(route.get('files',{}))!=1:
            print('Quantus-Steuerung nicht eindeutig bestätigt. Keine Schaltung.',file=sys.stderr)
            return 1 if 'DIVERGED' in states else 2
        return 0
    if args.mode=='review-check':
        check=profile(source,'review-status')
        prerequisites=check.get('review_requirements',{}).get('checks',{})
        states=(views['ai']['status'],bundle_state,check.get('adapter_status'))
        if 'DIVERGED' in states:
            print('Review übersprungen. Die lokale Bindung weicht ab.')
            return 1
        if (set(states)!={'PINNED_HISTORICAL'} or not prerequisites
                or set(prerequisites.values())!={'PRESENT'}):
            print('Review offen. Voraussetzungen mit halveth status --bindings prüfen.')
            return 2
        return 0
    info={'schema':'halveth.runtime.v1','observed':now(),'routes':views,'bindings_sha256':sha(data),
          'extension':{'files':active, 'status':bundle_state},
          'profiles':[profile(source,x) for x in ('qwen','review-status','frage','vorschlag','matheurteil')],'studio':studio(raw),
          'publishers':publishers(raw),'repositories':{'album':album_repository(film),'labor':repository(lab)},
          'history':history(lab),'scope':'local only; no fetch, no live publication or account checks'}
    output=receipt('runtime')/'audit.json'
    write(output,info)
    print('HALVETH-Erweiterung',bundle_state,
          '| lokales Installationsmanifest' if (HERE/'release.json').is_file() else '| lokale Erstbeobachtung')
    for k,d in views.items():
        if d.get('branch',k)==k and (args.action!='kurz' or d['status']!='PINNED_HISTORICAL'):
            print(f"{k:16} {d['status']:18} {d.get('binding',d.get('reason',''))}")
        if k=='v' and 'observed_route_sha256' in d:
            print('v · Definition',d['expected_route_sha256'][:12],'→',d['observed_route_sha256'][:12],
                  '| gleiche Pfade',d['same_paths'],'| gleiche Pins',d['same_pins'],'| Basis unverändert')
    for k,d in info['repositories'].items():
        print(k,d['status'],d.get('head',''),d.get('reason',''),
              '(lokaler Vergleich mit', comparison_label(d) + ', Remote-Stand ungeprüft)')
    for p in info['profiles'][:2]:
        print(_ai_status_line(p))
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
