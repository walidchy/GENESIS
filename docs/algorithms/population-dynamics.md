# Population dynamics: hunters, grazers and the Lotka–Volterra yardstick

How GENESIS compares what its hunters and grazers did with the classical predator–prey
model, and why it reports honestly when the two do not match.

Code: `backend/app/analytics/dynamics.py`, `backend/app/experiments/dynamics.py`.
Tests: `backend/tests/unit/test_dynamics.py`, and the dynamics tests in
`backend/tests/unit/test_experiments.py`.

## The model is a yardstick, not the engine

The Lotka–Volterra equations for prey `x` and predators `y`:

```
dx/dt = x (α − β y)      prey grow on their own and are eaten on encounter
dy/dt = y (δ x − γ)      predators grow by eating and die at a constant rate
```

**GENESIS does not implement these equations.** Its organisms move, sense, starve, strike and
reproduce one at a time. Grazers are limited by food, a hunter must digest before it can
strike again, and a "hunter" is an organism whose inherited carnivory lies above a threshold:
it can still digest plants, at a reduced yield. Populations change because individuals do
things, not because a formula is evaluated.

The model is used to ask a question about the result: *how much of what the runs did could
two such equations describe?* Its two signatures are testable:

1. populations cycle, with a period near `2π / √(αγ)` for small oscillations around the
   equilibrium `(γ/δ, α/β)`;
2. the predator peak follows the prey peak by a quarter of a period.

## What is computed

**Integrator.** `lotka_volterra` advances the model with the classical fourth-order
Runge–Kutta method (local error O(dt⁵), O(steps) time). It exists to generate reference
orbits for the tests and to check the fitting routine against a known answer.

**Conserved quantity.** `V = δx − γ ln x + βy − α ln y` is constant along every exact orbit,
so a numerical solution that drifts off its curve is wrong. This makes `V` a test of the
integrator that needs no reference solution.

**Fit.** Dividing each equation by its own variable makes it linear:

```
d(ln x)/dt = α − β y
d(ln y)/dt = −γ + δ x
```

The left sides are estimated with central differences of the logarithms and each line is
fitted by ordinary least squares, in O(n). The fit reports the four rates, the share of
variance each line explains (`R²` for grazers and for hunters), the equilibrium and the
predicted period, and whether the fit is **consistent**: all four rates must have the sign the
model requires. A run can be fitted and still not behave like the model, and `consistent`
is what says so.

Samples where either population is zero are skipped with their neighbours, because the
logarithm does not exist there. Central differences smooth the growth rate over two sampling
steps, so the estimated rates are biased towards zero when the sampling step is not small
against the cycle.

**Cycles.** `dominant_period` removes the mean and a straight-line trend, applies a Hann
window, and takes the periodogram (O(n log n)). It returns the period with the most power and
that period's share of the total power. Noise spreads its power thinly; a real cycle
concentrates it. No period is reported when the series is too short or flat, or when the
strongest component is the slowest one the series can resolve, which is a trend, not a cycle.

**Lag.** `lag_correlation` finds the shift at which the hunters' series best matches the
grazers', and Pearson's r at that shift (O(n · max_lag)).

## How an experiment is summarised

For every run that had hunters, after dropping the first quarter as the founders' transient:

- were hunters and grazers both alive at the end, and if not, when was each kind lost;
- the fit, its two `R²` values and whether it is consistent;
- whether each series has a dominant cycle. A cycle counts only when its period holds at least
  30% of the series' power;
- the lag of hunters behind grazers.

The unit is the run. A condition is summarised by counting runs (coexisted, grazers lost,
hunters lost, consistent fits, runs with a cycle) and taking medians of `R²`. Rates are never
pooled across runs as if the runs were one long series.

## What was measured

In "Predator and prey" (3 handling times × 8 seeds × 4,000 ticks), every run survived, yet
few runs gave rates with the model's signs, the fits explained little of the variance, and no
series had a dominant cycle. With the shortest handling time the grazers reached zero in 5 of
8 runs while the organisms classed as hunters persisted, because they still digest plants.
**These runs are not described by Lotka–Volterra**, and the report says so in those words.

That is a result, not a failure. The model assumes prey that grow without limit and predators
that eat nothing else; the engine has neither.

## Validation

- The integrator is compared with `scipy.integrate.solve_ivp` at tight tolerances, its error
  falls by the factor a fourth-order method must show when the step is halved, and `V` stays
  constant along its orbits.
- The fit recovers the rates of orbits generated by the integrator, and reports
  `consistent = False` on series that do not follow the model.
- The periodogram is compared with `scipy.signal.periodogram`; a pure sine returns its period,
  and flat, too short or trending series return none.
- A simulated orbit shows the predators trailing the prey by a quarter of a period, and a small
  oscillation has the period the linearised model predicts.

## Limits

- Two kinds only, split by a threshold on one inherited trait. Organisms near the threshold are
  not two species.
- The fit is a description. A good fit would not show that encounters cause the changes, and a
  poor one does not show that predation is unimportant.
- A few thousand ticks hold few cycles, so a period is poorly resolved even when one exists.

## References

- A. J. Lotka, *Elements of Physical Biology*, Williams and Wilkins, 1925.
- V. Volterra, "Fluctuations in the abundance of a species considered mathematically", *Nature*
  118, 558–560, 1926.
- J. D. Murray, *Mathematical Biology I: An Introduction*, 3rd ed., Springer, 2002.
- C. S. Holling, "The components of predation as revealed by a study of small-mammal predation
  of the European pine sawfly", *The Canadian Entomologist* 91, 293–320, 1959 (handling time).
