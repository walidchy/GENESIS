/**
 * What the experiments in docs/research found, as the home page shows it.
 *
 * Nothing here is typed from memory. `question` and `found` are the words of the table in
 * docs/research/README.md, and every figure is a value printed in the note it names, rounded
 * for display. findings.test.ts reads those files and fails if this list says anything else.
 */

export interface Figure {
  /** The condition the runs were made under. */
  condition: string;
  /** The mean, as the note prints it. */
  value: string;
}

export interface Finding {
  /** The note is docs/research/<slug>.md. */
  slug: string;
  question: string;
  found: string;
  /** What was measured, and how many independent runs stand behind each figure. */
  measure: string;
  figures: Figure[];
}

export const FINDINGS: Finding[] = [
  {
    slug: 'food-supply',
    question: 'Does a richer food supply carry a larger population?',
    found:
      'Yes, almost in proportion: doubling the regrowth multiplied the population by about 1.85.',
    measure: 'Mean population, 8 runs each',
    figures: [
      { condition: 'regrowth 1', value: '327.3' },
      { condition: 'regrowth 2', value: '599.6' },
      { condition: 'regrowth 4', value: '1122' },
    ],
  },
  {
    slug: 'controllers',
    question: "How much of a population's success comes from how its members decide?",
    found:
      'Prediction failed. Random, rule-based and neural populations were not shown to differ in size; they differed in turnover.',
    measure: 'Mean population, 8 runs each',
    figures: [
      { condition: 'random', value: '726.8' },
      { condition: 'rules', value: '658.8' },
      { condition: 'neural', value: '722.6' },
    ],
  },
  {
    slug: 'predator-prey',
    question: 'Does the time needed to digest a kill decide whether hunters and grazers coexist?',
    found:
      'Partly. Slow digestion keeps hunters rare, fast digestion empties the world of grazers, and the hunters then live on plants, which was not predicted. No cycles.',
    measure: 'Mean hunters, 8 runs each',
    figures: [
      { condition: '40 ticks', value: '202.4' },
      { condition: '100 ticks', value: '118.8' },
      { condition: '200 ticks', value: '19.6' },
    ],
  },
  {
    slug: 'drought-and-mutation',
    question: 'Does the mutation rate change how a population comes through a drought?',
    found:
      'Weakly. No mutation did no better than the default; a very high rate cost about 9% of the population. No single pair is established.',
    measure: 'Mean population, 8 runs each',
    figures: [
      { condition: 'rate 0', value: '295.4' },
      { condition: 'rate 0.12', value: '291.3' },
      { condition: 'rate 0.5', value: '267.0' },
    ],
  },
  {
    slug: 'learning',
    question: 'Is a population better off when its members learn during life?',
    found:
      'Not shown. Learning on top of inherited behaviour made no established difference; learning with nothing inherited did clearly worse.',
    measure: 'Mean population with sufficient food, 10 runs each',
    figures: [
      { condition: 'inherit', value: '476.8' },
      { condition: 'inherit and learn', value: '443.5' },
      { condition: 'learn only', value: '328.6' },
    ],
  },
  {
    slug: 'cost-of-a-long-life',
    question: 'Does paying for a long potential life make lifespans evolve shorter?',
    found: 'Yes, at each step of the cost.',
    measure: 'Mean inherited lifespan in ticks, 8 runs each',
    figures: [
      { condition: 'no cost', value: '3,489' },
      { condition: 'default cost', value: '2,472' },
      { condition: 'fourfold cost', value: '1,709' },
    ],
  },
  {
    slug: 'memory',
    question: 'What is a memory of places worth to an organism, and to a population?',
    found:
      'A remembering line takes over from one that does not; a whole population that remembers was not shown to be larger; at four times the default upkeep the advantage is gone.',
    measure: 'Share of the population the remembering line ends with, from one half, 12 runs each',
    figures: [
      { condition: 'no memory', value: '0.511' },
      { condition: 'memory, no upkeep', value: '0.872' },
      { condition: 'memory', value: '0.931' },
    ],
  },
];

/**
 * A figure as the page prints it: a share to two places, anything else as a whole number with
 * a separator from a thousand up.
 */
export function shown(value: string): string {
  const number = Number(value.replaceAll(',', ''));
  return Math.abs(number) < 1 ? number.toFixed(2) : Math.round(number).toLocaleString('en-US');
}
