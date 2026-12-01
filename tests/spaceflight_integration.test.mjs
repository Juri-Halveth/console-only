// Actual garden_live.js interaction/state QA under Node's VM.
// Canvas drawing is mocked; this is not evidence of browser/GPU visual output.
// Run from console-only root: node --experimental-vm-modules --test tests/spaceflight_integration.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {pathToFileURL} from 'node:url';

const project = path.resolve(process.env.KORRIDOT_ROOT || '.');
const sourceFile = process.env.KORRIDOT_LIVE_SOURCE ? path.resolve(process.env.KORRIDOT_LIVE_SOURCE) : path.join(project, 'src/garden_live.js');
const source = fs.readFileSync(sourceFile, 'utf8');
const noop = () => {};
const syntheticState = () => ({
  garden: [
    {seq:1,kind:'seed',name:'Konsole',parent:null,at:'2026-11-15T18:00:00Z',hash:'synthetic-1'},
    {seq:2,kind:'branch',name:'Welten',parent:'Konsole',at:'2026-11-15T18:00:01Z',hash:'synthetic-2'},
    {seq:3,kind:'note',name:'Welten',text:'Synthetic renderer QA evidence',at:'2026-11-15T18:00:02Z',hash:'synthetic-3'},
  ],
  runs:[], jobs:[], gardenHead:'synthetic-head', runHead:'', jobHead:''
});

async function runtime({search='',instrument=false}={}) {
  const listeners = new Map(), nodes = new Map(), imports = [], network = [];
  const ctx = new Proxy({
    createRadialGradient: () => ({addColorStop:noop}),
    createLinearGradient: () => ({addColorStop:noop}),
    measureText: text => ({width:String(text).length*6.2}),
    canvas:{width:1050,height:620}
  }, {get:(o,p)=>p in o ? o[p] : noop, set:(o,p,v)=>(o[p]=v,true)});
  const listen = (target, name, callback) => {
    const key = `${target}:${name}`;
    if (!listeners.has(key)) listeners.set(key, []);
    listeners.get(key).push(callback);
  };
  function element(id) {
    return {id,tagName:id==='world'||id==='cosmos'?'CANVAS':'DIV',style:{},dataset:{},
      value:'0',textContent:'',hidden:false,disabled:false,children:[],width:1050,height:620,
      classList:{add:noop,remove:noop,toggle:noop,contains:()=>false},
      addEventListener:(name,callback)=>listen(id,name,callback),
      removeEventListener:noop,setAttribute:noop,removeAttribute:noop,
      replaceChildren(){this.children=[];},append(...items){this.children.push(...items);},
      appendChild(item){this.children.push(item);return item;},
      focus:noop,blur:noop,getBoundingClientRect:()=>({width:1050,height:620,left:0,top:0}),
      hasPointerCapture:()=>false,setPointerCapture:noop,releasePointerCapture:noop,
      querySelectorAll:()=>[],
      getContext:type=>type==='2d'?ctx:null
    };
  }
  const get = id => nodes.get(id) || (nodes.set(id,element(id)),nodes.get(id));
  const document = {hidden:false,visibilityState:'visible',activeElement:null,
    getElementById:get,createElement:element,querySelector:()=>null,
    addEventListener:(name,callback)=>listen('document',name,callback)};
  let nextFrame = noop, clock = 0;
  const requestAnimationFrame = fn => (nextFrame=fn,1);
  const window = {devicePixelRatio:1,innerWidth:1050,innerHeight:620,
    matchMedia:()=>({matches:false,addEventListener:noop}),
    location:{hostname:'127.0.0.1',search},
    addEventListener:(name,callback)=>listen('window',name,callback),
    requestAnimationFrame};
  const state = syntheticState(), before = JSON.stringify(state), warnings=[];
  const sandbox = {document,window,console:{...console,warn:(...v)=>warnings.push(v.map(String).join(' '))},
    Math,Date,Array,Map,Set,Number,String,Object,Promise,Uint8Array,Uint32Array,Float32Array,AbortController,URLSearchParams,structuredClone,
    navigator:{hardwareConcurrency:4},setInterval:noop,clearInterval:noop,setTimeout,clearTimeout,
    performance:{now:()=>clock},requestAnimationFrame,cancelAnimationFrame:noop,
    fetch:async(url,options={})=>{
      network.push({url,method:options.method||'GET'});
      assert.equal(url,'/state','Unexpected network request in renderer');
      assert.equal(options.method||'GET','GET','Renderer attempted write');
      return {ok:true,json:async()=>state};
    }};
  const hook=`window.__importProbe={payload:simulationPayload,pending:()=>!!pendingImport,
    advance:seconds=>{simulationModel.step(seconds);drawScene();},
    follow:id=>{materialView.followId=id;followOrigin=null;spatialCamera('oblique');}};`;
  vm.runInNewContext(instrument?source.replace('window.__korridotProbe=Object.freeze({',hook+'window.__korridotProbe=Object.freeze({'):source, sandbox, {filename:sourceFile,
    importModuleDynamically:specifier=>{
      if (!/^\.\/[a-z0-9_-]+\.mjs$/i.test(specifier)) throw Error(`Nonlocal runtime import ${specifier}`);
      const promise=import(pathToFileURL(path.join(project,'src',specifier)).href);
      imports.push(promise);
      return promise;
    }});
  // Dynamic imports can enqueue the next renderer dependency. Wait for
  // the complete loader before using the synchronous animation driver.
  for (let start=0;start<imports.length;) {
    const batch=imports.slice(start);start+=batch.length;
    await Promise.all(batch);
    await new Promise(resolve=>setImmediate(resolve));
  }
  // Settle module `.then()` loaders and two awaited stages of the state poll.
  for(let i=0;i<6;i++) await Promise.resolve();
  const probe=window.__korridotProbe;
  assert.ok(probe?.spaceflight,'Spaceflight probe unavailable');
  assert.equal(probe.spaceflight().version,'1.0.0');
  function emit(target,type,properties={}) {
    const event={preventDefault:noop,stopPropagation:noop,repeat:false,target:get(target),
      currentTarget:get(target),...properties};
    return Promise.all((listeners.get(`${target}:${type}`)||[]).map(callback=>callback(event)));
  }
  function key(key,type='keydown') {emit('world',type,{key,code:key.length===1?`Key${key.toUpperCase()}`:key});}
  function step(dt=1/60) {clock+=dt*1000;nextFrame(clock);}
  function advance(seconds,hz=60,onFrame=noop) {
    for(let i=0;i<Math.round(seconds*hz);i++){step(1/hz);onFrame(probe.spaceflight(),probe.snapshot());}
  }
  step();  // Establish previous RAF timestamp before measurable integration.
  const finite=()=>{
    const state=probe.spaceflight();
    for(const group of ['camera','velocity']) {
      assert.ok(state[group],`Missing ${group}`);
      for(const axis of ['x','y','z']) assert.ok(Number.isFinite(state[group][axis]),`Nonfinite ${group}.${axis}`);
    }
    for(const angle of ['yaw','pitch','roll'])
      if(angle in state.camera)assert.ok(Number.isFinite(state.camera[angle]),`Nonfinite ${angle}`);
    assert.ok(Number.isFinite(state.beta) && state.beta>=0 && state.beta<1,`Invalid beta ${state.beta}`);
    for(const target of probe.snapshot().targets||[])
      for(const axis of ['x','y','depth'])assert.ok(Number.isFinite(target[axis]),`Nonfinite target ${axis}`);
    return state;
  };
  return {probe,get,key,emit,step,advance,finite,document,warnings,importProbe:window.__importProbe,
    unchanged:()=>assert.equal(JSON.stringify(state),before,'Renderer mutated synthetic Garden state'),
    network};
}

test('spaceflight initializes with finite camera and local read-only state',async()=>{
  const r=await runtime();r.finite();r.unchanged();
  assert.ok(r.network.length>=1,'Synthetic state not ingested');
  assert.equal(typeof r.probe.spaceflight().evidenceVisible,'boolean');
});

test('funding route finishes module loading with simulation off and matching controls',async()=>{
  const r=await runtime({search:'?spur=gg24'});
  assert.equal(r.probe.simulation().mode,'off');assert.equal(r.probe.simulation().state,null);
  assert.equal(r.get('simulationMode').value,'off');
  assert.equal(r.get('materialControls').hidden,true);assert.equal(r.get('simulationPNG').disabled,true);
  assert.match(r.get('watchStatus').textContent,/Modell AUS/);
  assert.doesNotMatch(r.get('watchStatus').textContent,/wird geladen/);
});

test('manual controls immediately interrupt the GG24 timeline approach',async()=>{
  const r=await runtime({search:'?spur=gg24'});
  const lastRow=r.get('timeline').children.at(-1).children[0];
  const camera=()=>r.probe.spaceflight().camera;
  const selectRow=()=>{
    r.key('Home');r.key('Home','keyup');
    lastRow.onclick();
    assert.equal(r.probe.snapshot().selected,'gg24-3');
  };
  r.key('g');r.key('g','keyup');
  assert.equal(r.probe.route().autopilot,true);
  lastRow.onclick();
  assert.equal(r.probe.route().autopilot,false,'selecting a report releases the previous pilot');
  r.step();
  assert.ok(camera().z>0,'without manual input, the camera approaches the row');

  for(const [key,axis] of [['ArrowRight','yaw'],['ArrowUp','pitch'],['d','x'],['e','y']]){
    selectRow();
    r.key(key);r.step();r.key(key,'keyup');
    assert.ok(camera()[axis]>0,key+' must move its own axis in the first frame');
    assert.equal(camera().z,0,key+' must release the automatic travel');
  }

  selectRow();
  await r.emit('world','wheel',{deltaY:-100});
  r.step();
  assert.ok(camera().z<0,'reverse wheel input must move away from the destination');

  selectRow();
  const mouse={pointerType:'mouse',pointerId:1,button:0,clientX:200,clientY:100};
  await r.emit('world','pointerdown',mouse);
  r.step();
  const approachZ=camera().z;
  assert.ok(approachZ>0,'a mouse press alone must leave travel active for picking');
  await r.emit('world','pointermove',{...mouse,clientX:300});
  r.step();
  assert.ok(Math.abs(camera().yaw+.32)<1e-8,'the next frame must show the full 100px drag');
  assert.equal(camera().z,approachZ,'a drag must take over the ongoing approach');
  await r.emit('world','pointerup',{...mouse,clientX:300});
  const heading=camera().yaw;
  r.advance(.2);
  assert.equal(camera().yaw,heading,'the view must stop turning when the pointer stops');
});

function importPacket(r,packet){
  const input=r.get('simulationImportFile'),text=JSON.stringify(packet);
  input.value='fixture.json';input.files=[{size:text.length,text:async()=>text}];
  return r.emit('simulationImportFile','change');
}

test('3D import restores a followed cell camera without a stale tracking delta',async()=>{
  const r=await runtime({search:'?modell=doppelacht',instrument:true});
  r.importProbe.follow('M00000');
  const saved=structuredClone(r.importProbe.payload());
  r.importProbe.advance(2);
  assert.notDeepEqual(structuredClone(r.importProbe.payload().observation.camera),saved.observation.camera);
  await importPacket(r,saved);r.probe.redraw();
  const restored=r.importProbe.payload();
  assert.deepEqual(structuredClone(restored.observation.camera),saved.observation.camera);
  assert.equal(restored.observation.view.followId,'M00000');
  assert.equal(restored.clock.playing,false);assert.equal(restored.model.tick,saved.model.tick);
});

test('3D import preserves the current scene while yielding and cancels on restart',async()=>{
  const r=await runtime({search:'?modell=doppelacht',instrument:true});
  r.importProbe.advance(4);const saved=structuredClone(r.importProbe.payload());
  const loading=importPacket(r,saved);
  for(let i=0;i<6;i++)await Promise.resolve();
  assert.ok(r.importProbe.pending());assert.match(r.get('watchStatus').textContent,/wird geprüft/);
  await r.emit('watchReset','click');await loading;
  assert.equal(r.importProbe.pending(),false);assert.equal(r.get('simulationImportFile').value,'');
  assert.equal(r.importProbe.payload().model.tick,0);
  assert.doesNotMatch(r.get('watchStatus').textContent,/wird geprüft|Import abgelehnt/);
});

test('a newer import supersedes pending replay without the old cleanup clearing it',async()=>{
  const r=await runtime({search:'?modell=doppelacht',instrument:true});
  const fresh=structuredClone(r.importProbe.payload());
  r.importProbe.advance(4);const old=structuredClone(r.importProbe.payload());
  const first=importPacket(r,old);for(let i=0;i<6;i++)await Promise.resolve();
  const second=importPacket(r,fresh);await Promise.all([first,second]);
  assert.equal(r.importProbe.pending(),false);assert.equal(r.get('simulationImportFile').value,'');
  assert.equal(r.importProbe.payload().model.tick,0);
  assert.deepEqual(structuredClone(r.importProbe.payload().observation.camera),fresh.observation.camera);
});

test('shell view shortcuts preserve optical distance while navigation exits it',async()=>{
  const r=await runtime({search:'?modell=doppelacht',instrument:true});
  const distance=r.probe.material().view.distance;assert.ok(Number.isFinite(distance));
  for(const key of ['f','Shift','r']){
    r.key(key);r.step();r.key(key,'keyup');
    assert.equal(r.probe.material().view.distance,distance,`${key} must preserve point-view optics`);
  }
  r.key('w');r.step();r.key('w','keyup');
  assert.equal(r.probe.material().view.distance,undefined,'forward navigation must exit point view');
});

test('off-axis W+Shift passes the old 240-unit end without teleporting back',async()=>{
  const r=await runtime();r.key('d');r.advance(1.5);r.key('d','keyup');
  r.key('w');r.key('Shift');
  let previous=r.probe.snapshot().z,maximum=previous;
  r.advance(12,60,(_,snapshot)=>{
    assert.ok(snapshot.z>=previous-1e-7,`Forward flight reversed or wrapped: ${previous} -> ${snapshot.z}`);
    previous=snapshot.z;maximum=Math.max(maximum,snapshot.z);r.finite();
  });
  assert.ok(maximum>300,`Flight did not pass old travel boundary: ${maximum}`);
  r.key('w','keyup');r.key('Shift','keyup');r.unchanged();
});

test('the Horizon button lines up a real inward crossing, a rear view keeps the optics, Home exits',async()=>{
  const r=await runtime();
  r.get('horizon').onclick();r.advance(2);
  r.key('w');r.advance(3);
  const entered=r.finite();
  assert.ok(BigInt(entered.interior.shell)>1n);
  r.key('w','keyup');r.key('x');r.advance(1.5);r.key('x','keyup');
  const atRest=r.finite();
  r.key('ArrowRight');r.advance(3);r.key('ArrowRight','keyup');
  const back=r.finite();
  assert.ok(back.camera.yaw>Math.PI/2);
  assert.equal(back.interior.shell,atRest.interior.shell);
  assert.ok(back.skyBend>=2.4);
  assert.ok(r.probe.route().lensRadius>0);
  r.key('Home');r.step();
  assert.equal(r.finite().interior,null);
  assert.equal(r.finite().camera.z,0);
});

test('D/E translation passes old ±7.2/±6 tube limits',async()=>{
  const r=await runtime();r.key('d');r.key('e');r.advance(4);
  const s=r.probe.snapshot();
  assert.ok(s.x>10,`Sideways motion still clamped at ${s.x}`);
  assert.ok(s.y>9,`Vertical motion still clamped at ${s.y}`);
  r.finite();r.key('d','keyup');r.key('e','keyup');r.unchanged();
});

test('yaw crosses pi; Home restores the origin and orientation',async()=>{
  const r=await runtime();r.key('ArrowRight');r.advance(6);r.key('ArrowRight','keyup');
  assert.ok(r.probe.snapshot().yaw>Math.PI,`Yaw remains bounded: ${r.probe.snapshot().yaw}`);
  r.key('w');r.key('d');r.advance(1);r.key('w','keyup');r.key('d','keyup');
  r.key('Home');r.key('Home','keyup');r.step();
  const s=r.probe.snapshot();
  for(const k of ['x','y','z','yaw','pitch','speed'])assert.ok(Math.abs(s[k])<1e-5,`Home did not reset ${k}: ${s[k]}`);
  r.finite();r.unchanged();
});

test('S reverses free flight, and X brakes actual velocity',async()=>{
  const r=await runtime();r.key('w');r.advance(3);r.key('w','keyup');
  const before=r.probe.snapshot().z;r.key('s');r.advance(3);r.key('s','keyup');
  assert.ok(r.probe.snapshot().z<before,'Reverse input failed to move back');
  assert.ok(r.probe.snapshot().speed<0,'Reverse velocity was not negative');
  r.key('x');r.advance(1.5);r.key('x','keyup');
  const v=r.finite().velocity;
  assert.ok(Math.hypot(v.x,v.y,v.z)<.2,`Brake left velocity ${JSON.stringify(v)}`);
  r.unchanged();
});

function touch(r, type, id, x, y) {
  return r.emit('world', type, {
    type, pointerType:'touch', pointerId:id, button:0, clientX:x, clientY:y
  });
}

test('one finger can tap, hold and look around without leaving its position', async () => {
  const r = await runtime();
  const camera = () => r.probe.spaceflight().camera;
  const position = () => [camera().x, camera().y, camera().z];
  const origin = position();

  await touch(r, 'pointerdown', 1, 160, 140);
  r.step();
  await touch(r, 'pointerup', 1, 160, 140);
  r.advance(.2);
  assert.deepEqual(position(), origin, 'tap moved the camera');

  await touch(r, 'pointerdown', 2, 210, 160);
  r.advance(.65);
  assert.deepEqual(position(), origin, 'holding one finger added thrust');
  const before = camera();
  await touch(r, 'pointermove', 2, 320, 225);
  r.advance(.4);
  assert.ok(Math.abs(camera().yaw - before.yaw) > .02, 'horizontal swipe must turn the camera');
  assert.ok(Math.abs(camera().pitch - before.pitch) > .02, 'vertical swipe must tilt the camera');
  await touch(r, 'pointerup', 2, 320, 225);
  r.advance(.3);
  assert.deepEqual(position(), origin, 'swiping or lifting one finger moved the camera');
});

for (const [gesture, sign] of [['spread', 1], ['pinch', -1]]) {
  test(`two fingers ${gesture} to fly ${sign > 0 ? 'forward' : 'backward'} along the view`, async () => {
    const r = await runtime();
    const before = r.finite().camera;
    await touch(r, 'pointerdown', 1, 420, 250);
    await touch(r, 'pointerdown', 2, 620, 250);
    for (let i = 1; i <= 6; i++) {
      await touch(r, 'pointermove', 1, 420 - sign * 10 * i, 250);
      await touch(r, 'pointermove', 2, 620 + sign * 10 * i, 250);
      r.step();
    }
    r.advance(.15);
    const after = r.finite().camera;
    const box = r.get('world').getBoundingClientRect();
    const expectedTravel = sign * 120 * 47.5 / Math.min(box.width, box.height);
    assert.ok(Math.abs(after.z - before.z - expectedTravel) < 1e-8,
      `${gesture} must travel at half the original touch sensitivity`);
    for (const field of ['x', 'y', 'yaw', 'pitch']) assert.equal(after[field], before[field], field);
  });
}

test('parallel fingers keep the view steady and the remaining finger resumes look at its current position', async () => {
  const r = await runtime();
  const before = r.finite().camera;
  await touch(r, 'pointerdown', 1, 210, 180);
  await touch(r, 'pointerdown', 2, 370, 180);
  for (let i = 1; i <= 4; i++) {
    await touch(r, 'pointermove', 1, 210 + 15 * i, 180 + 8 * i);
    await touch(r, 'pointermove', 2, 370 + 15 * i, 180 + 8 * i);
    r.step();
  }
  assert.deepEqual(r.finite().camera, before, 'a parallel two-finger move keeps the entire camera still');
  await touch(r, 'pointerup', 2, 430, 212);
  await touch(r, 'lostpointercapture', 2, 430, 212);
  await touch(r, 'pointermove', 1, 270, 212);
  r.advance(.3);
  assert.equal(r.finite().camera.yaw, before.yaw, 'remaining finger retained a stale horizontal anchor');
  assert.equal(r.finite().camera.pitch, before.pitch, 'remaining finger retained a stale vertical anchor');
  await touch(r, 'pointermove', 1, 215, 175);
  r.advance(.3);
  assert.ok(Math.abs(r.finite().camera.yaw - before.yaw) > .02, 'remaining finger should look again');
  assert.ok(Math.abs(r.finite().camera.pitch - before.pitch) > .02);
});

test('hidden page releases held input before resuming',async()=>{
  const r=await runtime();r.key('w');r.advance(2);
  assert.ok(r.probe.snapshot().speed>1);
  r.document.hidden=true;r.document.visibilityState='hidden';r.emit('document','visibilitychange');r.step();
  r.document.hidden=false;r.document.visibilityState='visible';r.emit('document','visibilitychange');
  r.advance(2);
  const v=r.finite().velocity;
  assert.ok(Math.hypot(v.x,v.y,v.z)<.2,`Held input survived hidden page: ${JSON.stringify(v)}`);
  r.unchanged();
});

test('60Hz and 120Hz input integration agree within 2 percent',async context=>{
  const positions=[];
  for(const hz of [60,120]){
    const r=await runtime();r.key('w');r.key('d');r.key('e');r.advance(6,hz);
    const s=r.finite().camera;positions.push([s.x,s.y,s.z]);r.unchanged();
  }
  const difference=Math.hypot(...positions[0].map((v,i)=>v-positions[1][i]));
  const reference=Math.max(1,Math.hypot(...positions[1]));
  assert.ok(difference/reference<.02,`Frame rate dependence ${(difference/reference*100).toFixed(3)}%; ${JSON.stringify(positions)}`);
  context.diagnostic(JSON.stringify({positions60Hz:positions[0],positions120Hz:positions[1],
    absoluteDifference:difference,relativeDifferencePercent:difference/reference*100}));
});
