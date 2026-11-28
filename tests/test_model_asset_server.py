"""Real ./garden live server against a fresh synthetic fixture only."""
import contextlib,hashlib,importlib.util,io,os,pathlib,shutil,subprocess,sys,tempfile,unittest
from urllib.request import urlopen
from urllib.error import HTTPError
from urllib.parse import urldefrag
ROOT=pathlib.Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'src'/f'{name}.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
garden=load('garden')
class ModelAssetServer(unittest.TestCase):
    def test_flugtor_uses_only_the_bundled_demo(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root/'src').mkdir()
            for name in ('garden.py', 'garden_live.py'):
                shutil.copy2(ROOT/'src'/name, root/'src'/name)
            shutil.copytree(ROOT/'docs', root/'docs')
            env = {**os.environ, 'CONSOLE_ZERO_NO_BROWSER': '1', 'PYTHONIOENCODING': 'utf-8'}
            with subprocess.Popen([sys.executable, '-B', str(root/'src/garden.py'), 'flugtor'],
                                  cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding='utf-8') as proc:
                try:
                    banner = proc.stdout.readline().split()
                    self.assertEqual(banner[:2], ['KORRIDOT', 'FLUGTOR:'])
                    url, fragment = urldefrag(banner[2])
                    self.assertEqual(fragment, 'horizon')
                    self.assertTrue(url.startswith('http://127.0.0.1:'))
                    for route, source, mime in (('', 'index.html', 'text/html'),
                                                ('airlock.css', 'airlock.css', 'text/css'),
                                                ('airlock.js', 'airlock.js', 'text/javascript'),
                                                ('airlock.js?v=1234', 'airlock.js', 'text/javascript'),
                                                ('preview.js', 'preview.js', 'text/javascript'),
                                                ('preview.js?v=abcd', 'preview.js', 'text/javascript'),
                                                ('horizon_space.mjs', 'horizon_space.mjs', 'text/javascript')):
                        with self.subTest(route=route), urlopen(url+route, timeout=4) as response:
                            self.assertEqual(response.headers.get_content_type(), mime)
                            self.assertEqual(response.read(), (root/'docs'/source).read_bytes())
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(url+'state', timeout=4)
                    self.assertEqual(caught.exception.code, 404)
                    caught.exception.close()
                finally:
                    proc.terminate()
                    try:
                        proc.communicate(timeout=4)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.communicate()
            self.assertFalse((root/'.zero').exists())

    def test_live_model_assets_and_read_only_synthetic_state(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);shutil.copytree(ROOT/'src',root/'src',ignore=shutil.ignore_patterns('__pycache__'))
            with contextlib.redirect_stdout(io.StringIO()):
                garden.init(root);garden.append(root,'seed','SYNTHETIC_TEST')
            before={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'.zero').rglob('*') if p.is_file()}
            proc=subprocess.Popen([sys.executable,'-B',str(root/'src/garden.py'),'live'],cwd=root,env={**os.environ,'CONSOLE_ZERO_NO_BROWSER':'1','PYTHONIOENCODING':'utf-8'},stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8')
            try:
                url=proc.stdout.readline().split()[2]
                for name in ['simulation_models.mjs','particle-dynamics.js','reference-physics.js','models.js','material-engine.js','material-model.js','material-view.js','doppelacht-source.js','doppelacht.js','doppelacht-view.js']:
                    with urlopen(url+name,timeout=4) as response:
                        self.assertEqual(response.status,200);self.assertIn('text/javascript',response.headers['Content-Type'])
                        self.assertEqual(response.read(),(ROOT/'src'/name).read_bytes())
                with urlopen(url+'state',timeout=4) as response:self.assertEqual(response.status,200)
                for name, mime in (('field_physics.mjs', 'text/javascript'),
                                   ('airlock.js', 'text/javascript'), ('airlock.css', 'text/css')):
                    with self.subTest(asset=name), urlopen(url+name,timeout=4) as response:
                        self.assertEqual(response.headers.get_content_type(), mime)
                        self.assertEqual(response.read(), (ROOT/'src'/name).read_bytes())
                after={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'.zero').rglob('*') if p.is_file()}
                self.assertEqual(after,before)
            finally:
                proc.terminate()
                try:proc.communicate(timeout=4)
                except subprocess.TimeoutExpired:proc.kill();proc.communicate()
if __name__=='__main__':unittest.main()
