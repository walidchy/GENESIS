/** The 3D scene, which only a browser that draws with graphics acceleration is given. */
import { expect, Lab, test } from './support';

test('the flat map takes over when the browser takes the 3D context away, and the scene returns', async ({
  page,
}) => {
  const lab = await Lab.open(page);
  const scene = page.getByRole('img', {
    name: 'Live three-dimensional view of the simulated world',
  });
  test.skip(
    (await scene.count()) === 0,
    'this browser draws without graphics acceleration, so it has no scene to lose',
  );

  // A graphics reset, done the way the browser itself offers for testing one.
  await scene
    .locator('canvas')
    .evaluate((canvas: HTMLCanvasElement) =>
      canvas.getContext('webgl2')?.getExtension('WEBGL_lose_context')?.loseContext(),
    );
  const map = page.getByRole('img', { name: 'Live flat map of the simulated world' });
  await expect(map).toBeVisible();

  // The lab is still an instrument on the map: the world steps.
  await lab.button('Step').click();
  await expect.poll(() => lab.tick()).toBe(1);

  // A few seconds later the scene is back by itself.
  await expect(scene).toBeVisible({ timeout: 20_000 });
  await expect(map).toHaveCount(0);
  await lab.button('Step').click();
  await expect.poll(() => lab.tick()).toBe(2);
});
