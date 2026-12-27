import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Summary } from '../../types/experiments';
import { ExperimentsPage } from './ExperimentsPage';

const OUTCOMES = [
  { key: 'mean_population', label: 'Mean population', unit: 'organisms', description: 'Average.' },
  { key: 'mean_size', label: 'Mean size', unit: '', description: 'Body size.' },
  // measured by the engine of today, not by the one that produced the stored result below
  { key: 'mean_thermal_tolerance', label: 'Mean thermal tolerance', unit: '°', description: '' },
];
const PARAMETERS = [
  {
    path: 'resources.regen_rate',
    group: 'resources',
    kind: 'number',
    value: 3,
    minimum: 0,
    maximum: 500,
    choices: null,
    description: 'Pellets spawned per tick.',
  },
];
const summary = (mean: number): Summary => ({
  n: 3,
  mean,
  median: mean,
  variance: 4,
  sd: 2,
  sem: 1.15,
  minimum: mean - 2,
  q1: mean - 1,
  q3: mean + 1,
  maximum: mean + 2,
  ci_low: mean - 5,
  ci_high: mean + 5,
  confidence: 0.95,
});
const band = (value: number) => ({
  mean: [50, value],
  low: [50, value - 5],
  high: [50, value + 5],
});
const condition = (label: string, mean: number) => ({
  label,
  overrides: {},
  runs: 3,
  extinctions: 0,
  capped: 0,
  outcomes: { mean_population: summary(mean), mean_size: summary(1) },
  series: { tick: [0, 100], population: band(mean), size: band(1) },
});
const BRIEF = {
  id: 7,
  name: 'Food supply',
  question: 'Does more food carry more organisms?',
  status: 'finished',
  error: null,
  conditions: ['low', 'high'],
  seeds: 3,
  ticks: 100,
  primary_outcome: 'mean_population',
  created_at: '2026-12-25T17:00:00+00:00',
  runs_done: 6,
  runs_total: 6,
};
const DETAIL = {
  ...BRIEF,
  spec: {
    name: 'Food supply',
    question: BRIEF.question,
    hypothesis: 'More food, more organisms.',
    preset: 'first-life',
    base: {},
    conditions: [
      { label: 'low', overrides: {} },
      { label: 'high', overrides: {} },
    ],
    seeds: [1, 2, 3],
    ticks: 100,
    primary_outcome: 'mean_population',
  },
  result: {
    result_version: 1,
    outcomes: {
      mean_population: { label: 'Mean population', unit: 'organisms', description: 'Average.' },
      mean_size: { label: 'Mean body size', unit: '', description: 'As this result measured it.' },
    },
    conditions: [condition('low', 100), condition('high', 200)],
    runs: [1, 2, 3].flatMap((seed) =>
      ['low', 'high'].map((label) => ({
        condition: label,
        seed,
        ticks: 100,
        ticks_run: 100,
        extinct_at: null,
        state_hash: 'abc',
        seconds: 0.1,
        outcomes: { mean_population: label === 'low' ? 98 + seed : 198 + seed, mean_size: 1 },
      })),
    ),
    provenance: {
      engine_version: '0.3.0',
      python: '3.13.2',
      numpy: '2.5.5',
      platform: 'Windows',
      git_commit: 'abcdef1234',
      source_modified: true,
      workers: 4,
      started_at: '2026-12-25T17:00:00+00:00',
      finished_at: '2026-12-25T17:00:09+00:00',
      wall_seconds: 9,
      run_seconds: 20,
    },
  },
};
const COMPARE = {
  outcome: 'mean_population',
  declared_in_advance: true,
  comparison: {
    outcome: 'mean population',
    alpha: 0.05,
    paired: false,
    groups: {},
    hypotheses: { null: 'The means are the same.', alternative: 'The means differ.' },
    assumptions: [{ name: 'Independent observations', status: 'required', detail: 'One per run.' }],
    primary: {
      test: "Welch's t-test",
      statistic: -61.2,
      p_value: 0.00001,
      df: [4],
      effect: "Hedges' g",
      effect_size: -40,
      estimate: -100,
      ci_low: -104.5,
      ci_high: -95.5,
      n: [3, 3],
      notes: [],
    },
    check: null,
    variance_check: null,
    pairwise: [],
    decision: 'reject the null hypothesis',
    significant: true,
    interpretation: 'Mean population was higher in high than in low.',
    cautions: ['Only 3 runs in the smallest condition.'],
  },
  survival: {
    labels: ['low', 'high'],
    columns: ['survived', 'extinct'],
    table: [
      [1, 2],
      [3, 0],
    ],
    horizon: 100,
    curves: {
      low: {
        time: [40, 70],
        at_risk: [3, 2],
        events: [1, 1],
        survival: [2 / 3, 1 / 3],
        n: 3,
        observed: 2,
        median: 70,
        restricted_mean: 70,
      },
      high: {
        time: [],
        at_risk: [],
        events: [],
        survival: [],
        n: 3,
        observed: 0,
        median: null,
        restricted_mean: 100,
      },
    },
    test: null,
    time_test: null,
    interpretation: 'Time to extinction did not clearly differ.',
  },
  dynamics: {
    skip: 0.25,
    conditions: [
      {
        label: 'low',
        runs: 3,
        coexisted: 1,
        grazers_lost: 2,
        hunters_lost: 0,
        fitted: 3,
        consistent: 1,
        median_r2_grazers: 0.12,
        median_r2_hunters: 0.2,
        cycles: 0,
      },
    ],
    interpretation: 'Hunters and grazers were both alive at the end in 1 of 3 runs.',
    cautions: ['The model is a yardstick, not the rule of the engine.'],
  },
};

function stubApi(experiments: unknown[]) {
  const posted: unknown[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string, init?: RequestInit) => {
      const url = String(input);
      let body: unknown = [];
      if (url.endsWith('/outcomes')) body = OUTCOMES;
      else if (url.includes('/parameters')) body = PARAMETERS;
      else if (url.endsWith('/presets'))
        body = [{ slug: 'first-life', title: 'First life', question: '' }];
      else if (url.includes('/compare')) body = COMPARE;
      else if (url.endsWith('/experiments') && init?.method === 'POST') {
        posted.push(JSON.parse(String(init.body)));
        body = { ...BRIEF, status: 'queued', runs_done: 0 };
      } else if (url.endsWith('/experiments')) body = experiments;
      else if (url.endsWith('/experiments/7')) body = DETAIL;
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
  return posted;
}

function renderPage() {
  const router = createMemoryRouter([{ path: '/', element: <ExperimentsPage /> }]);
  return render(<RouterProvider router={router} />);
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('ExperimentsPage', () => {
  it('says that the engine is not running in place of a form it could not fill, and tries again', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('The engine is not running.');
    expect(screen.queryByRole('button', { name: 'Run the experiment' })).toBeNull();

    stubApi([]);
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByRole('button', { name: 'Run the experiment' })).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('explains what is missing instead of sending an incomplete design', async () => {
    const posted = stubApi([]);
    renderPage();
    await screen.findByRole('option', { name: 'Mean population' });
    fireEvent.click(screen.getByRole('button', { name: 'Run the experiment' }));
    expect(await screen.findByText('Give the experiment a name.')).toBeInTheDocument();
    expect(screen.getByText('State the question the experiment asks.')).toBeInTheDocument();
    expect(screen.getByText('Enter a value.')).toBeInTheDocument();
    expect(posted).toEqual([]);
  });

  it('sends a single-factor design with shared seeds', async () => {
    const posted = stubApi([]);
    renderPage();
    await screen.findByRole('option', { name: 'regen rate' });
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Food supply' } });
    fireEvent.change(screen.getByLabelText('Question'), { target: { value: 'More food?' } });
    await waitFor(() =>
      expect(screen.getByRole('textbox', { name: 'Condition 1' })).toHaveValue('3'),
    );
    fireEvent.change(screen.getByRole('textbox', { name: 'Condition 2' }), {
      target: { value: '6' },
    });
    fireEvent.change(screen.getByLabelText('Seeds per condition'), { target: { value: '3' } });
    expect(screen.getByText(/2 conditions × 3 seeds = 6 runs/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Run the experiment' }));
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]).toMatchObject({
      name: 'Food supply',
      preset: 'first-life',
      seeds: [1, 2, 3],
      conditions: [
        { label: 'regen rate 3', overrides: { 'resources.regen_rate': 3 } },
        { label: 'regen rate 6', overrides: { 'resources.regen_rate': 6 } },
      ],
    });
  });

  it('marks a number that is not allowed and works out no total from it', async () => {
    stubApi([]);
    renderPage();
    await screen.findByRole('option', { name: 'Mean population' });
    expect(screen.getByText(/2 conditions × 8 seeds = 16 runs/)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Seeds per condition'), { target: { value: '-3' } });
    expect(screen.queryByText(/seeds = /)).toBeNull();
    // Nothing is marked before the design has been sent once.
    expect(screen.getByLabelText('Seeds per condition')).not.toBeInvalid();
    fireEvent.click(screen.getByRole('button', { name: 'Run the experiment' }));
    expect(await screen.findByText('Use between 2 and 64 seeds per condition.')).toBeVisible();
    expect(screen.getByLabelText('Seeds per condition')).toBeInvalid();
    expect(screen.getByLabelText('Ticks per run')).not.toBeInvalid();
  });

  it('asks before it deletes an experiment, and keeps it when told to', async () => {
    stubApi([BRIEF]);
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: /Food supply/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
    const deleted = () =>
      vi.mocked(fetch).mock.calls.filter(([, init]) => init?.method === 'DELETE').length;
    expect(screen.getByRole('group', { name: 'Delete this experiment' })).toHaveTextContent(
      /and its \d+ runs\? They cannot be brought back\./,
    );
    expect(deleted()).toBe(0);

    fireEvent.click(screen.getByRole('button', { name: 'Keep it' }));
    expect(screen.getByRole('button', { name: 'Delete' })).toBeInTheDocument();
    expect(deleted()).toBe(0);

    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
    fireEvent.click(screen.getByRole('button', { name: 'Delete it' }));
    await waitFor(() => expect(deleted()).toBe(1));
  });

  it('shows a finished experiment with its interpretation and cautions', async () => {
    stubApi([BRIEF]);
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: /Food supply/ }));
    expect(await screen.findByText('Does more food carry more organisms?')).toBeInTheDocument();
    expect(
      await screen.findByText('Mean population was higher in high than in low.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Only 3 runs in the smallest condition.')).toBeInTheDocument();
    expect(screen.getByText('The means are the same.')).toBeInTheDocument();
    // the engine's code was not the commit it names, and the page says so
    expect(screen.getByText(/commit abcdef1 with uncommitted changes/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'One row per run (CSV)' })).toHaveAttribute(
      'href',
      '/api/v1/experiments/7/export?format=csv',
    );
    const rows = screen.getAllByRole('row');
    expect(rows[1]).toHaveTextContent('low3100');
    expect(rows[2]).toHaveTextContent('high3200');
    expect(screen.getByRole('link', { name: 'Printable report' })).toHaveAttribute(
      'href',
      '/api/v1/experiments/7/report?alpha=0.05&paired=false',
    );
  });

  it('reads a stored result with what it measured, in its own words', async () => {
    stubApi([BRIEF]);
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: /Food supply/ }));
    const outcome = await screen.findByLabelText('Outcome');
    const offered = (select: HTMLElement) =>
      within(select)
        .getAllByRole('option')
        .map((option) => option.textContent);
    expect(offered(outcome)).toEqual(['Mean population (declared)', 'Mean body size']);
    fireEvent.change(outcome, { target: { value: 'mean_size' } });
    expect(screen.getByText('As this result measured it.')).toBeInTheDocument();
    // the series this result recorded: population and body size, nothing a later engine added
    expect(offered(screen.getByLabelText('Quantity over time'))).toEqual([
      'Population',
      'Mean body size',
    ]);
  });

  it('shows when runs died out and how hunters and grazers compare with the model', async () => {
    stubApi([BRIEF]);
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: /Food supply/ }));
    expect(
      await screen.findByText('Time to extinction did not clearly differ.'),
    ).toBeInTheDocument();
    const survival = screen
      .getByRole('heading', { name: 'Survival of the runs' })
      .closest('section');
    expect(survival).toHaveTextContent('low2 of 37070');
    expect(survival).toHaveTextContent('high0 of 3over half survived100');
    expect(
      screen.getByRole('img', { name: /Share of runs still alive over time/ }),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Hunters and grazers were both alive at the end in 1 of 3 runs.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('The model is a yardstick, not the rule of the engine.'),
    ).toBeInTheDocument();
  });
});
