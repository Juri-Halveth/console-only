"""Exercise the existing proposal path with the actual bound adapter's FakeNova.
No external model, productive NOVA workspace, or source modification.
"""
import argparse, contextlib, hashlib, importlib.util, io, json, os, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('proposal_candidate',ROOT/'tools/halveth/halveth_local.py')
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
adapter_path=ROOT/'tools/qwen/HALVETH-Qwen-NOVA-v3.sh'
raw=adapter_path.read_bytes()
assert hashlib.sha256(raw).hexdigest()==h.PROPOSAL_REVIEW_ADAPTER_SHA
ns={'__name__':'proposal_test_adapter','__file__':str(adapter_path)}
exec(compile(raw.split(b"<<'HALVETH_NOVA_PY'\n",1)[1].rsplit(b'\nHALVETH_NOVA_PY',1)[0],ns['__file__'],'exec'),ns)

def git(repo,*args):return subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True).stdout

@contextlib.contextmanager
def bound_env(values):
 # Clearing the entire process environment drops empty Git config values on Windows.
 previous = {key: os.environ.get(key) for key in values}
 try:
  os.environ.update(values)
  yield
 finally:
  for key, value in previous.items():
   if value is None: os.environ.pop(key, None)
   else: os.environ[key] = value

class NovaProposalTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.repo=self.root/'repo';self.repo.mkdir();git(self.repo,'init','-q');git(self.repo,'config','core.autocrlf','false');git(self.repo,'config','user.name','Local fixture');git(self.repo,'config','user.email','fixture@example.invalid');git(self.repo,'config','commit.gpgsign','false')
  (self.repo/'a.txt').write_bytes(b'one\n');(self.repo/'b.txt').write_bytes(b'bee\n');git(self.repo,'add','a.txt','b.txt');git(self.repo,'commit','-qm','fixture')
  (self.repo/'untracked.txt').write_bytes(b'local work\n')
  self.n=ns['FakeNova']();b=ns['canon']({'schema':'halveth.review.accepted-evidence.v1','case_id':'synthetic-review','source':{'commit':'fixture'},'facts':['A numeric test passed.'],'rules':['Keep unverified local work.']})
  self.sha=ns['sha'](b);self.row=ns['put'](self.n,ns['REVIEW_PREFIX']+self.sha+'.json',b,ns['REVIEW_TAG'],{},extra_tags=[])[0];self.sid=self.row['source_id']
  raw=ns['canon']({'model_answer':'RAW_MODEL_OUTPUT_DO_NOT_USE_AS_RULE'})
  ns['put'](self.n,ns['REVIEW_PREFIX']+ns['sha'](raw)+'.json',raw,'raw-review',{},extra_tags=[])
  self.args=argparse.Namespace(repo=str(self.repo),state=str(self.root/'state'),task='small local change',files=['a.txt'],slices=[],nova_review=True,adapter=None,sync_core=None,q7_bundle=None)
  self.value={'summary':'test','patch':'--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-one\n+two\n','checks':['actual-path countercheck'],'limits':['missing approval']}
  self.enterContext(bound_env({'HALVETH_REVIEW_SHA256':self.sha}))
  for name,value in [('proposal_review_runtime',lambda:(ns,self.n)),('pinned_model',lambda:{'digest':h.MODEL_DIGEST})]:
   p=patch.object(h,name,value);p.start();self.addCleanup(p.stop)
  self.calls=[]
 def model(self,method,path,payload):
  self.assertEqual((method,path),('POST','/api/generate'));self.calls.append(payload)
  return {'done':True,'done_reason':'stop','prompt_eval_count':1000,'response':json.dumps(self.value)}
 def invoke(self,model=None):
  with patch.object(h,'http_json',side_effect=model or self.model),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):return h.propose(self.args)
 def record(self):return next(Path(self.args.state).glob('*/proposal.json')).parent
 def preserved(self):
  self.assertEqual((self.repo/'a.txt').read_bytes(),b'one\n');self.assertEqual((self.repo/'b.txt').read_bytes(),b'bee\n');self.assertEqual((self.repo/'untracked.txt').read_bytes(),b'local work\n')
 def test_real_proposal_context_and_receipts(self):
  before=h.snapshot(self.repo)[0];self.assertEqual(self.invoke(),0);self.assertEqual(len(self.calls),1);p=json.loads(self.calls[0]['prompt']);self.assertEqual(p['nova_verified_context']['accepted_operator_review']['source_id'],self.sid);self.assertIn('Keep unverified local work.',json.dumps(p));self.assertNotIn('RAW_MODEL_OUTPUT_DO_NOT_USE_AS_RULE',json.dumps(p));self.assertEqual(len(p['files']),1);self.assertEqual(p['files'][0]['path'],'a.txt');self.assertIn('falsifying countercheck',self.calls[0]['system'])
  d=self.record();r=json.loads((d/'nova-binding.json').read_bytes());c=json.loads((d/'nova-context.json').read_bytes());self.assertEqual(r['state'],'PATCH_APPLIES_NOT_TESTED');self.assertTrue(r['context_rechecked_after_response']);self.assertEqual(c['context_sha256'],h.digest(h.encode(p['nova_verified_context'])))
  for key,filename in [('context_receipt_sha256','nova-context.json'),('request_sha256','request.json'),('response_sha256','response.json'),('proposal_sha256','proposal.json')]:self.assertEqual(r[key],h.file_hash(d/filename))
  self.assertFalse(r['executed_model_code']);self.assertFalse(r['answer_accepted_as_rule']);self.assertEqual(set(json.loads((d/'proposal.json').read_bytes())),h.PROPOSAL_RECEIPT_FIELDS);self.assertEqual(h.snapshot(self.repo)[0],before);self.assertEqual(len(self.n.rows),2);self.preserved()
 def test_missing_retracted_wrong_tag_or_modified_review_blocks(self):
  for kind in ('missing','retracted','wrong_tag','modified'):
   with self.subTest(kind=kind):
    oldrows=list(self.n.rows);oldtags=list(self.n.rows[0]['tags']);oldblob=self.n.blobs[self.sid]
    try:
     if kind=='missing':self.n.rows=self.n.rows[1:]
     if kind=='retracted':self.n.states[self.sid]['status']='retracted'
     if kind=='wrong_tag':self.n.rows[0]['tags']=['raw-review']
     if kind=='modified':self.n.blobs[self.sid]=oldblob+b' '
     with self.assertRaises((h.Stop,ValueError)):self.invoke()
     self.assertFalse(self.calls);self.preserved()
    finally:self.n.rows=oldrows;self.n.rows[0]['tags']=oldtags;self.n.states[self.sid]['status']='active';self.n.blobs[self.sid]=oldblob
 def test_verify_failure_blocks(self):
  with patch.object(self.n,'verify',return_value={'ok':False}):
   with self.assertRaises(h.Stop):self.invoke()
  self.assertFalse(self.calls)
 def test_retracted_during_model_call_rejects(self):
  def response(*a):
   r=self.model(*a);self.n.states[self.sid]['status']='retracted';return r
  self.assertEqual(self.invoke(response),1);d=self.record();r=json.loads((d/'nova-binding.json').read_bytes());self.assertFalse(r['context_rechecked_after_response']);self.assertEqual(r['state'],'REJECTED');self.assertFalse((d/'candidate.patch').exists());self.preserved()
 def test_outside_requested_file_rejected(self):
  self.value['patch']='--- a/b.txt\n+++ b/b.txt\n@@ -1 +1 @@\n-bee\n+two\n';self.assertEqual(self.invoke(),1);self.assertEqual(json.loads((self.record()/'proposal.json').read_bytes())['status'],'REJECTED');self.preserved()
 def test_concurrent_local_change_preserved(self):
  def response(*a):
   r=self.model(*a);(self.repo/'b.txt').write_bytes(b'parallel local edit\n');return r
  self.assertEqual(self.invoke(response),1);self.assertEqual((self.repo/'b.txt').read_bytes(),b'parallel local edit\n');self.assertEqual((self.repo/'a.txt').read_bytes(),b'one\n')
 def test_prompt_counter_required_and_bounded(self):
  def response(*a):
   r=self.model(*a);del r['prompt_eval_count'];return r
  self.assertEqual(self.invoke(response),1);self.preserved()
 def test_verified_math_card_included_not_raw(self):
  a,b=ns['fixture_split']();rows=[]
  for obj in (a,b):
   data=ns['canon'](obj);tag=ns['RAW_TAG'];rows.append(ns['put'](self.n,ns['raw_loc'](ns['sha'](data)),data,tag,{},extra_tags=[])[0])
  card=ns['build_card'](self.n,rows[-1]['digest']);c=ns['put'](self.n,ns['card_loc'](card),ns['canon'](card),ns['CARD_TAG'],{},extra_tags=[])[0]
  self.args.task='Geometrie Breite; small local change';self.assertEqual(self.invoke(),0);p=json.loads(self.calls[0]['prompt']);self.assertIn(c['source_id'],[x['source_id'] for x in p['nova_verified_context']['checked_cards']]);self.assertNotIn('math_rule_width1',self.calls[0]['prompt']);self.preserved()

class RuntimeBindingTests(unittest.TestCase):
 def test_modified_adapter_never_executes(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'bad.sh';p.write_bytes(b'changed adapter')
   with bound_env({'HALVETH_PROPOSAL_ADAPTER':str(p),'HALVETH_NOVA_CATALOG':td,'HALVETH_NOVA_SOURCE':td,'HALVETH_REVIEW_SHA256':'a'*64}):
    with self.assertRaisesRegex(h.Stop,'Adapter-Pin'):h.proposal_review_runtime()
 def test_missing_source_binding_never_loads_adapter(self):
  with bound_env({'HALVETH_PROPOSAL_ADAPTER':'not-opened','HALVETH_NOVA_CATALOG':'','HALVETH_NOVA_SOURCE':''}):
   with self.assertRaisesRegex(h.Stop,'Katalog-/Quellbindung'):h.proposal_review_runtime()


class PublicConfigurationTests(unittest.TestCase):
 def test_no_default_review_digest(self):
  with bound_env({'HALVETH_REVIEW_SHA256':''}):
   with self.assertRaisesRegex(h.Stop,'HALVETH_REVIEW_SHA256'):h.review_digest()
 def test_sibling_adapter_without_private_path(self):
  with bound_env({'HALVETH_PROPOSAL_ADAPTER':''}):
   self.assertEqual(h.review_adapter_path(),adapter_path)
   self.assertIn('condition_calculate',h.load_review_adapter())
 def test_dynamic_review_digest_selects_only_approved_record(self):
  n=ns['FakeNova']();b=ns['canon']({'schema':'halveth.review.accepted-evidence.v1','case_id':'second-fixture','source':{'commit':'fixture'},'facts':['Synthetic only.'],'rules':['Keep existing files.']});digest=ns['sha'](b)
  row=ns['put'](n,ns['REVIEW_PREFIX']+digest+'.json',b,ns['REVIEW_TAG'],{})[0]
  with bound_env({'HALVETH_REVIEW_SHA256':digest}):
   c=h.proposal_review_context((ns,n),'test');self.assertEqual(c['accepted_operator_review']['source_id'],row['source_id'])
  with bound_env({'HALVETH_REVIEW_SHA256':'f'*64}):
   with self.assertRaises(ValueError):h.proposal_review_context((ns,n),'test')
 def test_review_question_uses_direct_bound_adapter_not_garden(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);args=argparse.Namespace(command='frage',text='synthetic question',repo=str(p),adapter=str(adapter_path))
   with bound_env({'HALVETH_REVIEW_SHA256':'a'*64,'HALVETH_NOVA_CATALOG':td,'HALVETH_NOVA_SOURCE':td,'HALVETH_REVIEW_LOG_DIR':td}),patch.object(h,'repo_root',return_value=p),patch.object(h,'bash_path',return_value=Path('fixture-bash')),patch.object(h.subprocess,'call',return_value=0) as call:
    self.assertEqual(h.existing_adapter(args),0);argv=call.call_args.args[0];self.assertEqual(argv[-3:],[str(adapter_path),'frage','synthetic question']);self.assertNotIn('garden',argv);self.assertFalse(call.call_args.kwargs['shell'])
 def test_question_invalid_adapter_stops_before_child(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);a=p/'unverified.sh';a.write_bytes(b'changed');args=argparse.Namespace(command='frage',text='synthetic question',repo=str(p),adapter=str(a))
   with bound_env({'HALVETH_REVIEW_SHA256':'a'*64,'HALVETH_NOVA_CATALOG':td,'HALVETH_NOVA_SOURCE':td,'HALVETH_REVIEW_LOG_DIR':td}),patch.object(h,'repo_root',return_value=p),patch.object(h,'bash_path',return_value=Path('fixture-bash')),patch.object(h.subprocess,'call') as call:
    with self.assertRaisesRegex(h.Stop,'Adapter-Pin'):h.existing_adapter(args)
    call.assert_not_called()

if __name__=='__main__':unittest.main(verbosity=2)
