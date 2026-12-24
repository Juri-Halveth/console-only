"""Explicit, pinned fast-forward of one public research checkout only."""
import os
from pathlib import Path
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
        'refs/heads/main.lock', 'refs/remotes/origin/main.lock', 'packed-refs.lock')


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
    return dict(observed=rt.now(), head=run('rev-parse', '--verify', 'HEAD'),
                branch=run('rev-parse', '--symbolic-full-name', 'HEAD'),
                refs=refs)


def check(root, run, snap):
    require(snap['branch']==MAIN and snap['head']==snap['refs'].get(MAIN), 'NOT_MAIN')
    require(snap['head'] in (BASE, TARGET) and snap['refs'].get(TRACK) in (BASE, TARGET),
            'UNREVIEWED_LOCAL_REVISION')
    require(not any((root/'.git'/p).exists() for p in BUSY), 'GIT_OPERATION_ACTIVE')
    require(run('rev-parse', '--is-shallow-repository')=='false', 'SHALLOW_HISTORY')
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


def update(root, hooks, folder):
    run = lambda *args: git(root, hooks, *args)
    require(root and root.name=='halveth-forschungslabor' and (root/'.git').is_dir()
            and not (root/'.git').is_symlink() and not root.is_symlink()
            and root.samefile(rt._local_path(run('rev-parse', '--show-toplevel'))), 'NOT_LAB_ROOT')
    before = snapshot(run)
    rt.write(folder/'before.json', before)
    try:
        url = check(root, run, before)
        def verify_tip():
            require(run('ls-remote', '--exit-code', '--refs', url, MAIN)==TARGET+'\t'+MAIN,
                    'UNREVIEWED_REMOTE_TIP')
        verify_tip()
        if before['head']==TARGET and before['refs'][TRACK]==TARGET:
            return 'ALREADY_AT_TARGET'
        run('fetch', '--no-tags', '--no-recurse-submodules', '--no-write-fetch-head',
            '--no-auto-maintenance', '--no-prune', '--refmap=', url, MAIN)
        verify_tip()
        require(run('merge-base', before['head'], TARGET)==before['head'], 'NOT_FAST_FORWARD')
        require(not any(row.startswith('160000 ') for row in
                        run('ls-tree', '-r', '-z', TARGET).split('\0')), 'SUBMODULE_PRESENT')
        require(check(root, run, before)==url and snapshot(run)['refs']==before['refs']
                and run('symbolic-ref', 'HEAD')==MAIN, 'LOCAL_REFS_CHANGED')
        if before['head']!=TARGET:
            run('merge', '--ff-only', '--no-edit', '--no-autostash', '--no-overwrite-ignore', TARGET)
        if before['refs'][TRACK]!=TARGET:
            run('update-ref', TRACK, TARGET, before['refs'][TRACK])
        after = snapshot(run)
        require(after['refs']=={**before['refs'], MAIN:TARGET, TRACK:TARGET} and after['head']==TARGET,
                'POSTCHECK_REFS_CHANGED')
        check(root, run, after)
        return 'FAST_FORWARD' if before['head']!=TARGET else 'TRACKING_UPDATED'
    finally:
        rt.write(folder/'after.json', snapshot(run))


def main():
    folder = rt.receipt('labor-ff')
    try:
        require(len(sys.argv)==1, 'NO_ARGUMENTS_EXPECTED')
        film, root = rt.projects()
        require(root and (not film or root.resolve()!=film.resolve())
                and not folder.resolve().is_relative_to(root.resolve()), 'INVALID_LAB_PATH')
        with tempfile.TemporaryDirectory() as hooks:
            status = update(root, Path(hooks), folder)
        code = 0
    except (Open, OSError, ValueError, subprocess.SubprocessError) as err:
        status = 'OFFEN ' + (str(err) if isinstance(err, Open) else type(err).__name__)
        code = 2
    print('Labor', status, '| Ziel', TARGET, '| Beleg', folder if folder.exists() else 'keiner')
    return code


if __name__ == '__main__':
    sys.exit(main())
