/**
 * What the scripts that drive the real application share: the temporary server, a browser,
 * and waiting for something to become true.
 */
import { spawn } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { chromium } from 'playwright';

const here = dirname(fileURLToPath(import.meta.url));

export const pause = (ms) => new Promise((done) => setTimeout(done, ms));

/** Wait until `check` answers true. A script waits for a state, never for a length of time. */
export async function until(what, check, timeout = 240_000) {
  const deadline = Date.now() + timeout;
  for (;;) {
    if (await check()) return;
    if (Date.now() > deadline) throw new Error(`gave up waiting for ${what}`);
    await pause(250);
  }
}

/**
 * Start the API with an empty data folder, serving the built frontend (scripts/e2e-server.mjs).
 * Resolves once it answers, with its address and the function that stops it.
 */
export async function startServer(port) {
  const origin = `http://127.0.0.1:${port}`;
  const server = spawn(process.execPath, [join(here, 'e2e-server.mjs')], {
    stdio: 'inherit',
    env: { ...process.env, GENESIS_E2E_PORT: port },
  });
  let gone = false;
  server.on('exit', () => {
    gone = true;
  });
  const healthy = async () => {
    try {
      return (await fetch(`${origin}/api/v1/health`)).ok;
    } catch {
      return false;
    }
  };
  try {
    await until('the server', async () => gone || (await healthy()), 120_000);
    if (gone) throw new Error('the server stopped before it answered');
  } catch (cause) {
    server.kill();
    throw cause;
  }
  return { origin, stop: () => server.kill() };
}

/** An installed Edge or Chrome where there is one, the browser Playwright ships otherwise. */
export async function launch(args = []) {
  for (const channel of ['msedge', 'chrome']) {
    try {
      return await chromium.launch({ channel, headless: true, args });
    } catch {
      // try the next installed browser
    }
  }
  return chromium.launch({ headless: true, args });
}
