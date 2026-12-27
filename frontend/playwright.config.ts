import { defineConfig, devices } from '@playwright/test';

/**
 * Browser tests of the whole application: a real browser drives the built frontend, served by
 * the real API on its own port with its own empty data folder (see scripts/e2e-server.mjs).
 * `npm run e2e` builds the frontend first. Unit tests live in `src` and run with Vitest.
 *
 * Nothing here assumes a fast machine. How quickly a world advances depends on the processor
 * and on what else it is doing, so the tests wait for a tick to be reached, never for a time.
 */
const port = process.env.GENESIS_E2E_PORT ?? '8791';
const origin = `http://127.0.0.1:${port}`;

// Windows always has Edge, so nothing has to be downloaded there. Elsewhere (continuous
// integration) the browser comes from `npx playwright install chromium`.
const channel =
  process.env.GENESIS_E2E_CHANNEL ?? (process.platform === 'win32' ? 'msedge' : undefined);

// The app gives the 3D scene to a browser that draws with graphics acceleration and the flat
// map to one that does not, and the tests have to know which to expect. They expect the scene.
// GENESIS_E2E_SOFTWARE=1 starts the browser without acceleration and makes them expect the
// flat map: continuous integration sets it, because its runner has no graphics processor, and
// it shows at a desk what the runner sees.
const args = process.env.GENESIS_E2E_SOFTWARE ? ['--disable-gpu'] : [];

export default defineConfig({
  testDir: './e2e',
  outputDir: './test-results',
  // One world at a time: every open lab page runs an engine thread on the server.
  workers: 1,
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  // A test that only passes on a second attempt is a defect, so nothing is retried.
  retries: 0,
  // Tests that let a world run call test.slow(), which triples this.
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : [['list']],
  use: {
    baseURL: origin,
    // Recording every action competes with the engine for the processor: on a laptop running
    // on battery one test took 60 s with a trace and 20 s without. So a trace is recorded only
    // when asked for (GENESIS_E2E_TRACE=1), to understand a failure. A failure always leaves a
    // screenshot and the page's structure in test-results.
    trace: process.env.GENESIS_E2E_TRACE ? 'retain-on-failure' : 'off',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 1440, height: 900 },
        channel,
        launchOptions: { args },
      },
    },
  ],
  webServer: {
    command: 'node scripts/e2e-server.mjs',
    url: `${origin}/api/v1/health`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
