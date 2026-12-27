#!/usr/bin/env node
/**
 * Measure whether the engine and the page keep up with each other while a world runs.
 *
 *   npm run build
 *   node scripts/keepup.mjs                     the browser as it is
 *   node scripts/keepup.mjs 20 --disable-gpu    a browser that draws in software
 *
 * Opens the lab, runs the default world at the highest speed and prints a row about every
 * second: the ticks the engine advanced, how many ticks behind it the page was, the frames the
 * page received, the pictures it drew, and how long its main thread was held by tasks of more
 * than 50 ms. A page that is busy answers late, so each row says when it was really taken. It
 * ends by pausing the world and timing how long the page takes to say so. The table is
 * Markdown; under it are the picture of the world the browser was given and what drew it.
 *
 * Arguments: the seconds to run (default 12), then switches passed on to the browser.
 * Environment:
 *   GENESIS_KEEPUP_PORT   port for the temporary server (default 8794)
 *   GENESIS_KEEPUP_SLOW   how many times slower the page's processor is made, to see what a
 *                         weak machine sees (default 1: as fast as it is)
 *   GENESIS_KEEPUP_CLOCK  set to 1 to have frames sent by the engine's clock, as a program
 *                         that does not ask for each frame is sent them, and not at the
 *                         page's pace: what the page's asking is for
 */
import { launch, pause, startServer, until } from './stage.mjs';

const VIEW = { width: 1440, height: 900 };
const [seconds = '12', ...switches] = process.argv.slice(2);

const { origin, stop } = await startServer(process.env.GENESIS_KEEPUP_PORT ?? '8794');
const browser = await launch(switches);
try {
  const page = await browser.newPage({ viewport: VIEW, deviceScaleFactor: 1 });
  const byClock = process.env.GENESIS_KEEPUP_CLOCK === '1';
  await page.addInitScript((unpaced) => {
    const seen = { frames: 0, pictures: 0, held: 0 };
    window.__seen = seen;
    const Native = window.WebSocket;
    window.WebSocket = class extends Native {
      constructor(url, ...rest) {
        super(unpaced ? String(url).replace('?paced=true', '') : url, ...rest);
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
  }, byClock);
  await page.goto(`${origin}/world`);
  const time = page.getByRole('region', { name: 'Time' });
  const save = page.getByRole('link', { name: 'Save this exact moment to a file' });
  await save.waitFor();
  const session = /sessions\/([^/]+)\/snapshot/.exec(await save.getAttribute('href'))[1];
  await until('the first frame', () => page.evaluate(() => window.__seen.frames > 1));
  await pause(5000); // the camera's opening move, and the shaders compiled
  const slow = Number(process.env.GENESIS_KEEPUP_SLOW ?? 1);
  if (slow > 1) {
    const devtools = await page.context().newCDPSession(page);
    await devtools.send('Emulation.setCPUThrottlingRate', { rate: slow });
  }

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
    '| After, s | Engine ticks | Page behind by, in ticks | Frames received | Pictures drawn | Main thread held, ms |',
  );
  console.log('|---|---|---|---|---|---|');
  const started = Date.now();
  let before = { ...(await seen()), tick: await engine() };
  while (Date.now() - started < Number(seconds) * 1000) {
    await pause(1000);
    const [now, tick, page_] = await Promise.all([seen(), engine(), shown()]);
    console.log(
      `| ${((Date.now() - started) / 1000).toFixed(1)} | ${tick - before.tick} | ` +
        `${Math.max(0, tick - page_)} | ${now.frames - before.frames} | ` +
        `${now.pictures - before.pictures} | ${Math.round(now.held - before.held)} |`,
    );
    before = { ...now, tick };
  }

  const asked = Date.now();
  await time.getByRole('button', { name: 'Pause', exact: true }).click({ timeout: 180_000 });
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
      `${VIEW.height}. The browser's 3D graphics: ${adapter}.` +
      (slow > 1 ? ` The page's processor was made ${slow} times slower.` : '') +
      (byClock ? " Frames were sent by the clock, not at the page's pace." : ''),
  );
} finally {
  await browser.close();
  stop();
}
