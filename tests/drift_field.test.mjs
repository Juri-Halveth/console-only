import test from 'node:test';
import assert from 'node:assert/strict';
import { driftObjects, projectDrift } from '../src/drift_field.mjs';
import { createOpticsState, projectPointImages } from '../src/space_optics.mjs';

const camera = { x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 0 };
const viewport = { camera, width: 900, height: 640, zoom: 1 };
const center = [0, 0, 24];
const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, `${a} vs ${b}`);

test('seven stable world sources float independently of the camera and viewport', () => {
  const first = driftObjects(center, 0);
  assert.deepEqual(first, driftObjects(center, 0));
  assert.deepEqual(new Set(first.map(s => s.kind)), new Set([
    'sun-amber', 'sun-blue', 'planet-ring', 'planet-rust', 'planet-tide', 'astronaut', 'burger',
  ]));
  assert.equal(new Set(first.map(s => s.id)).size, first.length);
  const later = driftObjects(center, 6);
  const movedCenter = driftObjects([20, -3, 34], 0);
  for (const s of first) {
    assert.ok(s.radius > 0 && Number.isFinite(s.angle));
    const t = later.find(o => o.id === s.id), shifted = movedCenter.find(o => o.id === s.id);
    assert.ok(Math.hypot(...s.position.map((v, i) => t.position[i] - v)) > 0);
    for (const [i, delta] of [20, -3, 10].entries()) near(shifted.position[i] - s.position[i], delta);
  }
});

test('foreground and background appearances follow the existing finite-distance lens', () => {
  const optics = createOpticsState({ lensRadius: 0.16, focusDistance: 22 });
  const base = driftObjects(center, 0).find(s => s.kind === 'burger');
  const front = { ...base, position: [1.8, 0.6, 12], radius: 0.6 };
  const back = { ...base, position: [2.8, 0.6, 38], radius: 0.6 };
  for (const [body, branches] of [[front, ['primary']], [back, ['primary', 'secondary']]]) {
    const entries = projectDrift([body], { ...viewport, optics });
    const reference = projectPointImages(body.position, camera, viewport.width, viewport.height, 1, optics);
    assert.deepEqual(entries.map(i => i.branch).sort(), branches);
    for (const image of entries) {
      assert.equal(image.id, body.id);
      assert.equal(image.kind, 'burger');
      const expected = reference.find(r => r.branch === image.branch);
      near(image.x, expected.x);
      near(image.y, expected.y);
      assert.ok(image.opacity > 0 && image.opacity <= 1);
      assert.ok(image.radiusPx > 0 && image.radiusPx <= Math.min(viewport.width, viewport.height) * .07 + 1e-6);
    }
    if (entries.length === 2) {
      const orientation = e => Math.sign(e.xx * e.yy - e.xy * e.yx);
      assert.equal(orientation(entries[0]) * orientation(entries[1]), -1, 'opposite image parity');
    }
  }
});

test('nearby bodies respect the screen-size limit on desktop and a phone; flight can pass through their center', () => {
  const base = driftObjects(center, 0).find(s => s.kind === 'astronaut');
  const closeBody = { ...base, position: [0, 0, 3], radius: .8 };
  for (const [width, height] of [[1280, 680], [390, 500]]) {
    const options = { ...viewport, width, height, optics: createOpticsState() };
    const [image] = projectDrift([closeBody], options);
    near(image.radiusPx, .07 * Math.min(width, height));
    const singularValue = .5 * (Math.hypot(image.xx + image.yy, image.xy - image.yx)
      + Math.hypot(image.xx - image.yy, image.xy + image.yx));
    near(singularValue, image.radiusPx);
    assert.deepEqual(projectDrift([{ ...closeBody, position: [0, 0, 0] }], options), []);
  }
});
