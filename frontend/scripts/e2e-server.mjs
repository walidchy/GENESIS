#!/usr/bin/env node
/**
 * Start the application the way the launcher's single-port mode does, for the browser tests:
 * the API process serves the built frontend, on its own port and with its own empty data
 * folder. The developer's database and any server already running on port 8000 are untouched.
 *
 *   node scripts/e2e-server.mjs            (needs `npm run build` first)
 *
 * Environment:
 *   GENESIS_E2E_PORT   port to listen on (default 8791)
 *   GENESIS_PYTHON     interpreter to use; default is the backend's virtual environment, then
 *                      whatever `python` is on the PATH (as in continuous integration)
 */
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const frontend = realpathSync.native(join(dirname(fileURLToPath(import.meta.url)), '..'));
const backend = join(frontend, '..', 'backend');
const dist = join(frontend, 'dist');
const port = process.env.GENESIS_E2E_PORT ?? '8791';

if (!existsSync(join(dist, 'index.html'))) {
  console.error('The frontend is not built. Run `npm run build` first (or `npm run e2e`).');
  process.exit(1);
}

function interpreter() {
  if (process.env.GENESIS_PYTHON) return process.env.GENESIS_PYTHON;
  const local = [
    join(backend, '.venv', 'Scripts', 'python.exe'),
    join(backend, '.venv', 'bin', 'python'),
  ].find((candidate) => existsSync(candidate));
  return local ?? 'python';
}

const data = mkdtempSync(join(tmpdir(), 'genesis-e2e-'));
const server = spawn(
  interpreter(),
  [
    '-m',
    'uvicorn',
    'app.main:app',
    '--host',
    '127.0.0.1',
    '--port',
    port,
    '--log-level',
    'warning',
  ],
  {
    cwd: backend,
    stdio: 'inherit',
    env: {
      ...process.env,
      GENESIS_ENVIRONMENT: 'test',
      GENESIS_LOG_LEVEL: 'WARNING',
      GENESIS_DATA_DIR: data,
      // Named outright, so that a developer's own GENESIS_DATABASE_URL is never used by a test.
      GENESIS_DATABASE_URL: `sqlite:///${join(data, 'genesis.db').replaceAll('\\', '/')}`,
      GENESIS_FRONTEND_DIST: dist,
      // Two short runs at a time are plenty, and leave the machine responsive for the browser.
      GENESIS_BATCH_WORKERS: '2',
    },
  },
);

let stopping = false;
function stop() {
  if (stopping) return;
  stopping = true;
  server.kill();
}
process.on('SIGINT', stop);
process.on('SIGTERM', stop);
server.on('error', (cause) => {
  console.error(`Could not start the backend: ${cause.message}`);
  process.exitCode = 1;
});
server.on('exit', (code) => {
  try {
    rmSync(data, { recursive: true, force: true });
  } catch {
    // A file still held open on Windows: the folder is in the temp directory anyway.
  }
  process.exit(stopping ? 0 : (code ?? 1));
});
