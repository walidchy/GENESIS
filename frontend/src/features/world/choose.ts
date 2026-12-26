/**
 * Ways to select an organism without pointing at it: by a property of the latest frame, or by
 * stepping through the living in the order they were born. Nothing here changes the world; it
 * only decides which organism the inspector opens.
 */
import type { Frame } from '../../types/api';

type Organisms = Frame['organisms'];

export type Choice = 'earliest' | 'generation' | 'energy';

/** Ids are handed out in birth order, so the lowest living id was born before all the others. */
export const CHOICES: { key: Choice; label: string; meaning: string }[] = [
  { key: 'earliest', label: 'Earliest born', meaning: 'the living organism born before the rest' },
  { key: 'generation', label: 'Latest generation', meaning: 'the furthest from the founders' },
  { key: 'energy', label: 'Most energy', meaning: 'the fullest reserve right now' },
];

/**
 * The id of the organism that answers a choice, or null in an empty world. Ties go to the
 * earlier-born organism, so the same frame always gives the same answer. O(n).
 */
export function choose(organisms: Organisms, choice: Choice): number | null {
  const { id } = organisms;
  const score = choice === 'earliest' ? null : organisms[choice];
  let best: number | null = null;
  let most = -Infinity;
  for (let i = 0; i < id.length; i++) {
    const candidate = id[i];
    if (candidate === undefined) continue;
    const value = score ? (score[i] ?? -Infinity) : -candidate;
    if (value > most || (value === most && best !== null && candidate < best)) {
      most = value;
      best = candidate;
    }
  }
  return best;
}

/**
 * The living organism born next after `current` (step 1) or just before it (step -1), going
 * round at either end. `current` may be dead or null: the walk then starts beside where it was,
 * or at the earliest (step 1) or latest (step -1) born. O(n).
 */
export function neighbour(
  organisms: Organisms,
  current: number | null,
  step: 1 | -1,
): number | null {
  let beyond: number | null = null; // nearest id on the far side of `current`
  let end: number | null = null; // where the walk wraps to
  for (const candidate of organisms.id) {
    if (end === null || (step === 1 ? candidate < end : candidate > end)) end = candidate;
    if (current === null || (step === 1 ? candidate <= current : candidate >= current)) continue;
    if (beyond === null || (step === 1 ? candidate < beyond : candidate > beyond)) {
      beyond = candidate;
    }
  }
  return beyond ?? end;
}
