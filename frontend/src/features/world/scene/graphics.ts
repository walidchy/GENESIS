/**
 * Whether this browser can draw the 3D scene with graphics acceleration.
 *
 * A browser without acceleration still offers WebGL and draws it with the processor. The scene
 * is refused there on purpose. Measured on the development laptop, a browser drawing in software
 * showed ten pictures a second at the lightest level and kept every core so busy that the engine
 * beside it fell from 39 ticks a second to between 2 and 7 (docs/research/performance.md). The
 * flat map costs almost nothing, so that is what such a browser shows.
 *
 * The browser is asked first, with the attribute made for the question. Its answer is not
 * enough: Edge started with `--use-angle=swiftshader` grants the context and draws it in
 * software. So the name of what would draw is read too.
 *
 * It lives apart from the scene so that asking does not download Three.js.
 */

/** How the software renderers name themselves: Chromium's, Mesa's two, Windows' and Apple's. */
const SOFTWARE = /swiftshader|llvmpipe|softpipe|basic render|software/i;

export function acceleratedGraphics(): boolean {
  try {
    const context = document
      .createElement('canvas')
      .getContext('webgl2', { failIfMajorPerformanceCaveat: true });
    if (!context) return false;
    const names = context.getExtension('WEBGL_debug_renderer_info');
    const renderer: unknown = context.getParameter(
      names ? names.UNMASKED_RENDERER_WEBGL : context.RENDERER,
    );
    // Browsers keep only a few contexts alive at once, so this one is handed back at once.
    context.getExtension('WEBGL_lose_context')?.loseContext();
    return !SOFTWARE.test(String(renderer));
  } catch {
    return false;
  }
}
