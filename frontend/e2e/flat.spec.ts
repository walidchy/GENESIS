/** The lab in a browser that cannot draw in 3D: the flat map takes over and stays a working instrument. */
import type { Locator } from '@playwright/test';

import { expect, Lab, test } from './support';

interface Placed {
  id: number;
  /** Where the organism is drawn, in pixels from the top left of the map. */
  at: { x: number; y: number };
  /** Distance to its nearest neighbour, in pixels. */
  room: number;
}

test.beforeEach(async ({ page }) => {
  // Refuse every WebGL context, as a browser without 3D graphics does.
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (
      this: HTMLCanvasElement,
      kind: string,
      ...rest: unknown[]
    ) {
      return kind.startsWith('webgl') ? null : Reflect.apply(original, this, [kind, ...rest]);
    } as typeof original;
  });
});

/** Every organism of the open world with its place on the map, most isolated first. */
async function placed(lab: Lab, map: Locator): Promise<Placed[]> {
  const session = await lab.session();
  const { request } = lab.page;
  const world = (await (await request.get(`/api/v1/sessions/${session}/world`)).json()) as {
    width: number;
    height: number;
  };
  const frame = (await (await request.get(`/api/v1/sessions/${session}/frame`)).json()) as {
    organisms: { id: number[]; x: number[]; y: number[] };
  };
  const box = (await map.boundingBox()) ?? { width: 1, height: 1 };
  // The same fit as the map itself: the whole world, centred in the space it is given.
  const scale = Math.min(box.width / world.width, box.height / world.height);
  const left = (box.width - world.width * scale) / 2;
  const top = (box.height - world.height * scale) / 2;
  const { id, x, y } = frame.organisms;
  const spots = id.map((_, i) => ({ x: (x[i] ?? 0) * scale + left, y: (y[i] ?? 0) * scale + top }));
  return id
    .map((organism, i) => ({
      id: organism,
      at: spots[i] ?? { x: 0, y: 0 },
      room: Math.min(
        ...spots
          .filter((_, k) => k !== i)
          .map((other) => Math.hypot(other.x - (spots[i]?.x ?? 0), other.y - (spots[i]?.y ?? 0))),
      ),
    }))
    .sort((a, b) => b.room - a.room);
}

test('the flat map replaces the 3D view and opens the organism under a click', async ({ page }) => {
  const lab = await Lab.open(page);
  const map = page.getByLabel('Live flat map of the simulated world');
  await expect(map).toBeVisible();
  await expect(page.getByRole('img', { name: /three-dimensional/ })).toHaveCount(0);

  const [alone] = await placed(lab, map);
  expect(alone, 'an organism to click').toBeDefined();
  if (!alone) return;
  await map.click({ position: alone.at });
  await expect(lab.instruments.getByText(`Organism ${alone.id}`, { exact: true })).toBeVisible();
  await expect(lab.instruments.getByRole('heading', { name: 'Genome', exact: true })).toBeVisible();

  // A click on open ground, well away from it, lets go of the organism.
  await map.click({ position: { x: alone.at.x + alone.room / 2, y: alone.at.y } });
  await expect(lab.instruments.getByRole('button', { name: 'Earliest born' })).toBeVisible();

  // The colour legend still describes what the map draws.
  await page.getByRole('combobox', { name: 'Colour' }).selectOption('energy');
  await expect(page.getByText('starving')).toBeVisible();
});

test('a meteor placed on the flat map falls where the click was', async ({ page }) => {
  const lab = await Lab.open(page);
  const map = page.getByLabel('Live flat map of the simulated world');
  const [target] = await placed(lab, map);
  expect(target, 'an organism to aim at').toBeDefined();
  if (!target) return;
  await map.click({ position: target.at });
  await expect(lab.instruments.getByText(`Organism ${target.id}`, { exact: true })).toBeVisible();

  await page.getByRole('button', { name: 'Meteor', exact: true }).click();
  await expect(page.getByText(/click the ground to choose the place/)).toBeVisible();
  await map.click({ position: target.at });
  await expect(page.getByText(/click the ground to choose the place/)).toBeHidden();

  // The organism at the centre of the strike does not survive it.
  await lab.button('Step').click();
  await expect(lab.instruments.getByText(/It was killed by its environment at tick/)).toBeVisible();
  await lab.openTab('World');
  await expect(lab.instruments.getByText(/Meteor struck: [\d,]+ killed at once/)).toBeVisible();
});
