/**
 * The phases of one tick, in the order the engine runs them.
 *
 * The names and their order are those of the docstring of backend/app/simulation/engine.py;
 * phases.test.ts reads that file and fails if the two drift apart. The descriptions are
 * written for a visitor and say the same thing in plainer words.
 */

export interface Phase {
  name: string;
  does: string;
}

export const PHASES: Phase[] = [
  {
    name: 'events',
    does: 'Droughts, blooms and other events begin; the climate of the tick is set.',
  },
  { name: 'index', does: 'Food and organisms are indexed, so that each can find its neighbours.' },
  { name: 'sense', does: 'Every organism reads its senses. It knows nothing beyond their range.' },
  { name: 'decide', does: 'Its controller turns the senses into a turn, a throttle and a bite.' },
  { name: 'move', does: 'It turns, speeds up or slows, steps, and bounces off walls and rocks.' },
  {
    name: 'metabolize',
    does: 'It pays for upkeep, movement, heat and cold; it takes damage and heals.',
  },
  { name: 'hunt', does: 'A hunter touching a grazer strikes it, in a world with predation.' },
  { name: 'feed', does: 'Organisms touching food eat it: one pellet for one eater.' },
  {
    name: 'remember',
    does: 'Memories fade; a place of food or harm is stored, in a world with memory.',
  },
  { name: 'observe', does: 'A controller that learns is told what its action led to.' },
  {
    name: 'reproduce',
    does: 'Organisms with enough energy have offspring, and the offspring mutate.',
  },
  {
    name: 'die',
    does: 'The killed, the starved, the badly hurt and the old are removed, with the cause.',
  },
  { name: 'advance', does: 'Everyone ages; digestion and breeding timers run down.' },
  { name: 'regrow', does: 'Food grows back.' },
];
