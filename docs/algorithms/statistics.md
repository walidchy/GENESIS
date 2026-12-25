# Statistics

What GENESIS computes when it compares experimental conditions, why it is written by hand, and
how it is checked.

Code: `backend/app/analytics/distributions.py`, `stats.py`, `compare.py`.
Tests: `backend/tests/unit/test_distributions.py`, `test_stats.py`, `test_compare.py`.

## The unit of analysis

**One independent run (one seed) is one observation.** A run contributes one number per
outcome, for example its mean population over the second half of the run.

Ticks of one run are not independent: the population at tick 1001 is almost the population at
tick 1000. Neither are the organisms of one run: they share a world and a history. Feeding
either into a test as if they were separate observations would shrink every p-value towards
zero without any new evidence (pseudoreplication). No function in the statistics modules
accepts anything but per-run values, and the experiment runner only ever produces those.

## Why hand-written

Engine packages depend on NumPy, Pydantic and the standard library only, so the engine runs
headless anywhere and its results do not shift with the version of a statistics library.
SciPy is a test dependency: every deterministic routine below is compared with SciPy's own
result on the same data, to a relative tolerance of 1e-8 (1e-9 for the distribution
functions). The two resampling methods are random by nature and are checked more loosely.

## Distribution functions

Every p-value reduces to three special functions:

| Function | Gives | Method |
|---|---|---|
| regularized incomplete beta `I_x(a, b)` | Student's t, Fisher's F | continued fraction (modified Lentz) |
| regularized incomplete gamma `P(a, x)` | chi-square | series or continued fraction, whichever converges faster |
| complementary error function (standard library) | normal | closed form; quantiles by Acklam's rational approximation refined by one Halley step |

Reference: `scipy.special.betainc`, `gammainc`, `gammaincc`, and `scipy.stats.norm`, `t`, `f`,
`chi2`.

## Descriptive statistics

`describe` returns n, mean, median, variance and standard deviation (n − 1), standard error,
minimum, quartiles, maximum and the t confidence interval of the mean,
`mean ± t(1 − α/2, n − 1) · s / √n`.
Quantiles use linear interpolation between order statistics (NumPy's default).

## Tests

| Test | Question | Effect size reported | SciPy reference |
|---|---|---|---|
| Welch's t | do two independent groups differ in mean? (variances not assumed equal) | Hedges' g, CI of the difference | `ttest_ind(equal_var=False)` |
| Student's t | the same, assuming one variance | Hedges' g | `ttest_ind` |
| Paired t | the same seeds under two conditions | Cohen's dz, CI of the mean difference | `ttest_rel` |
| Mann–Whitney U | does one group tend to give larger values? | Cliff's delta | `mannwhitneyu` |
| One-way ANOVA | do several group means differ? | eta squared | `f_oneway` |
| Kruskal–Wallis H | do several groups share one distribution? (ranks) | epsilon squared | `kruskal` |
| Brown–Forsythe | do the groups have equal variances? | | `levene(center="median")` |
| Chi-square | are two classifications independent? | Cramér's V | `chi2_contingency(correction=False)` |
| Pearson r, Spearman rho | are two variables related (linearly, monotonically)? | r, rho | `pearsonr`, `spearmanr` |
| Permutation test | difference in means, assuming only exchangeability | | by construction |
| Bootstrap interval | percentile interval of any statistic | | `bootstrap` |

Details that matter:

- **Mann–Whitney** uses the exact null distribution when there are no ties and `n1 · n2 ≤ 400`,
  otherwise the normal approximation with tie and continuity corrections.
- **Kruskal–Wallis** and the ranks are tie-corrected.
- **Chi-square** applies no Yates correction and adds a note when an expected count is below 5,
  where the approximation becomes unreliable.
- **The permutation p-value** is `(1 + hits) / (1 + resamples)`, which can never be zero.
- **Hedges' g** is Cohen's d with the small-sample correction `1 − 3 / (4(n1 + n2) − 9)`.

## Several comparisons

With three or more conditions, pairwise Welch tests are adjusted by **Holm's step-down
method**, which controls the family-wise error rate without assuming independence.

A design may name a **control** condition. Every other condition is then compared with the
control and with nothing else: `k − 1` planned comparisons instead of `k(k − 1)/2`, so the
correction costs less power. Differences are reported as condition minus control.

## The guided comparison

`compare_groups` is what the Research Studio and the report call. For one declared outcome:

1. Summarise each condition (n, mean, standard deviation, confidence interval).
2. State the null and the alternative hypothesis in words.
3. Two conditions: Welch's t (paired t if the design is paired), with Mann–Whitney U as a
   check that needs no normality. Three or more: one-way ANOVA, with Kruskal–Wallis as the
   rank-based check, then Holm-adjusted pairs (or planned comparisons with the control).
4. Report what could be checked of the assumptions: Brown–Forsythe for equal variances when
   every condition has at least three runs, and a plain statement that normality cannot be
   judged from a handful of runs.
5. Decide at the chosen `alpha` and write the interpretation, with cautions: when the primary
   test and the rank-based check disagree, when variances differ, when groups are small.

A p-value below 0.001 is written `p < 0.001`, never `p = 0.000`.

## One primary outcome

A design declares its primary outcome before it runs. Every other outcome is reported as
**exploratory**: computed, shown, and not to be read as a confirmed finding. Testing many
outcomes and reporting the one that came out significant would make the stated error rate
meaningless.

## Limits

- Runs per condition are few (typically 6 to 10), so power is low for small effects and
  normality cannot be verified. A non-significant result is not evidence of no difference.
- One factor at a time: there is no factorial ANOVA and no mixed model.
- No power analysis is offered before a design runs.
- A correlation between two outcomes across runs says nothing about cause.

## References

- B. L. Welch, "The generalization of Student's problem when several different population
  variances are involved", *Biometrika* 34, 28–35, 1947.
- H. B. Mann and D. R. Whitney, "On a test of whether one of two random variables is
  stochastically larger than the other", *Annals of Mathematical Statistics* 18, 50–60, 1947.
- W. H. Kruskal and W. A. Wallis, "Use of ranks in one-criterion variance analysis", *Journal
  of the American Statistical Association* 47, 583–621, 1952.
- M. B. Brown and A. B. Forsythe, "Robust tests for the equality of variances", *Journal of the
  American Statistical Association* 69, 364–367, 1974.
- S. Holm, "A simple sequentially rejective multiple test procedure", *Scandinavian Journal of
  Statistics* 6, 65–70, 1979.
- S. H. Hurlbert, "Pseudoreplication and the design of ecological field experiments",
  *Ecological Monographs* 54, 187–211, 1984.
- W. H. Press et al., *Numerical Recipes*, 3rd ed., Cambridge University Press, 2007 (the
  continued fractions for the incomplete beta and gamma functions).
