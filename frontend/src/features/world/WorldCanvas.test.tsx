import { render } from '@testing-library/react';

import { FRAME, WORLD } from '../../test/engine';
import type { Frame, WorldSummary } from '../../types/api';
import type * as Render from './render';
import { drawWorld, type Look } from './render';
import { WorldCanvas } from './WorldCanvas';

vi.mock('./render', async (original) => ({
  ...(await original<typeof Render>()),
  drawWorld: vi.fn(),
  paintBiomes: vi.fn(() => document.createElement('canvas')),
}));

const world = WORLD as unknown as WorldSummary;
const LOOK: Look = { mode: 'species', slots: 0, selected: null, sight: 0 };

/** The screen refreshes when the test says so. */
let refresh: FrameRequestCallback = () => undefined;
const refreshes = (times: number) => {
  for (let i = 0; i < times; i += 1) refresh(0);
};
let width = 800;

beforeEach(() => {
  width = 800;
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
    refresh = callback;
    return 1;
  });
  vi.stubGlobal('cancelAnimationFrame', () => undefined);
  vi.spyOn(Element.prototype, 'clientWidth', 'get').mockImplementation(() => width);
  vi.spyOn(Element.prototype, 'clientHeight', 'get').mockReturnValue(600);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(
    {} as unknown as CanvasRenderingContext2D,
  );
  vi.mocked(drawWorld).mockClear();
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('WorldCanvas', () => {
  it('draws a frame once, however often the screen refreshes', () => {
    const frameRef = { current: { ...FRAME } as unknown as Frame };
    render(<WorldCanvas world={world} frameRef={frameRef} look={LOOK} />);
    refreshes(30);
    expect(drawWorld).toHaveBeenCalledTimes(1);
  });

  it('draws again for a new frame, another look and another size, and only then', () => {
    const frameRef = { current: { ...FRAME } as unknown as Frame };
    const { rerender } = render(<WorldCanvas world={world} frameRef={frameRef} look={LOOK} />);
    refreshes(3);

    frameRef.current = { ...FRAME } as unknown as Frame;
    refreshes(3);
    expect(drawWorld).toHaveBeenCalledTimes(2);

    // The page hands over a new object on every render; the same look in it changes nothing.
    rerender(<WorldCanvas world={world} frameRef={frameRef} look={{ ...LOOK }} />);
    refreshes(3);
    expect(drawWorld).toHaveBeenCalledTimes(2);

    rerender(<WorldCanvas world={world} frameRef={frameRef} look={{ ...LOOK, selected: 7 }} />);
    refreshes(3);
    expect(drawWorld).toHaveBeenCalledTimes(3);
    expect(vi.mocked(drawWorld).mock.lastCall?.[6]).toMatchObject({ selected: 7 });

    width = 640;
    refreshes(3);
    expect(drawWorld).toHaveBeenCalledTimes(4);
  });

  it('draws nothing while there is no frame to show', () => {
    render(<WorldCanvas world={world} frameRef={{ current: null }} look={LOOK} />);
    refreshes(5);
    expect(drawWorld).not.toHaveBeenCalled();
  });
});
