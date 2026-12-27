/**
 * A stand-in for the engine, for tests of pages that open a live world: the answers of the
 * REST API, and a socket through which a test can speak as the engine does.
 */
import { act } from '@testing-library/react';
import { vi } from 'vitest';

export const PRESETS = [
  { slug: 'living-planet', title: 'Living planet', question: 'Which ways of life persist?' },
];
export const SUMMARY = {
  id: 'abc123',
  name: 'Living planet',
  status: 'paused',
  speed: 30,
  tick: 0,
  population: 120,
  births: 0,
  deaths: 0,
  max_generation: 0,
  controller: 'rule',
  rate: 0,
  predation: false,
  parent: null,
  branch_tick: null,
};
export const WORLD = {
  width: 1000,
  height: 1000,
  boundary: 'closed',
  cell: 20,
  biome_palette: ['#6f9e4c'],
  biome_names: ['grassland'],
  biomes: [[0]],
  relief: [[0.5]],
  version: 0,
  obstacles: [],
  food_colour: '#9be08a',
};

export const TIMELINE = {
  tick: 0,
  origin: 0,
  keyframes: [0],
  parent: null,
  branch_tick: null,
  series: { tick: [0], population: [120], hunters: [0] },
  events: [],
};

/** Three living organisms, listed out of birth order as a frame may list them. */
export const FRAME = {
  tick: 5,
  organisms: {
    id: [40, 12, 77],
    x: [100, 200, 300],
    y: [100, 200, 300],
    heading: [0, 0, 0],
    size: [1, 1, 1],
    energy: [0.2, 0.5, 0.9],
    generation: [1, 0, 2],
    speed: [0, 0, 0],
    health: [1, 1, 1],
    species: [0, 0, 0],
    diet: [0, 0, 0],
    swift: [1, 1, 1],
  },
  food: { x: [], y: [] },
  climate: { light: 1, temperature: 0, growth: 1, season: null },
  events: [],
  waiting: [],
  world_version: 0,
  status: 'paused',
  rate: 0,
  births_at: [],
  deaths_at: [],
  new_events: [],
  metrics: {
    tick: 5,
    population: 3,
    food: 0,
    mean_energy: 0.5,
    mean_age: 5,
    mean_generation: 1,
    max_generation: 2,
    lineages: 3,
    gene_variance: 0,
    mean_pairwise_distance: 0,
    trait_means: {},
    births: 2,
    deaths: 0,
    deaths_by_cause: {},
    blocked_births: 0,
    hunters: 0,
    species: 1,
    immigrants: 0,
  },
};

export function reportOf(id: number) {
  return {
    id,
    alive: true,
    born: 0,
    died: null,
    cause: null,
    generation: 0,
    parent: null,
    founder: id,
    children: 0,
    children_alive: 0,
    ancestors: [],
    species: 0,
    species_name: 'Luminora tenuis',
    body: null,
    genes: null,
    senses: null,
    action: null,
    network: null,
    learning: null,
  };
}

/** The sockets the page opened, newest last, so a test can speak as the engine. */
export const sockets: MockSocket[] = [];

export class MockSocket {
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  /** What the page sent to the engine, oldest first. */
  readonly sent: string[] = [];
  constructor(readonly url: string) {
    sockets.push(this);
  }
  send(text: string) {
    this.sent.push(text);
  }
  close() {}
}

export function engineSays(message: object) {
  const socket = sockets[sockets.length - 1];
  act(() => socket?.onmessage?.({ data: JSON.stringify(message) } as MessageEvent<string>));
}

/** What the page asked of the engine: "POST /sessions/abc123/control play", and so on. */
export function asked(): string[] {
  const calls = vi.mocked(fetch).mock.calls as [string, RequestInit?][];
  return calls.map(([url, init]) => {
    const body = typeof init?.body === 'string' ? init.body : '';
    return `${init?.method ?? 'GET'} ${url} ${body}`.trim();
  });
}

/**
 * A backend that answers every request the page makes, with one world and no history.
 * `missing` names the end of an address that it answers with "not found".
 */
export function stubBackend({ missing }: { missing?: string } = {}) {
  vi.stubGlobal('WebSocket', MockSocket);
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) => {
      const url = String(input);
      if (missing && url.endsWith(missing)) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: 'session not found' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }
      const organism = /\/organisms\/(\d+)$/.exec(url);
      const body = (() => {
        if (organism) return reportOf(Number(organism[1]));
        if (url.endsWith('/presets')) return PRESETS;
        if (url.includes('/timeline')) return TIMELINE;
        if (url.endsWith('/species')) return { tick: 0, total: 0, living: 0, species: [] };
        return SUMMARY;
      })();
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
}
