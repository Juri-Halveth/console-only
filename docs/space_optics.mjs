/**
 * Shared direction optics for the KORRIDOT scene.
 *
 * The forward map is the exact special-relativistic aberration formula for a
 * source sight direction and an observer moving along `axis` at beta = v/c.
 * Its inverse uses -beta. Finite point projection has explicit clip bounds;
 * lensing is a bounded angular model, not ray-march geometry. The application chooses how its visual flight speed
 * maps to beta; that choice does not measure a physical velocity.
 *
 * Vectors may be [x, y, z] or {x, y, z}; returned vectors are arrays. Camera
 * coordinates are right / up / forward. CSS pixels have a top-left origin.
 * Camera yaw/pitch/roll match the existing garden_live.js projection exactly.
 */

// KORRIDOT_SPUR_LINSE_V11
export const MAX_ABERRATION_BETA = 0.999999;
const PREPARED = Symbol('preparedSpaceOptics');
const FORWARD = Object.freeze([0, 0, 1]);
// Same angular exclusion in the CPU and shader maps. Near either pole the
// azimuth is ill-conditioned; the two discrete point images cannot represent
// the aligned ring. Keep the guard explicit rather than choosing an azimuth.
export const LENS_ANGLE_EPSILON = 1e-5;

function components(value) {
  if (!value) return null;
  const result = Array.isArray(value) || ArrayBuffer.isView(value)
    ? [value[0], value[1], value[2]]
    : [value.x, value.y, value.z];
  return result.every(Number.isFinite) ? result : null;
}

/** Normalize without overflowing for very large finite inputs. */
export function normalizeDirection(value, fallback = FORWARD) {
  const v = components(value);
  if (!v) return normalizeFallback(fallback);
  const largest = Math.max(Math.abs(v[0]), Math.abs(v[1]), Math.abs(v[2]));
  if (!(largest > 0)) return normalizeFallback(fallback);
  const x = v[0] / largest, y = v[1] / largest, z = v[2] / largest;
  const length = Math.hypot(x, y, z);
  return [x / length, y / length, z / length];
}

function normalizeFallback(value) {
  const v = components(value);
  if (!v) return [...FORWARD];
  const largest = Math.max(Math.abs(v[0]), Math.abs(v[1]), Math.abs(v[2]));
  if (!(largest > 0)) return [...FORWARD];
  const length = Math.hypot(v[0] / largest, v[1] / largest, v[2] / largest);
  return v.map(n => n / largest / length);
}

/** Create once per frame and share the same state with Canvas and WebGL. */
export function createOpticsState({ beta = 0, axis = FORWARD, lensAxis = FORWARD, lensRadius = 0, focusDistance = Infinity, skyAxis = FORWARD, skyBend = 0 } = {}) {
  beta = Number.isFinite(beta)
    ? Math.max(-MAX_ABERRATION_BETA, Math.min(MAX_ABERRATION_BETA, beta)) : 0;
  skyBend = Number.isFinite(skyBend) ? Math.min(2.8,Math.max(0,skyBend)) : 0;
  return Object.freeze({
    beta,
    axis: Object.freeze(normalizeDirection(axis)),
    inverseGamma: Math.sqrt((1 - beta) * (1 + beta)),
    lensAxis: Object.freeze(normalizeDirection(lensAxis)),
    lensRadius: Number.isFinite(lensRadius) ? Math.max(0,Math.min(.24,lensRadius)) : 0,
    focusDistance: Number.isFinite(focusDistance)?Math.max(0,focusDistance):Infinity,
    skyAxis: Object.freeze(normalizeDirection(skyAxis)),
    skyBend,
    skyWarp: Object.freeze([Math.cosh(skyBend)-1,Math.sinh(skyBend)]),
    [PREPARED]: true,
  });
}

export const IDENTITY_OPTICS = createOpticsState();

function prepared(state) {
  return state && state[PREPARED] ? state : createOpticsState(state || {});
}

function aberrate(direction, state, reverse) {
  const n = normalizeDirection(direction);
  const s = prepared(state), axis = s.axis;
  const beta = reverse ? -s.beta : s.beta;
  if (beta === 0) return n;
  const mu = Math.max(-1, Math.min(1,
    n[0] * axis[0] + n[1] * axis[1] + n[2] * axis[2]));
  const denominator = Math.max(1e-12, 1 + beta * mu);
  const parallel = (mu + beta) / denominator;
  const transverse = s.inverseGamma / denominator;
  return normalizeDirection([
    (n[0] - axis[0] * mu) * transverse + axis[0] * parallel,
    (n[1] - axis[1] * mu) * transverse + axis[1] * parallel,
    (n[2] - axis[2] * mu) * transverse + axis[2] * parallel,
  ], n);
}


/** Primary branch of the bounded point-lens map; null outside its domain. */
export function lensForwardDirection(source, axis, thetaE=0){
  return lensImageDirections(source,axis,thetaE).find(i=>i.branch==='primary')?.direction??null;
}

function nonzeroDirection(value){
  const v=components(value);
  return v&&v.some(x=>x!==0)?normalizeDirection(v):null;
}
function lensFrame(direction,axis){
  const mu=Math.max(-1,Math.min(1,direction.reduce((sum,v,i)=>sum+v*axis[i],0)));
  const tangent=direction.map((v,i)=>v-mu*axis[i]),st=Math.hypot(...tangent);
  return {angle:Math.atan2(st,mu),tangent,st};
}
function regularLensAngle(angle){
  return angle>LENS_ANGLE_EPSILON&&angle<Math.PI-LENS_ANGLE_EPSILON;
}
function directionInFrame(axis,frame,angle){
  return normalizeDirection(axis.map((v,i)=>v*Math.cos(angle)+frame.tangent[i]/frame.st*Math.sin(angle)));
}

/** Inverse on the regular image domain only. The sign of b identifies the
 * branch: primary has b>0, secondary b<0 (opposite azimuth).
 * Never clamp the measured angle to a larger number; that changes the map.
 * Return null at unresolved poles, the ring, or outside the image domain.
 */
export function lensInverseDirection(observed,axis,thetaE=0,branch){
  const n=nonzeroDirection(observed);
  if(!n||!Number.isFinite(thetaE)||thetaE<0||
      (branch!==undefined&&branch!=='primary'&&branch!=='secondary'))return null;
  if(thetaE===0)return branch==='secondary'?null:n;
  const k=nonzeroDirection(axis);if(!k)return null;
  const frame=lensFrame(n,k),theta=frame.angle;
  if(!regularLensAngle(theta)||frame.st<=0)return null;
  const b=theta-thetaE*thetaE/theta;
  if(!regularLensAngle(Math.abs(b)))return null;
  if(branch!==undefined&&branch!==(b>0?'primary':'secondary'))return null;
  return directionInFrame(k,frame,b);
}

/** Rest-frame source direction -> apparent camera direction. */
export function forwardDirection(direction, state = IDENTITY_OPTICS) {
  return aberrate(direction, state, false);
}

/** Apparent camera direction -> rest-frame source direction. */
export function inverseDirection(direction, state = IDENTITY_OPTICS) {
  return aberrate(direction, state, true);
}

/** Frequency ratio for the given rest-frame source direction. No RGB shift. */
export function dopplerFactor(direction, state = IDENTITY_OPTICS) {
  const n = normalizeDirection(direction), s = prepared(state);
  const mu = Math.max(-1, Math.min(1,
    n[0] * s.axis[0] + n[1] * s.axis[1] + n[2] * s.axis[2]));
  return (1 + s.beta * mu) / s.inverseGamma;
}

function angles(camera = {}) {
  return [camera.yaw, camera.pitch, camera.roll].map(a => Number.isFinite(a) ? a : 0);
}

/** Rotate a vector only; positions must have the camera position subtracted. */
export function worldToCameraVector(vector, camera = {}) {
  const [x, y, z] = components(vector) || [0, 0, 0];
  const [yaw, pitch, roll] = angles(camera);
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const cr = Math.cos(roll), sr = Math.sin(roll);
  const xx = x * cy - z * sy, zz = x * sy + z * cy;
  const yy = y * cp - zz * sp, depth = y * sp + zz * cp;
  return [xx * cr - yy * sr, xx * sr + yy * cr, depth];
}

/** Exact inverse of worldToCameraVector. */
export function cameraToWorldVector(vector, camera = {}) {
  const [x, y, z] = components(vector) || [0, 0, 0];
  const [yaw, pitch, roll] = angles(camera);
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const cr = Math.cos(roll), sr = Math.sin(roll);
  const xx = x * cr + y * sr, yy = -x * sr + y * cr;
  const wy = yy * cp + z * sp, zz = -yy * sp + z * cp;
  return [xx * cy + zz * sy, wy, -xx * sy + zz * cy];
}

export function cameraBasis(camera = {}) {
  return {
    right: cameraToWorldVector([1, 0, 0], camera),
    up: cameraToWorldVector([0, 1, 0], camera),
    forward: cameraToWorldVector([0, 0, 1], camera),
  };
}

export function focalLength(width, height, lens = 1) {
  if (!(width > 0 && height > 0 && lens > 0) ||
      ![width, height, lens].every(Number.isFinite)) return null;
  const focal=Math.min(width * 0.94, height * 1.03) * lens;
  return Number.isFinite(focal)&&focal>0?focal:null;
}

/** Finite source/lens geometry. lensRadius is the angle for a source at infinity.
 * The thin-lens efficiency D_ls/D_s vanishes continuously at the lens plane.
 * It is a declared angular model, not null-geodesic integration.
 */
export function lensRadiusAtDistance(distance,state=IDENTITY_OPTICS){
  const s=prepared(state);
  if(distance!==Infinity&&(!Number.isFinite(distance)||distance<=0))return null;
  if(!(s.lensRadius>0))return 0;
  if(distance===Infinity)return s.lensRadius;
  if(distance<=s.focusDistance||!Number.isFinite(s.focusDistance))return 0;
  return s.lensRadius*Math.sqrt(Math.max(0,1-s.focusDistance/distance));
}
export function lensImageDirections(source,axis,thetaE=0){
  const n=nonzeroDirection(source);
  if(!n||!Number.isFinite(thetaE)||thetaE<0)return[];
  if(thetaE===0)return[{direction:n,branch:'primary'}];
  const k=nonzeroDirection(axis);if(!k)return[];
  const frame=lensFrame(n,k),b=frame.angle;
  if(!regularLensAngle(b)||frame.st<=0)return[];
  // Stable quadratic roots: the secondary is -r^2/primary, not the
  // subtraction of nearly equal b and sqrt(b^2+4r^2).
  const primary=.5*(b+Math.hypot(b,2*thetaE));
  const secondary=-thetaE*thetaE/primary;
  return [[primary,'primary'],[secondary,'secondary']].flatMap(([theta,branch])=>{
    // Do not wrap a primary beyond pi around the opposite pole. The regular
    // secondary may still exist even where the primary is not representable.
    if(!regularLensAngle(Math.abs(theta)))return[];
    return[{direction:directionInFrame(k,frame,theta),branch}];
  });
}

// Interior display geometry: tan(apparentAngle/2) = exp(bend)*tan(sourceAngle/2).
// This form stays finite at both poles. Reversing sinh(bend) inverts the map.
function skyImage(n, state, inverse=false) {
  if (state.skyBend === 0) return {direction:n, magnification:1};
  const axis=state.skyAxis, [coshMinusOne,sinh]=state.skyWarp;
  const s=inverse?-sinh:sinh;
  const mu=Math.max(-1,Math.min(1,n[0]*axis[0]+n[1]*axis[1]+n[2]*axis[2]));
  const along=coshMinusOne*mu-s;
  return {
    direction: normalizeDirection(n.map((v,i)=>v+along*axis[i])),
    magnification: 1/(1+coshMinusOne-s*mu),
  };
}
/** Project all regular image branches of one stable source.
 * Radial clipping is the default; cameraDepth is explicitly opt-in and uses
 * pre-optical camera Z, not apparent Z. Sky points are directional proxies:
 * retain their geometric distance for projection but use infinity for lensing.
 */
export function projectPointImages(point,camera,width,height,lens=1,state=IDENTITY_OPTICS,
    {near=.8,far=310,clipMode='radial',sourceId='',sourceKind='finite'}={}){
  const p=components(point),position=components(camera),focal=focalLength(width,height,lens);
  if(!p||!position||focal===null||
      !Number.isFinite(near)||near<0||!(far===Infinity||Number.isFinite(far))||far<=near||
      !['radial','cameraDepth'].includes(clipMode)||!['finite','sky'].includes(sourceKind))return[];
  const relative=p.map((v,i)=>v-position[i]),distance=Math.hypot(...relative);
  if(!(distance>0)||!Number.isFinite(distance))return[];
  const local=worldToCameraVector(relative,camera);
  if(!local.every(Number.isFinite))return[];
  const clipDistance=clipMode==='radial'?distance:local[2];
  if(clipDistance<near||clipDistance>far)return[];
  const restDirection=normalizeDirection(local),s=prepared(state);
  const sourceDistance=sourceKind==='sky'?Infinity:distance;
  const apparent=forwardDirection(restDirection,s),radius=lensRadiusAtDistance(sourceDistance,s),doppler=dopplerFactor(restDirection,s);
  return lensImageDirections(apparent,s.lensAxis,radius).flatMap(image=>{
    const {direction:n,magnification}=skyImage(image.direction,s);
    if(n[2]<=1e-9)return [];
    const depth=distance*n[2];
    const x=width*.5+n[0]*focal/n[2],y=height*.5-n[1]*focal/n[2];
    const scale=focal/depth/doppler*magnification;
    if(![x,y,depth,scale].every(Number.isFinite)||!(depth>0))return[];
    return{x,y,depth,distance,sourceDistance,cameraDepth:local[2],doppler,
      scale,branch:image.branch,sourceId,observationId:sourceId+':image:'+image.branch,lensRadius:radius};
  });
}
/** Compatibility: first visible image (primary if present). */
export function projectPoint(...args){return projectPointImages(...args)[0]||null;}

/** A CSS pixel -> rest-frame world sight direction. With an active lens,
 * omission of distance is UNKNOWN, not infinity. Pass a known positive
 * finite distance or explicitly Infinity for a sky source. Null is not a ray.
 * Optional branch validates the inferred branch against observation metadata.
 */
export function worldRayFromPixel(x,y,camera,width,height,lens=1,
    state=IDENTITY_OPTICS,{distance,branch}={}){
  const focal=focalLength(width,height,lens);
  if(focal===null||!Number.isFinite(x)||!Number.isFinite(y))return null;
  const s=prepared(state);
  if(distance===undefined&&s.lensRadius>0)return null;
  const radius=distance===undefined?0:lensRadiusAtDistance(distance,s);
  if(radius===null)return null;
  const v=[(x-width*.5)/focal,(height*.5-y)/focal,1];
  if(!v.every(Number.isFinite))return null;
  const pixelDirection=normalizeDirection(v);
  const unbent=skyImage(pixelDirection,s,true).direction;
  const apparent=lensInverseDirection(unbent,s.lensAxis,radius,branch);
  if(apparent===null)return null;
  return normalizeDirection(cameraToWorldVector(inverseDirection(apparent,s),camera));
}

// Opaque model spheres: the boundary is the cone of tangent rays, not a
// circle centred on the projected centre. The two angular observer maps
// (aberration and sky bend) preserve spherical caps. Point-lens deflection
// is deliberately NOT applied to this foreground occlusion layer; the
// point-source lens model does not define a depth-resolved opaque volume.
const dot3=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
function boostCap(cap,axis,beta){
  if(beta===0)return cap;
  const mu=dot3(cap.normal,axis),g=Math.sqrt((1-beta)*(1+beta));
  const n=cap.normal.map((v,i)=>g*(v-mu*axis[i])+(mu+cap.cos*beta)*axis[i]);
  const length=Math.hypot(...n);
  return {normal:n.map(v=>v/length),cos:Math.max(-1,Math.min(1,(cap.cos+beta*mu)/length)),sin:Math.min(1,g*cap.sin/length)};
}

/** Outside-only sphere observation. Angles are applied before perspective.
 * ellipse is null when the tangent cone crosses the camera plane; use spans.
 * An inside camera belongs to the navigation model, not an exterior disk.
 */
export function projectOpaqueSphere(center,radius,camera,width,height,lens=1,state=IDENTITY_OPTICS){
  const c=components(center),o=components(camera),f=focalLength(width,height,lens);
  if(!c||!o||f===null||!Number.isFinite(radius)||radius<=0)return null;
  const relative=c.map((v,i)=>v-o[i]),distance=Math.hypot(...relative);
  if(!Number.isFinite(distance)||distance<=radius)return null;
  const s=prepared(state),ratio=radius/distance;
  const original={normal:normalizeDirection(worldToCameraVector(relative,camera)),cos:Math.sqrt((1-ratio)*(1+ratio)),sin:ratio};
  const cap=boostCap(boostCap(original,s.axis,s.beta),s.skyAxis,-Math.tanh(s.skyBend));
  const [a,b,z]=cap.normal,h=cap.cos,r=cap.sin,d=(z-r)*(z+r);
  let ellipse=null;
  if(h>0&&z>r&&d>0){
    const e={x:width/2+f*z*a/d,y:height/2-f*z*b/d,major:f*h*r/d,minor:f*r/Math.sqrt(d),rotation:Math.atan2(-b,a)};
    if(Object.values(e).every(Number.isFinite)&&e.major>0&&e.minor>0)ellipse=e;
  }
  return {center:c,radius,distance,camera:{x:o[0],y:o[1],z:o[2],yaw:angles(camera)[0],pitch:angles(camera)[1],roll:angles(camera)[2]},
    width,height,focal:f,lens,cap,ellipse,observer: createOpticsState({beta:s.beta,axis:s.axis,skyAxis:s.skyAxis,skyBend:s.skyBend})};
}

export function sphereContainsPixel(sphere,x,y){
  if(!sphere||!Number.isFinite(x)||!Number.isFinite(y))return false;
  const u=(x-sphere.width/2)/sphere.focal,v=(sphere.height/2-y)/sphere.focal;
  return dot3(sphere.cap.normal,[u,v,1])>=sphere.cap.cos*Math.hypot(u,v,1);
}

/** Exact horizontal intersections of the cap and a CSS-pixel scan line.
 * Keep the UNSQUARED inequality when choosing intervals (including caps
 * larger than a hemisphere). This also handles off-centre grazing views.
 */
export function sphereScreenSpans(sphere,y){
  if(!sphere||!Number.isFinite(y))return [];
  const {width,height,focal,cap}=sphere;
  const [a,b,c]=cap.normal,h=cap.cos,v=(height/2-y)/focal,k=b*v+c;
  const lo=-width/2/focal,hi=width/2/focal;
  const A=a*a-h*h,B=2*a*k,C=k*k-h*h*(1+v*v);
  const roots=[];
  if(h===0){if(a!==0)roots.push(-k/a);}
  else if(Math.abs(A)<1e-14*Math.max(Math.abs(B),Math.abs(C),1e-30)){
    if(B!==0)roots.push(-C/B);
  }else{
    const disc=B*B-4*A*C;
    if(disc>=0){const q=-.5*(B+(B<0?-1:1)*Math.sqrt(disc));if(q!==0)roots.push(q/A,C/q);else roots.push(-B/(2*A));}
  }
  const cuts=[lo,...roots.filter(u=>Number.isFinite(u)&&u>lo&&u<hi).sort((x,z)=>x-z),hi],spans=[];
  for(let i=1;i<cuts.length;i++){
    const l=cuts[i-1],r=cuts[i];if(r<=l)continue;
    const u=(l+r)/2;
    if(a*u+k>=h*Math.hypot(u,v,1))spans.push([width/2+l*focal,width/2+r*focal]);
  }
  return spans;
}

/** First forward surface intersection along an observer ray, in model units.
 * Compare with the SOURCE distance, not the apparent Z or sphere centre.
 */
export function opaqueSphereHit(sphere,x,y){
  if(!sphere||!sphereContainsPixel(sphere,x,y))return null;
  const ray=worldRayFromPixel(x,y,sphere.camera,sphere.width,sphere.height,sphere.lens,sphere.observer);
  if(!ray)return null;
  const c=sphere.center.map((v,i)=>v-[sphere.camera.x,sphere.camera.y,sphere.camera.z][i]);
  const along=dot3(c,ray);
  if(along<=0)return null;
  const cross=[c[1]*ray[2]-c[2]*ray[1],c[2]*ray[0]-c[0]*ray[2],c[0]*ray[1]-c[1]*ray[0]];
  const perp=Math.hypot(...cross),r=sphere.radius;
  if(perp>r*(1+1e-12))return null;
  const half=Math.sqrt(Math.max(0,(r-perp)*(r+perp)));
  const near=(sphere.distance-r)*((sphere.distance+r)/(along+half));
  return Number.isFinite(near)&&near>=0?near:null;
}
export function sphereOccludes(sphere,observation){
  if(!sphere||!observation||!Number.isFinite(observation.distance))return false;
  const hit=opaqueSphereHit(sphere,observation.x,observation.y);
  return hit!==null&&observation.distance>hit;
}

/** Painter ordering for point/line glyphs, not a per-pixel Z-buffer.
 * Positive apparent camera depth comes from the actual projected image.
 * Stable input order breaks ties; invalid/missing projections are omitted.
 */
export function orderProjectedDrawables(entries){
  return entries.filter(e=>Number.isFinite(e.depth)&&e.depth>0).sort((a,b)=>b.depth-a.depth);
}

/**
 * GLSL ES 3.00 equivalents. Include after the shader precision declarations.
 * `soRayFromPixel` accepts TOP-LEFT CSS pixels. For gl_FragCoord use
 * vec2(gl_FragCoord.x / resolution.x, 1. - gl_FragCoord.y / resolution.y)*css.
 * `angles` is vec3(yaw,pitch,roll), identical to garden_live.js.
 */
export const OPTICS_GLSL = `
const float SO_MAX_BETA = 0.999999;
vec3 soUnit(vec3 v) {
  float biggest=max(max(abs(v.x),abs(v.y)),abs(v.z));
  if(!(biggest>0.0))return vec3(0.0,0.0,1.0);
  v/=biggest;
  return v*inversesqrt(dot(v,v));
}

// warp = (cosh(bend)-1, sinh(bend)); the inverse flips only the second term.
// Zero-valued uniforms retain the original projection for older consumers.
vec4 soSkyImage(vec3 n, vec3 axis, vec2 warp) {
  if(warp.y==0.0) return vec4(n,1.0);
  float mu=clamp(dot(n,axis),-1.0,1.0);
  return vec4(soUnit(n+axis*(warp.x*mu-warp.y)),1.0/(1.0+warp.x-warp.y*mu));
}

// A zero vector is an explicit INVALID image/ray sentinel, never a direction.
const float SO_LENS_EPS = ${LENS_ANGLE_EPSILON.toFixed(6)};
const float SO_PI = 3.141592653589793;
bool soRegularLensAngle(float a){return a>SO_LENS_EPS&&a<SO_PI-SO_LENS_EPS;}
float soLensRadiusAtDistance(float distance,float radius,float focus){
  return radius>0.0&&distance>focus?radius*sqrt(max(0.0,1.0-focus/distance)):0.0;
}
vec3 soLensImage(vec3 source,vec3 axis,float r,float branch){
  if(r<=0.0)return branch>.5?vec3(0.0):source;
  vec3 k=soUnit(axis);float mu=clamp(dot(source,k),-1.0,1.0);
  vec3 t=source-mu*k;float st=length(t);float b=atan(st,mu);
  if(!soRegularLensAngle(b)||st<=0.0)return vec3(0.0);
  float primary=.5*(b+sqrt(b*b+4.0*r*r));
  float theta=branch>.5?-r*r/primary:primary;
  if(!soRegularLensAngle(abs(theta)))return vec3(0.0);
  return soUnit(k*cos(theta)+(t/st)*sin(theta));
}
vec3 soLensForward(vec3 source,vec3 axis,float r){return soLensImage(source,axis,r,0.0);}
vec3 soLensInverse(vec3 observed,vec3 axis,float r){
  if(r<=0.0)return observed;
  vec3 k=soUnit(axis);float mu=clamp(dot(observed,k),-1.0,1.0);
  vec3 t=observed-mu*k;float st=length(t);float theta=atan(st,mu);
  if(!soRegularLensAngle(theta)||st<=0.0)return vec3(0.0);
  float b=theta-r*r/theta;
  if(!soRegularLensAngle(abs(b)))return vec3(0.0);
  return soUnit(k*cos(b)+(t/st)*sin(b));
}

vec3 soForwardDirection(vec3 direction,float beta,vec3 velocityAxis) {
  vec3 n=soUnit(direction),axis=soUnit(velocityAxis);
  beta=clamp(beta,-SO_MAX_BETA,SO_MAX_BETA);
  float mu=clamp(dot(n,axis),-1.0,1.0);
  float denominator=max(1e-12,1.0+beta*mu);
  float inverseGamma=sqrt((1.0-beta)*(1.0+beta));
  return soUnit((n-axis*mu)*(inverseGamma/denominator)
    +axis*((mu+beta)/denominator));
}
vec3 soInverseDirection(vec3 direction,float beta,vec3 velocityAxis) {
  return soForwardDirection(direction,-beta,velocityAxis);
}
float soDopplerFactor(vec3 restDirection,float beta,vec3 velocityAxis) {
  beta=clamp(beta,-SO_MAX_BETA,SO_MAX_BETA);
  float mu=clamp(dot(soUnit(restDirection),soUnit(velocityAxis)),-1.0,1.0);
  return (1.0+beta*mu)/sqrt((1.0-beta)*(1.0+beta));
}
vec3 soWorldToCamera(vec3 v,vec3 angles) {
  float cy=cos(angles.x),sy=sin(angles.x);
  float cp=cos(angles.y),sp=sin(angles.y);
  float cr=cos(angles.z),sr=sin(angles.z);
  float xx=v.x*cy-v.z*sy,zz=v.x*sy+v.z*cy;
  float yy=v.y*cp-zz*sp,depth=v.y*sp+zz*cp;
  return vec3(xx*cr-yy*sr,xx*sr+yy*cr,depth);
}
vec3 soCameraToWorld(vec3 v,vec3 angles) {
  float cy=cos(angles.x),sy=sin(angles.x);
  float cp=cos(angles.y),sp=sin(angles.y);
  float cr=cos(angles.z),sr=sin(angles.z);
  float xx=v.x*cr+v.y*sr,yy=-v.x*sr+v.y*cr;
  float wy=yy*cp+v.z*sp,zz=-yy*sp+v.z*cp;
  return vec3(xx*cy+zz*sy,wy,-xx*sy+zz*cy);
}
vec3 soRayFromPixel(vec2 pixel,vec2 cssSize,float lens,vec3 angles,
                    float beta,vec3 velocityAxis) {
  float focal=min(cssSize.x*.94,cssSize.y*1.03)*lens;
  vec3 apparent=soUnit(vec3((pixel.x-cssSize.x*.5)/focal,
                          (cssSize.y*.5-pixel.y)/focal,1.0));
  return soUnit(soCameraToWorld(soInverseDirection(apparent,beta,velocityAxis),angles));
}
`;
