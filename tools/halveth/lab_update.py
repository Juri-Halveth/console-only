"""One public lab only. The default is pinned. --latest follows a verified descendant."""
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime as rt
sys.path.pop(0)

URL = 'https://github.com/Juri-Halveth/halveth-forschungslabor'
BASE = '8010d324527b8dd6d5371cb8eaeb72d9233b4166'
TARGET = 'a6c07b7c6713b321a53d1f6a688228ebc5f4c334'
MAIN = 'refs/heads/main'
TRACK = 'refs/remotes/origin/main'
BUSY = ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'REBASE_HEAD', 'BISECT_LOG',
        'sequencer', 'rebase-apply', 'rebase-merge', 'index.lock', 'HEAD.lock',
        'refs/heads/main.lock', 'refs/remotes/origin/main.lock', 'packed-refs.lock', 'shallow.lock')


class Open(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Open(reason)


def git(root, hooks, *args):
    online = args[0] in ('ls-remote', 'fetch')
    env = {k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0',
               GIT_ALLOW_PROTOCOL='https' if online else '', GIT_NO_REPLACE_OBJECTS='1',
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', GCM_INTERACTIVE='never')
    tls = []
    if online:
        # Isolated Git still needs the platform's trusted certificate store.
        if os.name == 'nt':
            tls = ['-c', 'http.sslBackend=schannel']
        elif ssl.get_default_verify_paths().cafile:
            tls = ['-c', 'http.sslCAInfo='+ssl.get_default_verify_paths().cafile]
    cmd = ['git', '--no-pager', '-C', str(root), '-c', 'core.hooksPath='+str(hooks),
           '-c', 'core.fsmonitor=false', '-c', 'submodule.recurse=false', '-c', 'credential.helper=',
           '-c', 'http.followRedirects=false', '-c', 'http.sslVerify=true', '-c', 'http.extraHeader=',
           '-c', 'gc.auto=0', *tls, *args]
    p = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if p.returncode:
        raise Open('GIT_' + args[0].upper().replace('-', '_') + '_FAILED')
    return p.stdout.decode('utf-8', 'surrogateescape').rstrip('\r\n')


def snapshot(run):
    refs = {}
    rows = run('for-each-ref', '--format=%(refname) %(objectname) %(symref)')
    for row in rows.splitlines():
        name, oid, link = row.split(' ', 2)
        # origin/HEAD usually follows origin/main. Compare its symbolic
        # destination separately from the commit on the actual tracking ref.
        refs[name] = 'ref: '+link if link else oid
    shallow = run('rev-parse', '--is-shallow-repository')
    require(shallow in ('true','false'), 'UNKNOWN_HISTORY_DEPTH')
    return dict(observed=rt.now(), head=run('rev-parse', '--verify', 'HEAD'), shallow=shallow=='true',
                branch=run('rev-parse', '--symbolic-full-name', 'HEAD'),
                refs=refs)


def ancestor(run, older, newer, reason):
    """Use only the actual local commit graph, with replacements disabled."""
    if older != newer:
        require(run('merge-base', older, newer)==older, reason)


def check(root, run, snap, latest):
    require(snap['branch']==MAIN and snap['head']==snap['refs'].get(MAIN), 'NOT_MAIN')
    require(not any((root/'.git'/p).exists() for p in BUSY), 'GIT_OPERATION_ACTIVE')
    require(not (root/'.git/info/grafts').exists(), 'UNSUPPORTED_GRAFTS')
    require(latest or not snap['shallow'], 'SHALLOW_HISTORY')
    for rev in {snap['head'], snap['refs'].get(TRACK)}:
        if rev not in (BASE, TARGET):
            require(latest and re.fullmatch('[0-9a-f]{40}', rev or ''), 'UNREVIEWED_LOCAL_REVISION')
            # A depth-1 clone can start after TARGET without containing it.
            # update() repeats this check with full history before any ref write.
            if not snap['shallow']:
                ancestor(run, TARGET, rev, 'UNREVIEWED_LOCAL_REVISION')
    url = run('config', '--get-all', 'remote.origin.url')
    require(url in (URL, URL+'.git') and run('remote','get-url','--all','origin') == url,
            'ORIGIN_MISMATCH')
    keys = run('config', '--name-only', '--list').lower().splitlines()
    require(not any(k.startswith(('filter.', 'url.', 'branch.main.mergeoptions', 'core.sparsecheckout',
                                  'core.worktree', 'remote.origin.uploadpack', 'http.https://'))
                    for k in keys), 'UNSUPPORTED_GIT_CONFIG')
    require(not run('status', '--porcelain=v1', '--untracked-files=all', '--ignore-submodules=none'),
            'WORKTREE_DIRTY')
    require(all(row.startswith('H ') for row in run('ls-files', '-v', '-z').split('\0') if row),
            'NONSTANDARD_INDEX')
    return url


def remote_tip(run, url):
    listing = run('ls-remote', '--exit-code', '--refs', url, MAIN)
    match = re.fullmatch(r'([0-9a-f]{40})\t' + re.escape(MAIN), listing)
    require(match and match[1] != '0'*40, 'INVALID_REMOTE_TIP')
    return match[1]


def update(root, hooks, folder, *, latest=False):
    run = lambda *args: git(root, hooks, *args)
    require(root and root.name=='halveth-forschungslabor' and (root/'.git').is_dir()
            and not (root/'.git').is_symlink() and not root.is_symlink()
            and root.samefile(rt._local_path(run('rev-parse', '--show-toplevel'))), 'NOT_LAB_ROOT')
    before = snapshot(run)
    policy = dict(mode='latest' if latest else 'pinned', anchor=TARGET)
    before.update(policy)
    rt.write(folder/'before.json', before)
    try:
        url = check(root, run, before, latest)
        target = policy['remote_before'] = remote_tip(run, url)
        require(latest or target==TARGET, 'UNREVIEWED_REMOTE_TIP')
        # Deepen only this explicitly selected public main. In particular,
        # never apply origin's wildcard refspec to any local archive branch.
        policy['unshallow_requested'] = before['shallow']
        if before['shallow'] or before['head']!=target or before['refs'][TRACK]!=target:
            depth = ['--unshallow'] if before['shallow'] else []
            run('fetch', '--no-tags', '--no-recurse-submodules', '--no-write-fetch-head',
                '--no-auto-maintenance', '--no-prune', '--refmap=', *depth, url, MAIN)
        policy['remote_after'] = remote_tip(run, url)
        require(policy['remote_after']==target, 'REMOTE_TIP_CHANGED')
        require(run('rev-parse', '--is-shallow-repository')=='false', 'SHALLOW_HISTORY_REMAINS')
        require(run('cat-file','-t',target)=='commit', 'INVALID_TARGET_COMMIT')
        ancestor(run, TARGET, target, 'REMOTE_OUTSIDE_ANCHOR')
        ancestor(run, before['head'], target, 'NOT_FAST_FORWARD')
        ancestor(run, before['refs'][TRACK], target, 'TRACKING_NOT_FAST_FORWARD')
        require(not any(row.startswith('160000 ') for row in
                        run('ls-tree', '-r', '-z', target).split('\0')), 'SUBMODULE_PRESENT')
        current = snapshot(run)
        require(current['refs']==before['refs'] and current['branch']==MAIN
                and current['head']==before['head'], 'LOCAL_REFS_CHANGED')
        require(not current['shallow'] and check(root, run, current, latest)==url, 'LOCAL_STATE_CHANGED')
        if before['head']==target and before['refs'][TRACK]==target:
            return 'ALREADY_AT_TARGET'
        if before['head']!=target:
            run('merge', '--ff-only', '--no-edit', '--no-autostash', '--no-overwrite-ignore', target)
        if before['refs'][TRACK]!=target:
            run('update-ref', '--no-deref', TRACK, target, before['refs'][TRACK])
        after = snapshot(run)
        require(after['refs']=={**before['refs'], MAIN:target, TRACK:target} and after['head']==target,
                'POSTCHECK_REFS_CHANGED')
        check(root, run, after, latest)
        return 'FAST_FORWARD' if before['head']!=target else 'TRACKING_UPDATED'
    finally:
        rt.write(folder/'after.json', {**snapshot(run), **policy})


def main():
    folder = rt.receipt('labor-ff')
    latest = sys.argv[1:]==['--latest']
    try:
        require(len(sys.argv)==1 or latest, 'EXPECTED_OPTIONAL_LATEST')
        film, root = rt.projects()
        require(root and (not film or root.resolve()!=film.resolve())
                and not folder.resolve().is_relative_to(root.resolve()), 'INVALID_LAB_PATH')
        with tempfile.TemporaryDirectory() as hooks:
            status = update(root, Path(hooks), folder, latest=latest)
        code = 0
    except (Open, OSError, ValueError, subprocess.SubprocessError) as err:
        status = 'OFFEN ' + (str(err) if isinstance(err, Open) else type(err).__name__)
        code = 2
    print('Labor', status, '| Ziel', 'origin/main (online)' if latest else TARGET,
          '| Beleg', folder if folder.exists() else 'keiner')
    return code


if __name__ == '__main__':
    sys.exit(main())
