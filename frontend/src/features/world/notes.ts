/**
 * Field notes: a chronicle of a run, written only from recorded facts.
 *
 * Every sentence restates numbers the engine stored (species births and extinctions, events and
 * their measured effect, extremes of the population curve). Nothing is interpreted: a note never
 * says why something happened.
 */
import type { LoggedEvent, SpeciesNode, TimelineData } from '../../types/api';

export type NoteTone = 'birth' | 'death' | 'event' | 'record';

export interface FieldNote {
  tick: number;
  tone: NoteTone;
  text: string;
}

const count = (n: number) => n.toLocaleString('en-US');
const plural = (n: number, one: string, many = `${one}s`) => `${count(n)} ${n === 1 ? one : many}`;

export const EVENT_LABEL: Record<LoggedEvent['kind'], string> = {
  drought: 'Drought',
  bloom: 'Bloom',
  heatwave: 'Heatwave',
  cold_snap: 'Cold snap',
  meteor: 'Meteor',
  migration: 'Migration',
};

function eventNote(event: LoggedEvent): FieldNote {
  const label = EVENT_LABEL[event.kind];
  const { effect } = event;
  let text = `${label} began, lasting ${plural(event.duration, 'tick')}.`;
  if (event.kind === 'meteor') {
    text = `${label} struck: ${count(effect.fatal ?? 0)} killed at once, ${count(
      Math.max(0, (effect.injured ?? 0) - (effect.fatal ?? 0)),
    )} more injured.`;
  } else if (event.kind === 'migration') {
    text = `${plural(effect.arrived ?? 0, 'unrelated newcomer')} arrived.`;
  }
  return { tick: event.tick, tone: 'event', text };
}

function speciesNotes(species: SpeciesNode[]): FieldNote[] {
  const names = new Map(species.map((s) => [s.id, s.name]));
  return species.flatMap((s) => {
    const notes: FieldNote[] = [];
    if (s.parent !== null) {
      const from = names.get(s.parent);
      notes.push({
        tick: s.born,
        tone: 'birth',
        text: `${s.name} branched off${from ? ` from ${from}` : ''}.`,
      });
    }
    if (s.extinct !== null) {
      notes.push({
        tick: s.extinct,
        tone: 'death',
        text: `${s.name} died out after ${plural(s.extinct - s.born, 'tick')}; at most ${count(
          s.peak,
        )} lived at once.`,
      });
    }
    return notes;
  });
}

function recordNotes(timeline: TimelineData): FieldNote[] {
  const { tick, population } = timeline.series;
  if (population.length < 8) return [];
  let high = 0;
  population.forEach((value, i) => {
    if (value > (population[high] ?? 0)) high = i;
  });
  const notes: FieldNote[] = [];
  // A maximum at the edge of the record may still be rising: it is not a peak yet.
  if (high > 0 && high < population.length - 4) {
    notes.push({
      tick: tick[high] ?? 0,
      tone: 'record',
      text: `The population peaked at ${count(population[high] ?? 0)}.`,
    });
  }
  const last = population.length - 1;
  if (population[last] === 0) {
    const end = population.indexOf(0);
    notes.push({ tick: tick[end] ?? 0, tone: 'death', text: 'The last organism died.' });
  }
  return notes;
}

/** Newest first. */
export function fieldNotes(timeline: TimelineData | null, species: SpeciesNode[]): FieldNote[] {
  if (!timeline) return [];
  return [
    ...timeline.events.map(eventNote),
    ...speciesNotes(species),
    ...recordNotes(timeline),
  ].sort((a, b) => b.tick - a.tick);
}
