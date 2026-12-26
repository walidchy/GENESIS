# Research notes

Experiments that were run in this repository, with what they asked, what was predicted, what
was measured and what it does not show. Each note is written from the stored result of its
experiment; no number in it was typed from memory.

| Note | Question | What was found |
|---|---|---|
| [Food supply](food-supply.md) | Does a richer food supply carry a larger population? | Yes, almost in proportion: doubling the regrowth multiplied the population by about 1.85. |
| [Controllers](controllers.md) | How much of a population's success comes from how its members decide? | **Prediction failed.** Random, rule-based and neural populations were not shown to differ in size; they differed in turnover. |
| [Hunters and grazers](predator-prey.md) | Does the time needed to digest a kill decide whether hunters and grazers coexist? | Partly. Slow digestion keeps hunters rare, fast digestion empties the world of grazers, and the hunters then live on plants, which was not predicted. No cycles. |
| [Mutation and drought](drought-and-mutation.md) | Does the mutation rate change how a population comes through a drought? | Weakly. No mutation did no better than the default; a very high rate cost about 9% of the population. No single pair is established. |
| [Learning and instinct](learning.md) | Is a population better off when its members learn during life? | **Not shown.** Learning on top of inherited behaviour made no established difference; learning with nothing inherited did clearly worse. |
| [The cost of a long life](cost-of-a-long-life.md) | Does paying for a long potential life make lifespans evolve shorter? | Yes, at each step of the cost. |
| [Memory](memory.md) | What is a memory of places worth to an organism, and to a population? | A remembering line takes over from one that does not; a whole population that remembers was not shown to be larger; at four times the default upkeep the advantage is gone. |
| [Performance](performance.md) | How fast does the engine run on the target machine? | Measured ticks per second by population size. |

Of the twelve designs behind these notes, three came out as predicted without reservation.
The rest failed, held only in part or stayed open, and they are reported the same way as the
ones that held.

## How a note is made

1. **The question and the prediction come first.** A design is a JSON file in
   [`experiments/`](../../experiments/) that states a question, a hypothesis, the conditions,
   the seeds, the length of a run and one primary outcome. It is committed before its runs
   exist. Where a design was written after looking at earlier runs, the note says so.
2. **A run is the unit.** Each condition is run on several seeds. One (condition, seed) cell is
   one independent world and one observation. Ticks of a run, and organisms in it, are never
   counted as observations: they are correlated.
3. **One declared comparison.** The primary outcome is compared between conditions with
   Welch's t-test or Welch's ANOVA, a rank-based test as a check, and Holm's correction for
   the pairs. When the two tests disagree the note says that the conclusion is fragile, and
   the remedy is more seeds, not a choice between tests. Every other outcome is listed as
   exploratory: a lead for a later experiment.
4. **Runs come from a clean checkout.** A result records the engine version, the commit and
   whether any source file differed from that commit. The notes use only results whose source
   was unmodified.
5. **Limits are part of the note.** Each one ends with what it does not show.

The statistics are implemented in this repository and checked against SciPy in the test
suite; see [statistics](../algorithms/statistics.md) and
[survival analysis](../algorithms/survival-analysis.md).

## Checking a note

Every table under [`data/`](data/) has one row per run, with the SHA-256 of the state that run
ended in. [`data/manifest.json`](data/manifest.json) records the design each table belongs to,
the engine version and commit, and the Python, NumPy and platform of the runs.

```powershell
cd backend
.\.venv\Scripts\python ..\scripts\verify_research.py --all --cells 2
```

makes two runs of every table again and compares their hashes with the published ones. On the
machine and versions in the manifest all 24 matched on 26 December 2026, including tables
made before later features were added: a feature that is switched off leaves a run
bit-identical. On another platform or NumPy version the hashes may differ in the last digit of
a floating-point operation; the script names what differs.

To publish a new experiment next to the notes:

```powershell
.\.venv\Scripts\python -m app.cli experiment ..\experiments\my-design.json --workers 6
.\.venv\Scripts\python ..\scripts\research_data.py ..\experiments\output\my-design.json --design my-design
.\.venv\Scripts\python ..\scripts\research_figures.py ..\experiments\output\my-design.json --series population food
```

## What these notes are not

They describe a simplified computational model. An organism here is a row of numbers that a
few rules update. Nothing in these notes is a claim about living organisms, about
intelligence, or about what an organism experiences. Where a note says that a line "gains" or
a controller "does better", it means a count of organisms in runs of this engine, on the
configurations named.
