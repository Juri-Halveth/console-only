"""Offline regression tests. All Git operations target disposable fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import album


class AlbumTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'album'
        self.root.mkdir()
        self.out = self.root.parent / 'snapshot'
        self.git('init', '-q')
        self.git('config', 'user.email', 'local@example.invalid')
        self.git('config', 'user.name', 'Local')
        self.git('config', 'core.autocrlf', 'false')
        self.git('config', 'commit.gpgsign', 'false')
        self.put('.gitignore', b'ignored\n')
        self.put('deleted', b'old')
        self.put('original', b'content')
        self.put('media', b'\x00initial')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args])

    def put(self, rel, data):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def test_exact_layers_and_no_source_changes(self):
        self.put('media', b'\x00staged')
        self.git('add', 'media')
        self.put('media', b'\x00unstaged')
        self.git('mv', 'original', 'renamed arm')
        (self.root / 'deleted').unlink()
        self.put('extra/new', b'\x00unstaged')
        self.put('ignored', b'skip me')
        index = (self.root / '.git/index').read_bytes()
        first = album._state(self.root)
        d = album.snapshot(self.root, self.out)
        self.assertEqual(first, album._state(self.root))
        self.assertEqual(index, (self.root / '.git/index').read_bytes())
        self.assertFalse(d['sync_allowed'])
        self.assertTrue(d['review_required'])
        self.assertEqual(d['count'], 4)
        self.assertTrue(all(x['rationale'] is None for x in d['entries']))
        self.assertNotIn('ignored', d['paths'])
        self.assertIsNone(d['paths']['deleted']['working'])
        self.assertEqual(next(x for x in d['entries'] if x['index']=='renamed')['from'], 'original')
        row = d['paths']['media']
        for descriptor, data in [(row['base']['0'], b'\x00initial'),
                                 (row['index']['0'], b'\x00staged'),
                                 (row['working'], b'\x00unstaged')]:
            self.assertEqual((self.out / 'objects' / descriptor['sha256']).read_bytes(), data)
        self.assertEqual(row['working']['sha256'], d['paths']['extra/new']['working']['sha256'])
        for layer in ('index.patch', 'worktree.patch'):
            self.assertIn(b'GIT binary patch', (self.out / layer).read_bytes())
        self.assertEqual(d, album.verify(self.out))

    def test_clean_and_destination_rules(self):
        self.assertEqual(album.snapshot(self.root, self.out)['count'], 0)
        with self.assertRaises(FileExistsError):
            album.snapshot(self.root, self.out)
        with self.assertRaises(ValueError):
            album.snapshot(self.root, self.root / 'subdir' / 'out')
        self.assertFalse((self.root / 'subdir').exists())

    def test_staged_deletion_with_replacement(self):
        self.git('rm', '-q', 'deleted')
        self.put('deleted', b'new')
        d = album.snapshot(self.root, self.out)
        self.assertEqual({r['xy'] for r in d['entries']}, {'D ', '??'})
        self.assertEqual(d['paths']['deleted']['index'], {})
        self.assertEqual(d['paths']['deleted']['working']['sha256'], album._digest(b'new'))
        rows = {r['xy']: r for r in album.review(self.out)['entries']}
        self.assertEqual(rows['D ']['base_to_index']['state'], 'DELETED')
        self.assertEqual(rows['D ']['index_to_working']['state'], 'UNCHANGED')
        self.assertEqual(rows['??']['base_to_index']['state'], 'UNCHANGED')
        self.assertEqual(rows['??']['index_to_working']['state'], 'ADDED')

    def test_review_uses_only_snapshot_and_reports_changes_without_source(self):
        self.put('lane/run.py', b'def private_name():\n    return 1\n')
        self.git('add', 'lane/run.py')
        self.git('commit', '-qm', 'lane')
        self.put('lane/run.py', b'def private_name():\n    return 12\n')
        self.git('add', 'lane/run.py')
        self.put('lane/run.py', b'def private_name():\n    return 12\nraise Exception("SECRET")\n')
        self.put('tests/test_render.py', b'async def foo(): pass\n')
        self.put('README.md', b'SECRET\nSECRET\n')
        self.git('mv', 'original', 'other name')
        self.put('other name', b'content\nchanged\n')
        album.snapshot(self.root, self.out)
        self.put('lane/run.py', b'different')
        with patch.object(album, '_git', side_effect=AssertionError('live operation')):
            result = album.review(self.out)
        self.assertEqual(result['scope_counts'], {
            'test': 1, 'documentation': 1, 'implementation': 1, 'other': 1})
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        self.assertFalse(result['sync_allowed'])
        self.assertTrue(all(x['rationale'] is None for x in result['entries']))
        self.assertNotIn('private_name', json.dumps(result))
        self.assertNotIn('SECRET', json.dumps(result))
        rows = {r['path']: r for r in result['entries']}
        a = rows['lane/run.py']['base_to_index']
        self.assertEqual((a['byte_delta'], a['lines_added'], a['lines_removed']), (1, 1, 1))
        self.assertEqual(a['top_level_python'], {'added_or_changed': 1, 'removed_or_changed': 1})
        b = rows['lane/run.py']['index_to_working']
        self.assertEqual(b['lines_added'], 1)
        self.assertEqual(b['top_level_python']['added_or_changed'], 0)
        self.assertEqual(rows['README.md']['index_to_working']['lines_added'], 2)
        self.assertEqual(rows['other name']['from'], 'original')
        self.assertEqual(rows['other name']['base_to_index']['state'], 'UNCHANGED')
        self.assertEqual(rows['other name']['index_to_working']['state'], 'MODIFIED')

    def test_review_fallbacks_and_integrity(self):
        self.put('bad.py', b'def oops(\n')
        self.put('media', b'\x00video')
        self.put('large.mp4', b'L' * (256*1024+1))
        self.put('old.txt', b'\xff')
        album.snapshot(self.root, self.out)
        result = album.review(self.out)
        rows = {r['path']: r['index_to_working'] for r in result['entries']}
        self.assertEqual(rows['bad.py']['analysis'], 'TEXT_ONLY_PARSE_ERROR')
        self.assertEqual(rows['bad.py']['lines_added'], 1)
        self.assertEqual(rows['media']['analysis'], 'BINARY')
        self.assertEqual(rows['large.mp4']['analysis'], 'TOO_LARGE')
        self.assertEqual(rows['old.txt']['analysis'], 'NON_UTF8')
        self.assertIsNone(rows['media']['lines_added'])
        self.assertEqual(rows['large.mp4']['byte_delta'], 256*1024+1)
        (self.out / 'manifest.sha256').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            album.review(self.out)

    def test_review_no_changes_is_not_approval(self):
        album.snapshot(self.root, self.out)
        review = album.review(self.out)
        self.assertEqual(review['status'], 'NO_CHANGES')
        self.assertEqual(review['count'], 0)
        self.assertFalse(review['sync_allowed'])

    def test_invalid_backup(self):
        self.put('new', b'data')
        album.snapshot(self.root, self.out)
        for p in (self.out/'manifest.json', self.out/'worktree.patch', next((self.out/'objects').iterdir())):
            original = p.read_bytes()
            p.write_bytes(original + b'!')
            with self.assertRaises(ValueError):
                album.verify(self.out)
            p.write_bytes(original)

    @unittest.skipIf(os.name == 'nt', 'POSIX filenames and symbolic links')
    def test_link_text_and_newline_name(self):
        secret = self.root.parent / 'outside'
        secret.write_bytes(b'outside')
        (self.root / 'link').symlink_to(secret)
        self.put('line\nbreak', b'x')
        d = album.snapshot(self.root, self.out)
        self.assertIn('line\nbreak', d['paths'])
        self.assertEqual(d['paths']['link']['working']['mode'], '120000')
        self.assertFalse((self.out/'objects'/album._digest(b'outside')).exists())

    def test_mutation_prevents_completion(self):
        self.put('new', b'a')
        original = album._working
        def changed(root, name, folder=None):
            data = original(root, name, folder)
            if folder:
                self.put('new', b'b')
            return data
        with patch.object(album, '_working', changed):
            with self.assertRaisesRegex(ValueError, 'changed'):
                album.snapshot(self.root, self.out)
        self.assertFalse((self.out / 'manifest.sha256').exists())


if __name__ == '__main__':
    unittest.main()
