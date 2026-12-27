/**
 * The table of action values an organism acts from, as the engine holds it.
 *
 * The map shows, for each of the situations the organism can tell apart, the action it values
 * most; the tint says by how much. A cell is left empty when no action stands above the
 * others, so a table that knows nothing looks like one. The bars give the exact values for one
 * situation: the organism's own by default, or the one under the pointer.
 */
import { useState } from 'react';

import { Badge } from '../../../components/ui/Badge';
import { cx } from '../../../lib/cx';
import type { LearningReport } from '../../../types/api';
import { GRAZER_COLOR, HUNTER_COLOR } from '../chartColors';
import {
  changedPreferences,
  choiceText,
  largestValue,
  preference,
  situationText,
  stateIndex,
  widestMargin,
} from '../learning';
import { MIST_100 } from '../../../styles/tokens';

const ORIGIN: Record<LearningReport['kind'], string> = {
  qlearning:
    'Born with an empty table. Every value here was learned from its own experience, and none of it is passed on to its offspring.',
  instinct:
    'Born with this table, inherited from its parent with mutation. Nothing it experiences changes it.',
  hybrid:
    'Born with an inherited table, then adjusted by its own experience. Its offspring inherit the table it was born with, not what it has learned.',
};

const WIDTH = 336;
const LABEL = 76;
const CELL_W = (WIDTH - LABEL) / 5;
const CELL_H = 21;
const HEAD = 30;
const BLOCK = HEAD + 5 * CELL_H + 8;
const INK = MIST_100;

/** One mark per action, drawn around the origin. Identity never rests on colour. */
function Glyph({ action, x, y }: { action: number; x: number; y: number }) {
  const stroke = {
    stroke: INK,
    strokeWidth: 1.5,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    fill: 'none',
  };
  const at = `translate(${x} ${y})`;
  switch (action) {
    case 0: // forward
      return <path transform={at} d="M0 4.5V-4.5M-3.2 -1.3L0 -4.5L3.2 -1.3" {...stroke} />;
    case 1: // turn left
      return <path transform={at} d="M4.5 0H-4.5M-1.3 -3.2L-4.5 0L-1.3 3.2" {...stroke} />;
    case 2: // turn right
      return <path transform={at} d="M-4.5 0H4.5M1.3 -3.2L4.5 0L1.3 3.2" {...stroke} />;
    case 3: // eat
      return <circle transform={at} r={3.2} fill={INK} />;
    default: // rest
      return <path transform={at} d="M-2 -3.5V3.5M2 -3.5V3.5" {...stroke} />;
  }
}

function short(label: string): string {
  return label.replace(/^(food|other) /, '');
}

function signed(value: number, digits: number): string {
  return `${value > 0 ? '+' : value < 0 ? '−' : ''}${Math.abs(value).toFixed(digits)}`;
}

export function ValueTable({ learning }: { learning: LearningReport }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const [atBirth, setAtBirth] = useState(false);

  const comparable = learning.learns && learning.inborn !== null;
  const table = atBirth && learning.inborn ? learning.inborn : learning.table;
  const widest = widestMargin(table);
  const largest = largestValue(table);
  const changed = changedPreferences(learning);
  const state = pointed ?? learning.state;
  const values = table[state] ?? [];
  const own = pointed === null && !atBirth;

  return (
    <div>
      <p className="text-xs leading-relaxed text-mist-300">{ORIGIN[learning.kind]}</p>

      {comparable && (
        <div className="mt-3 flex gap-1" role="group" aria-label="Which table to show">
          {[false, true].map((birth) => (
            <button
              key={String(birth)}
              type="button"
              aria-pressed={atBirth === birth}
              onClick={() => setAtBirth(birth)}
              className={cx(
                'rounded-md border px-2 py-0.5 text-2xs transition-colors',
                atBirth === birth
                  ? 'border-lumen-500/60 bg-lumen-500/10 text-lumen-200'
                  : 'border-abyss-500 text-mist-300 hover:border-abyss-400',
              )}
            >
              {birth ? 'At birth' : 'Now'}
            </button>
          ))}
        </div>
      )}

      <div className="mt-3">
        <div className="flex min-h-6 items-center justify-between gap-2">
          <span className="section-title">
            {pointed === null ? 'Its situation now' : 'Situation under the pointer'}
          </span>
          {own && learning.explored && <Badge tone="ember">random try</Badge>}
        </div>
        <p className="mt-0.5 text-sm text-mist-100" data-testid="situation">
          {situationText(learning, state)}
        </p>
        <div className="mt-2 grid gap-1.5">
          {learning.actions.map((name, action) => {
            const value = values[action] ?? 0;
            const share = largest > 0 ? (Math.abs(value) / largest) * 50 : 0;
            const taken = own && action === learning.choice;
            return (
              <div
                key={name}
                className="grid grid-cols-[6.6rem_1fr_3.8rem] items-center gap-2 text-xs"
              >
                <span
                  className={cx(
                    'flex items-center gap-1.5 truncate',
                    taken ? 'text-mist-50' : 'text-mist-300',
                  )}
                >
                  <svg viewBox="-6 -6 12 12" className="size-3 shrink-0" aria-hidden>
                    <Glyph action={action} x={0} y={0} />
                  </svg>
                  {name}
                  {taken && (
                    <span className="rounded-sm bg-abyss-600 px-1 text-2xs text-mist-100">
                      taken
                    </span>
                  )}
                </span>
                <div className="relative h-1.5 rounded-full bg-abyss-600">
                  <span className="absolute top-1/2 left-1/2 h-3 w-px -translate-y-1/2 bg-mist-500" />
                  <span
                    className="absolute top-0 h-full rounded-full"
                    style={{
                      width: `${share}%`,
                      left: value < 0 ? `${50 - share}%` : '50%',
                      background: value < 0 ? HUNTER_COLOR : GRAZER_COLOR,
                    }}
                  />
                </div>
                <span className="text-right text-mist-100">{signed(value, 4)}</span>
              </div>
            );
          })}
        </div>
        <p className="mt-2 min-h-12 text-xs text-mist-300">
          {own
            ? choiceText(learning)
            : pointed === null
              ? 'The values it was born with, for the situation it is in now.'
              : `What it ${atBirth ? 'was born expecting' : 'expects'} of each action in the situation under the pointer.`}
        </p>
      </div>

      {learning.learns && learning.reward !== null && learning.changed !== null && (
        <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
          <div className="rounded-md border border-abyss-600/70 px-2 py-1.5">
            <dt className="text-mist-400">Reward of its last tick</dt>
            <dd className="text-sm text-mist-50">{signed(learning.reward, 4)}</dd>
          </div>
          <div className="rounded-md border border-abyss-600/70 px-2 py-1.5">
            <dt className="text-mist-400">Situations it has learned in</dt>
            <dd className="text-sm text-mist-50">
              {learning.changed} of {learning.table.length}
            </dd>
          </div>
        </dl>
      )}

      <div className="mt-4">
        <span className="section-title">Its preference in each situation</span>
        <svg
          viewBox={`0 0 ${WIDTH} ${BLOCK * learning.energy.length}`}
          className="mt-1 w-full"
          role="group"
          aria-label="The preferred action in each situation"
          onPointerLeave={() => setPointed(null)}
        >
          {learning.energy.map((energyName, energy) => {
            const top = energy * BLOCK;
            return (
              <g key={energyName}>
                <text x={0} y={top + 11} className="fill-mist-200 text-3xs">
                  When {energyName}
                </text>
                {learning.other.map((name, other) => (
                  <text
                    key={name}
                    x={LABEL + (other + 0.5) * CELL_W}
                    y={top + HEAD - 6}
                    textAnchor="middle"
                    className="fill-mist-400 text-3xs"
                  >
                    {short(name)}
                  </text>
                ))}
                {learning.food.map((foodName, food) => {
                  const y = top + HEAD + food * CELL_H;
                  return (
                    <g key={foodName}>
                      <text
                        x={LABEL - 6}
                        y={y + CELL_H / 2 + 3}
                        textAnchor="end"
                        className="fill-mist-300 text-3xs"
                      >
                        {foodName}
                      </text>
                      {learning.other.map((otherName, other) => {
                        const index = stateIndex(learning, { food, energy, other });
                        const prefers = preference(table[index] ?? []);
                        const x = LABEL + other * CELL_W;
                        const current = index === learning.state;
                        const label =
                          prefers.action === null
                            ? 'no action stands out'
                            : `prefers ${learning.actions[prefers.action]}`;
                        return (
                          <g
                            key={otherName}
                            role="img"
                            aria-label={`${situationText(learning, index)}: ${label}`}
                            onPointerEnter={() => setPointed(index)}
                          >
                            <rect
                              x={x + 1}
                              y={y + 1}
                              width={CELL_W - 2}
                              height={CELL_H - 2}
                              rx={3}
                              className={cx(
                                'fill-abyss-600',
                                index === pointed ? 'stroke-lumen-300' : 'stroke-transparent',
                              )}
                            />
                            {prefers.action !== null && (
                              <>
                                <rect
                                  x={x + 1}
                                  y={y + 1}
                                  width={CELL_W - 2}
                                  height={CELL_H - 2}
                                  rx={3}
                                  fill={GRAZER_COLOR}
                                  fillOpacity={0.12 + 0.6 * (prefers.margin / widest)}
                                  pointerEvents="none"
                                />
                                <Glyph
                                  action={prefers.action}
                                  x={x + CELL_W / 2}
                                  y={y + CELL_H / 2}
                                />
                              </>
                            )}
                            {current && (
                              <rect
                                x={x + 1}
                                y={y + 1}
                                width={CELL_W - 2}
                                height={CELL_H - 2}
                                rx={3}
                                fill="none"
                                stroke={INK}
                                strokeWidth={1.5}
                                pointerEvents="none"
                              />
                            )}
                            {comparable && !atBirth && changed.has(index) && (
                              <circle
                                cx={x + CELL_W - 6}
                                cy={y + 6}
                                r={2}
                                fill={HUNTER_COLOR}
                                pointerEvents="none"
                              />
                            )}
                          </g>
                        );
                      })}
                    </g>
                  );
                })}
              </g>
            );
          })}
        </svg>

        <ul className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-2xs text-mist-300">
          {learning.actions.map((name, action) => (
            <li key={name} className="flex items-center gap-1">
              <svg viewBox="-6 -6 12 12" className="size-3" aria-hidden>
                <Glyph action={action} x={0} y={0} />
              </svg>
              {name}
            </li>
          ))}
        </ul>
        <p className="mt-1.5 text-2xs leading-relaxed text-mist-400">
          Columns are the other organism it must mind. A stronger tint is a clearer preference; an
          empty cell means no action stands above the others. The outlined cell is its situation
          now.
          {comparable &&
            !atBirth &&
            ' An orange dot marks a preference that experience has changed since birth.'}
        </p>
      </div>

      <details className="mt-3 text-xs">
        <summary className="cursor-pointer text-mist-300 hover:text-mist-100">
          All values as numbers
        </summary>
        <table className="mt-2 w-full table-fixed text-2xs">
          <thead>
            <tr className="text-mist-400">
              {learning.actions.map((name) => (
                <th key={name} scope="col" className="pb-1 text-right font-normal">
                  {name.replace('turn ', '')}
                </th>
              ))}
            </tr>
          </thead>
          {table.map((row, index) => (
            // The table has a fixed order: a group is its situation, a column its action.
            <tbody key={index} className="border-t border-abyss-600/50">
              <tr>
                <th
                  scope="rowgroup"
                  colSpan={row.length}
                  className="pt-1 text-left font-normal text-mist-300"
                >
                  {situationText(learning, index)}
                </th>
              </tr>
              <tr>
                {row.map((value, action) => (
                  <td key={action} className="pb-1 text-right text-mist-100">
                    {value.toFixed(4)}
                  </td>
                ))}
              </tr>
            </tbody>
          ))}
        </table>
      </details>
    </div>
  );
}
