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
        self.git('commit','--allow-empty','-qm','earlier')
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

    def descendant(self, parent, label):
        return self.git('commit-tree', parent+'^{tree}', '-p', parent, '-m', label)

    def update(self, *, latest=False, on_fetch=None, source=None):
        local = lab.git
        def offline(root, hooks, *args):
            if args[0]=='ls-remote':
                self.network.append(args)
                return self.remote+'\t'+lab.MAIN
            if args[0]=='fetch':
                self.network.append(args)
                self.assertIn('--no-tags',args)
                self.assertIn('--no-recurse-submodules',args)
                self.assertIn('--no-write-fetch-head', args)
                self.assertIn('--refmap=', args)
                self.assertEqual(args[-2:], (lab.URL+'.git', lab.MAIN))
                if source is not None:
                    self.assertIn('--unshallow', args)
                    with patch.dict(os.environ, GIT_ALLOW_PROTOCOL='file'):
                        self.git(*args[:-2], source.as_uri(), lab.MAIN)
                if on_fetch:
                    on_fetch()
                return ''
            return local(root,hooks,*args)
        with patch.multiple(lab,git=offline,BASE=self.base,TARGET=self.target):
            return lab.update(self.root,self.hooks,self.receipt,latest=latest)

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

    def test_latest_allows_repeated_verified_advances(self):
        self.remote = self.descendant(self.target, 'first')
        self.assertEqual(self.update(latest=True), 'FAST_FORWARD')
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.remote)
        first = self.remote
        self.receipt = self.receipt.parent/'second'
        self.remote = self.descendant(first, 'second')
        self.assertEqual(self.update(latest=True), 'FAST_FORWARD')
        before, after = [json.loads((self.receipt/name).read_bytes())
                         for name in ('before.json', 'after.json')]
        self.assertEqual(before['head'], first)
        self.assertEqual(after['head'], self.remote)
        self.assertEqual(after['refs'][lab.TRACK], self.remote)
        self.assertEqual(after['mode'], 'latest')
        self.assertEqual(after['anchor'], self.target)
        self.assertEqual(after['remote_before'], after['remote_after'])
        self.assertEqual(after['remote_after'], self.remote)
        self.assertEqual(after['refs']['refs/heads/experiment'], self.target)

    def test_real_shallow_fetch_preserves_two_unpublished_commits_and_tags(self):
        source = self.root
        shallow = source.parent/'Kopie'/'halveth-forschungslabor'
        with patch.dict(os.environ, GIT_ALLOW_PROTOCOL='file'):
            self.git('clone','-q','--depth=1',source.as_uri(),str(shallow))
        self.git('merge','--ff-only',self.target)
        self.git('commit','--allow-empty','-qm','next release')
        self.remote = self.git('rev-parse','HEAD')
        self.git('tag','unrequested')
        self.git('branch','unrequested')
        self.root = shallow
        self.git('remote','set-url','origin',lab.URL+'.git')
        self.git('checkout','-qb','local/archive')
        for i in ('first','second'):
            (self.root/i).write_bytes(i.encode())
            self.git('add',i)
            self.git('commit','-qm',i)
        self.git('tag','archive')
        self.git('checkout','-q','main')
        old = self.git('rev-list', 'main..local/archive')
        self.assertEqual(len(old.splitlines()),2)
        self.assertEqual(self.git('rev-parse','--is-shallow-repository'),'true')
        self.assertEqual(self.update(latest=True, source=source), 'FAST_FORWARD')
        self.assertEqual(self.git('rev-parse','--is-shallow-repository'),'false')
        self.assertEqual(self.git('rev-parse','HEAD'),self.remote)
        self.assertEqual(self.git('rev-list', 'main..local/archive'), old)
        self.assertEqual(self.git('cherry','main','local/archive').count('+ '), 2)
        self.assertEqual(self.git('tag','--list'),'archive')
        self.assertNotIn('unrequested',self.git('show-ref'))
        before, after = [json.loads((self.receipt/name).read_bytes())
                         for name in ('before.json', 'after.json')]
        self.assertTrue(before['shallow'])
        self.assertTrue(after['unshallow_requested'])
        self.assertFalse(after['shallow'])
        self.assertEqual(after['refs'],{**before['refs'],lab.MAIN:self.remote,lab.TRACK:self.remote})

    def test_shallow_descendant_with_missing_anchor(self):
        source = self.root
        self.git('merge', '--ff-only', self.target)
        self.git('commit', '--allow-empty', '-qm', 'post-anchor')
        shallow = source.parent/'Kopie'/'halveth-forschungslabor'
        with patch.dict(os.environ, GIT_ALLOW_PROTOCOL='file'):
            self.git('clone', '-q', '--depth=1', source.as_uri(), str(shallow))
        self.git('commit', '--allow-empty', '-qm', 'release')
        self.remote = self.git('rev-parse', 'HEAD')
        self.root = shallow
        self.git('remote', 'set-url', 'origin', lab.URL+'.git')
        self.assertNotIn(self.target, self.git('rev-list', '--all'))
        self.assertEqual(self.update(latest=True, source=source), 'FAST_FORWARD')
        self.assertIn(self.target, self.git('rev-list', 'HEAD'))
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.remote)
        self.assertEqual(self.git('rev-parse', lab.TRACK), self.remote)

    def test_shallow_non_anchor_rechecked_before_writes(self):
        # A local ref before the anchor would otherwise be a valid fast-forward.
        old = self.git('rev-parse', 'HEAD^')
        self.git('update-ref', lab.TRACK, old)
        boundary = self.root/'.git/shallow'
        boundary.write_bytes((old+'\n').encode())
        with self.assertRaisesRegex(lab.Open, 'UNREVIEWED_LOCAL_REVISION'):
            self.update(latest=True, on_fetch=boundary.unlink)
        self.assertIn('--unshallow', self.network[1])
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
        self.assertEqual(self.git('rev-parse', lab.TRACK), old)

    def test_shallow_needs_explicit_latest(self):
        (self.root/'.git/shallow').write_bytes((self.base+'\n').encode())
        self.blocked('SHALLOW_HISTORY')
        self.assertFalse(self.network)

    def test_incomplete_deepening_blocks_merge(self):
        (self.root/'.git/shallow').write_bytes((self.base+'\n').encode())
        with self.assertRaisesRegex(lab.Open, 'SHALLOW_HISTORY_REMAINS'):
            self.update(latest=True)
        self.assertIn('--unshallow', self.network[1])
        self.assertEqual(self.git('rev-parse','HEAD'),self.base)
        self.assertEqual(self.git('rev-parse',lab.TRACK),self.base)

    def test_default_does_not_follow_even_a_valid_descendant(self):
        self.remote = self.descendant(self.target, 'newer')
        self.blocked('UNREVIEWED_REMOTE_TIP')

    def test_latest_no_rollback_of_tracking_ref(self):
        ahead = self.descendant(self.target, 'ahead')
        self.git('update-ref', lab.TRACK, ahead)
        with self.assertRaisesRegex(lab.Open, 'TRACKING_NOT_FAST_FORWARD'):
            self.update(latest=True)
        self.assertEqual(self.git('rev-parse', lab.TRACK), ahead)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)

    def test_latest_refuses_local_divergence_after_anchor(self):
        self.git('merge', '--ff-only', self.target)
        self.git('commit', '--allow-empty', '-qm', 'mine')
        old = self.git('rev-parse', 'HEAD')
        self.remote = self.descendant(self.target, 'theirs')
        with self.assertRaisesRegex(lab.Open, 'NOT_FAST_FORWARD'):
            self.update(latest=True)
        self.assertEqual(self.git('rev-parse', 'HEAD'), old)
        self.assertEqual(self.git('rev-parse', lab.TRACK), self.base)

    def test_latest_refuses_unanchored_tip_even_if_fast_forward(self):
        self.remote = self.descendant(self.base, 'other line')
        with self.assertRaisesRegex(lab.Open, 'REMOTE_OUTSIDE_ANCHOR'):
            self.update(latest=True)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)

    def test_latest_refuses_local_start_before_anchor_except_base(self):
        self.git('commit', '--allow-empty', '-qm', 'other line')
        with self.assertRaisesRegex(lab.Open, 'UNREVIEWED_LOCAL_REVISION'):
            self.update(latest=True)
        self.assertEqual(self.network, [])

    def test_latest_detects_remote_race(self):
        moving = self.descendant(self.target, 'moving')
        with self.assertRaisesRegex(lab.Open, 'REMOTE_TIP_CHANGED'):
            self.update(latest=True, on_fetch=lambda: setattr(self, 'remote', moving))
        after = json.loads((self.receipt/'after.json').read_bytes())
        self.assertEqual(after['head'], self.base)
        self.assertEqual(after['refs'][lab.TRACK], self.base)
        self.assertEqual(after['remote_before'], self.target)
        self.assertEqual(after['remote_after'], moving)

    def test_latest_preserves_local_tracking_race(self):
        moving = self.descendant(self.target, 'moving')
        with self.assertRaisesRegex(lab.Open, 'LOCAL_REFS_CHANGED'):
            self.update(latest=True, on_fetch=lambda: self.git('update-ref', lab.TRACK, moving))
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
        self.assertEqual(self.git('rev-parse', lab.TRACK), moving)

    def test_latest_rechecks_worktree_during_fetch(self):
        with self.assertRaisesRegex(lab.Open, 'WORKTREE_DIRTY'):
            self.update(latest=True, on_fetch=lambda: (self.root/'seed').write_bytes(b'mine'))
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
        self.assertEqual((self.root/'seed').read_bytes(), b'mine')

    def test_only_one_complete_main_hash_is_valid(self):
        valid = self.target+'\t'+lab.MAIN
        for listing in (valid[1:], 'a'+valid, 'x'+valid[1:], valid+'\n'+valid,
                        '0'*40+'\t'+lab.MAIN, valid+'2', valid.replace('main','other')):
            with self.subTest(listing=listing), self.assertRaisesRegex(lab.Open, 'INVALID_REMOTE_TIP'):
                lab.remote_tip(lambda *a: listing, lab.URL)

    def test_latest_cli_is_explicit(self):
        with patch.object(lab.rt, 'projects', return_value=(None, self.root)), \
                patch.object(lab.rt, 'receipt', return_value=self.receipt), \
                patch.object(lab, 'update', return_value='TEST') as run, patch('builtins.print'):
            for args, expected in (([],False), (['--latest'],True)):
                with patch.object(sys, 'argv', ['lab_update.py', *args]):
                    self.assertEqual(lab.main(), 0)
                    self.assertIs(run.call_args.kwargs['latest'], expected)
            with patch.object(sys, 'argv', ['lab_update.py', '--latest', '--extra']):
                self.assertEqual(lab.main(), 2)
            self.assertEqual(run.call_count, 2)


if __name__ == '__main__':
    unittest.main()
