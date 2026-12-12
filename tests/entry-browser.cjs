// Start measuring before any page script. A final screenshot cannot catch a flash.
'use strict';
const assert = require('node:assert/strict');
const { startFlight } = require('./flight-server.cjs');

const cases = [
  { id: 'horizon', route: '#horizon', hold: 'preview.js', door: true },
  { id: 'preparing', route: '#horizon', hold: 'simulation_models.mjs', door: true },
  { id: 'landing', route: '', hold: 'airlock.js', door: true },
  { id: 'touch', route: '', hold: 'horizon_space.mjs', touch: true },
  { id: 'world', route: '#world', hold: 'simulation_models.mjs' },
  { id: 'model', route: '?modell=doppelacht', hold: 'simulation_models.mjs' },
  { id: 'funding', route: '?spur=gg24', hold: 'gg24-funding.mjs' },
  { id: 'css-error', route: '#horizon', hold: 'airlock.css', fail: true },
  { id: 'module-error', route: '?spur=gg24', hold: 'gg24-funding.mjs', fail: true },
];

function observe(door) {
  // The driver owns both barriers. Even a spurious data-room="visible" must fail.
  const log = window.entryFrames = { held: true, entered: false, blocked: 0, early: 0, shown: 0 };
  window.addEventListener('keydown', e => {
    if (e.isTrusted && e.key === 'Escape' && document.querySelector('#airlock')?.open) log.entered = true;
  }, true);
  function frame(t) {
    const shell = document.querySelector('.shell');
    if (shell) {
      const room = getComputedStyle(shell);
      const visible = room.visibility === 'visible' && Number(room.opacity) > 0 && shell.getClientRects().length > 0;
      const ready = window.__korridotStartup?.snapshot().ready;
      const open = document.querySelector('#airlock')?.open;
      if (log.held || !ready || open || (door && !log.entered)) {
        log.blocked++;
        if (visible || !shell.inert) {
          log.early++;
          log.first ??= { t, visible, inert: shell.inert, open, ready };
        }
      } else if (visible && !shell.inert) {
        log.shown++;
      }
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

async function check(browser, base, test) {
  const page = await browser.newPage(test.touch
    ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }
    : { viewport: { width: 1280, height: 800 } });
  page.setDefaultTimeout(15000);
  let release, intercepted;
  const paused = new Promise(resolve => { release = resolve; });
  try {
    await page.addInitScript(observe, !!test.door);
    await page.route('**/*', async route => {
      const url = new URL(route.request().url());
      if (url.origin !== base) return route.abort();
      if (url.pathname === '/' + test.hold) {
        intercepted = true;
        await paused;
        if (test.fail) return route.abort();
      }
      await route.continue();
    });
    await Promise.all([
      page.waitForRequest(request => new URL(request.url()).pathname === '/' + test.hold),
      page.goto(base + '/' + test.route, { waitUntil: 'commit' }),
    ]);
    // The parser can block on a stylesheet before the shell exists.
    if (!test.fail) {
      const start = await page.evaluate(() => window.entryFrames.blocked);
      await page.waitForFunction(n => window.entryFrames.blocked >= n + 8, start);
      if (test.id === 'preparing') {
        await page.waitForFunction(() => window.__korridotProbe?.spaceflight().opticsReady);
        const shutters = page.locator('#airlock[inert]:not([open])');
        assert.ok(await shutters.isVisible());
        await page.keyboard.press('Escape');
        assert.ok(await shutters.isVisible());
        assert.ok(await page.locator('.shell[inert]').isHidden());
      }
      const before = await page.evaluate(() => window.entryFrames);
      assert.equal(before.early, 0, test.id + ': exposed before release ' + JSON.stringify(before));
      assert.ok(intercepted, 'Expected request for ' + test.hold);
      assert.notEqual(await page.evaluate(() => window.__korridotStartup?.snapshot().ready), true,
        test.id + ': reported readiness before ' + test.hold);
      await page.evaluate(() => { window.entryFrames.held = false; });
    }
    release();
    if (test.fail) {
      await page.locator('#roomStartup[data-state="error"] #roomStartupReload').waitFor();
      const start = await page.evaluate(() => window.entryFrames.blocked);
      await page.waitForFunction(n => window.entryFrames.blocked >= n + 8, start);
      assert.ok(intercepted);
    } else {
      if (test.door) {
        await page.locator('#airlock[open] .airlock-trigger').waitFor();
        assert.equal(await page.evaluate(() => window.__korridotStartup.snapshot().ready), true);
        // A lifecycle event must never be treated as a user's choice.
        await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true })));
        assert.ok(await page.locator('#airlock[open]').isVisible());
        await page.keyboard.press('Escape');
      }
      await page.waitForFunction(() => window.entryFrames.shown >= 2);
      if (test.touch) await page.locator('#shipStart').waitFor();
    }
    const log = await page.evaluate(() => window.entryFrames);
    assert.equal(log.early, 0, test.id + ': ' + JSON.stringify(log));
    assert.equal(log.shown > 0, !test.fail);
    return { id: test.id, blocked: log.blocked, early: log.early, shown: log.shown };
  } finally {
    release();
    await page.close();
  }
}

// A separate synthetic document exposes one and only one sample. Keep it
// inert to prove that the visual check works independently of input blocking.
async function singleFrameControl(browser, base) {
  const page = await browser.newPage();
  try {
    await page.addInitScript(observe, true);
    await page.route('**/*', route => route.fulfill({
      contentType: 'text/html',
      body: '<div class="shell" inert style="visibility:hidden;opacity:0">control</div>',
    }));
    await page.goto(base + '/control');
    await page.waitForFunction(() => window.entryFrames.blocked >= 2);
    const count = await page.evaluate(() => new Promise(resolve => {
      const room = document.querySelector('.shell');
      requestAnimationFrame(() => {
        room.style.cssText = 'visibility:visible;opacity:1';
        requestAnimationFrame(() => {
          room.style.cssText = 'visibility:hidden;opacity:0';
          requestAnimationFrame(() => resolve(window.entryFrames.early));
        });
      });
    }));
    assert.equal(count, 1, 'Observer missed or overcounted the one-sample control');
    return count;
  } finally {
    await page.close();
  }
}

// Follow a real cross-document history entry before the operator opens the room.
// Re-check the barrier both on a freshly loaded document and after restoration.
async function historyCheck(browser, base) {
  const page = await browser.newPage();
  page.setDefaultTimeout(15000);
  const samples = [];
  let delay = 0;
  try {
    await page.addInitScript(observe, true);
    await page.route('**/*', async route => {
      const url = new URL(route.request().url());
      if (url.origin !== base) return route.abort();
      if (url.pathname === '/preview.js' && delay) {
        await new Promise(resolve => setTimeout(resolve, delay));
      }
      await route.continue();
    });
    async function closed(action) {
      await page.locator('#airlock[open] .airlock-trigger').waitFor();
      const before = await page.evaluate(() => window.entryFrames.blocked);
      await page.waitForFunction(n => window.entryFrames.blocked >= n + 4, before);
      const log = await page.evaluate(() => window.entryFrames);
      assert.equal(log.early, 0, action + ': ' + JSON.stringify(log));
      assert.equal(log.shown, 0);
      samples.push({ action, blocked: log.blocked, early: log.early });
    }
    await page.goto(base + '/#horizon');
    await closed('initial');
    delay = 350;
    await page.reload();
    await closed('reload');
    delay = 65;
    await page.goto(base + '/airlock.css');
    await page.goBack();
    assert.equal(new URL(page.url()).hash, '#horizon');
    await closed('back');
    await page.evaluate(() => { window.entryFrames.held = false; });
    await page.keyboard.press('Escape');
    await page.waitForFunction(() => window.entryFrames.shown >= 2);
    assert.equal(await page.evaluate(() => window.entryFrames.early), 0);
    return samples;
  } finally {
    await page.close();
  }
}


async function run(root) {
  const { chromium } = require(process.env.HALVETH_PLAYWRIGHT || 'playwright');
  const { url, server } = await startFlight(root);
  let browser;
  try {
    browser = await chromium.launch({ executablePath: process.env.HALVETH_BROWSER || undefined });
    const base = new URL(url).origin;
    const checks = [];
    for (const test of cases) checks.push(await check(browser, base, test));
    const page = await browser.newPage({ javaScriptEnabled: false });
    await page.goto(url);
    assert.ok(await page.locator('#roomStartup noscript').isVisible());
    assert.ok(await page.locator('#roomStartupReload').isVisible());
    assert.ok(await page.locator('.shell[inert]').isHidden());
    assert.equal(await page.locator('.shell[inert]').count(), 1);
    await page.close();
    const history = await historyCheck(browser, base);
    const control = await singleFrameControl(browser, base);
    return { schema: 'flight-entry.v1', chromium: browser.version(), checks, history, noScript: true, control };
  } finally {
    server.kill();
    await browser?.close();
  }
}

module.exports = { run };
if (require.main === module) run().then(result => console.log(JSON.stringify(result))).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
