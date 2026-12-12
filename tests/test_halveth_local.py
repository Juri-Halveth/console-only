"""Local integration contract tests; no Ollama or productive NOVA required."""
from pathlib import Path
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch

TEST_ROOT=Path(__file__).resolve().parent.parent
CANDIDATES=([Path(os.environ['HALVETH_LOCAL_TEST_PACKAGE'])/'halveth_local.py'] if os.environ.get('HALVETH_LOCAL_TEST_PACKAGE') else []) + [TEST_ROOT/'halveth_local.py',TEST_ROOT/'tools/halveth/halveth_local.py']
WORKFLOW=next((p for p in CANDIDATES if p.is_file()),None)
if WORKFLOW is None:raise RuntimeError('halveth_local.py not found; set HALVETH_LOCAL_TEST_PACKAGE to its directory')
spec=importlib.util.spec_from_file_location('halveth_local_review',WORKFLOW)
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)


def write_fixture(path,text):
 """Write exact UTF-8 bytes without platform newline translation."""
 return path.write_bytes(text.encode("utf-8"))


def shellgit(repo,*args):
 return subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True).stdout


class LocalContractTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  self.repo=self.root/'repository with space';self.repo.mkdir()
  shellgit(self.repo,'init','-q');shellgit(self.repo,'config','core.autocrlf','false');shellgit(self.repo,'config','user.name','Local test');shellgit(self.repo,'config','user.email','local-test@example.invalid')
  write_fixture(self.repo/'a.txt','one\n');write_fixture(self.repo/'b.txt','bee\n')
  shellgit(self.repo,'add','a.txt','b.txt');shellgit(self.repo,'commit','-qm','fixture')
  self.head=shellgit(self.repo,'rev-parse','HEAD').decode().strip()
  self.state=self.root/'state';self.package=self.root/'package';self.package.mkdir()
  self.args=argparse.Namespace(repo=str(self.repo),state=str(self.state),adapter=None,sync_core=None,q7_bundle=None)
  self.package_check=patch.object(h,'check_package',return_value={});self.package_check.start();self.addCleanup(self.package_check.stop)
  self.adapter=self.root/'adapter.sh';self.core=self.root/'core.py';self.q7=self.root/'archive.zip'
  write_fixture(self.adapter,"#!/usr/bin/env bash\n# --require-complete-tests\npython - \\<<'HALVETH_NOVA_PY'\nimport unittest\nclass First(unittest.TestCase):\n def test_one(self):pass\nclass Second(unittest.TestCase):\n def test_two(self):pass\nHALVETH_NOVA_PY\n".replace('\\<<','<<'))
  self.core.write_bytes(b'core fixture');self.q7.write_bytes(b'archive fixture')
 def tearDown(self):self.tmp.cleanup()
 def quiet(self,fn,*args):
  with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):return fn(*args)
 def make_symlink(self,path,target):
  try:path.symlink_to(target)
  except OSError as e:self.skipTest('Symlink creation unavailable: '+str(e))
 def proposal(self,rel='a.txt',originals=None):
  shellgit(self.repo,'checkout','-qb','halveth/local-review')
  folder=self.root/'proposal';folder.mkdir()
  change='--- a/'+rel+'\n+++ b/'+rel+'\n@@ -1 +1 @@\n-'+('one' if rel=='a.txt' else 'bee')+'\n+two\n'
  write_fixture(folder/'candidate.patch',change)
  before,_,_=h.snapshot(self.repo)
  receipt={'schema':'halveth.local.proposal.v1','time_utc':h.now(),'repository':str(self.repo),'base':before,'original_files':originals if originals is not None else {rel:h.file_hash(self.repo/rel)},'source_ranges':{key:[[1,1]] for key in (originals or {rel:None})},'model_digest':h.MODEL_DIGEST,'model_calls':1,'executed_model_code':False,'status':'PATCH_APPLIES_NOT_TESTED','patch_sha256':h.digest(change.encode('utf-8')),'paths':[rel],'summary':'test change','suggested_checks':[],'limits':[]}
  h.save(folder/'proposal.json',receipt);self.args.proposal=str(folder)
  return folder,receipt
 def contract_response(self,summary,extra=None):
  lines=['TEST_RESULT: '+json.dumps(summary)]
  if extra:lines+=['TEST_RESULT: '+json.dumps(extra)]
  fake=subprocess.CompletedProcess([],0,('\n'.join(lines)+'\n').encode(),b'')
  with patch.object(h,'check_package',return_value={}),patch.object(h,'default_adapter',return_value=self.adapter),patch.object(h,'default_core',return_value=self.core),patch.object(h,'default_q7',return_value=self.q7),patch.object(h,'bash_path',return_value=self.root/'bound-bash-fixture'),patch.object(h,'run',return_value=fake):
   try:return self.quiet(h.contract,self.args)
   except h.Stop:return 1
 def summary(self):
  return {'schema':'halveth.nova.self-test.v1','adapter_version':'2026-12-09.q7-sync-equivalence-rules.1','tests_run':2,'failures':0,'errors':0,'skipped':[],'complete':True,'success':True,'required_complete':True}
 def plan(self,patches=(),copies=()):
  h.save(self.package/'INTEGRATION-PLAN.json',{'schema':'halveth.local.integration-plan.v1','base_commit':self.head,'patches':list(patches),'copies':list(copies)})
 def test_repo_adapter_precedes_delivery_copy(self):
  repo_adapter=self.repo/'tools/qwen/HALVETH-Qwen-NOVA-v3.sh';repo_adapter.parent.mkdir(parents=True);write_fixture(repo_adapter,'repo version')
  delivered=self.package/'adapter/HALVETH-Qwen-NOVA-v3.sh';delivered.parent.mkdir(parents=True);write_fixture(delivered,'delivery version')
  with patch.object(h,'HERE',self.package):selected=h.default_adapter(self.args)
  # Windows runners may expose the same temporary folder via its 8.3 alias.
  self.assertTrue(selected.samefile(repo_adapter))
  self.assertFalse(selected.samefile(delivered))
 def test_valid_test_summary(self):self.assertEqual(self.contract_response(self.summary()),0)
 def test_incomplete_summary_rejected(self):self.assertNotEqual(self.contract_response({'complete':True,'success':True}),0)
 def test_multiple_summaries_rejected(self):self.assertNotEqual(self.contract_response(self.summary(),self.summary()),0)
 def test_failure_count_cannot_be_hidden_by_success(self):
  value=self.summary();value['failures']=1;self.assertNotEqual(self.contract_response(value),0)
 def test_zero_tests_rejected(self):
  value=self.summary();value['tests_run']=0;self.assertNotEqual(self.contract_response(value),0)
 def test_bool_test_count_rejected(self):
  value=self.summary();value['tests_run']=True;self.assertNotEqual(self.contract_response(value),0)
 def test_strict_json_rejects_duplicate_and_nonfinite(self):
  for raw in ('{"a":1,"a":2}','{"a":NaN}','{"a":Infinity}'):
   with self.subTest(raw=raw),self.assertRaises(h.Stop):h.strict_json(raw)
 def test_safe_paths_reject_escapes(self):
  for raw in ('../outside','/absolute','a/../b','a//b','a/./b','.git/config','C:/file','a\\b','a\nb'):
   with self.subTest(raw=raw),self.assertRaises(h.Stop):h.safe_relative(raw)
 def test_inside_rejects_existing_symlink(self):
  outside=self.root/'outside';write_fixture(outside,'one\n');(self.repo/'a.txt').unlink();self.make_symlink(self.repo/'a.txt',outside)
  with self.assertRaises(h.Stop):h.inside(self.repo,'a.txt')
 def test_run_preserves_literal_arguments(self):
  import sys
  values=['space name','&','*',';','%','!','$(literal)','$literal','`literal`']
  r=h.run([sys.executable,'-c','import json,sys;print(json.dumps(sys.argv[1:]))',*values]);self.assertEqual(r.returncode,0);self.assertEqual(json.loads(r.stdout),values)
 def test_native_msys_drive_conversion(self):
  fake_os=types.SimpleNamespace(name='nt',path=os.path)
  fake_path=lambda x:types.SimpleNamespace(resolve=lambda:str(x))
  with patch.object(h,'os',fake_os),patch.object(h,'Path',side_effect=fake_path):
   self.assertEqual(h.native_path('/c/Users/a/file name.py'),'C:/Users/a/file name.py')
   self.assertEqual(h.native_path('/cygdrive/e/HALVETH/data'),'E:/HALVETH/data')
   self.assertEqual(h.native_path('C:/Program Files/Git/usr/bin/bash.exe'),'C:/Program Files/Git/usr/bin/bash.exe')
 def test_windows_bash_rejects_linux_runner(self):
  fake_os=types.SimpleNamespace(name='nt',environ={'HALVETH_LOCAL_BASH':'bound'})
  p=self.root/'bash.exe';write_fixture(p,'fixture')
  with patch.object(h,'os',fake_os),patch.object(h,'native_path',return_value=p),patch.object(h,'run',return_value=subprocess.CompletedProcess([],0,b'GNU bash x86_64-pc-linux-gnu',b'')):
   with self.assertRaises(h.Stop):h.bash_path()
 def test_windows_bash_accepts_bound_cygwin_runner(self):
  fake_os=types.SimpleNamespace(name='nt',environ={'HALVETH_LOCAL_BASH':'bound'})
  p=self.root/'bash.exe';write_fixture(p,'fixture')
  with patch.object(h,'os',fake_os),patch.object(h,'native_path',return_value=p),patch.object(h,'run',return_value=subprocess.CompletedProcess([],0,b'GNU bash 5.3.20 x86_64-pc-cygwin',b'')):
   self.assertEqual(h.bash_path(),p)
 def test_accept_valid_proposal(self):
  folder,_=self.proposal();self.assertEqual(self.quiet(h.accept_proposal,self.args),0);self.assertEqual((self.repo/'a.txt').read_text(),'two\n');self.assertEqual(json.loads((folder/'applied.json').read_text())['status'],'APPLIED_NOT_TESTED')
 def test_accept_rejects_stale_file(self):
  self.proposal();write_fixture(self.repo/'a.txt','changed in parallel\n')
  with self.assertRaises(h.Stop):self.quiet(h.accept_proposal,self.args)
  self.assertEqual((self.repo/'a.txt').read_text(),'changed in parallel\n')
 def test_accept_rejects_changed_head(self):
  self.proposal();shellgit(self.repo,'commit','--allow-empty','-qm','parallel')
  with self.assertRaises(h.Stop):self.quiet(h.accept_proposal,self.args)
 def test_accept_rejects_changed_patch(self):
  folder,_=self.proposal();write_fixture(folder/'candidate.patch','changed')
  with self.assertRaises(h.Stop):self.quiet(h.accept_proposal,self.args)
 def test_accept_rejects_changed_patch_line_endings(self):
  folder,receipt=self.proposal()
  candidate=folder/'candidate.patch';original=candidate.read_bytes()
  self.assertEqual(h.digest(original),receipt['patch_sha256'])
  self.assertNotIn(b'\r',original)
  candidate.write_bytes(original.replace(b'\n',b'\r\n'))
  with self.assertRaisesRegex(h.Stop,'Patchbytes geaendert'):
   self.quiet(h.accept_proposal,self.args)
  self.assertEqual((self.repo/'a.txt').read_bytes(),b'one\n')
 def test_accept_rejects_unbound_target(self):
  self.proposal('b.txt',originals={'a.txt':h.file_hash(self.repo/'a.txt')})
  with self.assertRaises(h.Stop):self.quiet(h.accept_proposal,self.args)
  self.assertEqual((self.repo/'b.txt').read_text(),'bee\n')
 def test_accept_rejects_wrong_receipt_schema(self):
  folder,r=self.proposal();r['schema']='wrong';h.save(folder/'proposal.json',r)
  with self.assertRaises(h.Stop):self.quiet(h.accept_proposal,self.args)
 def test_accept_rejects_wrong_model_digest_type(self):
  folder,r=self.proposal();r['model_digest']=123;h.save(folder/'proposal.json',r)
  with self.assertRaises(h.Stop):self.quiet(h.accept_proposal,self.args)
 def test_accept_rejects_symlink_source(self):
  self.proposal();outside=self.root/'outside';write_fixture(outside,'one\n');(self.repo/'a.txt').unlink();self.make_symlink(self.repo/'a.txt',outside)
  with self.assertRaises(h.Stop):self.quiet(h.accept_proposal,self.args)
  self.assertEqual(outside.read_text(),'one\n')
 def test_patch_paths_rejects_newfiles_and_mismatch(self):
  for text in ('--- /dev/null\n+++ b/a.txt\n@@ -0,0 +1 @@\n+one\n','--- a/a.txt\n+++ b/b.txt\n@@ -1 +1 @@\n-one\n+two\n','new file mode 100644\n--- a/a.txt\n+++ b/a.txt\n'):
   with self.subTest(text=text),self.assertRaises(h.Stop):h.patch_paths(text)
 def propose_fake(self,value,modify=None,files=None,slices=None,outer=None):
  self.args.task='small local change';self.args.files=['a.txt'] if files is None else files;self.args.slices=slices or []
  def response(method,path,payload=None):
   if modify:modify()
   return outer if outer is not None else {'done':True,'done_reason':'stop','response':json.dumps(value)}
  with patch.object(h,'pinned_model',return_value={'digest':h.MODEL_DIGEST}),patch.object(h,'http_json',side_effect=response):
   return self.quiet(h.propose,self.args)
 def test_propose_never_applies_patch(self):
  value={'summary':'test','patch':'--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-one\n+two\n','checks':['Run a local test'],'limits':[]}
  self.assertEqual(self.propose_fake(value),0);self.assertEqual((self.repo/'a.txt').read_text(),'one\n')
  r=json.loads(next(self.state.glob('*/proposal.json')).read_text());self.assertEqual(r['status'],'PATCH_APPLIES_NOT_TESTED');self.assertFalse(r['executed_model_code'])
 def test_generated_proposal_can_be_accepted_byte_exactly(self):
  shellgit(self.repo,'checkout','-qb','halveth/local-review')
  value={'summary':'test','patch':'--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-one\n+two\n','checks':[],'limits':[]}
  self.assertEqual(self.propose_fake(value),0)
  self.assertEqual((self.repo/'a.txt').read_bytes(),b'one\n')
  record=next(self.state.glob('*/proposal.json'));receipt=json.loads(record.read_text())
  candidate=record.parent/'candidate.patch'
  self.assertEqual(candidate.read_bytes(),value['patch'].encode('utf-8'))
  self.assertEqual(h.file_hash(candidate),receipt['patch_sha256'])
  self.args.proposal=str(record.parent)
  self.assertEqual(self.quiet(h.accept_proposal,self.args),0)
  self.assertEqual((self.repo/'a.txt').read_bytes(),b'two\n')
  self.assertEqual(json.loads((record.parent/'applied.json').read_text())['status'],'APPLIED_NOT_TESTED')
 def test_propose_refuses_unrequested_file(self):
  value={'summary':'test','patch':'--- a/b.txt\n+++ b/b.txt\n@@ -1 +1 @@\n-bee\n+two\n','checks':[],'limits':[]}
  self.assertEqual(self.propose_fake(value),1);self.assertEqual((self.repo/'b.txt').read_text(),'bee\n')
 def test_propose_detects_concurrent_source_change(self):
  value={'summary':'test','patch':'--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-one\n+two\n','checks':[],'limits':[]}
  self.assertEqual(self.propose_fake(value,lambda:write_fixture(self.repo/'a.txt','parallel\n')),1)
  self.assertEqual((self.repo/'a.txt').read_text(),'parallel\n')
 def test_empty_model_patch_saved_as_rejected(self):
  value={'summary':'Cannot complete','patch':'','checks':[],'limits':['Insufficient context']}
  self.assertEqual(self.propose_fake(value),1)
  r=json.loads(next(self.state.glob('*/proposal.json')).read_text());self.assertEqual(r['status'],'REJECTED');self.assertTrue(next(self.state.glob('*/response.json')).is_file())
 def long_source(self):
  lines=[f'row{i:04d}-abcdefghijklmnop\n' for i in range(1,2001)]
  write_fixture(self.repo/'a.txt',''.join(lines));shellgit(self.repo,'add','a.txt');shellgit(self.repo,'commit','-qm','large fixture')
  return lines
 def slice_patch(self,lines,line=100):
  return '--- a/a.txt\n+++ b/a.txt\n@@ -'+str(line-1)+',3 +'+str(line-1)+',3 @@\n '+lines[line-2]+'-'+lines[line-1]+'+changed row\n '+lines[line]
 def test_valid_large_file_slice(self):
  lines=self.long_source();self.assertGreater((self.repo/'a.txt').stat().st_size,16000)
  value={'summary':'slice','patch':self.slice_patch(lines),'checks':[],'limits':[]}
  self.assertEqual(self.propose_fake(value,files=[],slices=['a.txt:99:101']),0)
  r=json.loads(next(self.state.glob('*/proposal.json')).read_text());self.assertEqual(r['source_ranges'],{'a.txt':[[99,101]]});self.assertEqual(r['original_files']['a.txt'],h.file_hash(self.repo/'a.txt'))
  request=json.loads(next(self.state.glob('*/request.json')).read_text());sent=json.loads(request['prompt'])['files'][0]
  self.assertEqual(sent['first_line'],99);self.assertEqual(sent['last_line'],101);self.assertNotIn(lines[1899].strip(),sent['content'])
 def test_slice_rejects_outside_hunk(self):
  lines=self.long_source();value={'summary':'slice','patch':self.slice_patch(lines,150),'checks':[],'limits':[]}
  self.assertEqual(self.propose_fake(value,files=[],slices=['a.txt:99:101']),1)
 def test_slice_rejects_misnumbered_original_hunk(self):
  lines=self.long_source()
  incorrectly_numbered=self.slice_patch(lines,150).replace('@@ -149,3 +149,3 @@','@@ -99,3 +99,3 @@')
  value={'summary':'slice','patch':incorrectly_numbered,'checks':[],'limits':[]}
  self.assertEqual(self.propose_fake(value,files=[],slices=['a.txt:99:101']),1)
  r=json.loads(next(self.state.glob('*/proposal.json')).read_text());self.assertEqual(r['status'],'REJECTED');self.assertIn('Originalzeile',r['reason'])
 def test_slice_binds_unseen_file_contents(self):
  lines=self.long_source();value={'summary':'slice','patch':self.slice_patch(lines),'checks':[],'limits':[]}
  def change_unseen():
   changed=list(lines);changed[1899]='unseen parallel edit\n';write_fixture(self.repo/'a.txt',''.join(changed))
  self.assertEqual(self.propose_fake(value,modify=change_unseen,files=[],slices=['a.txt:99:101']),1)
  r=json.loads(next(self.state.glob('*/proposal.json')).read_text());self.assertEqual(r['status'],'REJECTED');self.assertIn('geaendert',r['reason'])
 def test_outer_response_schema_error_is_recorded(self):
  self.assertEqual(self.propose_fake({},outer=['invalid envelope']),1)
  r=json.loads(next(self.state.glob('*/proposal.json')).read_text());self.assertEqual(r['status'],'REJECTED')
 def test_outer_response_text_type_error_is_recorded(self):
  self.assertEqual(self.propose_fake({},outer={'done':True,'done_reason':'stop','response':{}}),1)
  r=json.loads(next(self.state.glob('*/proposal.json')).read_text());self.assertEqual(r['status'],'REJECTED')
 def test_prepare_preserves_dirty_origin(self):
  write_fixture(self.repo/'a.txt','local edit\n');write_fixture(self.repo/'private.txt','untracked local fixture\n')
  write_fixture(self.package/'helper.txt','helper\n');self.plan(copies=[{'source':'helper.txt','target':'tools/helper.txt','sha256':h.file_hash(self.package/'helper.txt')}])
  original=shellgit(self.repo,'status','--porcelain=v1','-z')
  with patch.object(h,'HERE',self.package),patch.object(h,'BASE_COMMIT',self.head):self.assertEqual(self.quiet(h.prepare,self.args),0)
  self.assertEqual(shellgit(self.repo,'status','--porcelain=v1','-z'),original);self.assertEqual((self.repo/'a.txt').read_text(),'local edit\n')
  record=next(self.state.glob('*/integration.json'));r=json.loads(record.read_text());tree=Path(r['worktree'])
  self.assertEqual((tree/'a.txt').read_text(),'local edit\n');self.assertFalse((tree/'private.txt').exists());self.assertEqual((tree/'tools/helper.txt').read_text(),'helper\n');self.assertFalse(r['published'])
 def test_prepare_conflict_preserves_origin(self):
  write_fixture(self.repo/'a.txt','local edit\n')
  write_fixture(self.package/'conflict.patch','--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-one\n+another edit\n')
  self.plan(patches=[{'path':'conflict.patch','sha256':h.file_hash(self.package/'conflict.patch')}])
  with patch.object(h,'HERE',self.package),patch.object(h,'BASE_COMMIT',self.head):self.assertEqual(self.quiet(h.prepare,self.args),1)
  self.assertEqual((self.repo/'a.txt').read_text(),'local edit\n');r=json.loads(next(self.state.glob('*/integration.json')).read_text());self.assertEqual(r['status'],'BLOCKED_PRESERVED')
 def test_prepare_changed_head_rejected_before_copy(self):
  self.plan()
  with patch.object(h,'HERE',self.package),patch.object(h,'BASE_COMMIT','0'*40),self.assertRaises(h.Stop):self.quiet(h.prepare,self.args)
  self.assertFalse(self.state.exists())

 def integration_fixture(self):
  self.plan()
  with patch.object(h,'HERE',self.package),patch.object(h,'BASE_COMMIT',self.head):self.assertEqual(self.quiet(h.prepare,self.args),0)
  record=next(self.state.glob('*/integration.json'));r=json.loads(record.read_text());tree=Path(r['worktree'])
  (tree/'tests').mkdir();write_fixture(tree/'tests/fixture.test.mjs','// local fixture\n')
  shellgit(tree,'add','tests/fixture.test.mjs')
  return record,tree
 def flight_report(self):
  checks=[dict(id=name,blocked=8,early=0,shown=0 if name.endswith('-error') else 2)
          for name in ('horizon','preparing','landing','touch','world','model','funding','css-error','module-error')]
  return dict(schema='flight-entry.v1',checks=checks,noScript=True,control=1)
 def run_integration_fixture(self,tree,fail_at=None,mutate_at_end=False,flight_output=None):
  called=[];actual_run=h.run;actual_executable=h.executable
  def fake_run(argv,**kwargs):
   args=[str(x) for x in argv];name=None
   if 'tools/build_preview.py' in args:name='preview'
   elif 'diff' in args and '--exit-code' in args and '-C' not in args:name='preview_tracked'
   elif 'unittest' in args:name='python'
   elif 'tests/entry-browser.cjs' in args:name='flight_entry'
   elif args[0]=='node-fixture':name='node'
   elif 'tools/qwen/check_contract.py' in args:name='adapter_full'
   if name is None:return actual_run(argv,**kwargs)
   called.append(name)
   if name=='adapter_full' and mutate_at_end:write_fixture(tree/'a.txt','concurrent change\n')
   output=b'local fixture result\n'
   if name=='flight_entry':
    output=json.dumps(self.flight_report()).encode() if flight_output is None else flight_output
   return subprocess.CompletedProcess(args,1 if name==fail_at else 0,output,b'')
  with patch.object(h,'default_core',return_value=self.core),patch.object(h,'default_q7',return_value=self.q7),patch.object(h,'bash_path',return_value=self.root/'bound-bash-fixture'),patch.object(h,'executable',side_effect=lambda n:'node-fixture' if n=='node' else actual_executable(n)),patch.object(h,'run',side_effect=fake_run):
   rc=self.quiet(h.integration_tests,self.args)
  return rc,called
 def test_integration_commands_are_ordered_and_recorded(self):
  record,tree=self.integration_fixture();rc,called=self.run_integration_fixture(tree)
  self.assertEqual(rc,0);self.assertEqual(called,['preview','preview_tracked','python','node','flight_entry','adapter_full'])
  receipt=json.loads(record.read_text());self.assertEqual(receipt['status'],'LOCAL_TESTS_PASSED')
  result=Path(receipt['test_result']);self.assertEqual(h.file_hash(result),receipt['test_result_sha256']);data=json.loads(result.read_text());self.assertTrue(data['passed']);self.assertEqual(data['child_effects'],'NOT_MEASURED')
  self.assertEqual(data['browser_tests'],'FLIGHT_ENTRY_PASSED')
 def test_integration_requires_browser_evidence(self):
  record,tree=self.integration_fixture()
  for failure,raw in [('flight_entry',None),(None,b''),(None,b'{}')]:
   rc,called=self.run_integration_fixture(tree,fail_at=failure,flight_output=raw)
   self.assertEqual(rc,1);self.assertEqual(called[-1],'flight_entry')
   receipt=json.loads(record.read_text())
   self.assertEqual(receipt['status'],'LOCAL_TESTS_FAILED')
   self.assertEqual(json.loads(Path(receipt['test_result']).read_text())['browser_tests'],'FLIGHT_ENTRY_FAILED')
 def test_browser_receipt_rejects_a_single_early_frame_or_missing_control(self):
  for change in (dict(control=0),dict(noScript=False)):
   report=self.flight_report()
   report.update(change)
   self.assertFalse(h.verified_flight_entry(json.dumps(report).encode()))
  for change in (dict(early=1),dict(shown=0),dict(blocked=7),dict(id='touch'),dict(early=False)):
   report=self.flight_report()
   report['checks'][0].update(change)
   self.assertFalse(h.verified_flight_entry(json.dumps(report).encode()))
 def test_integration_stops_after_first_failed_check(self):
  record,tree=self.integration_fixture();rc,called=self.run_integration_fixture(tree,fail_at='python')
  self.assertEqual(rc,1);self.assertEqual(called,['preview','preview_tracked','python']);self.assertEqual(json.loads(record.read_text())['status'],'LOCAL_TESTS_FAILED')
 def test_integration_detects_changed_source_during_checks(self):
  record,tree=self.integration_fixture();rc,called=self.run_integration_fixture(tree,mutate_at_end=True)
  self.assertEqual(rc,1);data=json.loads(Path(json.loads(record.read_text())['test_result']).read_text());self.assertFalse(data['git_observation_stable']);self.assertFalse(data['passed'])
 def test_research_dispatch_preserves_fixed_arguments_and_exit(self):
  folder=self.package/'research';folder.mkdir();(folder/'sources').mkdir();write_fixture(folder/'verify_math_bundle.py','#fixture');write_fixture(folder/'replay_selected_originals.py','#fixture')
  for command,runner in [('forschung-pruefen','verify_math_bundle.py'),('forschung-tests','replay_selected_originals.py')]:
   with self.subTest(command=command),patch.object(h,'HERE',self.package),patch.object(h.subprocess,'call',return_value=3) as call:
    self.args.command=command;self.assertEqual(self.quiet(h.research,self.args),3)
    argv=call.call_args.args[0];self.assertEqual(Path(argv[2]).name,runner);self.assertIn('--bundle',argv);self.assertIn('--sources',argv);self.assertFalse(call.call_args.kwargs['shell'])

 def resume_fixture(self):
  write_fixture(self.repo/'a.txt','patch version\n')
  first=shellgit(self.repo,'diff','--binary','--full-index','HEAD','--','a.txt')
  write_fixture(self.repo/'a.txt','one\n')
  write_fixture(self.repo/'b.txt','second patch\n')
  second=shellgit(self.repo,'diff','--binary','--full-index','HEAD','--','b.txt')
  write_fixture(self.repo/'b.txt','bee\n')
  (self.package/'first.patch').write_bytes(first);(self.package/'second.patch').write_bytes(second);write_fixture(self.package/'helper.txt','remaining copy\n')
  patches=[{'path':name,'sha256':h.file_hash(self.package/name)} for name in ('first.patch','second.patch')]
  self.plan(patches=patches,copies=[{'source':'helper.txt','target':'tools/helper.txt','sha256':h.file_hash(self.package/'helper.txt')}])
  write_fixture(self.repo/'a.txt','local edit\n')
  with patch.object(h,'HERE',self.package),patch.object(h,'BASE_COMMIT',self.head):self.assertEqual(self.quiet(h.prepare,self.args),1)
  record=next(self.state.glob('*/integration.json'));r=json.loads(record.read_text());tree=Path(r['worktree'])
  self.assertEqual(r['status'],'BLOCKED_PRESERVED');self.assertEqual(r['next_patch'],0);self.assertEqual(r['pending_patch'],'first.patch');self.assertTrue(r['snapshot_applied']);self.assertTrue(shellgit(tree,'ls-files','--unmerged'))
  return record,tree
 def test_resume_remaining_patches_and_copies_after_declared_resolution(self):
  record,tree=self.resume_fixture();write_fixture(tree/'a.txt','locally reconciled\n');shellgit(tree,'add','a.txt');self.args.resolved_patch='first.patch'
  with patch.object(h,'HERE',self.package):self.assertEqual(self.quiet(h.integration_resume,self.args),0)
  r=json.loads(record.read_text());self.assertEqual(r['status'],'PREPARED_REQUIRES_TESTS');self.assertEqual(r['next_patch'],2);self.assertNotIn('pending_patch',r)
  self.assertEqual((tree/'a.txt').read_text(),'locally reconciled\n');self.assertEqual((tree/'b.txt').read_text(),'second patch\n');self.assertEqual((tree/'tools/helper.txt').read_text(),'remaining copy\n');self.assertEqual((self.repo/'a.txt').read_text(),'local edit\n');self.assertEqual((self.repo/'b.txt').read_text(),'bee\n')
  self.assertIn(b'tools/helper.txt',shellgit(tree,'diff','--cached','--name-only'));self.assertEqual(r['manual_resolutions'][0]['scope'],'USER_DECLARED_RESOLUTION_REQUIRES_TESTS_AND_REVIEW')
 def test_resume_rejects_unresolved_git_conflict(self):
  record,tree=self.resume_fixture();self.args.resolved_patch='first.patch'
  with patch.object(h,'HERE',self.package),self.assertRaisesRegex(h.Stop,'Git-Konflikte'):self.quiet(h.integration_resume,self.args)
  self.assertTrue(shellgit(tree,'ls-files','--unmerged'));self.assertEqual((tree/'b.txt').read_text(),'bee\n')
 def test_resume_rejects_changed_plan(self):
  record,tree=self.resume_fixture();self.args.resolved_patch=None
  p=self.package/'INTEGRATION-PLAN.json';p.write_bytes(p.read_bytes()+b'\n')
  with patch.object(h,'HERE',self.package),self.assertRaisesRegex(h.Stop,'Integrationsplan'):self.quiet(h.integration_resume,self.args)
  self.assertEqual(json.loads(record.read_text())['status'],'BLOCKED_PRESERVED');self.assertFalse((tree/'tools/helper.txt').exists())
 def test_resume_rejects_wrong_pending_patch_name(self):
  record,tree=self.resume_fixture();write_fixture(tree/'a.txt','reconciled\n');shellgit(tree,'add','a.txt');self.args.resolved_patch='second.patch'
  with patch.object(h,'HERE',self.package),self.assertRaisesRegex(h.Stop,'tatsaechlich blockierte'):self.quiet(h.integration_resume,self.args)
  r=json.loads(record.read_text());self.assertEqual(r['next_patch'],0);self.assertEqual(r['pending_patch'],'first.patch');self.assertEqual((tree/'b.txt').read_text(),'bee\n')

if __name__=='__main__':unittest.main(verbosity=2)
