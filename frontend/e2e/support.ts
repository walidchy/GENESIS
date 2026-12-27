/**
 * Shared ground for the browser tests: a page that fails a test on its own errors, and the few
 * moves every lab test makes. Everything is located the way a person finds it, by role and name.
 */
import { expect, test as base, type Locator, type Page } from '@playwright/test';

export const test = base.extend<{ problems: string[] }>({
  // Whatever else a test checks, it fails if the page throws, logs an error, or the server
  // answers with a failure of its own.
  problems: [
    async ({ page }, provide) => {
      const problems: string[] = [];
      page.on('pageerror', (error) => problems.push(`uncaught: ${error.message}`));
      page.on('response', (response) => {
        if (response.status() >= 500) problems.push(`${response.status()} ${response.url()}`);
      });
      page.on('console', (message) => {
        if (message.type() !== 'error') return;
        // The browser logs every failed request itself. A 404 for a world that was just closed
        // is expected; a server failure is caught above.
        if (message.text().startsWith('Failed to load resource')) return;
        problems.push(message.text());
      });
      await provide(problems);
      expect(problems, 'errors raised by the page').toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

const number = (text: string) => Number(text.replaceAll(',', ''));

/** The two pictures of a world, by the names a screen reader gives them. */
export const SCENE = 'Live three-dimensional view of the simulated world';
export const FLAT_MAP = 'Live flat map of the simulated world';

/**
 * Whether the browser of this run was started without graphics acceleration (see
 * playwright.config.ts). The tests do not ask the page which picture it chose: they know which
 * one such a browser must be given.
 */
export const software = Boolean(process.env.GENESIS_E2E_SOFTWARE);

/** The picture of the world the browser of this run must be given. */
export function worldPicture(page: Page): Locator {
  return page.getByRole('img', { name: software ? FLAT_MAP : SCENE });
}

/** The live laboratory, as a person uses it. */
export class Lab {
  constructor(readonly page: Page) {}

  /**
   * Open the lab and wait for its first world. `quality` 3 is the lightest 3D rendering; a
   * browser without graphics acceleration shows the flat map whatever is asked.
   */
  static async open(page: Page, options: { preset?: string; quality?: number } = {}): Promise<Lab> {
    const lab = new Lab(page);
    await page.goto(`/world?quality=${options.quality ?? 3}`);
    await lab.settled();
    if (options.preset) await lab.choose(options.preset);
    return lab;
  }

  get world(): Locator {
    return this.page.getByRole('combobox', { name: 'World' });
  }

  get time(): Locator {
    return this.page.getByRole('region', { name: 'Time' });
  }

  get instruments(): Locator {
    return this.page.getByRole('complementary', { name: 'Instruments' });
  }

  button(name: string): Locator {
    return this.time.getByRole('button', { name, exact: true });
  }

  get saveLink(): Locator {
    return this.page.getByRole('link', { name: 'Save this exact moment to a file' });
  }

  /** The id of the open world on the server, read from its save link; null while none is open. */
  async session(): Promise<string | null> {
    if ((await this.saveLink.count()) === 0) return null;
    const href = (await this.saveLink.getAttribute('href')) ?? '';
    return /sessions\/([^/]+)\/snapshot/.exec(href)?.[1] ?? null;
  }

  /**
   * Wait until a world is open, paused, and its first frame has arrived. Before that the page
   * already shows "paused" and "tick 0", so the population is what tells the two apart.
   */
  async settled(): Promise<void> {
    await expect(this.saveLink).toBeVisible();
    await this.expectStatus('paused');
    await this.openTab('World');
    await expect.poll(() => this.stat('Population')).toBeGreaterThan(0);
  }

  async choose(preset: string): Promise<void> {
    const before = await this.session();
    await this.world.selectOption(preset);
    await expect.poll(() => this.session()).not.toBe(before);
    await expect.poll(() => this.session()).not.toBeNull();
    await expect.poll(() => this.tick()).toBe(0);
    await this.settled();
  }

  /** What the page says the world is doing, so that a failure names what it said instead. */
  async expectStatus(status: 'paused' | 'running' | 'stopped' | 'extinct'): Promise<void> {
    await expect(this.page.getByRole('status', { name: 'State of the world' })).toHaveText(status);
  }

  async tick(): Promise<number> {
    const text = await this.time.locator('p', { hasText: /^tick [\d,]+$/ }).innerText();
    return number(/tick ([\d,]+)/.exec(text)?.[1] ?? 'NaN');
  }

  /** A figure of the World tab, by its label. */
  async stat(label: string): Promise<number> {
    const tile = this.instruments.locator('div', {
      has: this.page.getByText(label, { exact: true }),
    });
    return number(await tile.last().locator('p').last().innerText());
  }

  /**
   * Run as fast as the lab offers until at least `target`, then pause. Returns the tick the
   * world stopped at, which is usually a little past the target.
   *
   * The speed is whatever the machine gives: a throttled laptop with a browser open manages a
   * few ticks per second, a desktop several hundred. The wait therefore grows with the distance
   * to run and gives up only below two and a half ticks per second.
   */
  async runUntil(target: number): Promise<number> {
    const distance = Math.max(0, target - (await this.tick()));
    await this.time.getByRole('combobox', { name: 'Speed' }).selectOption('480');
    await this.button('Play').click();
    await expect
      .poll(() => this.tick(), { timeout: 30_000 + distance * 400 })
      .toBeGreaterThanOrEqual(target);
    await this.button('Pause').click();
    await this.expectStatus('paused');
    // The last frame of a run carries the tick the world stopped at.
    let last = -1;
    await expect
      .poll(async () => {
        const now = await this.tick();
        const still = now === last;
        last = now;
        return still;
      })
      .toBe(true);
    return last;
  }

  get moment(): Locator {
    return this.time.getByRole('slider', { name: 'Moment to branch from' });
  }

  /** Wait until the dock has read the recorded past up to `tick` (it asks again every 1.2 s). */
  async pastReadUpTo(tick: number): Promise<void> {
    await expect(this.moment).toHaveAttribute('max', String(tick));
  }

  async openTab(name: 'World' | 'Tree of life' | 'Organism'): Promise<void> {
    await this.instruments.getByRole('tab', { name, exact: true }).click();
  }
}
