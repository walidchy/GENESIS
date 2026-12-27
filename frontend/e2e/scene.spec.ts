/** The 3D scene, which only a browser that draws with graphics acceleration is given. */
import { expect, FLAT_MAP, Lab, SCENE, software, test } from './support';

test('a browser that draws in software is given the flat map and never the scene', async ({
  page,
}) => {
  test.skip(!software, 'the browser of this run draws with graphics acceleration');
  await Lab.open(page);
  // Such a browser still offers 3D graphics; what would draw them is named if this fails.
  const renderer = await page.evaluate(() => {
    const context = document.createElement('canvas').getContext('webgl2');
    const names = context?.getExtension('WEBGL_debug_renderer_info');
    if (!context) return 'no 3D graphics at all';
    return String(context.getParameter(names ? names.UNMASKED_RENDERER_WEBGL : context.RENDERER));
  });
  await expect(
    page.getByRole('img', { name: FLAT_MAP }),
    `the picture of the world in a browser that draws with: ${renderer}`,
  ).toBeVisible();
  await expect(page.getByRole('img', { name: SCENE })).toHaveCount(0);
});

test('the flat map takes over when the browser takes the 3D context away, and the scene returns', async ({
  page,
}) => {
  test.skip(software, 'a browser that draws in software has no scene to lose');
  const lab = await Lab.open(page);
  const scene = page.getByRole('img', { name: SCENE });

  // A graphics reset, done the way the browser itself offers for testing one.
  await scene
    .locator('canvas')
    .evaluate((canvas: HTMLCanvasElement) =>
      canvas.getContext('webgl2')?.getExtension('WEBGL_lose_context')?.loseContext(),
    );
  const map = page.getByRole('img', { name: FLAT_MAP });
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
