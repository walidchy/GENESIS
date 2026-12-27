/** An experiment from the question to the exported record: designed, run, read, deleted. */
import { expect, test } from './support';

const NAME = 'Food supply, in miniature';

test('an experiment is designed, run on several seeds, read and exported', async ({ page }) => {
  test.setTimeout(240_000);
  await page.goto('/experiments');
  await expect(page.getByText(/No experiments yet\./)).toBeVisible();

  // A design with gaps is explained on the page instead of being sent.
  await page.getByRole('button', { name: 'Run the experiment' }).click();
  await expect(page.getByRole('alert')).toContainText('Give the experiment a name.');
  await expect(page.getByRole('alert')).toContainText('State the question the experiment asks.');

  await page.getByLabel('Name', { exact: true }).fill(NAME);
  await page
    .getByLabel('Question', { exact: true })
    .fill('Does food that regrows faster carry a larger population?');
  await page
    .getByLabel('Hypothesis, written before the runs')
    .fill('Yes: three times the regrowth feeds clearly more organisms.');
  await page.getByLabel('Starting world').selectOption('first-life');
  await page.getByLabel('Parameter to vary').selectOption('resources.regen_rate');

  // The first condition starts as the world's own value, so one condition is always the control.
  const own = page.getByRole('textbox', { name: 'Condition 1' });
  await expect(own).toHaveValue('4');
  await page.getByRole('textbox', { name: 'Condition 2' }).fill('4');
  await page.getByLabel('Seeds per condition').fill('3');
  await page.getByLabel('Ticks per run').fill('300');
  await page.getByRole('button', { name: 'Run the experiment' }).click();
  await expect(page.getByText('This value is already a condition.')).toBeVisible();

  await page.getByRole('textbox', { name: 'Condition 2' }).fill('12');
  await expect(
    page.getByText('2 conditions × 3 seeds = 6 runs, 1,800 ticks in total'),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Run the experiment' }).click();

  // The runs happen in worker processes; the page follows them to the end.
  await expect(page.getByRole('heading', { name: NAME })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'What the runs show' })).toBeVisible({
    timeout: 180_000,
  });
  await expect(page.getByText('finished', { exact: true }).first()).toBeVisible();
  await expect(
    page.getByText('2 conditions × 3 seeds × 300 ticks, starting from first-life'),
  ).toBeVisible();

  // One row per condition, each counting three independent runs.
  const rows = page.getByRole('table').first().getByRole('row');
  await expect(rows).toHaveCount(3);
  await expect(rows.nth(1)).toContainText('regen rate 4');
  await expect(rows.nth(2)).toContainText('regen rate 12');
  for (const row of [rows.nth(1), rows.nth(2)]) {
    await expect(row.getByRole('cell').nth(1)).toHaveText('3');
  }
  await expect(page.getByText('Null hypothesis')).toBeVisible();
  await expect(page.getByText(/Decision at α = 0\.05/)).toBeVisible();

  // Looking at another outcome is allowed, and labelled as exploration.
  await page.getByLabel('Outcome').selectOption('births');
  await expect(page.getByText(/not the outcome declared before the runs/)).toBeVisible();
  await page.getByLabel('Outcome').selectOption('mean_population');
  await expect(page.getByText(/not the outcome declared before the runs/)).toBeHidden();

  // The record leaves the page in three forms, and each holds the six runs.
  const csvLink = page.getByRole('link', { name: 'One row per run (CSV)' });
  const csv = await (await page.request.get((await csvLink.getAttribute('href')) ?? '')).text();
  const lines = csv.trim().split(/\r?\n/);
  expect(lines).toHaveLength(7);
  expect(lines[0]).toContain('seed');
  expect(lines[0]).toContain('state_hash');
  expect(lines[0]).toContain('mean_population');

  const jsonLink = page.getByRole('link', { name: 'Full record (JSON)' });
  const record = (await (
    await page.request.get((await jsonLink.getAttribute('href')) ?? '')
  ).json()) as {
    result_version: number;
    spec: { name: string };
    runs: { seed: number; condition: string; state_hash: string }[];
  };
  expect(record.result_version).toBe(2);
  expect(record.spec.name).toBe(NAME);
  expect(record.runs).toHaveLength(6);
  expect(new Set(record.runs.map((run) => run.seed))).toEqual(new Set([1, 2, 3]));
  for (const run of record.runs) expect(run.state_hash).toMatch(/^[0-9a-f]{64}$/);

  const reportLink = page.getByRole('link', { name: 'Printable report' });
  const report = await page.request.get((await reportLink.getAttribute('href')) ?? '');
  expect(report.ok()).toBe(true);
  expect(report.headers()['content-type']).toContain('text/html');
  expect(await report.text()).toContain(NAME);

  // It is kept in the list until it is deleted.
  const list = page.getByRole('navigation', { name: 'Experiments' });
  await expect(list.getByRole('button', { name: new RegExp(NAME) })).toBeVisible();
  await page.reload();
  await expect(list.getByRole('button', { name: new RegExp(NAME) })).toBeVisible();
  await list.getByRole('button', { name: new RegExp(NAME) }).click();
  await expect(page.getByRole('heading', { name: 'What the runs show' })).toBeVisible();
  await page.getByRole('button', { name: 'Delete', exact: true }).click();
  await page.getByRole('button', { name: 'Delete it' }).click();
  await expect(list.getByRole('button', { name: new RegExp(NAME) })).toHaveCount(0);
});

test('a design file is accepted, a broken one is explained, and a rerun repeats every run', async ({
  page,
}) => {
  test.setTimeout(240_000);
  await page.goto('/experiments');
  const file = page.locator('input[type="file"]');
  const list = page.getByRole('navigation', { name: 'Experiments' });

  await file.setInputFiles({
    name: 'broken.json',
    mimeType: 'application/json',
    buffer: Buffer.from('{ "name": "half a design" '),
  });
  await expect(page.getByRole('alert')).toContainText('The file is not valid JSON.');

  // The format of the command line: `python -m app.cli experiment design.json`.
  const design = {
    name: 'From a file',
    question: 'Does a larger founding population end larger?',
    hypothesis: '',
    preset: 'first-life',
    base: {},
    conditions: [
      { label: 'founders 60', overrides: { 'organisms.initial_population': 60 } },
      { label: 'founders 120', overrides: { 'organisms.initial_population': 120 } },
    ],
    control: null,
    seeds: [11, 12],
    ticks: 200,
    primary_outcome: 'final_population',
  };
  const upload = { name: 'design.json', mimeType: 'application/json' };

  /** Run the design once more and return its table of runs, then delete the experiment. */
  const runOnce = async (): Promise<string> => {
    await file.setInputFiles({ ...upload, buffer: Buffer.from(JSON.stringify(design)) });
    await expect(page.getByRole('heading', { name: 'From a file' })).toBeVisible();
    await expect(page.getByText('finished', { exact: true }).first()).toBeVisible({
      timeout: 180_000,
    });
    await expect(page.getByRole('table').first().getByRole('row')).toHaveCount(3);
    const link = page.getByRole('link', { name: 'One row per run (CSV)' });
    const table = await (await page.request.get((await link.getAttribute('href')) ?? '')).text();
    await page.getByRole('button', { name: 'Delete', exact: true }).click();
    await page.getByRole('button', { name: 'Delete it' }).click();
    await expect(list.getByRole('button', { name: /From a file/ })).toHaveCount(0);
    return table;
  };

  const first = await runOnce();
  expect(first.trim().split(/\r?\n/)).toHaveLength(5);
  // Same design, same seeds: every run ends in the same state, hash for hash.
  await page.getByRole('button', { name: 'New experiment' }).click();
  expect(await runOnce()).toBe(first);
});
