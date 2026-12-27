/**
 * The laboratory for the scripts that show it (tour.mjs and film.mjs): find its controls by the
 * names on the page, open a world, run it to a moment, and design an experiment.
 */
import { until } from './stage.mjs';

const number = (text) => Number(String(text).replaceAll(',', ''));

/** The live laboratory, driven the way a person drives it: by the names on the page. */
export class Lab {
  constructor(page, origin) {
    this.page = page;
    this.origin = origin;
    this.time = page.getByRole('region', { name: 'Time' });
    this.instruments = page.getByRole('complementary', { name: 'Instruments' });
    this.saveLink = page.getByRole('link', { name: 'Save this exact moment to a file' });
  }

  async session() {
    if ((await this.saveLink.count()) === 0) return null;
    const href = (await this.saveLink.getAttribute('href')) ?? '';
    return /sessions\/([^/]+)\/snapshot/.exec(href)?.[1] ?? null;
  }

  async tick() {
    const text = await this.time.locator('p', { hasText: /^tick [\d,]+$/ }).innerText();
    return number(/tick ([\d,]+)/.exec(text)?.[1] ?? 'NaN');
  }

  async stat(label) {
    const tile = this.instruments.locator('div', {
      has: this.page.getByText(label, { exact: true }),
    });
    return number(await tile.last().locator('p').last().innerText());
  }

  async tab(name) {
    await this.instruments.getByRole('tab', { name, exact: true }).click();
  }

  async settled() {
    await this.saveLink.waitFor();
    await this.tab('World');
    await until('the first frame of the world', async () => (await this.stat('Population')) > 0);
  }

  async open(preset) {
    await this.page.goto(`${this.origin}/world`);
    await this.settled();
    if (!preset) return;
    const before = await this.session();
    await this.page.getByRole('combobox', { name: 'World' }).selectOption(preset);
    await until(`the world ${preset}`, async () => {
      const now = await this.session();
      return now !== null && now !== before;
    });
    await until('tick 0', async () => (await this.tick()) === 0);
    await this.settled();
  }

  async runUntil(target) {
    await this.time.getByRole('combobox', { name: 'Speed' }).selectOption('480');
    await this.time.getByRole('button', { name: 'Play', exact: true }).click();
    return this.haltAt(target);
  }

  /** Let a running world reach at least `target`, then pause it. Returns the tick it stands at. */
  async haltAt(target) {
    await until(`tick ${target}`, async () => (await this.tick()) >= target, 600_000);
    await this.time.getByRole('button', { name: 'Pause', exact: true }).click();
    await this.page.locator('header').getByText('paused', { exact: true }).waitFor();
    let last = -1;
    await until('the world to stand still', async () => {
      const now = await this.tick();
      const still = now === last;
      last = now;
      return still;
    });
    return last;
  }

  /** Run to at least `target` and on until it is day there, so that the picture is lit. */
  async runUntilDay(target) {
    const day = this.page.locator('header').getByText('day', { exact: true });
    await this.time.getByRole('combobox', { name: 'Speed' }).selectOption('480');
    await this.time.getByRole('button', { name: 'Play', exact: true }).click();
    await until(
      `tick ${target} by day`,
      async () => (await this.tick()) >= target && (await day.count()) > 0,
      900_000,
    );
    await this.time.getByRole('button', { name: 'Pause', exact: true }).click();
    await this.page.locator('header').getByText('paused', { exact: true }).waitFor();
  }
}

/** Fill in a small experiment, ready to run: three conditions, six seeds each. */
export async function designExperiment(page, origin) {
  await page.goto(`${origin}/experiments`);
  await page.getByLabel('Name', { exact: true }).fill('Food supply and population');
  await page
    .getByLabel('Question', { exact: true })
    .fill('Does food that regrows faster carry a larger population?');
  await page
    .getByLabel('Hypothesis, written before the runs')
    .fill('Yes: the mean population rises with the regrowth rate.');
  await page.getByLabel('Starting world').selectOption('first-life');
  await page.getByLabel('Parameter to vary').selectOption('resources.regen_rate');
  await page.getByRole('textbox', { name: 'Condition 2' }).fill('8');
  await page.getByRole('button', { name: 'Add a condition' }).click();
  await page.getByRole('textbox', { name: 'Condition 3' }).fill('12');
  await page.getByLabel('Seeds per condition').fill('6');
  await page.getByLabel('Ticks per run').fill('600');
}
