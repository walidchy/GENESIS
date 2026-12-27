#!/usr/bin/env node
/**
 * Film the running application for the README.
 *
 *   npm run build
 *   node scripts/film.mjs [folder] [--only name,name]      default folder: ../docs/film
 *
 * Writes genesis.mp4 (every take, captioned) and genesis.webp (a few seconds of it that move
 * on their own at the top of the README).
 *
 * What is filmed is the real application at the speed it really ran: the script starts the API
 * with an empty data folder (scripts/e2e-server.mjs), drives the built frontend in a headless
 * browser and keeps the pictures the browser shows, each for as long as it was on screen. The
 * waits between two scenes are cut out; nothing is sped up. Two things are added: a pointer,
 * which a headless browser does not draw, and a caption strip below the picture.
 *
 * Environment:
 *   GENESIS_FFMPEG      an ffmpeg with libx264 and libwebp; default is `ffmpeg` on the PATH
 *   GENESIS_FILM_PORT   port for the temporary server (default 8794)
 */
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { designExperiment, Lab } from './lab.mjs';
import { launch, pause, startServer, until } from './stage.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const onlyAt = args.indexOf('--only');
const only = onlyAt >= 0 ? new Set((args[onlyAt + 1] ?? '').split(',')) : null;
const folder = args.find((arg, i) => !arg.startsWith('--') && (onlyAt < 0 || i !== onlyAt + 1));
const out = resolve(folder ?? join(here, '..', '..', 'docs', 'film'));
const ffmpeg = process.env.GENESIS_FFMPEG ?? 'ffmpeg';

const VIEW = { width: 1440, height: 900 };
const STRIP = 60;
const now = () => Date.now() / 1000;

function encode(parameters) {
  const run = spawnSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', ...parameters], {
    stdio: ['ignore', 'inherit', 'inherit'],
  });
  if (run.error) throw new Error(`could not run ${ffmpeg}: ${run.error.message}`);
  if (run.status !== 0) throw new Error(`${ffmpeg} stopped with status ${run.status}`);
}

/** The pictures of every take on one clock, with the caption each moment carries. */
class Reel {
  constructor(work) {
    this.work = work;
    this.shots = [];
    this.captions = [];
    this.marks = {};
    this.length = 0;
    this.saving = [];
  }

  async roll(page) {
    this.cdp = await page.context().newCDPSession(page);
    this.taken = [];
    this.cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
      const file = join(this.work, `${String(this.saving.length).padStart(6, '0')}.jpg`);
      this.saving.push(writeFile(file, Buffer.from(data, 'base64')));
      this.taken.push({ file, at: metadata.timestamp ?? now() });
      this.cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => undefined);
    });
    await this.cdp.send('Page.startScreencast', {
      format: 'jpeg',
      quality: 94,
      maxWidth: VIEW.width,
      maxHeight: VIEW.height,
    });
    await until('the first picture', async () => this.taken.length > 0, 10_000);
    this.from = this.taken[0].at;
  }

  /** Where the film stands at this instant, in seconds. */
  get clock() {
    return this.length + now() - this.from;
  }

  say(text) {
    this.captions.push({ text, from: this.clock });
  }

  mark(name) {
    this.marks[name] = this.clock;
  }

  async cut() {
    const end = now();
    await this.cdp.send('Page.stopScreencast');
    await this.cdp.detach();
    for (const [i, { file, at }] of this.taken.entries()) {
      const next = this.taken[i + 1]?.at ?? Math.max(end, at + 0.04);
      this.shots.push({ file, seconds: next - at });
    }
    const seconds = Math.max(end, this.taken.at(-1).at + 0.04) - this.from;
    console.log(
      `  ${seconds.toFixed(1)} s, ${(this.taken.length / seconds).toFixed(1)} pictures/s`,
    );
    this.length += seconds;
  }
}

/** A pointer for the film: it goes where the browser's own goes and rings when pressed. */
function drawPointer() {
  const put = () => {
    const pointer = document.createElement('div');
    pointer.style.cssText =
      'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;opacity:0';
    pointer.innerHTML =
      '<svg width="26" height="26" viewBox="0 0 26 26"><path d="M3 2l17 9.5-7.6 1.9-3.9 7z" ' +
      'fill="#f2f7fb" stroke="#04070c" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.documentElement.append(pointer);
    window.addEventListener(
      'pointermove',
      (event) => {
        pointer.style.opacity = '1';
        pointer.style.transform = `translate(${event.clientX - 3}px, ${event.clientY - 2}px)`;
      },
      true,
    );
    window.addEventListener(
      'pointerdown',
      (event) => {
        const ring = document.createElement('div');
        ring.style.cssText =
          'position:fixed;width:36px;height:36px;border-radius:50%;border:2px solid #f2f7fb;' +
          'z-index:2147483646;pointer-events:none;' +
          `left:${event.clientX - 18}px;top:${event.clientY - 18}px`;
        document.documentElement.append(ring);
        ring.animate(
          [
            { opacity: 0.9, transform: 'scale(0.4)' },
            { opacity: 0, transform: 'scale(1)' },
          ],
          { duration: 420, easing: 'ease-out' },
        ).onfinish = () => ring.remove();
      },
      true,
    );
  };
  if (document.documentElement) put();
  else document.addEventListener('DOMContentLoaded', put);
}

/** The hand: moves the pointer the way a person would, and presses what the page names. */
class Hand {
  constructor(page) {
    this.page = page;
    this.at = { x: VIEW.width * 0.6, y: VIEW.height * 0.55 };
  }

  async glide(x, y, ms = 650) {
    const { x: fromX, y: fromY } = this.at;
    const started = Date.now();
    for (;;) {
      const t = Math.min(1, (Date.now() - started) / ms);
      const eased = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2;
      await this.page.mouse.move(fromX + (x - fromX) * eased, fromY + (y - fromY) * eased);
      if (t === 1) break;
      await pause(12);
    }
    this.at = { x, y };
  }

  /** Press a control, at its middle or at a share of its width. */
  async press(locator, share = 0.5) {
    const box = await locator.boundingBox();
    if (!box) throw new Error(`nothing to press: ${locator}`);
    await this.glide(box.x + box.width * share, box.y + box.height / 2);
    await pause(120);
    await this.page.mouse.click(this.at.x, this.at.y);
  }

  async drag(dx, dy, ms) {
    await this.page.mouse.down();
    await this.glide(this.at.x + dx, this.at.y + dy, ms);
    await this.page.mouse.up();
  }
}

const { origin, stop } = await startServer(process.env.GENESIS_FILM_PORT ?? '8794');
const work = mkdtempSync(join(tmpdir(), 'genesis-film-'));
const reel = new Reel(work);

const speed = (lab, value) =>
  lab.time.getByRole('combobox', { name: 'Speed' }).selectOption(String(value));

// -- the takes -------------------------------------------------------------------------------

const takes = {
  async home(page, hand) {
    await page.goto(`${origin}/`);
    const link = page.getByRole('link', { name: 'Open this world in the lab' });
    await link.waitFor();
    await pause(4000);
    await reel.roll(page);
    reel.say('The home page is already running a world.');
    await pause(2600);
    await hand.press(link);
    await pause(250);
    await reel.cut();
    const lab = new Lab(page, origin);
    await lab.settled();
    await pause(1200);

    await reel.roll(page);
    reel.say('The lab carries on with the same run, at the tick it has reached.');
    await pause(700);
    await hand.press(lab.time.getByRole('button', { name: 'Play', exact: true }));
    await pause(3000);
    await reel.cut();
  },

  async world(page, hand) {
    const lab = new Lab(page, origin);
    await lab.open();
    await lab.runUntilDay(1000);
    await speed(lab, 60);
    await hand.glide(560, 420, 50);
    await lab.time.getByRole('button', { name: 'Play', exact: true }).click();
    await pause(1500);

    await reel.roll(page);
    reel.mark('world');
    reel.say('Organisms forage, hunt, breed with mutation and die. One colour per species.');
    await hand.glide(700, 430, 500);
    await hand.drag(-330, -40, 2600);
    reel.say('Now a meteor.');
    await hand.press(page.getByRole('button', { name: 'Meteor', exact: true }));
    await hand.glide(560, 440, 700);
    await pause(200);
    await page.mouse.click(hand.at.x, hand.at.y);
    await pause(4200);
    reel.mark('worldEnd');
    await hand.press(lab.instruments.getByRole('tab', { name: 'Tree of life', exact: true }));
    reel.say('New species branch off as genomes drift apart.');
    await pause(3000);
    await reel.cut();
  },

  async mind(page, hand) {
    const lab = new Lab(page, origin);
    await lab.open('neural-minds');
    await lab.runUntil(900);
    await speed(lab, 30);
    await lab.tab('Organism');
    await hand.glide(620, 430, 50);
    await lab.time.getByRole('button', { name: 'Play', exact: true }).click();
    await pause(1000);

    await reel.roll(page);
    reel.say('In this world brains start random, and only selection shapes them.');
    await hand.press(lab.instruments.getByRole('button', { name: 'Latest generation' }));
    await hand.press(lab.instruments.getByRole('button', { name: 'Follow', exact: true }));
    await hand.glide(560, 430, 600);
    for (let turn = 0; turn < 14; turn++) {
      await page.mouse.wheel(0, -110);
      await pause(60);
    }
    await lab.instruments
      .getByRole('heading', { name: 'Mind', exact: true })
      .evaluate((heading) => heading.scrollIntoView({ block: 'start', behavior: 'smooth' }));
    reel.say('Open any organism: this is its network, with the activations of its latest tick.');
    await pause(5200);
    await reel.cut();
  },

  /** The world of the timelines picture in tour.mjs: a drought from the first tick on. */
  async timelines(page, hand) {
    const lab = new Lab(page, origin);
    await lab.open('first-life');
    const end = await lab.runUntil(560);
    const moment = lab.time.getByRole('slider', { name: 'Moment to branch from' });
    await until(
      'the recorded past',
      async () => (await moment.getAttribute('max')) === String(end),
    );
    await hand.glide(640, 560, 50);

    await reel.roll(page);
    reel.say('Go back to a past moment and branch a second history, with one thing changed.');
    await pause(900);
    await hand.press(moment, 0.003);
    await lab.time.getByRole('combobox').last().selectOption('drought');
    await pause(700);
    await hand.press(lab.time.getByRole('button', { name: 'Branch', exact: true }));
    await pause(500);
    await reel.cut();
    await page
      .getByRole('navigation', { name: 'Timelines' })
      .getByRole('button', { name: /Branch 1/ })
      .waitFor();
    await until('the branch', async () => (await lab.tick()) < end);
    await speed(lab, 120);

    await reel.roll(page);
    await hand.press(lab.time.getByRole('button', { name: 'Play', exact: true }));
    await pause(1800);
    await reel.cut();
    await until('most of the drought', async () => (await lab.tick()) >= end - 160);

    await reel.roll(page);
    reel.say('The same world, with a drought (solid) and without it (dashed).');
    await pause(4200);
    await reel.cut();
    console.log(`  the first history stops at tick ${end}, the branch at ${await lab.tick()}`);
  },

  async experiment(page, hand) {
    await designExperiment(page, origin);
    await page.getByRole('button', { name: 'Run the experiment' }).click();
    const result = page.getByRole('heading', { name: 'What the runs show' });
    await result.waitFor({ timeout: 900_000 });
    await pause(1200);
    await hand.glide(700, 480, 50);

    await reel.roll(page);
    reel.say('A question is answered over many seeds, with the statistics shown.');
    await pause(1200);
    for (let turn = 0; turn < 40; turn++) {
      await page.mouse.wheel(0, 14);
      await pause(28);
    }
    await pause(2600);
    await reel.cut();
  },
};

// -- the film --------------------------------------------------------------------------------

/** One picture per caption, set in the application's own type and colours. */
async function captionStrips(browser) {
  const page = await browser.newPage({ viewport: { width: VIEW.width, height: STRIP } });
  await page.goto(`${origin}/experiments`);
  const files = [];
  for (const [i, { text }] of reel.captions.entries()) {
    await page.evaluate((words) => {
      const strip = document.createElement('p');
      strip.textContent = words;
      strip.style.cssText =
        'margin:0;height:100vh;display:grid;place-items:center;font:500 22px var(--font-sans);' +
        'color:var(--color-mist-50);background:var(--color-abyss-900);' +
        'border-top:1px solid var(--color-abyss-600);box-sizing:border-box';
      document.body.replaceChildren(strip);
      return document.fonts.ready.then(() => undefined);
    }, text);
    const file = join(work, `caption-${i}.png`);
    await page.screenshot({ path: file });
    files.push(file);
  }
  await page.close();
  return files;
}

async function develop(browser) {
  await Promise.all(reel.saving);
  const strips = await captionStrips(browser);
  const list = join(work, 'shots.txt');
  const entry = ({ file, seconds }) =>
    `file '${file.replaceAll('\\', '/')}'\nduration ${seconds.toFixed(4)}\n`;
  // ffmpeg passes over the time given to the last picture of a list unless one follows it.
  const shots = [...reel.shots, { ...reel.shots.at(-1), seconds: 0.04 }];
  writeFileSync(list, `ffconcat version 1.0\n${shots.map(entry).join('')}`);

  const graph = [
    `[0:v]fps=30,scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,` +
      `format=yuv420p,pad=${VIEW.width}:${VIEW.height + STRIP}[v0]`,
    ...reel.captions.map(({ from }, i) => {
      const to = reel.captions[i + 1]?.from ?? reel.length + 1;
      const during = `gte(t,${from.toFixed(3)})*lt(t,${to.toFixed(3)})`;
      return `[v${i}][${i + 1}:v]overlay=0:${VIEW.height}:enable='${during}'[v${i + 1}]`;
    }),
  ].join(';');
  const film = join(out, 'genesis.mp4');
  encode([
    ...['-f', 'concat', '-safe', '0', '-i', list],
    ...strips.flatMap((file) => ['-i', file]),
    ...['-filter_complex', graph, '-map', `[v${reel.captions.length}]`],
    ...['-c:v', 'libx264', '-preset', 'slow', '-crf', '25', '-movflags', '+faststart'],
    ...['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', film],
  ]);
  const saved = [film];

  const { world, worldEnd } = reel.marks;
  if (world !== undefined) {
    const loop = join(out, 'genesis.webp');
    encode([
      ...['-ss', String(world), '-t', String(worldEnd - world), '-i', film],
      ...['-vf', `crop=${VIEW.width}:${VIEW.height}:0:0,fps=12,scale=900:-2:flags=lanczos`],
      ...['-c:v', 'libwebp_anim', '-quality', '62', '-compression_level', '6', '-loop', '0'],
      loop,
    ]);
    saved.push(loop);
  }
  for (const file of saved)
    console.log(`saved ${file} (${(statSync(file).size / 1e6).toFixed(1)} MB)`);
  console.log(`${reel.length.toFixed(1)} s`);
}

let failed = false;
let browser;
try {
  mkdirSync(out, { recursive: true });
  for (const [name, take] of Object.entries(takes)) {
    if (only && !only.has(name)) continue;
    console.log(name);
    // A browser of its own for each take, so that none pays for the graphics of the last.
    browser = await launch();
    const context = await browser.newContext({ viewport: VIEW, deviceScaleFactor: 1 });
    await context.addInitScript(drawPointer);
    const page = await context.newPage();
    try {
      await take(page, new Hand(page));
    } catch (cause) {
      await page.screenshot({ path: join(out, `FAILED-${name}.png`) }).catch(() => undefined);
      throw cause;
    }
    await browser.close();
  }
  browser = await launch();
  await develop(browser);
} catch (cause) {
  failed = true;
  console.error(cause instanceof Error ? cause.message : cause);
} finally {
  await browser?.close();
  stop();
  rmSync(work, { recursive: true, force: true });
}
process.exitCode = failed ? 1 : 0;
