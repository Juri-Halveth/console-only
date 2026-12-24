"""Router, local history and AI binding fixtures. No network, model or private files."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime as rt


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.state = self.root / 'receipts'
        self.env = dict(os.environ, HALVETH_LOCAL_STATE=str(self.state),
                        HALVETH_PROJECTS=str(self.root), HALVETH_REVIEW_BRANCH='review')
        self.env.pop('HALVETH_LAB_PATH', None)
        env_patch = patch.dict(os.environ, self.env, clear=True)
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.module = self.root / 'adapter'
        self.module.write_bytes(b'local adapter')
        self.pin = rt.sha(self.module.read_bytes())
        self.research = self.root / 'research' / 'komponenten' / 'catalog.json'
        self.research.parent.mkdir(parents=True)
        self.research.write_bytes(b'[]')
        self.catalog_pin = rt.sha(b'[]')
        self.review = self.root / 'review' / 'komponenten' / 'catalog.json'
        self.review.parent.mkdir(parents=True)
        self.review.write_bytes(b'{}')
        self.review_pin = rt.sha(b'operator evidence')
        self.proposal = self.root / 'entry.py'
        self.proposal.write_text(f'PROPOSAL_REVIEW_ADAPTER_SHA = "{self.pin}"\nraise RuntimeError()')
        self.router = self.source()

    def source(self):
        module = self.module.as_posix()
        catalog = self.research.parents[1].as_posix()
        review = self.review.parents[1].as_posix()
        return f'''halveth ()
{{
    case "$1" in
        ai)
            module='{module}';
            [[ "${{checked%% *}}" == "{self.pin}" ]]
            export HALVETH_ADAPTER_SHA256={self.pin};
            export HALVETH_NOVA_CATALOG="{catalog}";
            export HALVETH_RESEARCH_CATALOG_SHA256={self.catalog_pin};
            export HALVETH_NOVA_CATALOG='{review}' HALVETH_REVIEW_SHA256='{self.review_pin}';
            local hv_review_adapter="{module}";
            [[ "${{hv_review_digest%% *}}" == "{self.pin}" ]]
            HALVETH_NOVA_CATALOG="{review}" command bash --noprofile --norc "$hv_review_adapter"
            local hv_proposal_entry="{self.proposal.as_posix()}";
            [[ "${{hv_proposal_digest%% *}}" == "{rt.sha(self.proposal.read_bytes())}" ]]
            HALVETH_NOVA_CATALOG="{review}" HALVETH_PROPOSAL_ADAPTER="{module}"
        ;;
        studio)
            local dir404="{self.root.as_posix()}";
            _halveth_router_run bash "$dir404/film.sh"
        ;;
        quantus)
            _halveth_router_run bash "$unknown/quantus.sh"
        ;;
        status | pruefen)
            echo measured
        ;;
        --help | -h | help)
            echo usage
        ;;
    esac
}}'''

    def cli(self, mode, router=None):
        return subprocess.run([sys.executable, '-I', '-B', rt.__file__, mode],
                              input=(self.router if router is None else router).encode(),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)

    def test_unknown_paths_and_inline_aliases(self):
        raw = rt.bindings(self.router)
        baseline = rt.expected(raw)
        result = rt.compare(raw, baseline)
        self.assertEqual(result['quantus']['status'], 'UNKNOWN')
        self.assertEqual(result['studio']['status'], 'MISSING')
        self.assertEqual(result['pruefen']['binding'], 'dispatcher_only')
        self.assertEqual(result['help']['status'], 'PINNED_HISTORICAL')
        (self.root / 'film.sh').write_bytes(b'new')
        self.assertEqual(rt.compare(raw, baseline)['studio']['status'], 'UNKNOWN')
        self.assertEqual(rt.compare(raw, baseline)['ai']['status'], 'PINNED_HISTORICAL')
        self.module.write_bytes(b'changed')
        self.assertEqual(rt.compare(raw, baseline)['ai']['status'], 'DIVERGED')

    def test_carriage_return_diagnostic_cannot_approve_changed_code(self):
        body = '    case "$1" in\n        v)\n            ' + "log=${log//'\r'/};" + '\n        ;;\n'
        body += '        status | pruefen | ai | quantus | studio)\n            :\n        ;;\n'
        original = rt.bindings(body)
        without = body.replace('\r','')
        self.assertEqual(rt.v_difference(without,original['v']), 'CR_LITERAL_CHANGED')
        self.assertEqual(rt.v_difference(without.replace('log=', 'other='),original['v']), 'DECLARATION_DIVERGED')
        self.assertEqual(rt.compare(rt.bindings(without),rt.expected(original))['v']['status'], 'DIVERGED')

    def test_cli_enrollment_and_failures(self):
        self.assertEqual(self.cli('init').returncode, 0)
        file = self.state / 'bindings-v1.json'
        initial = file.read_bytes()
        self.assertEqual(self.cli('status').returncode, 0)
        self.assertEqual(self.cli('pruefen').returncode, 2)
        changed = self.router.replace('echo usage', 'echo modified')
        self.cli('init', changed)
        self.assertEqual(initial, file.read_bytes())
        self.assertEqual(self.cli('pruefen', changed).returncode, 1)
        self.assertEqual(self.cli('status', '').returncode, 2)
        self.assertEqual(self.cli('historie', '').returncode, 2)

    def test_review_and_catalog_are_distinct(self):
        research = rt.profile(self.router, 'qwen')
        self.assertEqual(research['status'], 'PINNED_HISTORICAL')
        self.assertEqual(research['expected_digest'], self.catalog_pin)
        self.assertIsNone(research['review_pin'])
        for action in ('review-status','frage','vorschlag','matheurteil'):
            d = rt.profile(self.router, action)
            self.assertEqual(d['adapter_status'], 'PINNED_HISTORICAL')
            self.assertEqual(d['catalog_digest'], rt.sha(b'{}'))
            self.assertIsNone(d['expected_digest'])
            self.assertEqual(d['review_pin'], self.review_pin)
            self.assertEqual(d['review_status'], 'NOT_TESTED')
            self.assertEqual(d['status'], 'UNKNOWN')
        self.research.write_bytes(b'changed')
        self.assertEqual(rt.profile(self.router, 'qwen')['status'], 'DIVERGED')

    def test_adapter_cannot_match_an_unrelated_pin(self):
        self.module.write_bytes(b'operator evidence')
        self.assertEqual(rt.profile(self.router,'qwen')['status'], 'DIVERGED')
        self.assertEqual(rt.profile(self.router,'frage')['status'], 'DIVERGED')
        self.proposal.write_bytes(b'changed')
        self.assertEqual(rt.profile(self.router,'vorschlag')['proposal_entry_status'], 'DIVERGED')

    def test_album_default_ref_and_local_deltas(self):
        repo = self.root / 'archive'
        repo.mkdir()
        def git(*args):
            return subprocess.check_output(['git', '-C', str(repo), *args]).decode().strip()
        git('init','-q','-b','feature/local')
        git('config','user.email','test@example.invalid')
        git('config','user.name','Local')
        git('config','commit.gpgsign','false')
        git('commit','--allow-empty','-qm','base')
        git('update-ref','refs/remotes/origin/main','HEAD')
        git('checkout','-qb','release/archive')
        git('commit','--allow-empty','-qm','archive')
        dest='refs/remotes/origin/release/archive'
        git('update-ref',dest,'HEAD')
        os.environ.pop('HALVETH_ALBUM_BRANCH',None)
        self.assertEqual(rt.album_repository(repo)['status'],'UNKNOWN')
        git('symbolic-ref','refs/remotes/origin/HEAD',dest)
        self.assertEqual(rt.album_repository(repo)['status'],'CURRENT')
        git('checkout','-q','feature/local')
        git('commit','--allow-empty','-qm','extra')
        git('commit','--allow-empty','-qm','extra2')
        self.assertEqual(rt.album_repository(repo)['status'],'DIVERGED')
        (repo/'new').write_bytes(b'local')
        row=rt.album_repository(repo)
        self.assertEqual((row['target_ref'],row['status'],row['local_only'],row['target_only']),
                         (dest,'DIRTY',2,1))
        os.environ['HALVETH_ALBUM_BRANCH']='main'
        self.assertEqual(rt.album_repository(repo)['target_only'],0)
        os.environ['HALVETH_ALBUM_BRANCH']='wrong^'
        self.assertEqual(rt.album_repository(repo)['status'],'DIRTY')
        self.assertIsNone(rt.album_repository(repo)['target_revision'])
        self.assertEqual(git('branch','--show-current'),'feature/local')
        self.assertEqual((repo/'new').read_bytes(),b'local')

    def test_projects_and_history(self):
        repo = self.root / 'GITHUB_RESEARCH' / 'local-owner' / 'halveth-forschungslabor'
        repo.mkdir(parents=True)
        def git(*args):
            return subprocess.check_output(['git', '-C', str(repo), *args]).decode().strip()
        git('init','-q','-b','main')
        git('config','user.email','test@example.invalid')
        git('config','user.name','Local')
        git('config','commit.gpgsign','false')
        def save(path, data):
            (repo / path).write_bytes(data)
            git('add','--',path)
            git('commit','-qm',path)
            return git('rev-parse','HEAD')
        save('seed',b'seed')
        self.assertEqual(rt.projects()[1], repo)
        self.assertEqual(rt.history(repo)['state'], 'UNKNOWN')
        git('checkout','-qb','review')
        one = save('present.txt',b'one')
        two = save('absent.txt',b'two')
        git('checkout','-q','main')
        save('different.txt',b'other')
        git('cherry-pick',one)
        git('update-ref','refs/remotes/origin/main','HEAD')
        before = git('rev-parse','HEAD')
        self.assertEqual(rt.repository(repo)['status'],'CURRENT')
        (repo / 'loose').write_bytes(b'x')
        self.assertEqual(rt.repository(repo)['status'],'DIRTY')
        result = rt.history(repo)
        self.assertEqual(result['state'],'COMPARED')
        self.assertFalse(result['merge_performed'])
        self.assertEqual(result['experiments'],[
            {'commit':one, 'patch':'-', 'files':{'present.txt':'IDENTICAL'}},
            {'commit':two, 'patch':'+', 'files':{'absent.txt':'PATH_ABSENT'}}])
        self.assertEqual(git('rev-parse','HEAD'),before)
        self.assertEqual((repo/'loose').read_bytes(),b'x')
        self.assertEqual(self.cli('historie','').returncode,0)
        with patch.dict(os.environ, HALVETH_REVIEW_BRANCH='invalid..ref'):
            self.assertEqual(rt.history(repo)['state'],'UNKNOWN')
        with patch.dict(os.environ, HALVETH_PROJECTS=''):
            self.assertEqual(rt.projects(),(None,None))
            self.assertEqual(rt.repository(None)['status'],'UNKNOWN')


if __name__ == '__main__':
    unittest.main()
