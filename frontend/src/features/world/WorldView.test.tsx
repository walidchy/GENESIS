import { act, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { SceneOptions } from './scene/WorldScene';
import { WorldView } from './WorldView';

const graphics = vi.hoisted(() => ({ accelerated: true }));
const scenes = vi.hoisted(() => ({
  loaded: 0,
  fails: false,
  built: [] as { container: HTMLElement; options: SceneOptions; disposed: boolean }[],
}));

vi.mock('./scene/graphics', () => ({ acceleratedGraphics: () => graphics.accelerated }));
vi.mock('./scene/WorldScene', () => {
  scenes.loaded += 1;
  class WorldScene {
    stats = null;
    private readonly record;
    constructor(container: HTMLElement, options: SceneOptions) {
      if (scenes.fails) throw new Error('no context');
      this.record = { container, options, disposed: false };
      scenes.built.push(this.record);
    }
    dispose() {
      this.record.disposed = true;
    }
    clear() {}
    setMode() {}
    setHighlight() {}
    setSenseRadius() {}
    setMemory() {}
    setFollowing() {}
    setPlacing() {}
    setDrawing() {}
    setInsets() {}
  }
  return { WorldScene };
});

function renderView(onFlat = vi.fn()) {
  render(
    <WorldView
      world={null}
      frameRef={{ current: null }}
      onFrame={() => () => undefined}
      sessionId={null}
      mode="species"
      selected={null}
      species={null}
      senseRadius={0}
      memory={null}
      following={false}
      placing={null}
      insets={{ right: 0, bottom: 0 }}
      onSelect={vi.fn()}
      onPlace={vi.fn()}
      onFlat={onFlat}
    />,
  );
  return onFlat;
}

const scene = () => screen.queryByRole('img', { name: /three-dimensional view/ });
const map = () => screen.queryByRole('img', { name: 'Live flat map of the simulated world' });

describe('WorldView', () => {
  afterEach(() => {
    vi.useRealTimers();
    graphics.accelerated = true;
    scenes.fails = false;
    scenes.built.length = 0;
  });

  it('builds the 3D scene where the browser draws with graphics acceleration', async () => {
    const onFlat = renderView();
    await waitFor(() => expect(scenes.built).toHaveLength(1));
    expect(scenes.built[0]?.container).toBe(scene());
    expect(map()).toBeNull();
    expect(onFlat).toHaveBeenLastCalledWith(false);
  });

  it('shows the flat map without it, and never loads the scene', () => {
    graphics.accelerated = false;
    const before = scenes.loaded;
    const onFlat = renderView();
    expect(map()).not.toBeNull();
    expect(scene()).toBeNull();
    expect(onFlat).toHaveBeenLastCalledWith(true);
    expect(scenes.loaded).toBe(before);
    expect(scenes.built).toHaveLength(0);
  });

  it('falls back to the flat map when the scene cannot be built after all', async () => {
    scenes.fails = true;
    const onFlat = renderView();
    await waitFor(() => expect(map()).not.toBeNull());
    expect(scene()).toBeNull();
    expect(onFlat).toHaveBeenLastCalledWith(true);
  });

  it('shows the flat map when the browser takes the context away, then tries the scene once more', async () => {
    vi.useFakeTimers();
    const onFlat = renderView();
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(scenes.built).toHaveLength(1);

    // A graphics reset: the scene is given up and the map takes over at once.
    act(() => scenes.built[0]?.options.onLost?.());
    expect(map()).not.toBeNull();
    expect(scenes.built[0]?.disposed).toBe(true);
    expect(onFlat).toHaveBeenLastCalledWith(true);

    // A moment later the browser draws with acceleration again, and the scene is rebuilt.
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(scenes.built).toHaveLength(2);
    expect(scene()).not.toBeNull();
    expect(onFlat).toHaveBeenLastCalledWith(false);

    // A second loss is taken as the browser's last word: the map stays.
    act(() => scenes.built[1]?.options.onLost?.());
    await act(() => vi.advanceTimersByTimeAsync(60_000));
    expect(scenes.built).toHaveLength(2);
    expect(map()).not.toBeNull();
    expect(onFlat).toHaveBeenLastCalledWith(true);
  });

  it('keeps the flat map after a lost context if acceleration has not come back', async () => {
    vi.useFakeTimers();
    renderView();
    await act(() => vi.advanceTimersByTimeAsync(0));
    graphics.accelerated = false;
    act(() => scenes.built[0]?.options.onLost?.());
    await act(() => vi.advanceTimersByTimeAsync(60_000));
    expect(scenes.built).toHaveLength(1);
    expect(map()).not.toBeNull();
  });
});
