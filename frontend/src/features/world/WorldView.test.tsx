import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { WorldView } from './WorldView';

const graphics = vi.hoisted(() => ({ accelerated: true }));
const scenes = vi.hoisted(() => ({ loaded: 0, built: [] as unknown[], fails: false }));

vi.mock('./scene/graphics', () => ({ acceleratedGraphics: () => graphics.accelerated }));
vi.mock('./scene/WorldScene', () => {
  scenes.loaded += 1;
  class WorldScene {
    stats = null;
    constructor(container: HTMLElement) {
      if (scenes.fails) throw new Error('no context');
      scenes.built.push(container);
    }
    clear() {}
    dispose() {}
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
    graphics.accelerated = true;
    scenes.fails = false;
    scenes.built.length = 0;
  });

  it('builds the 3D scene where the browser draws with graphics acceleration', async () => {
    const onFlat = renderView();
    await waitFor(() => expect(scenes.built).toHaveLength(1));
    expect(scenes.built[0]).toBe(scene());
    expect(map()).toBeNull();
    expect(onFlat).not.toHaveBeenCalled();
  });

  it('shows the flat map without it, and never loads the scene', () => {
    graphics.accelerated = false;
    const before = scenes.loaded;
    const onFlat = renderView();
    expect(map()).not.toBeNull();
    expect(scene()).toBeNull();
    expect(onFlat).toHaveBeenCalledOnce();
    expect(scenes.loaded).toBe(before);
    expect(scenes.built).toHaveLength(0);
  });

  it('falls back to the flat map when the scene cannot be built after all', async () => {
    scenes.fails = true;
    const onFlat = renderView();
    await waitFor(() => expect(map()).not.toBeNull());
    expect(scene()).toBeNull();
    expect(onFlat).toHaveBeenCalledOnce();
  });
});
