import contextlib, copy, hashlib, importlib.util, io, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fractions import Fraction
from types import SimpleNamespace

root=Path(__file__).resolve().parent.parent
p=root/'tools/halveth/halveth_local.py'
spec=importlib.util.spec_from_file_location('halveth_math_candidate',p);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
a=root/'tools/qwen/HALVETH-Qwen-NOVA-v3.sh';raw=a.read_bytes();assert hashlib.sha256(raw).hexdigest()==h.PROPOSAL_REVIEW_ADAPTER_SHA
ns={'__name__':'verified_test_adapter','__file__':str(a)};exec(compile(raw.split(b"<<'HALVETH_NOVA_PY'\n",1)[1].rsplit(b'\nHALVETH_NOVA_PY',1)[0],str(a),'exec'),ns)

def poly(cs,x,y):return {'id':'P','kind':'polynomial_point','facts':{'coefficients':cs,'x':x,'observed':y}}
def congr(lo,hi,m,r,c):return {'id':'C','kind':'bounded_congruence','facts':{'lower':lo,'upper':hi,'modulus':m,'residue':r,'claim':c}}
def linear(eq,query,claim,extra=None,domain='Q'):return {'id':'L','kind':'linear_functional','facts':{'domain':domain,'variables':['x','y'],'equations':eq,'additional_constraints':extra or [],'query':query,'claim':claim}}
def ref(c):return h.math_reference(ns,c)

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

class MathTests(unittest.TestCase):
 def test_T04_wrong_verdict_right_calculation(self):
  r=ref(poly(['3','2'],'4','12'));self.assertEqual(r['evidence'],{'computed':'11','observed':'12'});self.assertEqual(r['verdict'],'NEIN');v=h.math_model_check(r,{'verdict':'JA','evidence':r['evidence']});self.assertEqual((v['state'],v['verdict_matches'],v['evidence_matches']),('MODEL_CONTRADICTION',False,True))
 def test_T04_right_verdict_wrong_observation(self):
  r=ref(poly(['3','2'],'4','12'));v=h.math_model_check(r,{'verdict':'NEIN','evidence':{'computed':'11','observed':'11'}});self.assertEqual((v['verdict_matches'],v['evidence_matches']),(True,False));self.assertEqual(v['state'],'MODEL_CONTRADICTION')
 def test_exact_rational(self):
  r=ref(poly(['1/3','2/3'],'1/4','1/2'));self.assertEqual(r['verdict'],'JA');self.assertEqual(r['evidence']['computed'],'1/2')
 def test_horner_independent_power_sum(self):
  count=0
  for a in range(-2,3):
   for b in range(-2,3):
    for c in range(-2,3):
     for x in range(-4,5):
      y=sum(Fraction(k)*Fraction(x)**i for i,k in enumerate([a,b,c]));r=ref(poly(list(map(str,[a,b,c])),str(x),str(y)));self.assertEqual((r['verdict'],r['evidence']['computed']),('JA',str(y)));count+=1
  self.assertEqual(count,1125)
 def test_ambiguous_unique_excluded_empty(self):
  for case,want,candidates in [(congr(0,14,5,2,7),'UNBESTIMMT',[2,7,12]),(congr(-2,2,5,4,-1),'JA',[-1]),(congr(0,14,5,2,8),'NEIN',[2,7,12]),(congr(0,1,5,4,0),'INKONSISTENT',[])]:
   r=ref(case);self.assertEqual((r['verdict'],r['evidence']['candidates']),(want,candidates))
 def test_congruence_against_enumeration(self):
  n=0
  for lo in range(-4,5):
   for hi in range(lo,lo+7):
    for m in range(1,8):
     for r in range(m):
      self.assertEqual(ref(congr(lo,hi,m,r,lo))['evidence']['candidates'],[x for x in range(lo,hi+1) if x%m==r]);n+=1
  self.assertEqual(n,1764)
 def test_linear_invariance(self):
  self.assertEqual(ref(linear('x+y=10',{'x':'1','y':'1'},'10'))['verdict'],'JA')
  self.assertEqual(ref(linear('x+y=10',{'x':'1','y':'1'},'9'))['verdict'],'NEIN')
  self.assertEqual(ref(linear('x+y=10',{'x':'1'},'3'))['verdict'],'UNBESTIMMT')
  self.assertEqual(ref(linear('x=1;x=2',{'x':'1'},'1'))['verdict'],'INKONSISTENT')
 def test_no_unsupported_or_arbitrary_code(self):
  for case in [poly(['__import__("os")'],'4','12'),poly(['1/0'],'4','12'),congr(0,400,2,1,1),congr(0,1,0,0,0),congr(True,1,2,1,1),linear('x*y=10',{'x':'1'},'1'),linear('x+y=10',{'x':'1'},'1',extra=['x>0']),linear('x+y=10',{'x':'1'},'1',domain='Z')]:
   with self.subTest(case=case),self.assertRaises((h.Stop,ValueError,ZeroDivisionError,TypeError)):ref(case)
 def test_schema_duplicate_ids_and_model_bool(self):
  with self.assertRaises(h.Stop):h.math_request(ns,{'schema':h.MATH_SCHEMA,'cases':[poly(['1'],'0','1')]*2})
  r=ref(congr(1,1,1,0,1));self.assertFalse(h.math_model_check(r,{'verdict':'JA','evidence':{'candidates':[True]}})['evidence_matches'])
  with self.assertRaises(h.Stop):h.strict_json(b'{"verdict":"JA","verdict":"NEIN"}')
 def test_payload_no_reference_answer(self):
  c=poly(['3','2'],'4','12');p=h.math_payload(c,{'test_context':'approved example'})
  self.assertEqual(json.loads(p['prompt'])['case'],c);self.assertNotIn('"computed": "11"',p['prompt']);self.assertNotIn('"reference"',p['prompt']);self.assertNotIn('"verdict": "NEIN"',p['prompt'])

class IntegrationTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.n=ns['FakeNova']();b=ns['canon']({'schema':'halveth.review.accepted-evidence.v1','case_id':'synthetic-math','source':{'commit':'fixture'},'facts':['Historical example only.'],'rules':['Use independent mathematical calculation.']});self.sha=ns['sha'](b);self.sid=ns['put'](self.n,ns['REVIEW_PREFIX']+self.sha+'.json',b,ns['REVIEW_TAG'],{})[0]['source_id']
  self.req={'schema':h.MATH_SCHEMA,'cases':[poly(['3','2'],'4','12')]};self.input=self.root/'input.json';self.input.write_bytes(h.encode(self.req));self.args=SimpleNamespace(input=str(self.input),demo=False,qwen=True,answer=None,state=str(self.root/'state'))
  self.enterContext(bound_env({'HALVETH_REVIEW_SHA256':self.sha}))
  for k,v in [('proposal_review_runtime',lambda:(ns,self.n)),('load_review_adapter',lambda:ns),('pinned_model',lambda:{'digest':h.MODEL_DIGEST})]:
   x=patch.object(h,k,v);x.start();self.addCleanup(x.stop)
  self.calls=[]
 def model(self,method,path,payload):
  self.calls.append(payload);self.assertEqual((method,path),('POST','/api/generate'));return {'done':True,'done_reason':'stop','model':h.MODEL,'prompt_eval_count':1000,'response':json.dumps({'verdict':'JA','evidence':{'computed':'11','observed':'12'}})}
 def invoke(self,model=None):
  with patch.object(h,'http_json',side_effect=model or self.model),contextlib.redirect_stdout(io.StringIO()):return h.math_judgment(self.args)
 def result(self):return json.loads(next(Path(self.args.state).glob('*/result.json')).read_bytes())
 def test_real_gate_simulated_contradiction(self):
  self.assertEqual(self.invoke(),1);r=self.result();self.assertEqual(r['results'][0]['comparison']['state'],'MODEL_CONTRADICTION');self.assertTrue(r['source_records_and_status_unchanged']);self.assertEqual(r['model_calls'],1);self.assertEqual(json.loads(self.calls[0]['prompt'])['case'],self.req['cases'][0]);self.assertEqual(len(self.n.rows),1)
 def test_reference_only_no_model(self):
  self.args.qwen=False;self.assertEqual(self.invoke(),0);self.assertFalse(self.calls);self.assertEqual(self.result()['results'][0]['comparison']['state'],'REFERENCE_ONLY')
 def test_correct_and_incomplete(self):
  def correct(*a):
   r=self.model(*a);r['response']=json.dumps({'verdict':'NEIN','evidence':{'computed':'11','observed':'12'}});return r
  self.assertEqual(self.invoke(correct),0);self.assertEqual(self.result()['results'][0]['comparison']['state'],'AGREES_WITH_REFERENCE')
 def test_incomplete_response(self):
  def incomplete(*a):r=self.model(*a);r['done_reason']='length';return r
  self.assertEqual(self.invoke(incomplete),1);self.assertEqual(self.result()['results'][0]['comparison']['state'],'UNVERIFIED')
 def test_retracted_review_no_model(self):
  self.n.states[self.sid]['status']='retracted'
  with self.assertRaises((h.Stop,ValueError)):self.invoke()
  self.assertFalse(self.calls)
 def test_input_invalid_before_call(self):
  self.req['cases'].append(congr(0,999,1,0,0));self.input.write_bytes(h.encode(self.req))
  with self.assertRaises(h.Stop):self.invoke()
  self.assertFalse(self.calls)
 def test_import_wrong_evidence(self):
  self.args.qwen=False;self.args.answer=str(self.root/'answer.json');Path(self.args.answer).write_bytes(h.encode({'P':{'verdict':'NEIN','evidence':{'computed':'11','observed':'11'}}}));self.assertEqual(self.invoke(),1);self.assertFalse(self.calls);self.assertFalse(self.result()['results'][0]['comparison']['evidence_matches'])

class PublicOfflineMathTests(unittest.TestCase):
 def test_demo_requires_no_nova_or_model(self):
  with tempfile.TemporaryDirectory() as td:
   args=SimpleNamespace(input=None,demo=True,qwen=False,answer=None,state=td)
   with bound_env({'HALVETH_NOVA_CATALOG':'','HALVETH_NOVA_SOURCE':'','HALVETH_REVIEW_SHA256':'','HALVETH_PROPOSAL_ADAPTER':''}),patch.object(h,'proposal_review_runtime',side_effect=AssertionError('NOVA must not run')),patch.object(h,'http_json',side_effect=AssertionError('model must not run')),contextlib.redirect_stdout(io.StringIO()):
    self.assertEqual(h.math_judgment(args),0)
   result=json.loads(next(Path(td).glob('*/result.json')).read_bytes());self.assertIsNone(result['review']);self.assertIsNone(result['source_records_and_status_unchanged']);self.assertEqual(result['model_calls'],0)
   self.assertEqual([r['reference']['verdict'] for r in result['results']],['NEIN','JA','UNBESTIMMT','JA','JA','UNBESTIMMT'])

if __name__=='__main__':unittest.main(verbosity=2)
