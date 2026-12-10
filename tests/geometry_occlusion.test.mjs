import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as optics from '../src/space_optics.mjs';

const W=1200,H=800,C={x:0,y:0,z:0,yaw:0,pitch:0,roll:0};
const close=(a,b,tol=1e-8)=>assert.ok(Math.abs(a-b)<=tol,`${a} != ${b}`);
const sphere=(center,radius,camera=C,state=optics.IDENTITY_OPTICS)=>optics.projectOpaqueSphere(center,radius,camera,W,H,1,state);
const dot=(a,b)=>a.reduce((sum,v,i)=>sum+v*b[i],0);
const intersection=(center,radius,camera,ray)=>{
  const d=center.map((v,i)=>v-[camera.x,camera.y,camera.z][i]);
  const b=dot(d,ray),c=dot(d,d)-radius*radius,disc=b*b-c;
  if(b<=0||disc<0)return null;
  return b-Math.sqrt(disc);
};

// Fixed independent quadratic tangent witness; the old circle is not a conic.
test('GEOM-01 off-axis sphere: exact horizontal tangent roots, not projected-centre circle',()=>{
  const s=sphere([8,0,20],5),f=optics.focalLength(W,H),e=s.ellipse;
  const disc=5*Math.sqrt(8**2+20**2-5**2),den=20**2-5**2;
  const left=W/2+f*(8*20-disc)/den,right=W/2+f*(8*20+disc)/den;
  close(e.x-e.major,left);close(e.x+e.major,right);
  close(e.x, W/2+f*160/375);close(e.minor,f*5/Math.sqrt(375));
  const oldRight=W/2+f*8/20+f*5/Math.sqrt(439);
  close(right-oldRight,55.532692732617306);
  assert.equal(optics.sphereContainsPixel(s,oldRight+20,H/2),true);
  assert.equal(optics.sphereContainsPixel(s,right+1,H/2),false);
  console.log('GEOM-01',JSON.stringify({left,right,oldRight,errorPx:right-oldRight}));
});
test('GEOM-02 on-axis and rolled off-axis silhouette: tangent rays on full ellipse',()=>{
  for(const cam of [C,{...C,roll:.73},{...C,yaw:.18,pitch:-.12,roll:1.13}]){
    const s=sphere([8,3,20],5,cam),e=s.ellipse;assert.ok(e);
    for(let i=0;i<256;i++){
      const a=i*Math.PI/128,dx=e.major*Math.cos(a),dy=e.minor*Math.sin(a),
        x=e.x+dx*Math.cos(e.rotation)-dy*Math.sin(e.rotation),y=e.y+dx*Math.sin(e.rotation)+dy*Math.cos(e.rotation);
      const ray=optics.worldRayFromPixel(x,y,cam,W,H);
      const rel=[8,3,20],along=dot(rel,ray);
      close(dot(rel,rel)-along*along,25,2e-10);
      assert.equal(optics.sphereContainsPixel(s,e.x+(x-e.x)*.999,e.y+(y-e.y)*.999),true);
      assert.equal(optics.sphereContainsPixel(s,e.x+(x-e.x)*1.001,e.y+(y-e.y)*1.001),false);
    }
  }
  const e=sphere([0,0,20],5).ellipse;close(e.major,e.minor);close(e.x,W/2);close(e.y,H/2);
});
test('GEOM-03 near surface and grazing view: clipped cap, no centre-Z pop',()=>{
  const s=sphere([5.2,0,3],5);assert.ok(s);assert.equal(s.ellipse,null);
  const spans=optics.sphereScreenSpans(s,H/2);assert.equal(spans.length,1);
  assert.ok(spans[0][0]>0&&spans[0][0]<W);close(spans[0][1],W);
  assert.equal(optics.sphereContainsPixel(s,1199,H/2),true);
  assert.equal(optics.sphereContainsPixel(s,10,H/2),false);
  const closeSphere=sphere([0,0,5.0001],5);assert.ok(closeSphere.ellipse.major>W);
  assert.equal(optics.sphereContainsPixel(closeSphere,0,0),true);
  assert.equal(sphere([0,0,5],5),null);assert.equal(sphere([0,0,4],5),null);
  assert.deepEqual(optics.sphereScreenSpans(sphere([0,0,-20],5),H/2),[]);
});
test('GEOM-04 first surface hit, not centre distance: old false foreground witness',()=>{
  const s=sphere([0,0,20],5);
  close(optics.opaqueSphereHit(s,W/2,H/2),15);
  const sample=d=>({x:W/2,y:H/2,distance:d});
  assert.equal(optics.sphereOccludes(s,sample(14)),false);
  assert.equal(optics.sphereOccludes(s,sample(15)),false);
  assert.equal(optics.sphereOccludes(s,sample(17)),true);
  assert.equal(optics.sphereOccludes(s,sample(30)),true);
  assert.equal(optics.opaqueSphereHit(s,0,0),null);
  assert.equal(optics.sphereOccludes(s,{x:0,y:0,distance:30}),false);
  assert.equal(optics.sphereOccludes(s,{x:W/2,y:H/2,distance:NaN}),false);
  console.log('GEOM-04',JSON.stringify({surfaceDistance:15,centerDistance:20,sourceDistance:17,oldOccluded:false,newOccluded:true}));
});
test('GEOM-05 180-degree camera turn reverses actual projected draw order',()=>{
  const A={x:0,y:0,z:10},B={x:0,y:0,z:20};
  for(const [camera,want] of [[C,['B','A']],[{...C,z:30,yaw:Math.PI},['A','B']]]){
    const entries=[{id:'A',...optics.projectPoint(A,camera,W,H)},{id:'B',...optics.projectPoint(B,camera,W,H)}];
    const result=optics.orderProjectedDrawables(entries).map(e=>e.id);
    assert.deepEqual(result,want);
    assert.deepEqual(entries.map(e=>e.id),['A','B']);
    console.log('GEOM-05',JSON.stringify({yaw:camera.yaw,depths:entries.map(e=>e.depth),order:result}));
  }
});
test('GEOM-06 individual lensed image ordering, ties and invalid observations',()=>{
  const state=optics.createOpticsState({lensRadius:.17,focusDistance:10});
  const a=optics.projectPointImages([6,1,25],C,W,H,1,state,{sourceId:'A'});
  assert.equal(a.length,2);assert.notEqual(a[0].depth,a[1].depth);
  const midpoint=(a[0].depth+a[1].depth)/2;
  const input=[a[0],{depth:midpoint,observationId:'between'},a[1],{depth:NaN},{depth:0},{depth:-1}];
  const ordered=optics.orderProjectedDrawables(input);
  assert.equal(ordered.length,3);assert.equal(ordered[1].observationId,'between');
  assert.ok(ordered[0].depth>midpoint&&ordered[2].depth<midpoint);
  assert.deepEqual(optics.orderProjectedDrawables([{id:1,depth:3},{id:2,depth:3}]).map(e=>e.id),[1,2]);
});
let seed=0x20261210;const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/2**32;};
test('GEOM-07 independent ray-sphere witnesses vs projected cap and screen spans under camera, aberration and sky bend',()=>{
  let hits=0,misses=0,spans=0,maxError=0,largeCaps=0;
  for(let i=0;i<96;i++){
    const camera={x:3,y:-2,z:5,yaw:random()*6-3,pitch:random()*2-1,roll:random()*6-3};
    const loc=[random()*12-6,random()*10-5,random()*22-5];
    const center=optics.cameraToWorldVector(loc,camera).map((v,j)=>v+[camera.x,camera.y,camera.z][j]);
    const d=Math.hypot(...loc),radius=d*(.08+random()*.91);
    const state=optics.createOpticsState({beta:random()*1.8-.9,axis:[random()-.5,random()-.5,random()-.5],skyBend:random()*2.5,skyAxis:[random()-.5,random()-.5,random()-.5]});
    const s=sphere(center,radius,camera,state);assert.ok(s);if(s.cap.cos<0)largeCaps++;
    for(let j=0;j<20;j++){
      const y=random()*H,intervals=optics.sphereScreenSpans(s,y);
      for(let k=0;k<8;k++){
        const x=random()*W,ray=optics.worldRayFromPixel(x,y,camera,W,H,1,state);
        const expected=intersection(center,radius,camera,ray);
        assert.equal(optics.sphereContainsPixel(s,x,y),expected!==null);
        assert.equal(intervals.some(([l,r])=>x>=l&&x<=r),expected!==null);spans++;
        const actual=optics.opaqueSphereHit(s,x,y);
        if(expected!==null){hits++;assert.notEqual(actual,null);maxError=Math.max(maxError,Math.abs(actual-expected));close(actual,expected,1e-8);}
        else{misses++;assert.equal(actual,null);}
      }
    }
  }
  assert.ok(hits>100&&misses>100&&largeCaps>0);
  console.log('GEOM-07',JSON.stringify({hits,misses,spans,largeCaps,maxError}));
});
test('GEOM-08 active point lens is explicitly excluded from opaque foreground layer',()=>{
  const base=optics.createOpticsState({beta:.2,skyBend:.35}),lensed=optics.createOpticsState({beta:.2,skyBend:.35,lensRadius:.15,focusDistance:2});
  const a=sphere([2,0,20],5,C,base),b=sphere([2,0,20],5,C,lensed);
  assert.deepEqual(a.cap,b.cap);assert.deepEqual(a.ellipse,b.ellipse);assert.equal(b.observer.lensRadius,0);
  for(const [center,radius] of [[[NaN,0,10],1],[[0,0,10],0],[[0,0,0],5]])assert.equal(sphere(center,radius),null);
});
// Actual production functions, extracted unchanged, with a recorded 2D context.
const source=fs.readFileSync(new URL('../src/garden_live.js',import.meta.url),'utf8');
const section=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)+1));
function fixture(camera=C){
  const draws=[],ctx={beginPath(){},moveTo(){},lineTo(){},stroke(){draws.push(['stroke']);},ellipse(...a){draws.push(['ellipse',...a]);},rect(...a){draws.push(['rect',...a]);},fill(){draws.push(['fill']);},save(){},restore(){}};
  const box={ctx,spaceOptics:optics,view:camera,width:W,height:H,lens:1,opticalState:optics.IDENTITY_OPTICS,TAU:Math.PI*2,
    zFor:()=>10,hashName:()=>1,fade:()=>1,
    surface:(z,angle)=>({x:.5*Math.cos(angle),y:.5*Math.sin(angle),z}),
    project:p=>optics.projectPoint(p,camera,W,H,1,optics.IDENTITY_OPTICS,{near:.01,far:390}),
    drawBeaconImage:(r,i,p)=>draws.push(['beacon',r.key,p.depth]),place:r=>r.point,
    horizonSpace:{horizonRadius:5},horizonCenter:()=>[8,0,20],interior:null};
  const functions=section('  function queueSegments(','  function place(')+section('  function drawBeacon(','  function drawBeaconImage(')+section('  function sphereShape(','  function darkWorldProjection(')+section('  function shipHorizonShape(','  function flightIsCovered(');
  vm.runInNewContext(functions+'\nthis.api={drawGate,drawBeacon,traceSpherePath,shipHorizonShape,paintShipHorizon};',box);
  return {api:box.api,draws,ctx};
}
test('GEOM-09 actual beacon draw queue reverses, rear gate is not wrongly culled',()=>{
  const a={key:'A',entry:{kind:'seed'},point:{x:0,y:0,z:10}},b={key:'B',entry:{kind:'branch'},point:{x:0,y:0,z:20}};
  for(const [camera,want] of [[C,['B','A']],[{...C,z:30,yaw:Math.PI},['A','B']]]){
    const {api,draws}=fixture(camera),queue=[];
    api.drawBeacon(a,0,queue);api.drawBeacon(b,1,queue);
    for(const entry of optics.orderProjectedDrawables(queue))entry.draw();
    assert.deepEqual(draws.map(x=>x[1]),want);
    const gate=[];api.drawGate(a,0,gate);assert.equal(gate.length,20);
    assert.ok(gate.every(e=>Number.isFinite(e.depth)&&e.depth>0));
  }
});
test('GEOM-10 actual horizon painter uses tangent ellipse; near-plane mask uses clipped spans',()=>{
  const f=fixture(),shape=f.api.shipHorizonShape();f.api.paintShipHorizon(shape);
  const call=f.draws.find(d=>d[0]==='ellipse');assert.ok(call);close(call[1],shape.ellipse.x);close(call[3],shape.ellipse.major);close(call[4],shape.ellipse.minor);
  assert.ok(f.draws.some(x=>x[0]==='fill'));
  assert.ok(!f.draws.some(x=>x[0]==='stroke'),'geometry-only mask must not emit a painted rim');
  assert.equal(f.ctx.shadowBlur,undefined);
  const g=fixture();assert.equal(g.api.traceSpherePath(sphere([5.2,0,3],5)),true);
  const rects=g.draws.filter(x=>x[0]==='rect');assert.ok(rects.length>100);
  assert.ok(rects.every(([,x,y,w,h])=>x>=-1e-9&&x+w<=W+1e-9&&y>=0&&y+h<=H&&w>0&&h>0));
});
test('GEOM-11 production preview shares corrected source and uses the new order and surface mask',()=>{
  const preview=fs.readFileSync(new URL('../docs/preview.js',import.meta.url),'utf8');
  assert.deepEqual(fs.readFileSync(new URL('../docs/space_optics.mjs',import.meta.url)),fs.readFileSync(new URL('../src/space_optics.mjs',import.meta.url)));
  for(const s of [source,preview]){
    assert.ok(s.includes('spaceOptics.orderProjectedDrawables(drawable)'));
    assert.ok(s.includes('spaceOptics.opaqueSphereHit(shape,image.x,image.y)'));
    assert.ok(s.includes('spaceOptics?.projectOpaqueSphere(center,radius,view,width,height,lens,opticalState)'));
    assert.ok(s.includes('ctx.ellipse(e.x,e.y,e.major,e.minor,e.rotation,0,TAU)'));
    assert.ok(!s.includes('drawable.sort((a,b)=>b.z-a.z)'));
    assert.ok(!s.includes('dep = z - cameraZ'));
  }
});

test('GEOM-12 actual flight branch draws no horizon mask by default, even before drift loads',()=>{
  const branch=section('    if((horizonFlight || interior)','    if(evidenceVisible)drawSimulationWithPlanet()');
  const declaration=source.match(/^  const horizonMaskEnabled = .*;$/m)[0];
  for(const [search,enabled] of [['',false],['?utm_source=chatgpt.com',false],['?horizonMask=0',false],['?horizonMask=1',true]]){
    for(const loaded of [false,true])for(const inside of [false,true]){
      const calls=[],shape={distance:20},images=[{distance:30},{distance:10}];
      const sandbox={query:new URLSearchParams(search),horizonFlight:true,interior:inside?{center:[0,0,20]}:null,viewingPoint:false,btcFlight:{active:false},spaceOptics:optics,
        driftField:loaded?{driftObjects:()=>[],projectDrift:()=>images}:null,prepareDrift(){},shipHorizonShape(){calls.push('shape');return inside?null:shape;},
        paintShipHorizon(){calls.push('mask');},paintDrift(ctx,rows){calls.push('drift:'+rows.length);},behindSphere(s,p){return p.distance>s.distance;},
        horizonCenter:()=>[0,0,20],driftSeconds:0,driftImages:[],view:C,width:W,height:H,lens:1,opticalState:optics.IDENTITY_OPTICS,ctx:{}};
      vm.runInNewContext(declaration+'\n'+branch,sandbox);
      assert.deepEqual(calls,enabled?(inside?(loaded?['shape','drift:2']:['shape']):(loaded?['shape','drift:1','mask','drift:1']:['shape','mask'])):(loaded?['drift:2']:[]));
    }
  }
});
