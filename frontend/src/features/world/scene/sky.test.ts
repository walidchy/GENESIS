import { describe, expect, it } from 'vitest';

import { HAZE_LIMIT, luminance, skyTones } from './sky';

const LIGHTS = Array.from({ length: 21 }, (_, i) => i / 20);
const WARMTHS = [-1, -0.5, 0, 0.5, 1];

describe('the sky of a world', () => {
  it('is dark at night and bright by day, at the horizon and overhead', () => {
    const night = skyTones(0, 0);
    const day = skyTones(1, 0);
    expect(luminance(night.haze)).toBeLessThan(0.12);
    expect(luminance(day.haze)).toBeGreaterThan(0.5);
    expect(luminance(night.zenith)).toBeLessThan(luminance(day.zenith));
    // The sky is always paler toward the horizon than overhead.
    for (const light of LIGHTS) {
      const { haze, zenith } = skyTones(light, 0);
      expect(luminance(haze)).toBeGreaterThan(luminance(zenith));
    }
  });

  it('brightens with the light and never the other way', () => {
    let before = -1;
    for (const light of LIGHTS) {
      const now = luminance(skyTones(light, 0).zenith);
      expect(now).toBeGreaterThanOrEqual(before);
      before = now;
    }
  });

  it('reddens the horizon only while the light is between night and day', () => {
    const redness = (light: number) => {
      const [r, , b] = skyTones(light, 0).haze;
      return r - b;
    };
    expect(redness(0.5)).toBeGreaterThan(0.1);
    expect(redness(0)).toBeLessThan(0);
    expect(redness(1)).toBeLessThan(0);
  });

  it('warms the horizon in a heatwave and pales it in a cold snap', () => {
    const [normalR, , normalB] = skyTones(1, 0).haze;
    const [hotR, , hotB] = skyTones(1, 1).haze;
    const [coldR, , coldB] = skyTones(1, -1).haze;
    expect(hotR - hotB).toBeGreaterThan(normalR - normalB);
    expect(coldB - coldR).toBeGreaterThan(normalB - normalR);
    // In the dark there is almost nothing to tint.
    const [nightR, , nightB] = skyTones(0, 0).haze;
    const [hotNightR, , hotNightB] = skyTones(0, 1).haze;
    expect(Math.abs(hotNightR - hotNightB - (nightR - nightB))).toBeLessThan(0.12);
  });

  it('keeps the horizon below the brightness that glows, whatever the conditions', () => {
    for (const light of LIGHTS) {
      for (const warmth of WARMTHS) {
        const { haze, zenith } = skyTones(light, warmth);
        expect(luminance(haze)).toBeLessThanOrEqual(HAZE_LIMIT + 1e-9);
        for (const channel of [...haze, ...zenith]) {
          expect(channel).toBeGreaterThanOrEqual(0);
          expect(channel).toBeLessThanOrEqual(1);
        }
      }
    }
  });

  it('changes smoothly, so a slow dawn has no jump in it', () => {
    // No colour moves more than twice as fast as the light does, at any point of the dawn.
    const step = 0.005;
    for (let light = step; light <= 1; light += step) {
      const before = skyTones(light - step, 0);
      const now = skyTones(light, 0);
      for (let c = 0; c < 3; c++) {
        expect(Math.abs((now.haze[c] ?? 0) - (before.haze[c] ?? 0))).toBeLessThan(2 * step);
        expect(Math.abs((now.zenith[c] ?? 0) - (before.zenith[c] ?? 0))).toBeLessThan(2 * step);
      }
    }
  });

  it('treats light and warmth outside their ranges as the nearest end', () => {
    expect(skyTones(-3, 0)).toEqual(skyTones(0, 0));
    expect(skyTones(7, 0)).toEqual(skyTones(1, 0));
    expect(skyTones(1, 9)).toEqual(skyTones(1, 1));
    expect(skyTones(1, -9)).toEqual(skyTones(1, -1));
  });
});
