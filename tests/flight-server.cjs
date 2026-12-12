// Both browser suites must exercise the packaged HTTP route and its asset allowlist.
'use strict';
const path = require('node:path');
const { spawn } = require('node:child_process');
const { createInterface } = require('node:readline');

async function startFlight(root = path.resolve(__dirname, '..')) {
  const server = spawn(process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3'), ['-B', 'src/garden.py', 'flugtor'], {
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

module.exports = { startFlight };
