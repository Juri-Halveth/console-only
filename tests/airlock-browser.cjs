// Exercise the unmodified Pages build with real browser input and animation clocks.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require(process.env.HALVETH_PLAYWRIGHT || 'playwright');

const site = path.resolve(__dirname, '../docs');
const output = path.resolve(process.env.HALVETH_TEST_OUTPUT || path.join(__dirname, '../evidence/review'));
const message = 'FLIEGEN SIE NICHT IN DAS SCHWARZE LOCH; SONST KOMMEN SIE NICHT MEHR RAUS HAHA';
const types = { '.html': 'text/html; charset=utf-8', '.mjs': 'text/javascript', '.js': 'text/javascript',
  '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.json': 'application/json' };

async function serve(req, res) {
  const pathname = new URL(req.url, 'http://localhost').pathname;
  if (!pathname.startsWith('/console-only/')) return res.writeHead(404).end();
  const file = path.resolve(site, pathname.slice('/console-only/'.length) || 'index.html');
  if (!file.startsWith(site + path.sep)) return res.writeHead(404).end();
  try {
    const body = await fs.readFile(file);
    res.writeHead(200, { 'Content-Type': types[path.extname(file)] || 'application/octet-stream' }).end(body);
  } catch {
    res.writeHead(404).end();
  }
}

// Copy visible text on DOM changes, including the last few letters as they vanish.
// This observer neither advances the clock nor sets the simulation state.
async function observeGate(page) {
  await page.evaluate(() => {
    const dialog = document.querySelector('#airlock');
    const line = dialog.querySelector('.airlock-message');
    const states = { phases: [], lines: [], coveredWorldDraws: 0 };
    const ctx = document.querySelector('#world').getContext('2d');
    const setTransform = ctx.setTransform;
    ctx.setTransform = function (...args) {
      if (dialog.open) states.coveredWorldDraws++;
      return setTransform.apply(this, args);
    };
    function record() {
      if (states.phases.at(-1) !== dialog.dataset.phase) states.phases.push(dialog.dataset.phase);
      if (states.lines.at(-1) !== line.textContent) states.lines.push(line.textContent);
    }
    record();
    new MutationObserver(record).observe(dialog, { attributes: true, attributeFilter: ['data-phase'],
      characterData: true, childList: true, subtree: true });
    window.airlockTestTrace = states;
  });
}

async function assertRedKey(page, button) {
  const bytes = await button.screenshot();
  const redPixels = await page.evaluate(async encoded => {
    const binary = Uint8Array.from(atob(encoded), ch => ch.charCodeAt(0));
    const image = await createImageBitmap(new Blob([binary], { type: 'image/png' }));
    const canvas = document.createElement('canvas');
    canvas.width = image.width;
    canvas.height = image.height;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(image, 0, 0);
    image.close();
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    let red = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i] > 95 && pixels[i] > pixels[i + 1] * 1.6 && pixels[i] > pixels[i + 2] * 1.35) red++;
    }
    return red;
  }, bytes.toString('base64'));
  assert.ok(redPixels >= 32, 'the rendered trigger must visibly contain red');
  return redPixels;
}

async function shutters(page) {
  return page.evaluate(() => ['left', 'right'].map(side => {
    const box = document.querySelector('.airlock-shutter--' + side).getBoundingClientRect();
    return box.left + box.width / 2;
  }));
}

async function expectFlightFocus(page) {
  await page.locator('#airlock').waitFor({ state: 'hidden' });
  await page.waitForFunction(() => document.activeElement?.id === 'world');
}

async function checkFundingRedraws(page) {
  const world = page.locator('#world');
  const slider = page.locator('#timeSlider');
  await world.scrollIntoViewIfNeeded();
  await world.evaluate(canvas => {
    const ctx = canvas.getContext('2d');
    let textDraws = 0;
    const fillText = ctx.fillText;
    ctx.fillText = function (...args) {
      textDraws++;
      return fillText.apply(this, args);
    };
    // Measure visible drawing independently of the application's FPS and status labels.
    window.gg24Drawing = {
      count: () => textDraws,
      waitFrames: async n => {
        for (let i = 0; i < n; i++) await new Promise(resolve => requestAnimationFrame(resolve));
      },
    };
  });
  await page.waitForFunction(() => window.gg24Drawing.count() > 0);
  const burst = await slider.evaluate(input => {
    const before = window.gg24Drawing.count();
    for (const value of ['1', '3', '2']) {
      input.value = value;
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }
    return { draws: window.gg24Drawing.count() - before, selected: window.__korridotProbe.snapshot().selected };
  });
  assert.equal(burst.draws, 0, 'scrubbing must not paint the canvas within input handlers');
  assert.equal(burst.selected, 'gg24-1');
  assert.equal(await page.locator('#detail h3').textContent(), await page.locator('[data-key="gg24-1"] strong').textContent());

  await slider.scrollIntoViewIfNeeded();
  await page.waitForFunction(() => document.querySelector('#world').getBoundingClientRect().bottom <= 0);
  // Give IntersectionObserver a rendering opportunity before starting the count.
  await page.evaluate(() => window.gg24Drawing.waitFrames(3));
  const offscreenStart = await page.evaluate(() => window.gg24Drawing.count());
  await slider.press('ArrowRight');
  assert.equal(await slider.inputValue(), '3');
  assert.equal(await page.evaluate(() => window.__korridotProbe.snapshot().selected), 'gg24-2');
  assert.equal(await page.locator('#detail h3').textContent(), await page.locator('[data-key="gg24-2"] strong').textContent());
  await page.evaluate(() => window.gg24Drawing.waitFrames(5));
  assert.equal(await page.evaluate(() => window.gg24Drawing.count()), offscreenStart, 'offscreen workshop drew the GG24 scene');

  await world.scrollIntoViewIfNeeded();
  await page.waitForFunction(count => window.gg24Drawing.count() > count, offscreenStart);
}

async function main() {
  const server = http.createServer(serve);
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  const result = { pagesBuild: 'docs/', checks: [] };
  let browser;
  try {
    await fs.mkdir(output, { recursive: true });
    browser = await chromium.launch({ headless: true, executablePath: process.env.HALVETH_BROWSER || undefined });
    result.browser = browser.version();
    async function check(name, location, options, run) {
      const page = await browser.newPage(options);
      await page.addInitScript(() => {
        window.airlockAudio = {available:typeof window.AudioContext === 'function', prepared:[], resumed:[]};
        if (window.airlockAudio.available) {
          window.AudioContext = class extends window.AudioContext {
            constructor(...options) {
              super(...options);
              window.airlockAudio.prepared.push(document.querySelector('#airlock').dataset.phase);
            }
            resume() {
              window.airlockAudio.resumed.push(document.querySelector('#airlock').dataset.phase);
              return super.resume();
            }
          };
        }
        const getContext = HTMLCanvasElement.prototype.getContext;
        window.flightGpuRequests = [];
        HTMLCanvasElement.prototype.getContext = function(type, ...options) {
          if (this.id === 'cosmos' && type === 'webgl2') {
            window.flightGpuRequests.push({covered: document.querySelector('#airlock')?.open === true});
          }
          return getContext.call(this, type, ...options);
        };
      });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
      try {
        await page.goto(origin + '/console-only/' + location);
        await page.waitForFunction(() => window.__korridotProbe?.spaceflight().opticsReady);
        const metrics = await run(page);
        assert.deepEqual(errors, []);
        result.checks.push({ name, passed: true, ...metrics });
        console.log('PASS ' + name);
      } catch (error) {
        result.checks.push({ name, passed: false, error: error.message, pageErrors: errors });
        throw error;
      } finally {
        await page.close();
      }
    }

    await check('Material-Direktlink, Tür, Text, freier Flug und Home', '?modell=material', { viewport: { width: 1100, height: 750 } }, async page => {
      const gate = page.locator('#airlock');
      assert.equal(await gate.isVisible(), false);
      assert.equal(await page.evaluate(() => window.__korridotProbe.simulation().mode), 'material');
      await page.locator('#horizon').click();
      await gate.waitFor();
      assert.equal(await gate.getAttribute('data-phase'), 'closed');
      await observeGate(page);
      const trigger = gate.locator('.airlock-trigger');
      const redPixels = await assertRedKey(page, trigger);
      await page.screenshot({ path: path.join(output, 'FLUGTOR_SCHLEUSE.png') });
      const shut = await shutters(page);
      await trigger.focus();
      await page.keyboard.press('Enter');
      await page.waitForFunction(expected => document.querySelector('#airlock .airlock-message').textContent === expected, message);
      const opened = await shutters(page);
      assert.equal(await page.evaluate(() => window.airlockTestTrace.coveredWorldDraws), 0,
        'the covered flight canvas should stay idle during opening and typing');
      assert.ok(opened[0] < shut[0] - 10 && opened[1] > shut[1] + 10, 'both door halves must visibly move apart');
      await page.screenshot({ path: path.join(output, 'FLUGTOR_WARNUNG.png') });
      await expectFlightFocus(page);
      await page.waitForFunction(() => window.flightGpuRequests.length > 0);
      assert.equal(await page.evaluate(() => window.flightGpuRequests.some(request => request.covered)), false,
        'GPU initialization should finish before the dialog takes focus');
      const { phases, lines } = await page.evaluate(() => window.airlockTestTrace);
      assert.deepEqual(phases, ['closed', 'opening', 'typing', 'holding', 'erasing', 'done']);
      assert.equal(lines[0], '');
      assert.equal(lines.at(-1), '');
      assert.ok(lines.every(line => message.startsWith(line)), 'visible text stays an exact prefix');
      const full = lines.indexOf(message);
      assert.equal(full, message.length, 'every character must be typed');
      assert.equal(lines.length - 1 - full, message.length, 'every character must be erased');
      assert.ok(lines.slice(1, full + 1).every((line, i) => line.length > lines[i].length));
      assert.ok(lines.slice(full + 1).every((line, i) => line.length < lines[full + i].length));

      // Let the horizon control align the camera, then fly across the actual boundary.
      await page.waitForFunction(() => window.__korridotProbe.spaceflight().skyBend > 0);
      await page.keyboard.down('w');
      try {
        await page.waitForFunction(() => window.__korridotProbe.spaceflight().interior !== null);
      } finally {
        await page.keyboard.up('w');
      }
      const interior = await page.evaluate(() => {
        const { interior, skyBend } = window.__korridotProbe.spaceflight();
        return { shell: interior.shell, skyBend };
      });
      await page.screenshot({ path: path.join(output, 'FLUGTOR_RAUMFLUG.png') });
      await page.keyboard.press('Home');
      await page.waitForFunction(() => !window.__korridotProbe.spaceflight().interior && window.__korridotProbe.snapshot().z === 0);
      const position = await page.evaluate(() => window.__korridotProbe.snapshot().x);
      await page.keyboard.down('d');
      try {
        await page.waitForFunction(start => Math.abs(window.__korridotProbe.snapshot().x - start) > 2, position);
      } finally {
        await page.keyboard.up('d');
      }
      const displaced = await page.evaluate(() => window.__korridotProbe.snapshot().x);
      await page.keyboard.press('Home');
      await page.waitForFunction(() => {
        const { x, y, z } = window.__korridotProbe.snapshot();
        return x === 0 && y === 0 && z === 0 && !window.__korridotProbe.spaceflight().interior;
      });
      return { redPixels, phases, typedPrefixes: full, erasedPrefixes: lines.length - 1 - full,
        shutterCenters: { shut, opened }, interior, xAfterThrust: displaced };
    });

    // Hold the real script, without delaying the app or assuming a network speed.
    for (const javaScriptEnabled of [true, false]) {
      const page = await browser.newPage({ javaScriptEnabled });
      let resume;
      const held = new Promise(resolve => { resume = resolve; });
      const name = javaScriptEnabled ? 'Barriere vor dem Szenenskript' : 'Eingang ohne JavaScript';
      try {
        await page.route('**/*', async route => {
          const url = new URL(route.request().url());
          if (url.origin !== origin) return route.abort();
          if (url.pathname.endsWith('/preview.js')) await held;
          await route.continue();
        });
        if (javaScriptEnabled) await page.addInitScript(() => {
          const samples = window.gateSamples = [];
          function sample() {
            const shell = document.querySelector('.shell');
            if (shell && document.documentElement.dataset.room !== 'visible') {
              const style = getComputedStyle(shell);
              samples.push(shell.inert && style.opacity === '0' && style.visibility === 'hidden');
            }
            requestAnimationFrame(sample);
          }
          requestAnimationFrame(sample);
        });
        await page.goto(origin + '/console-only/', {waitUntil:'commit'});
        await page.locator('#roomStartupReload').waitFor();
        await page.locator('.shell').waitFor({state:'attached'});
        assert.equal(await page.locator('.shell').isVisible(), false);
        if (javaScriptEnabled) {
          await page.waitForFunction(() => window.gateSamples.length >= 8);
          resume();
          await page.locator('#airlock[open]').waitFor();
          assert.ok(await page.evaluate(() => window.gateSamples.every(Boolean)));
          await page.keyboard.press('Escape');
          await page.locator('html[data-room="visible"] .shell:not([inert])').waitFor();
        } else {
          assert.ok(await page.locator('#roomStartup noscript').isVisible());
        }
        result.checks.push({ name, passed:true });
        console.log('PASS ' + name);
      } finally {
        resume();
        await page.close();
      }
    }

    await check('Kaltstart auf der öffentlichen Startseite', '', {viewport: {width: 1440, height: 900}}, async page => {
      const gate = page.locator('#airlock');
      await page.waitForFunction(() => !window.airlockAudio.available || window.airlockAudio.prepared.length > 0);
      assert.deepEqual(await page.evaluate(() => window.airlockAudio.resumed), []);
      await gate.locator('.airlock-trigger').click();
      await page.waitForFunction(() => document.querySelector('#airlock').dataset.phase === 'holding');
      assert.ok(await page.evaluate(() => window.__korridotProbe.simulation().state !== null &&
        window.__korridotProbe.startup().ready && document.querySelector('.shell').inert));
      assert.ok(await page.evaluate(() => window.flightGpuRequests.length > 0));
      await gate.locator('.airlock-skip').click();
      await expectFlightFocus(page);
      await page.waitForFunction(() => window.__korridotProbe.simulation().state !== null && window.flightGpuRequests.length > 0);
      assert.ok(await page.evaluate(() => window.flightGpuRequests.every(request => !request.covered)));
      const sound = await page.evaluate(() => window.airlockAudio);
      if (sound.available) {
        assert.deepEqual(sound.prepared, ['closed']);
        assert.deepEqual(sound.resumed, ['opening']);
      }
      return {preparedBehindDoor: true};
    });

    await check('Direktlink, Abbruch, Wiederöffnung und Escape', '#horizon', {}, async page => {
      const gate = page.locator('#airlock');
      // The shutter is already visible while the model is preparing. Escape
      // targets the active modal, not the inert painted shutter.
      await page.locator('#airlock[open]:not([inert]) .airlock-trigger').waitFor();
      await page.keyboard.press('Escape');
      await gate.waitFor({ state: 'hidden' });
      await page.locator('#horizon').click();
      await gate.locator('.airlock-trigger').click();
      await page.keyboard.press('Escape');
      await expectFlightFocus(page);
    });

    await check('Smartphone-Einstieg: sichtbares Schiff und Start mit einem Fingertipp', '', {
      viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true, isMobile: true, reducedMotion: 'reduce',
    }, async page => {
      const start = page.locator('#shipStart');
      await start.waitFor();
      await page.locator('html[data-ship-mode] #shipCraft').waitFor();
      assert.equal(await page.locator('#airlock').isVisible(), false);
      assert.equal(await page.locator('#workshopToggle').isVisible(), false);
      const width = await page.evaluate(() => window.innerWidth);
      const startBox = await start.boundingBox();
      assert.ok(startBox.width >= 24 && startBox.height >= 24 && startBox.x >= 0 && startBox.x + startBox.width <= width);
      const position = () => page.evaluate(() => window.__korridotProbe.spaceflight().camera);
      const parked = await position();
      await page.waitForTimeout(250);
      assert.deepEqual(await position(), parked, 'the ship moved before Start');
      await page.screenshot({ path: path.join(output, 'FLUGTOR_MOBIL.png') });
      await start.tap();
      await page.locator('html[data-ship-started] #shipThrottle').waitFor();
      await page.waitForFunction(z => window.__korridotProbe.spaceflight().camera.z > z + .05, parked.z);
      const controls = await page.locator('button:visible, input:visible, select:visible, a[href]:visible').evaluateAll(
        elements => elements.map(element => element.id));
      assert.ok(controls.includes('shipThrottle'));
      assert.ok(controls.every(id => id === 'shipStart' || id === 'shipThrottle'), 'extra mobile controls: ' + controls.join(', '));
      return { viewportWidth: width, startBox, controls };
    });

    for (const [query, mode] of [['?spur=gg24', 'off'], ['?modell=doppelacht', 'doppelacht'], ['#world', 'material']]) {
      await check('Forschungs-Direktlink ' + query, query, { reducedMotion: 'reduce' }, async page => {
        assert.equal(await page.locator('#airlock').isVisible(), false);
        await page.waitForFunction(expected => window.__korridotProbe.simulation().mode === expected, mode);
        if (mode === 'off') {
          // This route opens the workshop once its funding reports have loaded.
          await page.waitForFunction(() => document.querySelector('#connection').textContent.includes('GG24'));
          await checkFundingRedraws(page);
        } else {
          await page.locator('#workshopToggle').click();
        }
        await page.locator('#consoleWorkshop').waitFor();
        return { mode };
      });
    }
  } finally {
    await browser?.close();
    await new Promise(resolve => server.close(resolve));
    await fs.writeFile(path.join(output, 'FLUGTOR_BROWSER.json'), JSON.stringify(result, null, 2) + '\n');
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
