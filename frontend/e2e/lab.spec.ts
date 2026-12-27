/** The live laboratory: a world that plays, pauses and steps, and organisms that can be opened. */
import { expect, Lab, test, worldPicture } from './support';

test('the home page shows a world that is really running', async ({ page }) => {
  await page.goto('/');
  await expect(
    page.getByRole('heading', { level: 1, name: /A laboratory for artificial life/ }),
  ).toBeVisible();
  await expect(worldPicture(page)).toBeVisible();

  // The sentence under the title is read from the engine: its tick moves by itself.
  const account = page.getByText(/organisms are alive/);
  const tick = async () =>
    Number(/tick ([\d,]+)/.exec(await account.innerText())?.[1]?.replaceAll(',', ''));
  await expect.poll(tick, { timeout: 60_000 }).toBeGreaterThan(20);

  // And it stands still when the visitor asks it to.
  await page.getByRole('button', { name: 'Pause this world' }).click();
  await expect(page.getByRole('button', { name: 'Let this world run' })).toBeVisible();
  let last = -1;
  await expect
    .poll(
      async () => {
        const now = await tick();
        const still = now === last;
        last = now;
        return still;
      },
      { timeout: 30_000, intervals: [700] },
    )
    .toBe(true);
  const paused = await tick();
  await page.getByRole('button', { name: 'Let this world run' }).click();
  await expect.poll(tick, { timeout: 60_000 }).toBeGreaterThan(paused);
});

test('the lab opens on the world of the home page, and the world is given back on leaving', async ({
  page,
}) => {
  await page.goto('/');
  await expect(page.getByRole('navigation', { name: 'Primary' }).getByRole('status')).toContainText(
    'engine online',
  );
  const account = page.getByText(/organisms are alive/);
  await expect(account).toBeVisible({ timeout: 60_000 });
  const homeTick = async () =>
    Number(/tick ([\d,]+)/.exec(await account.innerText())?.[1]?.replaceAll(',', ''));
  await expect.poll(homeTick, { timeout: 60_000 }).toBeGreaterThan(5);
  const seen = await homeTick();

  // The world of the home page is the newest session on the server.
  const sessions = async () =>
    ((await (await page.request.get('/api/v1/sessions')).json()) as { id: string }[]).map(
      (session) => session.id,
    );
  const before = await sessions();
  const home = before.at(-1);
  expect(home).toBeDefined();

  await page.getByRole('link', { name: 'Open this world in the lab' }).click();
  await expect(page).toHaveURL(/\/world$/);
  const lab = new Lab(page);
  await expect(lab.world).toBeVisible();
  // The lab shows that same world, at least as far on as the home page showed it.
  await expect.poll(() => lab.session()).toBe(home);
  await expect.poll(() => lab.tick()).toBeGreaterThanOrEqual(seen);
  // And it started no second world beside it.
  expect(await sessions()).toEqual(before);

  // Leaving the lab gives the world back, as it does for a world the lab opened itself.
  await page.getByRole('link', { name: 'Experiments' }).click();
  await expect(page).toHaveURL(/\/experiments$/);
  await expect(page.getByRole('heading', { name: 'Ask the world a question' })).toBeVisible();
  await expect.poll(sessions).not.toContain(home);

  // Leaving the home page by another way gives its world back at once.
  await page.getByRole('link', { name: 'GENESIS home' }).click();
  await expect(page.getByText(/organisms are alive/)).toBeVisible({ timeout: 60_000 });
  const second = (await sessions()).at(-1);
  await page.getByRole('link', { name: 'Design an experiment' }).click();
  await expect(page).toHaveURL(/\/experiments$/);
  await expect.poll(sessions).not.toContain(second);
});

test('an address the app does not know still answers with the app', async ({ page }) => {
  await page.goto('/no/such/place');
  await expect(page.getByRole('heading', { name: 'This habitat does not exist.' })).toBeVisible();
  await page.getByRole('link', { name: 'Return to the surface' }).click();
  await expect(page).toHaveURL(/\/$/);
});

test('a world steps one tick at a time, plays, and says so when it pauses', async ({ page }) => {
  const lab = await Lab.open(page);
  expect(await lab.tick()).toBe(0);
  const founders = await lab.stat('Population');

  await lab.button('Step').click();
  await expect.poll(() => lab.tick()).toBe(1);
  await lab.button('Step').click();
  await expect.poll(() => lab.tick()).toBe(2);

  await lab.button('Play').click();
  await lab.expectStatus('running');
  await expect(lab.button('Step')).toBeDisabled();
  await expect.poll(() => lab.tick()).toBeGreaterThan(20);

  // The pause is announced by the server's own last frame, not assumed by the page.
  await lab.button('Pause').click();
  await lab.expectStatus('paused');
  await expect(lab.button('Play')).toBeVisible();
  await expect(lab.button('Step')).toBeEnabled();
  const stopped = await lab.tick();
  await page.waitForTimeout(700);
  expect(await lab.tick()).toBe(stopped);

  await lab.button('Reset').click();
  await expect.poll(() => lab.tick()).toBe(0);
  await expect.poll(() => lab.stat('Population')).toBe(founders);
});

test('the keyboard drives the lab', async ({ page }) => {
  const lab = await Lab.open(page);

  await page.keyboard.press('.');
  await expect.poll(() => lab.tick()).toBe(1);

  await page.keyboard.press('Space');
  await lab.expectStatus('running');
  await page.keyboard.press('Space');
  await lab.expectStatus('paused');

  await page.keyboard.press('?');
  await expect(page.getByText('play or pause')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByText('play or pause')).toBeHidden();

  await page.keyboard.press('h');
  await expect(lab.time).toBeHidden();
  await page.getByRole('button', { name: 'Show instruments' }).click();
  await expect(lab.time).toBeVisible();
});

test('an organism can be opened and followed through its family', async ({ page }) => {
  test.slow();
  const lab = await Lab.open(page);
  await lab.openTab('Organism');

  await lab.instruments.getByRole('button', { name: 'Earliest born' }).click();
  await expect(lab.instruments.getByText('Organism 0', { exact: true })).toBeVisible();
  const section = (name: string) => lab.instruments.getByRole('heading', { name, exact: true });
  for (const name of ['Body', 'Genome', 'Family']) await expect(section(name)).toBeVisible();
  await expect(lab.instruments.getByText(/Generation 0, born at tick 0/)).toBeVisible();

  // Senses are what it perceived in its latest tick: before the first tick there are none.
  await expect(lab.instruments.getByText('Newborn: it has not acted yet.')).toBeVisible();
  await expect(section('Senses')).toHaveCount(0);
  await lab.button('Step').click();
  await expect(section('Senses')).toBeVisible();

  // N and P walk through the living in the order they were born.
  await page.keyboard.press('n');
  await expect(lab.instruments.getByText('Organism 1', { exact: true })).toBeVisible();
  await page.keyboard.press('p');
  await expect(lab.instruments.getByText('Organism 0', { exact: true })).toBeVisible();

  // The first births of this world come between ticks 200 and 300. From then on an organism
  // has ancestors, and each of them can be opened.
  await lab.runUntil(300);
  await lab.instruments.getByRole('button', { name: 'Close' }).click();
  await lab.instruments.getByRole('button', { name: 'Latest generation' }).click();
  await expect(lab.instruments.getByText(/^Organism [\d,]+$/)).toBeVisible();
  const ancestors = lab.instruments.getByText('Ancestors').locator('..').getByRole('button');
  await expect(ancestors.first()).toBeVisible();
  const parent = (await ancestors.first().innerText()).trim();
  await ancestors.first().click();
  await expect(
    lab.instruments.getByText(`Organism ${Number(parent).toLocaleString('en-US')}`, {
      exact: true,
    }),
  ).toBeVisible();
});

test('the tree of life names the species of the run', async ({ page }) => {
  test.slow();
  const lab = await Lab.open(page);
  await lab.runUntil(120);
  await lab.openTab('Tree of life');
  await expect(lab.instruments.getByText(/living of/)).toBeVisible();
  const tree = lab.instruments.getByRole('group', { name: 'Tree of simulated species over time' });
  const species = tree.getByRole('button');
  await expect(species.first()).toBeVisible();

  // Choosing a species marks it as chosen; choosing it again lets go.
  await species.first().click();
  await expect(species.first()).toHaveAttribute('aria-pressed', 'true');
  await species.first().click();
  await expect(species.first()).toHaveAttribute('aria-pressed', 'false');
});

test('a world with memory shows what an organism remembers', async ({ page }) => {
  test.slow();
  const lab = await Lab.open(page, { preset: 'remembered-places' });
  await expect(lab.instruments.getByText('Places held')).toBeVisible();
  await expect(lab.instruments.getByText('Remembering line', { exact: true })).toBeVisible();

  const colour = page.getByRole('combobox', { name: 'Colour' });
  await colour.selectOption('memory');
  await expect(page.getByText('line founded without memory')).toBeVisible();

  await lab.runUntil(120);
  await lab.openTab('Organism');
  await lab.instruments.getByRole('button', { name: 'Earliest born' }).click();

  // Half of the founding lines remember. Walk on until one of them is open.
  const slots = lab.instruments.getByText(/\d of 4 slots in use/);
  const without = lab.instruments.getByText('Its line was founded without memory.', {
    exact: false,
  });
  const opened = lab.instruments.getByText(/^Organism [\d,]+$/);
  for (let step = 0; step < 40; step++) {
    await expect(slots.or(without).first()).toBeVisible();
    if (await slots.isVisible()) break;
    const before = (await opened.textContent()) ?? '';
    await page.keyboard.press('n');
    await expect(opened).not.toHaveText(before);
  }
  await expect(slots).toBeVisible();
  await expect(lab.instruments.getByRole('heading', { name: 'Memory', exact: true })).toBeVisible();

  // A world without memory offers none of this.
  await lab.choose('first-life');
  await expect(colour.getByRole('option', { name: 'Memory' })).toHaveCount(0);
  await expect(lab.instruments.getByText('Places held')).toHaveCount(0);
});
