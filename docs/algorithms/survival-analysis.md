# Survival analysis

How GENESIS answers "which worlds die out, and how soon?" without throwing away the runs that
did not die.

Code: `backend/app/analytics/survival.py`, used by `backend/app/experiments/runner.py`
(`survival_times`, `compare_survival`). Tests: `backend/tests/unit/test_survival.py`.

## The problem: runs that outlive the experiment

A run that goes extinct at tick 1,942 tells us exactly how long it lasted. A run still alive
when the experiment stops at tick 2,600 tells us only that it lasted **at least** 2,600 ticks.
That run is *right-censored*.

Two tempting shortcuts are both wrong:

- dropping the surviving runs keeps only the worlds that failed, and understates survival;
- counting a survivor's last tick as its extinction invents a death that was not observed.

Survival analysis uses exactly what each run carries: its duration, and whether that duration
ended in an extinction.

## The unit is the run

One run is one observation, with one duration. Organisms are never the unit here: the
organisms of one run share a world and a history, so their lifetimes are not independent.

## The survival curve (Kaplan–Meier)

`S(t)` is the share of runs still alive after tick `t`. At every tick `t` where `d` of the `n`
runs still at risk went extinct, the estimate steps down:

```
S(t) = S(t−) · (1 − d / n)
```

A run censored at `t` counts as at risk at `t` and leaves the risk set afterwards, without a
step. The result is a staircase that starts at 1.

**Uncertainty.** Greenwood's formula gives `Var[S(t)] = S(t)² · Σ d / (n(n − d))`. The
confidence band is computed on the `log(−log S)` scale and transformed back, so it never leaves
`[0, 1]`. It is undefined where `S` is exactly 0 or 1, and is drawn only where it exists.

**Summaries.** From the curve:

- the **median survival time**: the first tick at which `S(t) ≤ 0.5`, or "not reached" when
  more than half of the runs outlived the experiment;
- the **restricted mean**: the area under the curve up to the experiment's horizon, the mean
  number of ticks alive *within the time that was watched*. Unlike the median it always exists,
  and unlike a plain mean it does not pretend to know what happened after the horizon.

Complexity: O(n log n) for n runs.

## Comparing conditions

Two questions, two tests, both reported:

| Question | Test | What it uses |
|---|---|---|
| Do the conditions differ in **how many** runs died out? | chi-square on the table of extinct and surviving runs, with Cramér's V | counts only |
| Do they differ in **when** runs died out? | log-rank test | every extinction time and every censoring time |

**The log-rank test.** At each tick where an extinction occurred, the extinctions seen in a
condition are compared with the number expected if all conditions shared one hazard,
`E = d · n_condition / n`. Summed over time, `O − E` for the first `k − 1` conditions and its
hypergeometric covariance matrix `V` give the statistic `(O − E)ᵀ V⁻¹ (O − E)`, which follows a
chi-square distribution with `k − 1` degrees of freedom when the curves are equal.

The two tests can disagree, and that is informative: two conditions in which every run dies
are identical by count, yet one may die at tick 800 and the other at tick 2,400.

## Limits

- The log-rank test has little power when curves cross, and none when no run went extinct.
  When nothing died, the report says so instead of printing a test.
- With six to ten runs per condition the curve has few steps and wide bands.
- An expected count below 5 makes the chi-square approximation unreliable; a note is added.
- Censoring is assumed uninformative. Here it is: every run is watched for the same planned
  number of ticks, whatever happens in it.

## Validation

- The curve and its band are compared with `scipy.stats.ecdf` on censored data
  (`scipy.stats.CensoredData`), including the log-log confidence interval.
- The log-rank test is compared with `scipy.stats.logrank` and reproduces the published
  result for the Freireich leukaemia remission data (chi-square 16.79 on 1 degree of freedom).
- Edge cases are tested: no events, all events, ties, a single run, several groups.

## Where it appears

Whenever at least one run of an experiment died out, the result page and the printable report
show the step curves with their bands, a table (runs, extinctions, median, restricted mean)
and both tests. A measured example: in "Starvation with hunters" (3 conditions × 6 seeds ×
2,600 ticks), 0 of 6 runs died with the usual food regrowth, 6 of 6 with none (median tick
1,942) and 4 of 6 with a trickle (median tick 2,406); chi-square(2) = 12.6, p = 0.002,
V = 0.84; log-rank chi-square(2) = 25.3, p < 0.001.

## References

- E. L. Kaplan and P. Meier, "Nonparametric estimation from incomplete observations", *Journal
  of the American Statistical Association* 53, 457–481, 1958.
- M. Greenwood, "The natural duration of cancer", *Reports on Public Health and Medical
  Subjects* 33, 1–26, 1926.
- N. Mantel, "Evaluation of survival data and two new rank order statistics arising in its
  consideration", *Cancer Chemotherapy Reports* 50, 163–170, 1966.
- R. Peto and J. Peto, "Asymptotically efficient rank invariant test procedures", *Journal of
  the Royal Statistical Society A* 135, 185–207, 1972.
- E. A. Freireich et al., "The effect of 6-mercaptopurine on the duration of steroid-induced
  remissions in acute leukemia", *Blood* 21, 699–716, 1963.
