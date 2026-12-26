# ADR-0007: Statistics written by hand and validated against SciPy

- **Status:** accepted
- **Date:** 2026-12-24

## Context

Experiments compare conditions with confidence intervals, t-tests, ANOVA, rank tests,
chi-square, survival analysis and effect sizes. The engine packages may depend only on NumPy,
Pydantic and the standard library (ADR-0001, enforced by `tests/unit/test_architecture.py`),
so that the engine runs headless anywhere and a result does not depend on which scientific
stack happens to be installed.

## Problem

Where do the p-values come from: a library, or our own code?

## Considered alternatives

1. **Depend on SciPy at run time** — every test exists and is trusted, but the engine gains a
   large dependency, and a result can shift between SciPy versions without any change in
   GENESIS.
2. **Compute statistics in the browser** — keeps the backend small, but the headless CLI
   would have no statistics and two implementations would have to agree.
3. **Write them on NumPy and use SciPy only to check them** — a few hundred lines to own, and
   every routine has a reference to be compared with.

## Decision

Alternative 3. `app/analytics/distributions.py` implements the incomplete beta and gamma
functions (continued fractions) that give Student's t, F and chi-square; `stats.py`,
`survival.py` and `dynamics.py` build the tests on them. SciPy is a development dependency.
Each deterministic routine is compared with SciPy's result on the same data to a relative
tolerance of 1e-8 (1e-9 for the distribution functions).

## Reasons

- The engine stays importable with NumPy alone, on the target machine and in CI.
- A reader can follow a p-value down to a continued fraction: nothing is a black box.
- Validation is stronger than trust: the tests state exactly which reference each routine
  matches, and fail if a refactor changes a digit that matters.

## Trade-offs

- We own numerical code. A method SciPy has and we have not written is unavailable until it
  is written and validated.
- Only the methods the Research Studio needs exist; there is no factorial ANOVA or mixed model.

## Reconsider when

A needed method cannot be validated against a reference to 1e-8, or the set of methods grows
to the point where maintaining them costs more than a pinned run-time dependency.
