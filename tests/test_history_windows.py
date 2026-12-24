"""Offline Git fixtures for the native Python + Git Bash boundary."""
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'halveth'))
import runtime as rt
import history_check as hc
sys.path.pop(0)


class NativeHistory(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ['git', '-C', str(self.repo), '-c', 'user.name=Local',
             '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false',
             '-c', 'core.autocrlf=false', *args], stdin=subprocess.DEVNULL).decode().strip()

    def save(self, *names):
        for name in names:
            (self.folder / name).write_bytes(self.data[name])
        self.git('add', 'research')
        self.git('commit', '-qm', names[0])
        return self.git('rev-parse', 'HEAD')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='Git Bash ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / 'GITHUB_RESEARCH' / 'Prüfung mit Platz' / 'halveth-forschungslabor'
        self.folder = self.repo / hc.BASE
        self.folder.mkdir(parents=True)
        self.archive = self.root / 'Test Archiv.zip'
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(('GIT_', 'HALVETH_'))}
        self.review = 'codex/review-synthetic'
        env.update(HALVETH_LOCAL_STATE=str(self.root / 'runs'),
                   HALVETH_PROJECTS=str(self.root) + '\r\n',
                   HALVETH_REVIEW_BRANCH='refs/heads/' + self.review + '\r\n',
                   GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_ALLOW_PROTOCOL='')
        patcher = patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'core.abbrev', '8')
        self.git('config', 'core.autocrlf', 'false')
        self.data = {hc.MAIN: b'def base(): pass\r\n',
                     hc.FILES[0]: b'def restart(): pass\n', hc.FILES[1]: b'class Authority: pass\n',
                     hc.FILES[2]: b'# Receiver\r\n', hc.FILES[3]: b'# Renewal\n',
                     'Prüfung mit Leerzeichen.txt': b'\r\n', 'main.md': b'# Current\n'}
        self.base = self.save(hc.MAIN)
        self.git('checkout', '-qb', self.review)
        self.one = self.save(hc.FILES[1], hc.FILES[3])
        self.tip = self.save(hc.FILES[0], hc.FILES[2], 'Prüfung mit Leerzeichen.txt')
        self.git('checkout', '-q', 'main')
        self.main = self.save('main.md')
        self.git('update-ref', 'refs/remotes/origin/main', self.main)

    def test_native_paths_and_crlf(self):
        for value in ('/e/Das Projekt/Prüfung', 'E:/Das Projekt/Prüfung', r'E:\Das Projekt\Prüfung'):
            self.assertEqual(PureWindowsPath(rt._windows_path(value)),
                             PureWindowsPath(r'E:\Das Projekt\Prüfung'))
        self.assertEqual(rt._windows_path('//server/share/test'), '//server/share/test')
        self.assertEqual(rt.projects()[1], self.repo)
        with patch.object(rt.subprocess, 'check_output', return_value=b'one\r\ntwo\r\n') as run:
            self.assertEqual(rt.git(self.repo, 'fake').splitlines(), ['one', 'two'])
            self.assertEqual(run.call_args.kwargs['env']['GIT_ALLOW_PROTOCOL'], '')

    def test_current_is_only_a_local_tracking_ref(self):
        self.git('branch', 'origin/main', self.tip)
        result = rt.repository(self.repo)
        self.assertEqual(result['status'], 'CURRENT')
        self.assertEqual(result['target_revision'], self.main)
        self.assertEqual(result['target_ref'], 'refs/remotes/origin/main')
        self.assertEqual(result['remote_freshness'], 'UNKNOWN')
        self.assertFalse(result['live_remote'])
        self.git('update-ref', '-d', 'refs/remotes/origin/main')
        self.assertEqual(rt.repository(self.repo)['reason'], 'LOCAL_TARGET_UNAVAILABLE')

    def test_real_cherry_and_two_commits(self):
        self.assertEqual(self.git('cherry', '-v', 'main', self.review).count('+ '), 2)
        out = rt.history(rt.projects()[1])
        self.assertEqual(out['state'], 'COMPARED', out)
        self.assertEqual([(x['patch'], x['commit']) for x in out['experiments']],
                         [('+', self.one), ('+', self.tip)])
        name = hc.BASE + 'Prüfung mit Leerzeichen.txt'
        self.assertEqual(out['experiments'][1]['files'][name], 'PATH_ABSENT')
        self.assertEqual(out['main_source'], 'refs/heads/main')
        self.assertFalse(out['live_remote'])
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.main)
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_merge_tip_and_abbreviated_cherry(self):
        self.git('checkout', '-q', self.review)
        self.git('merge', '-q', '--no-ff', '-m', 'local fixture merge', 'main')
        self.git('checkout', '-q', 'main')
        self.assertEqual(self.git('cherry', '-v', 'main', self.review).count('+ '), 2)
        git = rt.git
        def short(root, *args):
            if args[0] == 'cherry':
                return '+ ' + self.one[:8] + '\r\n+ ' + self.tip[:8]
            return git(root, *args)
        with patch.object(rt, 'git', short):
            out = rt.history(self.repo)
        self.assertEqual(out['state'], 'COMPARED', out)
        self.assertEqual(out['patch_method'], 'rev_list_cherry_mark')
        self.assertEqual([x['commit'] for x in out['experiments']], [self.one, self.tip])
        self.assertFalse(out['merge_performed'])

    def test_unknown_has_reason_in_cli_and_receipt(self):
        for branch, reason in [('', 'REVIEW_BRANCH_UNSET'), ('bad ref', 'INVALID_REVIEW_REF'),
                               ('main', 'REVIEW_BRANCH_IS_MAIN'), ('missing', 'REVIEW_REF_UNAVAILABLE')]:
            with patch.dict(os.environ, HALVETH_REVIEW_BRANCH=branch):
                self.assertEqual(rt.history(self.repo)['reason'], reason)
        with patch.dict(os.environ, HALVETH_REVIEW_BRANCH='missing'):
            result = subprocess.run([sys.executable, '-IB', '-X', 'utf8', rt.__file__, 'historie'],
                                    capture_output=True, encoding='utf8')
        self.assertEqual(result.returncode, 2, result)
        self.assertIn('UNKNOWN REVIEW_REF_UNAVAILABLE', result.stdout)
        receipt, = (self.root / 'runs').glob('*/comparison.json')
        self.assertEqual(json.loads(receipt.read_text())['reason'], 'REVIEW_REF_UNAVAILABLE')

    def test_shallow_history(self):
        (self.repo / '.git' / 'shallow').write_bytes((self.base + '\n').encode())
        self.assertEqual(rt.history(self.repo)['reason'], 'SHALLOW_HISTORY')

    def test_definite_archive_mismatch_outweighs_shallow_history(self):
        (self.repo / '.git' / 'shallow').write_bytes((self.base + '\n').encode())
        with zipfile.ZipFile(self.archive, 'w') as archive:
            for name in hc.FILES:
                archive.writestr(hc.BASE+name, self.data[name]+b'\n')
        with patch.dict(os.environ, HALVETH_HISTORY_ARCHIVE=str(self.archive)):
            result = subprocess.run([sys.executable, '-IB', '-X', 'utf8', rt.__file__, 'historie'],
                                    capture_output=True, encoding='utf8')
        self.assertIn('SHALLOW_HISTORY', result.stdout)
        self.assertIn('Nachhall-ZIP MISMATCH', result.stdout)
        self.assertEqual(result.returncode, 1, result)

    def test_crlf_is_not_byte_equality(self):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            for name in hc.FILES:
                raw = self.data[name]
                if name == hc.FILES[0]:
                    raw = raw.replace(b'\n', b'\r\n')
                archive.writestr(hc.BASE + name, raw)
        result = hc.compare(self.archive, self.repo, self.tip + '\r\n')
        self.assertEqual(result['status'], 'MISMATCH')
        self.assertTrue(result['files'][hc.FILES[0]]['crlf_normalized_equal'])
        self.assertTrue(result['files'][hc.FILES[2]]['match'])
        self.assertFalse(result['live_remote'])
        with self.assertRaisesRegex(hc.Incomplete, 'ARCHIVE_MISSING'):
            hc.compare(self.root / 'missing.zip', self.repo, self.tip)


if __name__ == '__main__':
    unittest.main()
