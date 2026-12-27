#!/usr/bin/env node
/**
 * Take the documentation's screenshots from the running application.
 *
 *   npm run build
 *   node scripts/tour.mjs [folder] [--only name,name]      default folder: ../docs/screenshots
 *
 * Every picture is the real application doing what its caption says. The script starts the API
 * with an empty data folder (scripts/e2e-server.mjs), opens the built frontend in a headless
 * browser, runs worlds and one small experiment, and saves what the page shows. Nothing is
 * drawn or retouched afterwards. The worlds are seeded, so a rerun shows the same worlds; the
 * tick a world is stopped at depends on the speed of the machine, so the pictures differ in
 * detail from one run to the next.
 *
 * Environment:
 *   GENESIS_TOUR_PORT   port for the temporary server (default 8792)
 */
import { mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { designExperiment, Lab } from './lab.mjs';
import { launch, pause, startServer, until } from './stage.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const onlyAt = args.indexOf('--only');
const only = onlyAt >= 0 ? new Set((args[onlyAt + 1] ?? '').split(',')) : null;
const folder = args.find((arg, i) => !arg.startsWith('--') && (onlyAt < 0 || i !== onlyAt + 1));
const out = resolve(folder ?? join(here, '..', '..', 'docs', 'screenshots'));
const VIEW = { width: 1440, height: 900 };

const { origin, stop } = await startServer(process.env.GENESIS_TOUR_PORT ?? '8792');

/** Let the 3D scene finish easing the last frame in, then save the picture. */
async function shoot(lab, name) {
  await pause(1500);
  await lab.page.screenshot({ path: join(out, `${name}.png`) });
  console.log(`saved ${name}.png at tick ${await lab.tick()}`);
}

// -- the pictures ----------------------------------------------------------------------------

const pictures = {
  async landing(page) {
    await page.goto(`${origin}/`, { waitUntil: 'networkidle' });
    await pause(800);
    await page.screenshot({ path: join(out, 'landing.png') });
    console.log('saved landing.png');
  },

  /** The default world once several species have formed, by day, with its vital figures. */
  async lab(page) {
    const lab = new Lab(page, origin);
    await lab.open();
    await lab.runUntilDay(1900);
    await shoot(lab, 'lab');

    // The same moment, read as a tree of the species that formed.
    await lab.tab('Tree of life');
    const tree = lab.instruments.getByRole('group', {
      name: 'Tree of simulated species over time',
    });
    await tree.getByRole('button').first().waitFor();
    await shoot(lab, 'tree-of-life');
  },

  /** One organism of a remembering line, opened on the places it holds in memory. */
  async organism(page) {
    const lab = new Lab(page, origin);
    await lab.open('remembered-places');
    await page.getByRole('combobox', { name: 'Colour' }).selectOption('memory');
    await lab.runUntil(260);
    await lab.tab('Organism');
    await lab.instruments.getByRole('button', { name: 'Latest generation' }).click();
    const slots = lab.instruments.getByText(/[1-4] of 4 slots in use/);
    const opened = lab.instruments.getByText(/^Organism [\d,]+$/);
    await opened.waitFor();
    // Walk through the living until one that holds a remembered place is open.
    for (let step = 0; step < 200 && !(await slots.isVisible()); step++) {
      const before = await opened.textContent();
      await page.keyboard.press('n');
      await until('the next organism', async () => (await opened.textContent()) !== before, 20_000);
      await pause(150);
    }
    // The inspector is long: bring what this organism remembers to the top of the panel.
    await lab.instruments
      .getByRole('heading', { name: 'Memory', exact: true })
      .evaluate((heading) => heading.scrollIntoView({ block: 'start' }));
    await shoot(lab, 'organism');
  },

  /**
   * A drought branched from the first tick, beside the original it departs from. With the
   * engine alone the two populations are about 540 and 320 at tick 560, while the drought
   * (600 ticks) is still on.
   */
  async timelines(page) {
    const lab = new Lab(page, origin);
    await lab.open('first-life');
    const end = await lab.runUntil(560);
    const moment = lab.time.getByRole('slider', { name: 'Moment to branch from' });
    await until(
      'the recorded past',
      async () => (await moment.getAttribute('max')) === String(end),
    );
    await moment.focus();
    await page.keyboard.press('Home');
    await lab.time.getByText(/From tick/).waitFor();
    await lab.time.getByRole('combobox').last().selectOption('drought');
    await lab.time.getByRole('button', { name: 'Branch', exact: true }).click();
    await page
      .getByRole('navigation', { name: 'Timelines' })
      .getByRole('button', { name: /Branch 1/ })
      .waitFor();
    await until('the branch at tick 0', async () => (await lab.tick()) === 0);
    await lab.runUntil(end);
    // The dock asks for the recorded past every 1.2 s: wait for the branch's own line.
    await until('the branch in the chart', async () => (await moment.getAttribute('max')) !== '1');
    await pause(1500);
    await shoot(lab, 'timelines');
  },

  /** The same laboratory in a browser that refuses 3D graphics. */
  async flat(page) {
    await page.addInitScript(() => {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function getContext(kind, ...rest) {
        return String(kind).startsWith('webgl')
          ? null
          : Reflect.apply(original, this, [kind, ...rest]);
      };
    });
    const lab = new Lab(page, origin);
    await lab.open('predator-prey');
    await page.getByRole('combobox', { name: 'Colour' }).selectOption('diet');
    await lab.runUntil(200);
    await lab.tab('Organism');
    await lab.instruments.getByRole('button', { name: 'Most energy' }).click();
    await lab.instruments.getByText(/^Organism [\d,]+$/).waitFor();
    await shoot(lab, 'flat-map');
  },

  /** A small experiment from the design to the statistics: three conditions, six seeds each. */
  async experiment(page) {
    await designExperiment(page, origin);
    await page.screenshot({ path: join(out, 'experiment-design.png') });
    console.log('saved experiment-design.png');

    await page.getByRole('button', { name: 'Run the experiment' }).click();
    await page.getByRole('heading', { name: 'What the runs show' }).waitFor({ timeout: 900_000 });
    await pause(1200);
    await page.screenshot({ path: join(out, 'experiment-result.png'), fullPage: true });
    console.log('saved experiment-result.png');
  },
};

// -- run -------------------------------------------------------------------------------------

let failed = false;
let browser;
try {
  mkdirSync(out, { recursive: true });
  browser = await launch();
  for (const [name, take] of Object.entries(pictures)) {
    if (only && !only.has(name)) continue;
    const context = await browser.newContext({ viewport: VIEW, deviceScaleFactor: 1 });
    const page = await context.newPage();
    const problems = [];
    page.on('pageerror', (error) => problems.push(`uncaught: ${error.message}`));
    page.on('console', (message) => {
      if (message.type() === 'error' && !message.text().startsWith('Failed to load resource'))
        problems.push(message.text());
    });
    try {
      await take(page);
    } catch (cause) {
      failed = true;
      console.error(`${name}: ${cause instanceof Error ? cause.message : cause}`);
      await page.screenshot({ path: join(out, `FAILED-${name}.png`) }).catch(() => undefined);
    }
    if (problems.length) {
      failed = true;
      console.error(`${name}: the page reported ${problems.length} problem(s):`);
      for (const problem of problems) console.error(`  ${problem}`);
    }
    await context.close();
  }
} catch (cause) {
  failed = true;
  console.error(cause instanceof Error ? cause.message : cause);
} finally {
  await browser?.close();
  stop();
}
process.exitCode = failed ? 1 : 0;
