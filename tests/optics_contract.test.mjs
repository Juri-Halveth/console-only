import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as optics from '../src/space_optics.mjs';
import {projectPoint as fieldProject} from '../src/cosmos_field.mjs';
import {FRAG,STAR_VERT} from '../src/cosmos_renderer.mjs';

const C={x:0,y:0,z:0,yaw:0,pitch:0,roll:0};
const V={width:1200,height:700,lens:1};
const axis=[0,0,1];
const source=(b,a=0)=>[Math.sin(b)*Math.cos(a),Math.sin(b)*Math.sin(a),Math.cos(b)];
const point=(d,b,a=0)=>source(b,a).map(x=>d*x);
const close=(a,b,tol=1e-10)=>assert.ok(Math.abs(a-b)<=tol,`${a} != ${b}`);
const error=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
const equalDirection=(a,b,tol=1e-10)=>{assert.ok(a,'missing ray');assert.ok(error(a,b)<=tol,`ray error ${error(a,b)}`);};
const O=(p,s=optics.IDENTITY_OPTICS,options={})=>optics.projectPoint(p,C,V.width,V.height,V.lens,s,options);
const I=(p,s=optics.IDENTITY_OPTICS,options={})=>optics.projectPointImages(p,C,V.width,V.height,V.lens,s,options);
const R=(image,s,options={})=>optics.worldRayFromPixel(image.x,image.y,C,V.width,V.height,V.lens,s,options);
let seed=0x20261210;
function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/2**32;}

// Both original contradictory points must now have one declared interpretation.
test('CLIP-01 historical far witness: radial rejects, cameraDepth accepts',()=>{
  const p={x:40,y:0,z:309};
  assert.equal(fieldProject(p,C,V),null);assert.equal(O(p),null);
  assert.ok(fieldProject(p,C,{...V,clipMode:'cameraDepth'}));
  assert.ok(O(p,undefined,{clipMode:'cameraDepth'}));
});
test('CLIP-02 historical near witness: radial accepts, cameraDepth rejects',()=>{
  const p={x:.4,y:0,z:.7};
  assert.ok(fieldProject(p,C,V));assert.ok(O(p));
  assert.equal(fieldProject(p,C,{...V,clipMode:'cameraDepth'}),null);
  assert.equal(O(p,undefined,{clipMode:'cameraDepth'}),null);
});
test('CLIP-03 inclusive bounds, zero distance, back and invalid options',()=>{
  for(const z of [.8,310]){const p={x:0,y:0,z};assert.ok(fieldProject(p,C,V));assert.ok(O(p));}
  for(const z of [0,-1,.799999,310.000001]){const p={x:0,y:0,z};assert.equal(fieldProject(p,C,V),null);assert.equal(O(p),null);}
  const p={x:0,y:0,z:400};
  assert.ok(fieldProject(p,C,{...V,far:Infinity}));assert.ok(O(p,undefined,{far:Infinity}));
  for(const opts of [{clipMode:'guess'},{near:-1},{near:10,far:5},{far:NaN}]){
    assert.throws(()=>fieldProject(p,C,{...V,...opts}));assert.equal(O(p,undefined,opts),null);
  }
  assert.equal(optics.focalLength(1e308,1e308,10),null);
});
test('CLIP-04 identity projections agree for both clipping modes over 2048 poses',()=>{
  let visible=0,hidden=0;
  for(let i=0;i<2048;i++){
    const c={x:random()*20-10,y:random()*20-10,z:random()*20-10,yaw:random()*2-1,pitch:random()*2-1,roll:random()*2-1};
    const v={...V,near:.8,far:310,clipMode:i%2?'cameraDepth':'radial'};
    const p={x:c.x+random()*400-200,y:c.y+random()*400-200,z:c.z+random()*700-200};
    const a=fieldProject(p,c,v),b=optics.projectPoint(p,c,V.width,V.height,V.lens,undefined,v);
    assert.equal(a===null,b===null,`visibility at ${i}`);
    if(a){visible++;for(const k of ['x','y','depth','scale'])close(a[k],b[k],1e-9*Math.max(1,Math.abs(a[k])));}else hidden++;
  }
  assert.ok(visible>400&&hidden>400);
});
test('CLIP-05 radial clipping does not discard an aberrated rearward source',()=>{
  const p={x:Math.sqrt(3)*5,y:0,z:-5},s=optics.createOpticsState({beta:.9});
  const image=O(p,s);assert.ok(image&&image.depth>0&&image.cameraDepth<0);
  assert.equal(O(p,s,{clipMode:'cameraDepth'}),null);
});

test('LENS-01 historical foreground witness: missing distance is unknown, not sky',()=>{
  const s=optics.createOpticsState({lensRadius:.1,focusDistance:50}),p={x:1,y:0,z:10};
  const image=O(p,s),n=optics.normalizeDirection(p);
  assert.equal(image.lensRadius,0);assert.equal(R(image,s),null);
  equalDirection(R(image,s,{distance:image.distance}),n);
  // Deliberately ask a different question: a source at infinity on this pixel.
  const skyRay=R(image,s,{distance:Infinity});assert.ok(skyRay);
  const deg=Math.acos(Math.max(-1,Math.min(1,skyRay.reduce((sum,v,i)=>sum+v*n[i],0))))*180/Math.PI;
  close(deg,5.748625879953826,1e-8);
  for(const distance of [null,0,-1,NaN,-Infinity,'50']){
    assert.equal(R(image,s,{distance}),null);assert.equal(optics.lensRadiusAtDistance(distance,s),null);
  }
  equalDirection(R(O(p),optics.IDENTITY_OPTICS),n); // historical no-lens API
});
test('LENS-02 both image branches and source IDs survive exact finite-distance inverse',()=>{
  const d=90,b=.08,p=point(d,b),s=optics.createOpticsState({lensRadius:.07,focusDistance:50});
  const images=I(p,s,{sourceId:'bound-source'});
  assert.deepEqual(images.map(i=>i.branch),['primary','secondary']);
  assert.equal(new Set(images.map(i=>i.observationId)).size,2);
  assert.ok(images.every(i=>i.sourceId==='bound-source'&&Math.abs(i.sourceDistance-d)<1e-12));
  for(const image of images){
    equalDirection(R(image,s,{distance:image.distance}),source(b));
    equalDirection(R(image,s,{distance:image.distance,branch:image.branch}),source(b));
    assert.equal(R(image,s,{distance:image.distance,branch:image.branch==='primary'?'secondary':'primary'}),null);
  }
});
test('LENS-03 small secondary image: exact inverse below old 0.001 clamp',()=>{
  const n=source(.5),r=.01;
  const images=optics.lensImageDirections(n,axis,r);assert.equal(images.length,2);
  const s=images[1].direction,theta=Math.atan2(Math.hypot(s[0],s[1]),s[2]);
  assert.ok(theta<.001&&theta>optics.LENS_ANGLE_EPSILON);
  equalDirection(optics.lensInverseDirection(s,axis,r,'secondary'),n);
});
test('LENS-04 aligned ring, axis and antipode do not invent a point azimuth',()=>{
  const r=.1;
  for(const n of [[0,0,1],[0,0,-1],source(1e-7),source(Math.PI-1e-7)]){
    assert.deepEqual(optics.lensImageDirections(n,axis,r),[]);
    assert.equal(optics.lensForwardDirection(n,axis,r),null);
  }
  assert.equal(optics.lensInverseDirection(axis,axis,r),null);
  assert.equal(optics.lensInverseDirection([0,0,-1],axis,r),null);
  assert.equal(optics.lensInverseDirection(source(r),axis,r),null);
  // No lens => no artificial pole exclusion.
  for(const n of [axis,[0,0,-1]])equalDirection(optics.lensForwardDirection(n,axis,0),n);
});
test('LENS-05 folded primary excluded; regular secondary retained',()=>{
  const b=Math.PI-.0001,r=.24,n=source(b);
  assert.ok(.5*(b+Math.sqrt(b*b+4*r*r))>Math.PI);
  const images=optics.lensImageDirections(n,axis,r);
  assert.deepEqual(images.map(i=>i.branch),['secondary']);
  assert.equal(optics.lensForwardDirection(n,axis,r),null);
  equalDirection(optics.lensInverseDirection(images[0].direction,axis,r),n);
  assert.equal(optics.lensInverseDirection(source(.001),axis,r),null); // would require |b|>pi
});
test('LENS-06 finite/sky proxy contract and continuous finite lens-plane limit',()=>{
  const s=optics.createOpticsState({lensRadius:.1,focusDistance:50});
  const p=point(10,.1),finite=O(p,s),sky=I(p,s,{sourceKind:'sky',sourceId:'sky:0'});
  assert.equal(finite.lensRadius,0);assert.equal(sky.length,2);
  for(const image of sky){
    assert.equal(image.sourceDistance,Infinity);assert.equal(image.lensRadius,.1);
    equalDirection(R(image,s,{distance:image.sourceDistance,branch:image.branch}),source(.1));
  }
  assert.equal(O(p,s,{sourceKind:'unknown'}),null);
  assert.equal(optics.lensRadiusAtDistance(50,s),0);
  assert.ok(optics.lensRadiusAtDistance(50+1e-6,s)<2e-5);
  const infiniteFocus=optics.createOpticsState({lensRadius:.1,focusDistance:Infinity});
  assert.equal(optics.lensRadiusAtDistance(1e6,infiniteFocus),0);
  assert.equal(optics.lensRadiusAtDistance(Infinity,infiniteFocus),.1);
});
test('LENS-07 fixed-seed roundtrip: 1536 regular sources, 3072 lens images',()=>{
  let max=0;
  for(let i=0;i<1536;i++){
    const k=optics.normalizeDirection([random()-.5,random()-.5,random()-.5]);
    const a=2*Math.PI*random(),b=.05+2.85*random(),r=.02+.21*random();
    const helper=Math.abs(k[2])<.9?[0,0,1]:[0,1,0];
    const u=optics.normalizeDirection([k[1]*helper[2]-k[2]*helper[1],k[2]*helper[0]-k[0]*helper[2],k[0]*helper[1]-k[1]*helper[0]]);
    const v=[k[1]*u[2]-k[2]*u[1],k[2]*u[0]-k[0]*u[2],k[0]*u[1]-k[1]*u[0]];
    const n=optics.normalizeDirection(k.map((x,j)=>Math.cos(b)*x+Math.sin(b)*(Math.cos(a)*u[j]+Math.sin(a)*v[j])));
    const images=optics.lensImageDirections(n,k,r);assert.equal(images.length,2);
    for(const image of images){const ray=optics.lensInverseDirection(image.direction,k,r,image.branch);assert.ok(ray);max=Math.max(max,error(ray,n));}
  }
  assert.ok(max<1e-9,`maximum regular roundtrip error ${max}`);
  console.log('LENS_ROUNDTRIP_MAX_UNIT_VECTOR_ERROR:',max);
});
test('LENS-08 composed camera rotation, aberration and sky bend preserve finite rays',()=>{
  const c={x:3,y:-8,z:5,yaw:.3,pitch:-.2,roll:.13},d=120;
  const n=optics.normalizeDirection([.05,.08,1]),world=optics.cameraToWorldVector(n,c);
  const p=world.map((v,i)=>v*d+[c.x,c.y,c.z][i]);
  const s=optics.createOpticsState({beta:.2,axis:[.1,0,1],lensRadius:.07,focusDistance:25,lensAxis:[0,.02,1],skyBend:1.35,skyAxis:[.12,-.01,1]});
  const images=optics.projectPointImages(p,c,1280,720,1,s,{far:Infinity});assert.equal(images.length,2);
  for(const image of images)equalDirection(optics.worldRayFromPixel(image.x,image.y,c,1280,720,1,s,{distance:image.distance,branch:image.branch}),world);
});
test('RENDER-01 shader guards, signed quadratic root and square; generated optics copies match',()=>{
  assert.ok(FRAG.includes('dot(lensed,lensed)==0.0'));
  assert.ok(FRAG.includes('exp(-laneOffset*laneOffset)'));
  assert.doesNotMatch(FRAG,/r\*r\/max\(theta/);
  assert.ok(STAR_VERT.includes('dot(lensed,lensed)==0.0'));
  assert.ok(STAR_VERT.includes('a_local<.5?u_lensRadius:soLensRadiusAtDistance'));
  assert.ok(STAR_VERT.includes('-r*r/primary'));
  for(const p of ['space_optics.mjs','cosmos_renderer.mjs'])assert.deepEqual(fs.readFileSync(new URL('../docs/'+p,import.meta.url)),fs.readFileSync(new URL('../src/'+p,import.meta.url)));
});
