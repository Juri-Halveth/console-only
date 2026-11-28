import {projectPointImages} from './space_optics.mjs';
import {createCelestialSurface} from './drift_celestial.mjs';
import {paintTraveler} from './drift_art.mjs';

// Offsets and radii use the same model units as the flight camera. Time is
// simulation seconds. Small closed excursions keep the approach discoverable.
const field = [
  {kind:'sun-amber',   offset:[-8.1, 5.4, 24], radius:2.6,  drift:.38, tilt:0,    spin:.009},
  {kind:'sun-blue',    offset:[10.2,-6.5, 31], radius:2.0,  drift:.72, tilt:.20,  spin:-.013},
  {kind:'planet-ring', offset:[ 8.0, 3.9, 16], radius:1.65, drift:.47, tilt:-.19, spin:.012},
  {kind:'planet-tide', offset:[-5.6,-3.5,  6], radius:.84,  drift:.36, tilt:.21,  spin:-.011},
  {kind:'planet-rust', offset:[ 4.8, 2.4, -6], radius:.53,  drift:.18, tilt:.31,  spin:.017},
  {kind:'burger',      offset:[-2.8, 0.5, 11], radius:.91,  drift:.30, tilt:-.22, spin:.055},
  {kind:'astronaut',   offset:[ 2.0,-1.5,  6], radius:.85,  drift:.34, tilt:.29,  spin:-.042},
];

export function driftObjects(center, seconds) {
  return field.map(({kind, offset, radius, drift, tilt, spin}, i) => {
    const t = seconds * (.065 + i * .005) + i * 1.83;
    return {
      id:'flight:'+kind, kind, radius, angle:tilt + spin * seconds,
      position:[center[0]+offset[0]+drift*Math.cos(t),
        center[1]+offset[1]+drift*.72*Math.sin(t),
        center[2]+offset[2]+drift*.52*Math.sin(t*.73+i)],
    };
  });
}

// Project a small extended source. The local derivatives of the EXISTING lens
// map supply the image's scale, shear and parity. A secondary image on the
// opposite side therefore also reverses the burger's layers / astronaut's pose.
export function projectDrift(objects, {camera, width, height, zoom, optics}) {
  const entries = [];
  const extentLimit = .07 * Math.min(width, height);
  for (const object of objects) {
    const {position, radius, id, kind, angle} = object;
    const dx = position[0]-camera.x, dy = position[1]-camera.y, dz = position[2]-camera.z;
    const distance = Math.hypot(dx, dy, dz);
    if (distance <= radius || distance > 500) continue;
    const h = Math.hypot(dx, dz);
    const right = h > 1e-8 ? [dz/h, 0, -dx/h] : [1,0,0];
    const down = [-dy*right[2]/distance, (dx*right[2]-dz*right[0])/distance, dy*right[0]/distance];
    const step = Math.min(radius*.12, distance*.0008);
    const project = p => projectPointImages(p, camera, width, height, zoom, optics, {near:.05, far:Infinity, sourceId:id});
    const images = project(position);
    if (!images.length) continue;
    const offsetImage = axis => project(position.map((v,i)=>v+step*axis[i]));
    const horizontal = offsetImage(right), vertical = offsetImage(down);
    for (const p of images) {
      const xSample = horizontal.find(v=>v.branch===p.branch);
      const ySample = vertical.find(v=>v.branch===p.branch);
      if (!xSample || !ySample) continue;
      const scale = radius/step;
      let xx = (xSample.x-p.x)*scale, xy = (xSample.y-p.y)*scale;
      let yx = (ySample.x-p.x)*scale, yy = (ySample.y-p.y)*scale;
      // Largest singular value: includes tangential stretch of a lensed image.
      const major = .5*(Math.hypot(xx+yy, xy-yx)+Math.hypot(xx-yy, xy+yx));
      if (!Number.isFinite(major) || major < .35) continue;
      const radiusPx = Math.min(extentLimit, major);
      if (p.x+radiusPx < 0 || p.y+radiusPx < 0 || p.x-radiusPx > width || p.y-radiusPx > height) continue;
      const clamp = radiusPx/major;
      xx *= clamp; xy *= clamp; yx *= clamp; yy *= clamp;
      entries.push({id, kind, branch:p.branch, x:p.x, y:p.y, xx, xy, yx, yy, radiusPx,
        distance, angle, opacity:Math.min(1, major/.95, (distance-radius)/(radius*.3))});
    }
  }
  return entries.sort((a,b)=>b.distance-a.distance);
}

// Reuse the painted surfaces across flight frames and both optical branches.
// Transparent texels leave the original coloured star field visible.
export function createDriftPainter(doc) {
  const surfaces = new Map();
  return (ctx, entries) => {
    for (const e of entries) {
      if (!surfaces.has(e.kind)) {
        if (e.kind==='burger' || e.kind==='astronaut') {
          const sprite = doc.createElement('canvas');
          sprite.width = sprite.height = 256;
          const ink = sprite.getContext('2d');
          ink.setTransform(128,0,0,128,128,128);
          paintTraveler(ink, e.kind);
          surfaces.set(e.kind, sprite);
        } else {
          surfaces.set(e.kind, createCelestialSurface(doc, e.kind));
        }
      }
      ctx.save();
      ctx.globalAlpha = e.opacity;
      ctx.transform(e.xx,e.xy,e.yx,e.yy,e.x,e.y);
      ctx.rotate(e.angle);
      ctx.drawImage(surfaces.get(e.kind), -1, -1, 2, 2);
      ctx.restore();
    }
  };
}
