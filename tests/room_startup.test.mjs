// Exercise the actual independent supervisor with a deterministic clock.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const src=fs.readFileSync(new URL('../src/airlock.js',import.meta.url),'utf8');
function fixture(){
  let now=0,timer;
  const nodes=Object.fromEntries(['roomStartup','roomStartupTitle','roomStartupDetail','airlock','world','roomStartupReload'].map(id=>[id,{dataset:{},hidden:false,textContent:'',addEventListener(){}}]));
  nodes.airlock.open=false;nodes.airlock.close=()=>{nodes.airlock.open=false;};
  nodes.world.getBoundingClientRect=()=>({width:800,height:500,bottom:500,right:800,top:0,left:0});
  const room={inert:true};
  nodes.airlockStyle={sheet:{}};
  const events={},document={hidden:false,documentElement:{dataset:{}},querySelector:()=>room,getElementById:id=>nodes[id]},window={getComputedStyle:()=>({getPropertyValue:()=>"1"}),innerHeight:900,innerWidth:1000,addEventListener:(name,fn)=>events[name]=fn,setTimeout:fn=>{timer=fn;}};
  vm.runInNewContext(src,{window,document,performance:{now:()=>now},location:new URL('http://127.0.0.1:8765/'),URL});
  const g=window.__korridotStartup;
  return {nodes,document,events,g,room,tick(n){for(let i=0;i<n;i++){now+=1000;timer();}}};
}
test('loading is visible; only a completed frame dismisses it',()=>{
 const f=fixture();assert.equal(f.nodes.roomStartup.dataset.state,'loading');assert.equal(f.nodes.roomStartup.hidden,false);
 f.g.frame();assert.equal(f.nodes.roomStartup.hidden,true);assert.equal(f.g.snapshot().state,'ready');
});
test('a prepared door and a completed draw are independent of release',()=>{
 const f=fixture(),door=f.nodes.airlock;
 f.g.prepare(()=>{door.open=true;f.g.cover('closed');});
 f.g.reveal();assert.equal(f.room.inert,true);
 f.g.frame();assert.equal(door.open,true);assert.equal(f.g.snapshot().ready,true);
 f.g.reveal();assert.equal(f.room.inert,true);
 door.close();f.g.reveal();assert.equal(f.room.inert,false);
 f.g.fail('Renderer','lost');f.g.frame();f.g.reveal();
 assert.equal(f.room.inert,true);assert.equal(f.document.documentElement.dataset.room,'error');
});
test('critical error survives late frames, even if a partial scene was drawn',()=>{
 const f=fixture();f.g.fail('space_optics.mjs',new Error('wrong MIME'));f.g.frame();
 assert.equal(f.g.failed(),true);assert.equal(f.g.snapshot().state,'error');assert.equal(f.nodes.roomStartup.hidden,false);assert.match(f.nodes.roomStartupDetail.textContent,/space_optics\.mjs: wrong MIME/);
});
test('CPU fallback and optional failures remain visible without blocking the scene',()=>{
 const f=fixture();f.g.warn('GPU','CPU-Ersatzdarstellung');f.g.warn('drift_field.mjs','404');f.g.frame();
 assert.equal(f.g.failed(),false);assert.equal(f.g.snapshot().state,'degraded');assert.match(f.nodes.roomStartupDetail.textContent,/drift_field\.mjs: 404/);
 f.g.clear('GPU');assert.equal(f.g.snapshot().state,'degraded');f.g.clear('drift_field.mjs');assert.equal(f.g.snapshot().state,'ready');
});
test('startup timeout pauses while the airlock is open; late successful frame can recover',()=>{
 const f=fixture();f.nodes.airlock.open=true;f.tick(30);assert.equal(f.g.snapshot().state,'loading');f.nodes.airlock.open=false;
 f.tick(11);assert.equal(f.g.snapshot().state,'loading');f.tick(1);assert.equal(f.g.snapshot().state,'error');assert.equal(f.g.failed(),false);f.g.frame();assert.equal(f.g.snapshot().state,'ready');
});
test('hidden and offscreen views do not time out; a stalled visible renderer is reported',()=>{
 const f=fixture();f.g.frame();f.document.hidden=true;f.tick(40);assert.equal(f.g.snapshot().state,'ready');f.document.hidden=false;
 f.nodes.world.getBoundingClientRect=()=>({width:800,height:500,bottom:1600,right:800,top:1100,left:0});f.tick(40);assert.equal(f.g.snapshot().state,'ready');
 f.nodes.world.getBoundingClientRect=()=>({width:800,height:500,bottom:500,right:800,top:0,left:0});f.tick(15);assert.equal(f.g.snapshot().state,'error');
});
test('own script load and syntax errors are caught, extension errors are ignored',()=>{
 const f=fixture();f.events.error({filename:'chrome-extension://abcd/preview.js',message:'extension error'});assert.equal(f.g.failed(),false);
 f.events.error({target:{tagName:'SCRIPT',src:'http://127.0.0.1:8765/preview.js?v=123'}});assert.match(f.g.snapshot().fatal,/preview\.js/);
 const other=fixture();other.events.error({filename:'http://127.0.0.1:8765/preview.js',message:'Unexpected token'});assert.match(other.g.snapshot().fatal,/Unexpected token/);
});
test('error text is bounded and not interpreted as markup',()=>{
 const f=fixture();f.g.fail('Test','<img onerror=alert(1)>'+ 'X'.repeat(1000));assert.match(f.nodes.roomStartupDetail.textContent,/<img onerror=alert\(1\)>/);assert.ok(f.g.snapshot().fatal.length<=246);
});
