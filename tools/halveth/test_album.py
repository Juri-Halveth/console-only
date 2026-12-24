"""Offline regression tests. All Git operations target disposable fixtures."""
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
