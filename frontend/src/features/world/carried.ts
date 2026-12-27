/**
 * A world that one page was showing and hands to the lab, so that the lab carries on with it
 * where a new world would start at tick 0. It travels in the router's state, which may hold
 * anything, so it is read with care.
 */
export interface CarriedWorld {
  id: string;
  preset: string;
}

/** The router state that takes `world` along to the lab. */
export function carrying(world: CarriedWorld): { world: CarriedWorld } {
  return { world };
}

/** The world a router state carries, or null when it carries none. */
export function carriedWorld(state: unknown): CarriedWorld | null {
  if (typeof state !== 'object' || state === null) return null;
  const { world } = state as { world?: unknown };
  if (typeof world !== 'object' || world === null) return null;
  const { id, preset } = world as { id?: unknown; preset?: unknown };
  return typeof id === 'string' && typeof preset === 'string' ? { id, preset } : null;
}
