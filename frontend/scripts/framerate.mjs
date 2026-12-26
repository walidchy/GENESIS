#!/usr/bin/env node
/**
 * Measure how many pictures per second the 3D view of the lab draws, at each rendering level.
 *
 *   npm run build
 *   node scripts/framerate.mjs
 *
 * The world is the default one, paused at tick 0, so the engine takes no part: what is timed
 * is the drawing. The browser's limit of 60 pictures per second is lifted, or every machine
 * that can keep up would read 60. Prints a Markdown table and the graphics adapter that drew
 * it; to cost a change to the scene, run this before the change and after it.
 *
 * Environment:
 *   GENESIS_RATE_PORT   port for the temporary server (default 8793)
 */
import { launch, pause, startServer } from './stage.mjs';

const VIEW = { width: 1440, height: 900 };
const LEVELS = ['0, glow', '1, glow', '2, no glow', '3, no glow, 0.7 of the pixels each way'];
const READINGS = 3;
const SECONDS = 4;

const { origin, stop } = await startServer(process.env.GENESIS_RATE_PORT ?? '8793');
const browser = await launch(['--disable-frame-rate-limit', '--disable-gpu-vsync']);
try {
  console.log(`| Rendering level | Pictures per second, ${READINGS} readings of ${SECONDS} s |`);
  console.log('|---|---|');
  let adapter = 'unknown';
  for (const [level, name] of LEVELS.entries()) {
    const page = await browser.newPage({ viewport: VIEW, deviceScaleFactor: 1 });
    await page.addInitScript(() => {
      window.__pictures = 0;
      const count = () => {
        window.__pictures += 1;
        requestAnimationFrame(count);
      };
      requestAnimationFrame(count);
    });
    await page.goto(`${origin}/world?quality=${level}`);
    await page
      .getByRole('img', { name: 'Live three-dimensional view of the simulated world' })
      .waitFor();
    await page.getByRole('link', { name: 'Save this exact moment to a file' }).waitFor();
    await pause(7000); // the camera's opening move, and the shaders compiled
    adapter = await page.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2');
      const info = gl?.getExtension('WEBGL_debug_renderer_info');
      return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'unknown';
    });
    const rates = [];
    for (let reading = 0; reading < READINGS; reading++) {
      const before = await page.evaluate(() => window.__pictures);
      const started = Date.now();
      await pause(SECONDS * 1000);
      const drawn = (await page.evaluate(() => window.__pictures)) - before;
      rates.push(((drawn * 1000) / (Date.now() - started)).toFixed(1));
    }
    console.log(`| ${name} | ${rates.join(', ')} |`);
    await page.close();
  }
  console.log(`\nDrawn by: ${adapter}, at ${VIEW.width} by ${VIEW.height}.`);
} finally {
  await browser.close();
  stop();
}
