import { afterEach, describe, expect, it, vi } from 'vitest';

import { acceleratedGraphics } from './graphics';

/** What the browser answers when a canvas is asked for a drawing context. */
function browserAnswers(answer: () => unknown) {
  return vi
    .spyOn(HTMLCanvasElement.prototype, 'getContext')
    .mockImplementation(answer as HTMLCanvasElement['getContext']);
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

  it('says yes where the context is granted, and hands the context back', () => {
    const loseContext = vi.fn();
    const getExtension = vi.fn(() => ({ loseContext }));
    browserAnswers(() => ({ getExtension }));
    expect(acceleratedGraphics()).toBe(true);
    expect(getExtension).toHaveBeenCalledWith('WEBGL_lose_context');
    expect(loseContext).toHaveBeenCalledOnce();
  });

  it('says yes even where the context cannot be handed back', () => {
    browserAnswers(() => ({ getExtension: () => null }));
    expect(acceleratedGraphics()).toBe(true);
  });

  it('says no where asking fails outright', () => {
    browserAnswers(() => {
      throw new Error('blocked');
    });
    expect(acceleratedGraphics()).toBe(false);
  });
});
