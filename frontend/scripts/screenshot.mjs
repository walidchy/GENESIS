#!/usr/bin/env node
/**
 * Capture a screenshot of a running page and report browser console errors.
 *
 * Uses the locally installed Microsoft Edge or Google Chrome through Playwright, so no browser
 * download is required.
 *
 *   node scripts/screenshot.mjs http://127.0.0.1:5173/ out.png --width 1440 --height 900 --wait 1500
 *
 * Options:
 *   --width/--height   viewport size (default 1440×900)
 *   --wait             milliseconds to wait after load (default 1200)
 *   --full             capture the full scrollable page
 *   --mobile           emulate a 390×844 touch device (overrides width/height)
 *   --click <selector> click an element before capturing (repeatable)
 */
import { chromium } from 'playwright';

const args = process.argv.slice(2);
const [url, out] = args;
if (!url || !out) {
  console.error('usage: node scripts/screenshot.mjs <url> <out.png> [options]');
  process.exit(2);
}

function option(name, fallback) {
  const index = args.indexOf(`--${name}`);
  return index >= 0 && args[index + 1] !== undefined ? args[index + 1] : fallback;
}
const clicks = args.flatMap((arg, i) => (arg === '--click' ? [args[i + 1]] : []));
const mobile = args.includes('--mobile');

async function launch() {
  for (const channel of ['msedge', 'chrome']) {
    try {
      return await chromium.launch({ channel, headless: true });
    } catch {
      // try the next installed browser
    }
  }
  return chromium.launch({ headless: true });
}

const browser = await launch();
const context = await browser.newContext({
  viewport: mobile
    ? { width: 390, height: 844 }
    : { width: Number(option('width', 1440)), height: Number(option('height', 900)) },
  deviceScaleFactor: 1,
  hasTouch: mobile,
  isMobile: mobile,
});
const page = await context.newPage();
const problems = [];
page.on('console', (msg) => {
  if (msg.type() === 'error' || msg.type() === 'warning')
    problems.push(`[${msg.type()}] ${msg.text()}`);
});
page.on('pageerror', (err) => problems.push(`[pageerror] ${err.message}`));

await page.goto(url, { waitUntil: 'networkidle' });
for (const selector of clicks) {
  await page.click(selector);
  await page.waitForTimeout(300);
}
await page.waitForTimeout(Number(option('wait', 1200)));
await page.screenshot({ path: out, fullPage: args.includes('--full') });
await browser.close();

console.log(`saved ${out}`);
if (problems.length) {
  console.log(`console problems (${problems.length}):`);
  for (const p of problems) console.log(`  ${p}`);
} else {
  console.log('no console errors or warnings');
}
