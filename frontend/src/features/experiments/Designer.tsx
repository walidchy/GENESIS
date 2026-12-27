/** The form that turns a question into a design: one factor, several levels, shared seeds. */
import { useEffect, useRef, useState } from 'react';

import { Button } from '../../components/ui/Button';
import { CloseIcon } from '../../components/ui/icons';
import { api, ApiError } from '../../services/api';
import { experimentsApi } from '../../services/experiments';
import type { Preset } from '../../types/api';
import type { ExperimentSpec, Outcome, Parameter } from '../../types/experiments';
import {
  checkDraft,
  conditionColor,
  EMPTY_DRAFT,
  MAX_CONDITIONS,
  parameterName,
  readSpecFile,
  type Draft,
} from './design';

const FIELD =
  'w-full rounded-md border border-abyss-500 bg-abyss-800 px-2.5 text-sm text-mist-50 placeholder:text-mist-400 hover:border-abyss-400 aria-invalid:border-alarm-500';
const LABEL = 'mb-1 block text-xs font-medium text-mist-200';

function starterLevels(parameter: Parameter): string[] {
  if (parameter.kind === 'boolean') return ['false', 'true'];
  if (parameter.kind === 'choice') return (parameter.choices ?? []).slice(0, MAX_CONDITIONS);
  return [String(parameter.value), ''];
}

export function Designer({
  outcomes,
  onSubmit,
}: {
  outcomes: Outcome[];
  onSubmit: (spec: ExperimentSpec) => Promise<void>;
}) {
  const [draft, setDraft] = useState<Draft>(EMPTY_DRAFT);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [parameters, setParameters] = useState<Parameter[]>([]);
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const set = (changes: Partial<Draft>) => setDraft((current) => ({ ...current, ...changes }));

  useEffect(() => {
    const abort = new AbortController();
    api.presets(abort.signal).then(setPresets, () => undefined);
    return () => abort.abort();
  }, []);

  useEffect(() => {
    const abort = new AbortController();
    experimentsApi.parameters(draft.preset || null, abort.signal).then(
      (list) => {
        setParameters(list);
        // Start from the world as it is: the first condition is the unchanged value.
        setDraft((current) => {
          const found = list.find((p) => p.path === current.factor);
          const untouched = current.levels.every((level) => level === '');
          return found && untouched ? { ...current, levels: starterLevels(found) } : current;
        });
      },
      () => undefined,
    );
    return () => abort.abort();
  }, [draft.preset]);

  const parameter = parameters.find((p) => p.path === draft.factor);
  const check = checkDraft(draft, parameter);
  const outcome = outcomes.find((o) => o.key === draft.primaryOutcome);
  const groups = [...new Set(parameters.map((p) => p.group))];

  const send = async (spec: ExperimentSpec) => {
    setBusy(true);
    setError(null);
    try {
      await onSubmit(spec);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'The experiment could not be started.');
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    setTried(true);
    if (check.spec) void send(check.spec);
  };

  const openFile = async (file: File) => {
    try {
      await send(readSpecFile(await file.text()));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The file could not be read.');
    }
  };

  return (
    <form onSubmit={submit} className="max-w-3xl space-y-8 px-5 py-8 sm:px-8" noValidate>
      <header>
        <h2 className="font-display text-2xl text-mist-50">Ask the world a question</h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-mist-300">
          Change one thing, keep everything else equal, and repeat each condition with several
          seeds. Every run is an independent world; the comparison counts runs, never ticks.
        </p>
      </header>

      <section className="space-y-4">
        <div>
          <label className={LABEL} htmlFor="x-name">
            Name
          </label>
          <input
            id="x-name"
            className={`${FIELD} h-10`}
            maxLength={120}
            value={draft.name}
            onChange={(event) => set({ name: event.target.value })}
            placeholder="Food supply"
          />
        </div>
        <div>
          <label className={LABEL} htmlFor="x-question">
            Question
          </label>
          <textarea
            id="x-question"
            className={`${FIELD} py-2`}
            rows={2}
            maxLength={600}
            value={draft.question}
            onChange={(event) => set({ question: event.target.value })}
            placeholder="Does a richer food supply carry a larger population?"
          />
        </div>
        <div>
          <label className={LABEL} htmlFor="x-hypothesis">
            Hypothesis, written before the runs
          </label>
          <textarea
            id="x-hypothesis"
            className={`${FIELD} py-2`}
            rows={2}
            maxLength={600}
            value={draft.hypothesis}
            onChange={(event) => set({ hypothesis: event.target.value })}
            placeholder="What do you expect, and why?"
          />
        </div>
      </section>

      <section className="space-y-4">
        <h3 className="section-title">What changes between conditions</h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className={LABEL} htmlFor="x-preset">
              Starting world
            </label>
            <select
              id="x-preset"
              className={`${FIELD} h-10`}
              value={draft.preset}
              onChange={(event) => set({ preset: event.target.value })}
            >
              {presets.map((preset) => (
                <option key={preset.slug} value={preset.slug}>
                  {preset.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className={LABEL} htmlFor="x-factor">
              Parameter to vary
            </label>
            <select
              id="x-factor"
              className={`${FIELD} h-10`}
              value={draft.factor}
              onChange={(event) => {
                const next = parameters.find((p) => p.path === event.target.value);
                set({ factor: event.target.value, levels: next ? starterLevels(next) : ['', ''] });
              }}
            >
              {groups.map((group) => (
                <optgroup key={group} label={group}>
                  {parameters
                    .filter((p) => p.group === group)
                    .map((p) => (
                      <option key={p.path} value={p.path}>
                        {p.path.split('.').slice(1).join(' › ').replace(/_/g, ' ')}
                      </option>
                    ))}
                </optgroup>
              ))}
            </select>
          </div>
        </div>
        {parameter && (
          <p className="text-xs leading-relaxed text-mist-300">
            {parameter.description}{' '}
            <span className="text-mist-400">
              In this world: {String(parameter.value)}
              {parameter.minimum !== null && parameter.maximum !== null
                ? `, allowed ${parameter.minimum} to ${parameter.maximum}`
                : ''}
              .
            </span>
          </p>
        )}
        <fieldset>
          <legend className={LABEL}>
            Value of {parameter ? parameterName(parameter.path) : 'the parameter'} in each condition
          </legend>
          <div className="flex flex-wrap items-start gap-2">
            {draft.levels.map((level, i) => {
              const problem = tried ? check.levelErrors[i] : null;
              const change = (value: string) =>
                set({ levels: draft.levels.map((old, k) => (k === i ? value : old)) });
              return (
                <div key={i} className="w-36">
                  <div className="flex items-center gap-1.5">
                    <span
                      className="size-2.5 shrink-0 rounded-sm"
                      style={{ background: conditionColor(i) }}
                    />
                    {parameter && parameter.kind !== 'number' && parameter.kind !== 'integer' ? (
                      <select
                        aria-label={`Condition ${i + 1}`}
                        className={`${FIELD} h-9`}
                        value={level}
                        onChange={(event) => change(event.target.value)}
                      >
                        <option value="">choose</option>
                        {(parameter.choices ?? ['false', 'true']).map((choice) => (
                          <option key={choice}>{choice}</option>
                        ))}
                      </select>
                    ) : (
                      <input
                        aria-label={`Condition ${i + 1}`}
                        aria-invalid={Boolean(problem)}
                        className={`${FIELD} h-9`}
                        inputMode="decimal"
                        value={level}
                        onChange={(event) => change(event.target.value)}
                      />
                    )}
                    {draft.levels.length > 2 && (
                      <button
                        type="button"
                        aria-label={`Remove condition ${i + 1}`}
                        className="grid size-7 shrink-0 place-items-center rounded-md text-mist-400 transition hover:bg-abyss-700 hover:text-alarm-400 active:scale-[0.97]"
                        onClick={() => set({ levels: draft.levels.filter((_, k) => k !== i) })}
                      >
                        <CloseIcon />
                      </button>
                    )}
                  </div>
                  {problem && <p className="mt-1 pl-4 text-2xs text-alarm-400">{problem}</p>}
                </div>
              );
            })}
            {draft.levels.length < MAX_CONDITIONS && (
              <Button
                type="button"
                size="sm"
                onClick={() => set({ levels: [...draft.levels, ''] })}
              >
                Add a condition
              </Button>
            )}
          </div>
        </fieldset>
      </section>

      <section className="space-y-4">
        <h3 className="section-title">How it is measured</h3>
        <div className="grid gap-4 sm:grid-cols-3">
          {(
            [
              ['replicates', 'Seeds per condition'],
              ['firstSeed', 'First seed'],
              ['ticks', 'Ticks per run'],
            ] as const
          ).map(([key, label]) => (
            <div key={key}>
              <label className={LABEL} htmlFor={`x-${key}`}>
                {label}
              </label>
              <input
                id={`x-${key}`}
                type="number"
                aria-invalid={tried && check.invalid[key]}
                className={`${FIELD} h-10`}
                value={Number.isFinite(draft[key]) ? draft[key] : ''}
                onChange={(event) => set({ [key]: event.target.valueAsNumber })}
              />
            </div>
          ))}
        </div>
        {draft.levels.length > 2 && (
          <div>
            <label className={LABEL} htmlFor="x-control">
              Control condition
            </label>
            <select
              id="x-control"
              className={`${FIELD} h-10`}
              value={draft.control ?? ''}
              onChange={(event) =>
                set({ control: event.target.value === '' ? null : Number(event.target.value) })
              }
            >
              <option value="">None: compare every pair of conditions</option>
              {draft.levels.map((level, i) => (
                <option key={i} value={i}>
                  Condition {i + 1}
                  {level.trim() ? ` (${level.trim()})` : ''}
                </option>
              ))}
            </select>
            <p className="mt-1.5 text-xs text-mist-300">
              With a control, every other condition is compared with it and with nothing else: fewer
              comparisons, so each one is corrected less harshly.
            </p>
          </div>
        )}
        <div>
          <label className={LABEL} htmlFor="x-outcome">
            Primary outcome, chosen now
          </label>
          <select
            id="x-outcome"
            className={`${FIELD} h-10`}
            value={draft.primaryOutcome}
            onChange={(event) => set({ primaryOutcome: event.target.value })}
          >
            {outcomes.map((o) => (
              <option key={o.key} value={o.key}>
                {o.label}
              </option>
            ))}
          </select>
          {outcome && <p className="mt-1.5 text-xs text-mist-300">{outcome.description}</p>}
        </div>
      </section>

      <footer className="space-y-3 border-t border-abyss-600/60 pt-5">
        {/* A total worked out from a number that is not allowed would only be another wrong number. */}
        {!check.invalid.replicates && !check.invalid.ticks && (
          <p className="text-xs text-mist-300">
            {draft.levels.length} conditions × {draft.replicates} seeds = {check.runs} runs,{' '}
            {check.totalTicks.toLocaleString('en')} ticks in total
          </p>
        )}
        {tried && check.problems.length > 0 && (
          <ul role="alert" className="space-y-1 text-sm text-alarm-400">
            {check.problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        )}
        {error && (
          <p role="alert" className="text-sm text-alarm-400">
            {error}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" variant="primary" disabled={busy}>
            {busy ? 'Starting…' : 'Run the experiment'}
          </Button>
          <Button type="button" variant="ghost" onClick={() => fileRef.current?.click()}>
            Open a design file
          </Button>
          <input
            ref={fileRef}
            type="file"
            accept=".json,application/json"
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = '';
              if (file) void openFile(file);
            }}
          />
        </div>
      </footer>
    </form>
  );
}
