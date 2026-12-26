/** Everything known about the selected organism. */
import type { ReactNode } from 'react';

import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { Kbd } from '../../../components/ui/Panel';
import type { OrganismReport } from '../../../types/api';
import { HUNTER_COLOR, GRAZER_COLOR } from '../chartColors';
import { CHOICES, type Choice } from '../choose';
import { speciesColor } from '../scene/colors';
import { senseLabel } from '../labels';
import { MemoryView } from './MemoryView';
import { NeuralNet } from './NeuralNet';
import { ValueTable } from './ValueTable';

const CAUSE: Record<string, string> = {
  starvation: 'starved',
  damage: 'was killed by its environment',
  old_age: 'died of old age',
  predation: 'was eaten',
};

const GENE_LABEL: Record<string, string> = {
  size: 'size',
  max_speed: 'top speed',
  sensor_range: 'sight',
  metabolic_efficiency: 'thrift',
  reproduction_threshold: 'breeding energy',
  offspring_investment: 'gift to young',
  lifespan: 'lifespan',
  thermal_optimum: 'ideal warmth',
  thermal_tolerance: 'heat tolerance',
  pigment: 'pigment (neutral)',
  carnivory: 'carnivory',
};

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="border-t border-abyss-600/60 px-4 py-3">
      <h3 className="eyebrow">{title}</h3>
      {hint && <p className="mt-0.5 text-[0.7rem] text-mist-400">{hint}</p>}
      <div className="mt-2">{children}</div>
    </section>
  );
}

function Meter({ label, value, text }: { label: string; value: number; text: string }) {
  return (
    <div>
      <div className="flex justify-between text-xs">
        <span className="text-mist-300">{label}</span>
        <span className="data text-mist-100">{text}</span>
      </div>
      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-abyss-600">
        <div
          className="h-full rounded-full bg-lumen-500"
          style={{ width: `${Math.min(100, Math.max(0, value * 100))}%` }}
        />
      </div>
    </div>
  );
}

/** The gene's place in its valid range; the open tick marks the living population's mean. */
function GeneRow({ gene }: { gene: NonNullable<OrganismReport['genes']>[number] }) {
  return (
    <div className="grid grid-cols-[6.6rem_1fr_3.2rem] items-center gap-2 text-xs">
      <span className="truncate text-mist-300">{GENE_LABEL[gene.name] ?? gene.name}</span>
      <div className="relative h-1.5 rounded-full bg-abyss-600">
        <span
          className="absolute top-1/2 h-3 w-0.5 -translate-y-1/2 bg-mist-400"
          style={{ left: `${gene.population * 100}%` }}
        />
        <span
          className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-lumen-400 ring-2 ring-abyss-850"
          style={{ left: `${gene.gene * 100}%` }}
        />
      </div>
      <span className="data text-right text-mist-100">
        {gene.value >= 100 ? Math.round(gene.value) : gene.value.toFixed(2)}
      </span>
    </div>
  );
}

/** A signed reading around zero. */
function SenseRow({ name, value }: { name: string; value: number }) {
  const share = Math.min(1, Math.abs(value)) * 50;
  return (
    <div className="grid grid-cols-[8.2rem_1fr_3.2rem] items-center gap-2 text-xs">
      <span className="truncate text-mist-300">{senseLabel(name)}</span>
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
      <span className="data text-right text-mist-100">{value.toFixed(2)}</span>
    </div>
  );
}

function describeAction(report: OrganismReport): string {
  const { action, body } = report;
  if (!action || !body) return 'Newborn: it has not acted yet.';
  const parts: string[] = [];
  parts.push(
    Math.abs(action.turn) < 0.1
      ? 'holding its course'
      : `turning ${action.turn > 0 ? 'left' : 'right'}`,
  );
  parts.push(`at ${Math.round(action.throttle * 100)}% throttle`);
  if (body.digesting > 0) parts.push('while digesting');
  else if (action.eat) parts.push('and trying to eat');
  return `${parts.join(' ')}.`.replace(/^./, (c) => c.toUpperCase());
}

export function OrganismPanel({
  report,
  following,
  populated,
  onFollow,
  onSelect,
  onChoose,
}: {
  report: OrganismReport | null;
  following: boolean;
  /** Whether anything is alive to choose from. */
  populated: boolean;
  onFollow: (following: boolean) => void;
  onSelect: (id: number | null) => void;
  onChoose: (choice: Choice) => void;
}) {
  if (!report) {
    return (
      <div className="p-6 text-sm leading-relaxed text-mist-300">
        <p>
          Click any organism in the world to see its body, genes, senses and family, and what steers
          it: its network in a world of neural minds, its table of action values in a world of
          learners or instincts, the places it remembers in a world with memory.
        </p>
        <div role="group" aria-labelledby="choose-organism" className="mt-5">
          <h3 id="choose-organism" className="eyebrow">
            Or open one without pointing
          </h3>
          <div className="mt-2 flex flex-wrap gap-2">
            {CHOICES.map((choice) => (
              <Button
                key={choice.key}
                size="sm"
                title={`Open ${choice.meaning}`}
                disabled={!populated}
                onClick={() => onChoose(choice.key)}
              >
                {choice.label}
              </Button>
            ))}
          </div>
          <p className="mt-3 text-xs text-mist-400">
            {populated ? (
              <>
                <Kbd>N</Kbd> and <Kbd>P</Kbd> step to the next and the previous of the living, in
                the order they were born.
              </>
            ) : (
              'Nothing is alive in this world.'
            )}
          </p>
        </div>
      </div>
    );
  }
  const { body, genes, senses, network, learning, memory } = report;
  const sight = genes?.find((gene) => gene.name === 'sensor_range')?.value ?? 0;
  return (
    <div>
      <div className="px-4 py-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="eyebrow">Organism {report.id.toLocaleString('en-US')}</p>
            <h2 className="flex items-center gap-2 font-display text-lg text-mist-50 italic">
              <span
                aria-hidden
                className="size-2.5 shrink-0 rounded-full"
                style={{ background: speciesColor(report.species) }}
              />
              <span className="truncate">{report.species_name}</span>
            </h2>
          </div>
          {body ? (
            <Badge tone={body.hunter ? 'ember' : 'lumen'}>
              {body.hunter ? 'hunter' : 'grazer'}
            </Badge>
          ) : (
            <Badge tone="alarm">dead</Badge>
          )}
        </div>
        <p className="mt-2 text-sm text-mist-200">
          {body
            ? describeAction(report)
            : `It ${CAUSE[report.cause ?? ''] ?? 'died'} at tick ${report.died?.toLocaleString('en-US')}, aged ${(
                (report.died ?? 0) - report.born
              ).toLocaleString('en-US')} ticks.`}
        </p>
        <div className="mt-3 flex gap-2">
          {body && (
            <Button
              size="sm"
              variant={following ? 'primary' : 'secondary'}
              aria-pressed={following}
              onClick={() => onFollow(!following)}
            >
              {following ? 'Following' : 'Follow'}
            </Button>
          )}
          <Button size="sm" variant="ghost" onClick={() => onSelect(null)}>
            Close
          </Button>
        </div>
      </div>

      {body && (
        <Section title="Body">
          <div className="grid gap-2.5">
            <Meter
              label="Energy"
              value={body.energy / body.capacity}
              text={`${body.energy.toFixed(0)} / ${body.capacity.toFixed(0)}`}
            />
            <Meter label="Health" value={body.health} text={`${Math.round(body.health * 100)}%`} />
            <Meter
              label="Age"
              value={body.age / body.lifespan}
              text={`${body.age} / ${body.lifespan}`}
            />
          </div>
        </Section>
      )}
      {network && (
        <Section
          title="Mind"
          hint="Its latest tick. Orange carries a negative signal, teal a positive one."
        >
          <NeuralNet network={network} />
        </Section>
      )}
      {learning && (
        <Section
          title="Mind"
          hint="A table of action values: what it expects of each action in each situation it can tell apart."
        >
          <ValueTable learning={learning} />
        </Section>
      )}
      {senses && !network && (
        <Section title="Senses" hint="What it perceived in its latest tick, from −1 to 1.">
          <div className="grid gap-1.5">
            {Object.entries(senses).map(([name, value]) => (
              <SenseRow key={name} name={name} value={value} />
            ))}
          </div>
        </Section>
      )}
      {memory && body && (
        <Section
          title="Memory"
          hint={
            memory.remembers
              ? 'Places it stored during its own life. None of it is inherited, and each fades unless it is refreshed.'
              : undefined
          }
        >
          <MemoryView memory={memory} sight={sight} heading={body.heading} />
        </Section>
      )}
      {genes && (
        <Section title="Genome" hint="The dot is this organism; the tick is the population's mean.">
          <div className="grid gap-1.5">
            {genes.map((gene) => (
              <GeneRow key={gene.name} gene={gene} />
            ))}
          </div>
        </Section>
      )}
      <Section title="Family">
        <p className="text-xs text-mist-300">
          Generation <span className="data text-mist-100">{report.generation}</span>, born at tick{' '}
          <span className="data text-mist-100">{report.born}</span>.{' '}
          {report.children === 0
            ? 'No offspring yet.'
            : `${report.children} offspring, ${report.children_alive} alive.`}
        </p>
        {report.ancestors.length > 0 && (
          <div className="mt-2 flex flex-wrap items-center gap-1">
            <span className="text-xs text-mist-400">Ancestors</span>
            {report.ancestors.slice(0, 12).map((id) => (
              <button
                key={id}
                type="button"
                onClick={() => onSelect(id)}
                className="data rounded border border-abyss-500 px-1.5 text-[0.68rem] text-mist-200 hover:border-lumen-500/60"
              >
                {id}
              </button>
            ))}
          </div>
        )}
      </Section>
    </div>
  );
}
