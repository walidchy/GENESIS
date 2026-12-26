/** Time: a past moment branched into a new timeline, and a moment saved to a file and reopened. */
import { readFile } from 'node:fs/promises';

import type { APIRequestContext } from '@playwright/test';

import { expect, Lab, test } from './support';

interface Timeline {
  tick: number;
  parent: string | null;
  branch_tick: number | null;
  series: Record<string, number[]>;
}

async function timelineOf(request: APIRequestContext, session: string): Promise<Timeline> {
  const response = await request.get(`/api/v1/sessions/${session}/timeline?points=2000`);
  expect(response.ok(), 'the timeline is served').toBe(true);
  return (await response.json()) as Timeline;
}

test('a branch that changes nothing repeats the original, which stays as it was', async ({
  page,
}) => {
  test.slow();
  const lab = await Lab.open(page);
  const end = await lab.runUntil(240);
  const original = (await lab.session()) ?? '';

  // Pick a moment in the middle of the recorded past by clicking the population chart.
  const chart = lab.time.getByRole('img', {
    name: 'Population over time. Click to pick a past moment.',
  });
  expect((await timelineOf(page.request, original)).tick).toBe(end);
  await lab.pastReadUpTo(end);
  const box = (await chart.boundingBox()) ?? { width: 0, height: 0 };
  await chart.click({ position: { x: box.width / 2, y: box.height / 2 } });
  const pickedText = await lab.time.getByText(/From tick/).innerText();
  const picked = Number(/From tick\s+([\d,]+)/.exec(pickedText)?.[1]?.replaceAll(',', ''));
  expect(picked).toBeGreaterThan(0);
  expect(picked).toBeLessThan(end);

  await lab.button('Branch').click();
  const timelines = page.getByRole('navigation', { name: 'Timelines' });
  await expect(timelines.getByRole('button', { name: /Branch 1/ })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect.poll(() => lab.tick()).toBe(picked);
  const branch = (await lab.session()) ?? '';
  expect(branch).not.toBe(original);

  // Run the branch past the point the original reached. With nothing changed, a deterministic
  // engine must record the very same numbers at every tick both timelines sampled.
  await lab.runUntil(end);
  const first = await timelineOf(page.request, original);
  const second = await timelineOf(page.request, branch);
  expect(second.parent).toBe(original);
  expect(second.branch_tick).toBe(picked);
  let compared = 0;
  for (const name of ['population', 'births', 'deaths', 'food', 'mean_energy']) {
    const recorded = new Map(first.series.tick?.map((tick, i) => [tick, first.series[name]?.[i]]));
    second.series.tick?.forEach((tick, i) => {
      if (tick <= picked || !recorded.has(tick)) return;
      expect(second.series[name]?.[i], `${name} at tick ${tick}`).toBe(recorded.get(tick));
      compared += 1;
    });
  }
  expect(compared, 'ticks after the branch point that both timelines recorded').toBeGreaterThan(20);

  // The original was not touched by any of this.
  await timelines.getByRole('button', { name: 'Original' }).click();
  await expect(timelines.getByRole('button', { name: 'Original' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect.poll(() => lab.tick()).toBe(end);
  expect((await timelineOf(page.request, original)).tick).toBe(end);
});

test('a branch that starts with a drought departs from the original', async ({ page }) => {
  test.slow();
  const lab = await Lab.open(page, { preset: 'first-life' });
  const end = await lab.runUntil(200);
  const original = (await lab.session()) ?? '';
  await lab.pastReadUpTo(end);

  await lab.moment.focus();
  await page.keyboard.press('Home');
  await expect(lab.time.getByText(/From tick/)).toBeVisible();
  await lab.time.getByRole('combobox').last().selectOption('drought');
  await lab.button('Branch').click();

  const timelines = page.getByRole('navigation', { name: 'Timelines' });
  await expect(timelines.getByRole('button', { name: /Branch 1/ })).toBeVisible();
  await expect.poll(() => lab.tick()).toBe(0);
  // Nothing has happened yet: an event begins with the next tick, and the page says so.
  const header = page.locator('header');
  await expect(header.getByText('Drought, starts with the next tick')).toBeVisible();
  await lab.button('Step').click();
  await expect(header.getByText('Drought, 599 ticks left')).toBeVisible();
  await expect(header.getByText(/starts with the next tick/)).toHaveCount(0);

  await lab.runUntil(end);
  const first = await timelineOf(page.request, original);
  const second = await timelineOf(page.request, (await lab.session()) ?? '');
  const at = (timeline: Timeline, tick: number) =>
    timeline.series.food?.[timeline.series.tick?.indexOf(tick) ?? -1];
  const shared = (second.series.tick ?? []).filter(
    (tick) => tick > 100 && tick <= end && (first.series.tick ?? []).includes(tick),
  );
  expect(shared.length).toBeGreaterThan(10);
  // Food regrows at a tenth of its rate during a drought, so the branch holds much less of
  // it. The engine alone gives a little over a third of the original's food over these ticks.
  const total = (timeline: Timeline) =>
    shared.reduce((sum, tick) => sum + (at(timeline, tick) ?? 0), 0);
  expect(total(second)).toBeLessThan(total(first) * 0.6);
});

test('a moment saved to a file opens again as the same moment', async ({ page }) => {
  test.slow();
  const lab = await Lab.open(page);
  const tick = await lab.runUntil(120);
  const figures = async () => ({
    population: await lab.stat('Population'),
    births: await lab.stat('Births'),
    deaths: await lab.stat('Deaths'),
    food: await lab.stat('Food'),
  });
  const before = await figures();

  const [download] = await Promise.all([page.waitForEvent('download'), lab.saveLink.click()]);
  expect(download.suggestedFilename()).toMatch(new RegExp(`^genesis-.+-tick-${tick}\\.npz$`));
  const file = await download.path();
  // A snapshot is a zip of arrays with a JSON header: it starts with the zip signature.
  expect((await readFile(file)).subarray(0, 2).toString('latin1')).toBe('PK');

  // Leave for another world, then open the saved moment.
  await lab.choose('first-life');
  await page.locator('input[type="file"][accept=".npz"]').setInputFiles(file);
  await expect(lab.world).toHaveValue('');
  await expect(lab.world.locator('option:checked')).toHaveText('Restored world');
  await expect.poll(() => lab.tick()).toBe(tick);
  await lab.expectStatus('paused');
  await expect.poll(figures).toEqual(before);

  // A file that is not a snapshot is refused with an explanation, and the world stays open.
  await page.locator('input[type="file"][accept=".npz"]').setInputFiles({
    name: 'not-a-snapshot.npz',
    mimeType: 'application/octet-stream',
    buffer: Buffer.from('this is not a snapshot'),
  });
  await expect(page.getByRole('alert')).toBeVisible();
  expect(await lab.tick()).toBe(tick);
});
