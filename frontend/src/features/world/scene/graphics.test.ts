import { afterEach, describe, expect, it, vi } from 'vitest';

import { acceleratedGraphics } from './graphics';

const INTEL = 'ANGLE (Intel, Intel(R) UHD Graphics (0x00004628) Direct3D11 vs_5_0 ps_5_0, D3D11)';
const RENDERER = 0x1f01;
const UNMASKED_RENDERER = 0x9246;

/** What the browser answers when a canvas is asked for a drawing context. */
function browserAnswers(answer: () => unknown) {
  return vi
    .spyOn(HTMLCanvasElement.prototype, 'getContext')
    .mockImplementation(answer as HTMLCanvasElement['getContext']);
}

/** A context drawn by the renderer of that name, which a page can hand back. */
function drawnBy(renderer: string) {
  const loseContext = vi.fn();
  const context = {
    RENDERER,
    getExtension: (name: string) =>
      name === 'WEBGL_debug_renderer_info'
        ? { UNMASKED_RENDERER_WEBGL: UNMASKED_RENDERER }
        : { loseContext },
    getParameter: (parameter: number) =>
      parameter === UNMASKED_RENDERER ? renderer : 'WebKit WebGL',
  };
  return { context, loseContext };
}

describe('acceleratedGraphics', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('asks for a context that a browser drawing in software refuses', () => {
    const asked = browserAnswers(() => null);
    expect(acceleratedGraphics()).toBe(false);
    expect(asked).toHaveBeenCalledWith('webgl2', { failIfMajorPerformanceCaveat: true });
  });

  it('says yes where a graphics processor draws, and hands the context back', () => {
    const { context, loseContext } = drawnBy(INTEL);
    browserAnswers(() => context);
    expect(acceleratedGraphics()).toBe(true);
    expect(loseContext).toHaveBeenCalledOnce();
  });

  it.each([
    'ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)',
    'llvmpipe (LLVM 15.0.7, 256 bits)',
    'softpipe',
    'ANGLE (Microsoft, Microsoft Basic Render Driver Direct3D11 vs_5_0 ps_5_0, D3D11)',
    'Apple Software Renderer',
  ])('says no where the context is granted and %s draws it', (renderer) => {
    const { context, loseContext } = drawnBy(renderer);
    browserAnswers(() => context);
    expect(acceleratedGraphics()).toBe(false);
    expect(loseContext).toHaveBeenCalledOnce();
  });

  it('reads the name the browser gives to everyone where it hides the real one', () => {
    const getParameter = vi.fn((parameter: number) =>
      parameter === RENDERER ? 'llvmpipe' : INTEL,
    );
    browserAnswers(() => ({ RENDERER, getExtension: () => null, getParameter }));
    expect(acceleratedGraphics()).toBe(false);
    expect(getParameter).toHaveBeenCalledWith(RENDERER);
  });

  it('says yes even where the context cannot be handed back', () => {
    browserAnswers(() => ({ RENDERER, getExtension: () => null, getParameter: () => INTEL }));
    expect(acceleratedGraphics()).toBe(true);
  });

  it('says no where asking fails outright', () => {
    browserAnswers(() => {
      throw new Error('blocked');
    });
    expect(acceleratedGraphics()).toBe(false);
  });
});
