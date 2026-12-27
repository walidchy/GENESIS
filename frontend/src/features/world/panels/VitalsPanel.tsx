/** The state of the whole world: key numbers, evolving traits, causes of death, field notes. */
import { TimeChart } from '../../../components/charts/TimeChart';
import { Stat } from '../../../components/ui/Stat';
import type { SpeciesTree, TimelineData, WorldSummary } from '../../../types/api';
import { GRAZER_COLOR } from '../chartColors';
import { fieldNotes, type NoteTone } from '../notes';
import type { LiveState } from '../useSimulation';
import { MIST_300 } from '../../../styles/tokens';

const TRAITS: [string, string][] = [
  ['trait_size', 'Body size'],
  ['trait_max_speed', 'Top speed (u/tick)'],
  ['trait_sensor_range', 'Sight (u)'],
  ['trait_carnivory', 'Carnivory'],
  ['trait_lifespan', 'Inherited lifespan (ticks)'],
  ['trait_thermal_tolerance', 'Heat and cold tolerance (°)'],
];

const CAUSES: [string, string][] = [
  ['starvation', 'Starved'],
  ['predation', 'Eaten'],
  ['damage', 'Environment'],
  ['old_age', 'Old age'],
];

const NOTE_MARK: Record<NoteTone, string> = {
  birth: 'bg-moss-400',
  death: 'bg-alarm-500',
  event: 'bg-ember-400',
  record: 'bg-mist-200',
};

export function VitalsPanel({
  live,
  timeline,
  tree,
  memory = null,
}: {
  live: LiveState | null;
  timeline: TimelineData | null;
  tree: SpeciesTree | null;
  /** How memory is set up in this world; null where nobody remembers anything. */
  memory?: WorldSummary['memory'];
}) {
  const metrics = live?.metrics;
  const shares = timeline?.series.marked_share ?? [];
  const deaths = metrics?.deaths ?? 0;
  const notes = fieldNotes(timeline, tree?.species ?? []);
  return (
    <div>
      <div className="grid grid-cols-3 gap-x-3 gap-y-4 px-4 py-3">
        <Stat label="Population" value={(metrics?.population ?? 0).toLocaleString('en-US')} />
        <Stat label="Hunters" value={metrics?.hunters ?? 0} />
        <Stat label="Food" value={(metrics?.food ?? 0).toLocaleString('en-US')} />
        <Stat label="Births" value={(metrics?.births ?? 0).toLocaleString('en-US')} />
        <Stat label="Deaths" value={deaths.toLocaleString('en-US')} />
        <Stat
          label="Generation"
          value={metrics?.max_generation ?? 0}
          hint="Highest generation alive"
        />
        <Stat label="Species" value={metrics?.species ?? 0} hint="Living simulated species" />
        <Stat label="Lineages" value={metrics?.lineages ?? 0} hint="Founding lines still alive" />
        <Stat
          label="Diversity"
          value={(metrics?.mean_pairwise_distance ?? 0).toFixed(2)}
          hint="Mean genetic distance between sampled pairs"
        />
      </div>

      {memory && (
        <section className="border-t border-abyss-600/60 px-4 py-3">
          <h3 className="section-title">Memory</h3>
          <div className="mt-2 grid grid-cols-2 gap-x-3">
            <Stat
              label="Places held"
              value={(metrics?.memories ?? 0).toFixed(2)}
              hint={`Mean number of places an organism remembers, over the whole population. One organism can hold ${memory.slots}.`}
            />
            {memory.share < 1 && (
              <Stat
                label="Remembering line"
                value={`${Math.round((metrics?.marked_share ?? 0) * 100)}%`}
                hint="Share of the living whose line was founded with memory. The others store nothing and pay no upkeep."
              />
            )}
          </div>
          {memory.share < 1 && (
            <figure className="mt-3">
              <figcaption className="text-xs text-mist-300">
                Share of the living in the remembering line
              </figcaption>
              <TimeChart
                className="h-24"
                ceiling={1}
                label="Share of the living in the remembering line over time"
                series={
                  timeline
                    ? [
                        {
                          key: 'start',
                          label: 'At the start',
                          color: MIST_300,
                          reference: true,
                          ticks: timeline.series.tick,
                          values: shares.map(() => shares[0] ?? 0),
                        },
                        {
                          key: 'marked_share',
                          label: 'Remembering line',
                          color: GRAZER_COLOR,
                          ticks: timeline.series.tick,
                          values: shares,
                        },
                      ]
                    : []
                }
              />
            </figure>
          )}
        </section>
      )}

      <section className="border-t border-abyss-600/60 px-4 py-3">
        <h3 className="section-title">Mean traits of the living</h3>
        <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-3">
          {TRAITS.map(([key, label]) => (
            <figure key={key}>
              <figcaption className="text-xs text-mist-300">{label}</figcaption>
              <TimeChart
                className="h-20"
                label={`${label} over time`}
                series={
                  timeline
                    ? [
                        {
                          key,
                          label,
                          color: GRAZER_COLOR,
                          ticks: timeline.series.tick,
                          values: timeline.series[key] ?? [],
                        },
                      ]
                    : []
                }
              />
            </figure>
          ))}
        </div>
      </section>

      <section className="border-t border-abyss-600/60 px-4 py-3">
        <h3 className="section-title">How lives ended</h3>
        <div className="mt-2 grid gap-1.5">
          {CAUSES.map(([key, label]) => {
            const n = metrics?.deaths_by_cause[key] ?? 0;
            return (
              <div
                key={key}
                className="grid grid-cols-[5.5rem_1fr_3.2rem] items-center gap-2 text-xs"
              >
                <span className="text-mist-300">{label}</span>
                <div className="h-2">
                  <div
                    className="h-full rounded-r bg-mist-400"
                    style={{ width: `${deaths > 0 ? (n / deaths) * 100 : 0}%` }}
                  />
                </div>
                <span className="text-right text-mist-100">{n.toLocaleString('en-US')}</span>
              </div>
            );
          })}
        </div>
      </section>

      <section className="border-t border-abyss-600/60 px-4 py-3">
        <h3 className="section-title">Field notes</h3>
        {notes.length === 0 ? (
          <p className="mt-2 text-xs text-mist-400">
            Nothing to report yet. New species, extinctions, disasters and peaks are written down
            here as they are recorded.
          </p>
        ) : (
          <ol className="mt-2 grid gap-2">
            {notes.slice(0, 40).map((note, i) => (
              <li key={`${note.tick}-${i}`} className="flex gap-2.5 text-xs leading-snug">
                <span
                  aria-hidden
                  className={`mt-1 size-1.5 shrink-0 rounded-full ${NOTE_MARK[note.tone]}`}
                />
                <span className="text-mist-200">
                  <span className="mr-1.5 text-mist-400">{note.tick.toLocaleString('en-US')}</span>
                  {note.text}
                </span>
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}
