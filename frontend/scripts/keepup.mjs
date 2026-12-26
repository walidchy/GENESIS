#!/usr/bin/env node
/**
 * Measure whether the engine and the page keep up with each other while a world runs.
 *
 *   npm run build
 *   node scripts/keepup.mjs                     the browser as it is
 *   node scripts/keepup.mjs 20 --disable-gpu    a browser that draws in software
 *
 * Opens the lab, runs the default world at the highest speed and prints one row per second:
 * the ticks the engine advanced, how many ticks behind it the page was, the frames the page
 * received, the pictures it drew, and how long its main thread was held by tasks of more than
 * 50 ms. It ends by pausing the world and timing how long the page takes to say so. The table
 * is Markdown; under it are the picture of the world the browser was given and what drew it.
 *
 * Arguments: the seconds to run (default 12), then switches passed on to the browser.
 * Environment:
 *   GENESIS_KEEPUP_PORT   port for the temporary server (default 8794)
 */
import { launch, pause, startServer, until } from './stage.mjs';

const VIEW = { width: 1440, height: 900 };
const [seconds = '12', ...switches] = process.argv.slice(2);

const { origin, stop } = await startServer(process.env.GENESIS_KEEPUP_PORT ?? '8794');
const browser = await launch(switches);
try {
  const page = await browser.newPage({ viewport: VIEW, deviceScaleFactor: 1 });
  await page.addInitScript(() => {
    const seen = { frames: 0, pictures: 0, held: 0 };
    window.__seen = seen;
    const Native = window.WebSocket;
    window.WebSocket = class extends Native {
      constructor(...parts) {
        super(...parts);
        this.addEventListener('message', () => {
          seen.frames += 1;
        });
      }
    };
    const count = () => {
      seen.pictures += 1;
      requestAnimationFrame(count);
    };
    requestAnimationFrame(count);
    new PerformanceObserver((list) => {
      for (const task of list.getEntries()) seen.held += task.duration;
    }).observe({ entryTypes: ['longtask'] });
  });
  await page.goto(`${origin}/world`);
  const time = page.getByRole('region', { name: 'Time' });
  const save = page.getByRole('link', { name: 'Save this exact moment to a file' });
  await save.waitFor();
  const session = /sessions\/([^/]+)\/snapshot/.exec(await save.getAttribute('href'))[1];
  await until('the first frame', () => page.evaluate(() => window.__seen.frames > 1));
  await pause(5000); // the camera's opening move, and the shaders compiled

  const seen = () => page.evaluate(() => ({ ...window.__seen }));
  const shown = async () =>
    Number(
      (await time.locator('p', { hasText: /^tick [\d,]+$/ }).innerText())
        .replace('tick ', '')
        .replaceAll(',', ''),
    );
  const engine = async () =>
    (await (await fetch(`${origin}/api/v1/sessions/${session}`)).json()).tick;

  await time.getByRole('combobox', { name: 'Speed' }).selectOption('480');
  await time.getByRole('button', { name: 'Play', exact: true }).click();
  console.log(
    '| Second | Engine ticks | Page behind by, in ticks | Frames received | Pictures drawn | Main thread held, ms |',
  );
  console.log('|---|---|---|---|---|---|');
  let before = { ...(await seen()), tick: await engine() };
  for (let second = 1; second <= Number(seconds); second += 1) {
    await pause(1000);
    const [now, tick, page_] = await Promise.all([seen(), engine(), shown()]);
    console.log(
      `| ${second} | ${tick - before.tick} | ${Math.max(0, tick - page_)} | ` +
        `${now.frames - before.frames} | ${now.pictures - before.pictures} | ` +
        `${Math.round(now.held - before.held)} |`,
    );
    before = { ...now, tick };
  }

  const asked = Date.now();
  await time.getByRole('button', { name: 'Pause', exact: true }).click();
  const clicked = Date.now();
  await page.locator('header').getByText('paused', { exact: true }).waitFor({ timeout: 180_000 });
  const said = Date.now();

  const flat = await page
    .getByRole('img', { name: 'Live flat map of the simulated world' })
    .count();
  const adapter = await page.evaluate(() => {
    const gl = document.createElement('canvas').getContext('webgl2');
    const info = gl?.getExtension('WEBGL_debug_renderer_info');
    return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'no 3D graphics';
  });
  console.log(
    `\nThe click on Pause took ${clicked - asked} ms, and the page said "paused" ` +
      `${said - clicked} ms after it.`,
  );
  console.log(
    `The world was shown ${flat ? 'as the flat map' : 'in 3D'}, at ${VIEW.width} by ` +
      `${VIEW.height}. The browser's 3D graphics: ${adapter}.`,
  );
} finally {
  await browser.close();
  stop();
}
