"""Real local Git, substituted public transport, no remote access."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'/'halveth'))
import lab_update as lab
sys.path.pop(0)


class LabUpdate(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), '-c','user.name=Local',
            '-c','user.email=test@example.invalid','-c','commit.gpgsign=false',*args]).decode().strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.root = home/'halveth-forschungslabor'
        self.root.mkdir()
        self.hooks = home/'empty hooks'
        self.hooks.mkdir()
        self.receipt = home/'receipt'
        env = {k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_ALLOW_PROTOCOL='', GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1')
        p = patch.dict(os.environ,env,clear=True)
        p.start()
        self.addCleanup(p.stop)
        self.git('init','-q','-b','main')
        self.git('remote','add','origin',lab.URL+'.git')
        (self.root/'seed').write_bytes(b'seed')
        self.git('add','seed')
        self.git('commit','-qm','seed')
        self.base = self.git('rev-parse','HEAD')
        self.git('update-ref',lab.TRACK,self.base)
        self.git('symbolic-ref','refs/remotes/origin/HEAD',lab.TRACK)
        self.git('checkout','-qb','experiment')
        (self.root/'new').write_bytes(b'new')
        self.git('add','new')
        self.git('commit','-qm','next')
        self.target = self.git('rev-parse','HEAD')
        self.git('checkout','-q','main')
        self.remote = self.target
        self.network = []

    def update(self):
        local = lab.git
        def offline(root, hooks, *args):
            if args[0]=='ls-remote':
                self.network.append(args)
                return self.remote+'\t'+lab.MAIN
            if args[0]=='fetch':
                self.network.append(args)
                self.assertIn('--no-tags',args)
                self.assertIn('--no-recurse-submodules',args)
                return ''
            return local(root,hooks,*args)
        with patch.multiple(lab,git=offline,BASE=self.base,TARGET=self.target):
            return lab.update(self.root,self.hooks,self.receipt)

    def test_fast_forward_only_and_no_hook(self):
        hook = self.root/'.git/hooks/post-merge'
        hook.write_bytes(b'#!/bin/sh\ntouch BAD\n')
        hook.chmod(0o755)
        self.assertEqual(self.update(),'FAST_FORWARD')
        self.assertFalse((self.root/'BAD').exists())
        self.assertEqual(self.git('rev-parse','HEAD'),self.target)
        before, after = [json.loads((self.receipt/name).read_bytes()) for name in ('before.json','after.json')]
        self.assertEqual(before['head'],self.base)
        self.assertEqual(after['refs']['refs/remotes/origin/HEAD'],'ref: '+lab.TRACK)
        self.assertEqual(after['refs'],{**before['refs'],lab.MAIN:self.target,lab.TRACK:self.target})
        self.receipt = self.receipt.parent/'second'
        self.assertEqual(self.update(),'ALREADY_AT_TARGET')

    def blocked(self, reason):
        old = self.git('rev-parse','HEAD')
        with self.assertRaisesRegex(lab.Open,reason):
            self.update()
        self.assertEqual(self.git('rev-parse','HEAD'),old)
        self.assertNotIn('fetch',[x[0] for x in self.network])

    def test_newer_unknown_remote(self):
        self.remote = 'f'*40
        self.blocked('UNREVIEWED_REMOTE_TIP')

    def test_dirty(self):
        (self.root/'seed').write_bytes(b'mine')
        self.blocked('WORKTREE_DIRTY')
        self.assertEqual((self.root/'seed').read_bytes(),b'mine')

    def test_other_repository(self):
        self.git('remote','set-url','origin',lab.URL+'.other')
        self.blocked('ORIGIN_MISMATCH')

    def test_detached(self):
        self.git('checkout','-q','--detach')
        self.blocked('NOT_MAIN')

    def test_operation(self):
        (self.root/'.git/rebase-apply').mkdir()
        self.blocked('GIT_OPERATION_ACTIVE')

    def test_non_main_branch(self):
        self.git('checkout','-q','experiment')
        self.blocked('NOT_MAIN')

    def test_unreviewed_local_commit(self):
        self.git('commit','--allow-empty','-qm','other')
        self.blocked('UNREVIEWED_LOCAL_REVISION')


if __name__ == '__main__':
    unittest.main()
