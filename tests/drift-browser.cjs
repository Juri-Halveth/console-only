// Run against the packaged flight entrance, including its HTTP asset allowlist.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { createInterface } = require('node:readline');
const { chromium } = require(process.env.HALVETH_PLAYWRIGHT || 'playwright');

const root = path.resolve(__dirname, '..');
const output = path.resolve(process.env.HALVETH_TEST_OUTPUT || path.join(root, 'evidence/review'));
const kinds = ['sun-amber', 'sun-blue', 'planet-ring', 'planet-rust', 'planet-tide', 'astronaut', 'burger'];

async function startFlight() {
  const server = spawn(process.env.PYTHON || 'python', ['-B', 'src/garden.py', 'flugtor'], {
    cwd: root, env: { ...process.env, CONSOLE_ZERO_NO_BROWSER: '1', PYTHONIOENCODING: 'utf-8' },
    stdio: ['ignore', 'pipe', 'inherit'],
  });
  const lines = createInterface({ input: server.stdout });
  try {
    const url = await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => reject(new Error('Flight server startup timed out')), 10000);
      server.once('error', err => { clearTimeout(timeout); reject(err); });
      server.once('exit', code => { clearTimeout(timeout); reject(new Error('Flight server exited: ' + code)); });
      lines.on('line', line => {
        const m = line.match(/http:\/\/127\.0\.0\.1:\d+\/#horizon/);
        if (m) { clearTimeout(timeout); resolve(m[0]); }
      });
    });
    return { url, server };
  } catch (err) {
    server.kill();
    throw err;
  } finally {
    lines.close();
  }
}

async function portraitStatistics(page) {
  return page.evaluate(async kinds => {
    const { createCelestialSurface } = await import('./drift_celestial.mjs');
    const { paintTraveler } = await import('./drift_art.mjs');
    const records = {};
    for (const kind of kinds) {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 128;
      const c = canvas.getContext('2d');
      c.translate(64,64);
      c.scale(64,64);
      if (kind === 'astronaut' || kind === 'burger') paintTraveler(c, kind);
      else c.drawImage(createCelestialSurface(document, kind), -1, -1, 2, 2);
      const pixels = c.getImageData(0, 0, 128, 128).data;
      let area = 0, cyan = 0, warm = 0, emission = 0, centralFlux = 0;
      for (let i = 0; i < pixels.length; i += 4) {
        const [r, g, b, a] = pixels.subarray(i, i + 4);
        if (a < 8) continue;
        const pixel = i >> 2, d = Math.hypot((pixel % 128 - 63.5) / 64, ((pixel >> 7) - 63.5) / 64);
        area++;
        if (b > r * 1.15) cyan++;
        if (r > b * 1.2) warm++;
        const luma = (.2126*r + .7152*g + .0722*b) * a / 255;
        if (d > .8) emission += luma;
        if (d < .22) centralFlux += luma;
      }
      records[kind] = { area, cyan, warm, outerFlux: Math.round(emission), centralFlux: Math.round(centralFlux) };
    }
    return records;
  }, kinds);
}

async function openGate(page, url, touch) {
  await page.goto(url);
  if (touch) {
    await page.locator('html[data-ship-mode] #shipStart').tap();
    await page.locator('html[data-ship-started] #shipThrottle').waitFor();
  } else {
    await page.locator('.airlock-trigger').click();
    await page.locator('.airlock-skip').click();
    await page.waitForFunction(() => document.activeElement.id === 'world' && !document.querySelector('#airlock').open);
  }
  await page.waitForFunction(() => window.__korridotProbe.spaceflight().skyBend > .1);
}

async function observe(page) {
  return page.evaluate(() => {
    const p = window.__korridotProbe;
    const { camera, skyBend, interior } = p.spaceflight();
    const r = document.querySelector('#world').getBoundingClientRect();
    const entries = p.drift();
    return { viewport: { width: r.width, height: r.height }, camera, skyBend, shell: interior?.shell,
      canvasDraws: window.objectDraws,
      entries: entries.filter(e => e.x >= 0 && e.x < r.width && e.y >= 0 && e.y < r.height) };
  });
}

async function capture(page, label) {
  const result = await observe(page);
  assert.ok(result.entries.length, 'expected a visible body in ' + label);
  const limit = Math.min(result.viewport.width, result.viewport.height) * .07 + .2;
  assert.ok(result.entries.every(e => e.radiusPx > 0 && e.radiusPx <= limit), 'size bound in ' + label);
  await page.locator('.stage').screenshot({ path: path.join(output, 'DRIFT_' + label + '.png') });
  return result;
}

async function mobileFlightGestures(page) {
  const session = await page.context().newCDPSession(page);
  try {
    const canvas = page.locator('#world');
    await canvas.scrollIntoViewIfNeeded();
    await canvas.focus();
    const box = await canvas.boundingBox();
    const x = Math.round(box.x + box.width / 2), y = Math.round(box.y + box.height / 2);
    const point = (id, dx, dy = 0) => ({ id, x: x + dx, y: y + dy });
    const touch = (type, ...touchPoints) => session.send('Input.dispatchTouchEvent', { type, touchPoints });
    const camera = () => page.evaluate(() => window.__korridotProbe.spaceflight().camera);
    const throttle = page.locator('#shipThrottle');
    const results = {};
    const initial = await camera();
    assert.ok(Number(await throttle.inputValue()) > 0 && Number(await throttle.inputValue()) < 30);
    await page.waitForFunction(z => window.__korridotProbe.spaceflight().camera.z > z + .1, initial.z);
    const slowSpeed = await page.evaluate(() => Math.hypot(...Object.values(window.__korridotProbe.spaceflight().velocity)));
    assert.ok(slowSpeed > 0 && slowSpeed < 4, 'Start should fly slowly');
    await throttle.press('End');
    await page.waitForFunction(() => window.__korridotProbe.spaceflight().interior !== null);
    const inside = await camera();
    await throttle.press('Home');
    await page.waitForFunction(z => {
      const { interior, camera } = window.__korridotProbe.spaceflight();
      return !interior && camera.z < z - 1;
    }, inside.z);
    const outside = await camera();
    assert.equal(outside.yaw, inside.yaw);
    assert.equal(outside.pitch, inside.pitch);
    results.reverse = { slowSpeed, interiorZ: inside.z, exteriorZ: outside.z };

    // Tap the native range's center then step to its exact neutral detent.
    const slider = await throttle.boundingBox();
    await page.touchscreen.tap(slider.x + slider.width / 2, slider.y + slider.height / 2);
    const nearZero = Number(await throttle.inputValue());
    assert.ok(Math.abs(nearZero) <= 5, 'middle of throttle should be neutral');
    const increment = await throttle.evaluate(el => Number(el.step) || 1);
    for (let i = 0; i < Math.ceil(Math.abs(nearZero) / increment); i++)
      await throttle.press(nearZero > 0 ? 'ArrowLeft' : 'ArrowRight');
    assert.equal(Number(await throttle.inputValue()), 0);
    await page.waitForFunction(() => Math.hypot(...Object.values(window.__korridotProbe.spaceflight().velocity)) < .001);
    const stopped = await camera();
    await touch('touchStart', point(1, -36), point(2, 36));
    for (const halfSpan of [52, 70, 82, 55, 36]) {
      await touch('touchMove', point(1, -halfSpan), point(2, halfSpan));
      const at = await camera();
      assert.ok(Math.hypot(at.x - stopped.x, at.y - stopped.y, at.z - stopped.z) < .01, 'pinch moved the ship');
    }
    await touch('touchEnd');
    assert.equal(Number(await throttle.inputValue()), 0);
    await touch('touchStart', point(1, -48));
    await touch('touchMove', point(1, 42, 22));
    await page.waitForFunction(yaw => Math.abs(window.__korridotProbe.spaceflight().camera.yaw - yaw) > .02, stopped.yaw);
    await touch('touchEnd');
    results.steering = { initialYaw: stopped.yaw, turnedYaw: (await camera()).yaw };
    results.viewportScale = await page.evaluate(() => window.visualViewport.scale);
    assert.equal(results.viewportScale, 1, 'the browser zoomed the page during flight');
    return results;
  } finally {
    await session.detach();
  }
}

async function main() {
  await fs.mkdir(output, { recursive: true });
  const { url, server } = await startFlight();
  let browser;
  try {
    browser = await chromium.launch({ executablePath: process.env.HALVETH_BROWSER || undefined, headless: true });
    const report = { browser: browser.version(), launch: 'garden flugtor', frames: {}, pageErrors: [] };
    for (const touch of [false, true]) {
      const page = await browser.newPage({
        viewport: touch ? { width: 390, height: 844 } : { width: 1280, height: 860 }, deviceScaleFactor: 1,
        hasTouch: touch, isMobile: touch, reducedMotion: 'reduce',
      });
      // Observe actual paint calls at the world canvas, independent of its geometry probe.
      await page.addInitScript(() => {
        window.objectDraws = 0;
        const original = CanvasRenderingContext2D.prototype.drawImage;
        CanvasRenderingContext2D.prototype.drawImage = function(image, ...args) {
          if (this.canvas.id === 'world' && args.length === 4 &&
              args[0] === -1 && args[1] === -1 && args[2] === 2 && args[3] === 2) {
            window.objectDraws++;
          }
          return original.call(this, image, ...args);
        };
      });
      page.on('pageerror', err => report.pageErrors.push(err.message));
      await openGate(page, url, touch);
      await page.waitForFunction(() => window.__korridotProbe.drift?.().some(e => e.branch === 'secondary'));
      await page.waitForFunction(() => window.__korridotProbe.spaceflight().skyBend > .34);
      const key = touch ? 'MOBIL' : 'ANFLUG';
      report.frames[key] = await capture(page, key);
      assert.ok(report.frames[key].canvasDraws >= report.frames[key].entries.length);
      if (!touch) {
        report.portraits = await portraitStatistics(page);
        for (const r of Object.values(report.portraits)) assert.ok(r.area > 50 && r.area < 128*128);
        assert.ok(report.portraits['sun-blue'].cyan > report.portraits['sun-blue'].warm);
        assert.ok(report.portraits['sun-amber'].warm > report.portraits['sun-amber'].cyan);
        const core = id => report.portraits[id].centralFlux;
        assert.ok(Math.min(core('sun-amber'), core('sun-blue')) >
          Math.max(...kinds.filter(k => !k.startsWith('sun-')).map(core)));

        // Toggle the actual background renderer twice in one browser task: same camera, same model time.
        report.rendererSwitch = await page.evaluate(() => {
          const p = window.__korridotProbe, button = document.querySelector('#cosmosToggle');
          const renderer = () => document.querySelector('#cosmos').style.visibility === 'visible' ? 'GPU' : 'CPU';
          const phase1 = renderer(), before = JSON.stringify(p.drift());
          button.click();
          const phase2 = renderer(), sameWithoutGpu = JSON.stringify(p.drift()) === before;
          button.click();
          return { before: phase1, switched: phase2, restored: renderer(), sameWithoutGpu,
            sameAfterRestore: JSON.stringify(p.drift()) === before, hadGpu: p.cosmos().ready };
        });
        assert.ok(report.rendererSwitch.sameWithoutGpu && report.rendererSwitch.sameAfterRestore);
        assert.equal(report.rendererSwitch.switched, 'CPU');
        if (report.rendererSwitch.hadGpu) {
          assert.equal(report.rendererSwitch.before, 'GPU');
          assert.equal(report.rendererSwitch.restored, 'GPU');
        }
        await page.keyboard.down('w');
        try {
          await page.waitForFunction(() => window.__korridotProbe.spaceflight().interior !== null);
        } finally { await page.keyboard.up('w'); }
        report.frames.HORIZONT = await capture(page, 'HORIZONT');
        const previous = await page.evaluate(() => window.__korridotProbe.snapshot().yaw);
        await page.keyboard.down('ArrowRight');
        try {
          await page.waitForFunction(yaw => Math.abs(window.__korridotProbe.snapshot().yaw - yaw) > .25, previous);
        } finally { await page.keyboard.up('ArrowRight'); }
        report.afterTurn = await observe(page);
        const turned = report.afterTurn.camera.yaw;
        assert.ok(Math.abs(turned - report.frames.HORIZONT.camera.yaw) > .1);
        await page.keyboard.press('Home');
        await page.waitForFunction(() => window.__korridotProbe.snapshot().z === 0 && !window.__korridotProbe.spaceflight().interior);
      } else {
        report.mobileGestures = await mobileFlightGestures(page);
        const research = new URL('?modell=doppelacht', url);
        await page.goto(research.href);
        await page.waitForFunction(() => window.__korridotProbe?.simulation().mode === 'doppelacht');
        assert.deepEqual(await page.evaluate(() => window.__korridotProbe.drift()), []);
      }
      await page.close();
    }
    assert.deepEqual(report.pageErrors, []);
    await fs.writeFile(path.join(output, 'DRIFT_BROWSER.json'), JSON.stringify(report, null, 2) + '\n');
    console.log('PASS desktop/mobile approach, interior, camera turn, Home, body palettes');
  } finally {
    await browser?.close();
    server.kill();
  }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
