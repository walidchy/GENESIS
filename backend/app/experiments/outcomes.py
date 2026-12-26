"""Outcomes: one number per run, the values statistical tests are allowed to compare.

Each outcome reduces a whole run to a single observation. Time-averaged outcomes use the
second half of the run, after the founding transient.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.analytics.metrics import KEY_TRAITS


@dataclass(frozen=True)
class Outcome:
    key: str
    label: str
    unit: str
    description: str
    measure: Callable[[dict], float]


def _late_mean(name: str) -> Callable[[dict], float]:
    def measure(run: dict) -> float:
        values = run["series"][name]
        late = values[len(values) // 2 :]
        return float(sum(late) / len(late))

    return measure


def _late_difference(name: str, minus: str) -> Callable[[dict], float]:
    def measure(run: dict) -> float:
        values = [a - b for a, b in zip(run["series"][name], run["series"][minus], strict=True)]
        late = values[len(values) // 2 :]
        return float(sum(late) / len(late))

    return measure


def _final(name: str) -> Callable[[dict], float]:
    return lambda run: float(run["final"][name])


def _deaths(cause: str) -> Callable[[dict], float]:
    return lambda run: float(run["final"]["deaths_by_cause"].get(cause, 0))


def _trait(name: str) -> Callable[[dict], float]:
    return lambda run: float(run["last_living"]["trait_means"][name])


_TRAIT_UNITS = {
    "size": "",
    "max_speed": "u/tick",
    "sensor_range": "u",
    "metabolic_efficiency": "",
    "lifespan": "ticks",
    "thermal_tolerance": "degrees",
    "carnivory": "",
}

# Trait outcomes are named ``mean_<gene>``. The gene ``lifespan`` is the inherited maximum age,
# and its label says so: "mean lifespan" would be read as how long organisms lived, which is
# ``mean_age_at_death``.
_TRAIT_LABELS = {"lifespan": "Mean inherited lifespan"}

OUTCOMES: dict[str, Outcome] = {
    outcome.key: outcome
    for outcome in (
        Outcome(
            "final_population",
            "Final population",
            "organisms",
            "Organisms alive at the last tick.",
            _final("population"),
        ),
        Outcome(
            "mean_population",
            "Mean population, second half",
            "organisms",
            "Time-average of the population over the second half of the run.",
            _late_mean("population"),
        ),
        Outcome(
            "peak_population",
            "Peak population",
            "organisms",
            "The largest sampled population.",
            lambda run: float(max(run["series"]["population"])),
        ),
        Outcome(
            "survival_ticks",
            "Ticks survived",
            "ticks",
            "Tick at which the population first died out, or the length of the run if it "
            "never did.",
            lambda run: float(run["extinct_at"] or run["ticks"]),
        ),
        Outcome(
            "mean_hunters",
            "Mean hunters, second half",
            "organisms",
            "Time-average number of organisms with carnivory above the hunting threshold.",
            _late_mean("hunters"),
        ),
        Outcome(
            "mean_grazers",
            "Mean grazers, second half",
            "organisms",
            "Time-average number of organisms below the hunting threshold.",
            _late_difference("population", "hunters"),
        ),
        Outcome(
            "mean_food",
            "Standing food, second half",
            "pellets",
            "Time-average number of pellets left uneaten. A population stops growing when food "
            "is too thin for it to live on, so a lower level means it lives on thinner food.",
            _late_mean("food"),
        ),
        Outcome(
            "max_generation",
            "Generations",
            "",
            "The highest generation number reached by any organism.",
            lambda run: float(run["last_living"]["max_generation"]),
        ),
        Outcome("births", "Births", "", "All births during the run.", _final("births")),
        Outcome(
            "mean_age_at_death",
            "Mean age at death",
            "ticks",
            "Mean age at death of the organisms that died during the run (0 if none did). "
            "How long organisms lived, as opposed to the lifespan they inherited.",
            _final("mean_age_at_death"),
        ),
        Outcome(
            "starvation_deaths",
            "Deaths by starvation",
            "",
            "Deaths recorded as starvation.",
            _deaths("starvation"),
        ),
        Outcome(
            "predation_deaths",
            "Deaths by predation",
            "",
            "Deaths recorded as predation.",
            _deaths("predation"),
        ),
        Outcome(
            "species",
            "Simulated species",
            "",
            "Genetic clusters alive at the end. A cluster of similar genomes, not a "
            "biological species.",
            lambda run: float(run["last_living"]["species"]),
        ),
        Outcome(
            "diversity",
            "Genetic diversity",
            "",
            "Mean pairwise genome distance in the last living sample.",
            lambda run: float(run["last_living"]["mean_pairwise_distance"]),
        ),
        Outcome(
            "marked_share",
            "Share of the marked line",
            "",
            "Share of the last living sample that descends from the marked founders: the line "
            "that has memory when organisms.memory.share is below 1. Two lines that do equally "
            "well keep their starting shares, give or take chance. It is 1 in a world where "
            "every founder is marked.",
            lambda run: float(run["last_living"]["marked_share"]),
        ),
        *(
            Outcome(
                f"mean_{trait}",
                _TRAIT_LABELS.get(trait, f"Mean {trait.replace('_', ' ')}"),
                _TRAIT_UNITS.get(trait, ""),
                f"Population mean of the inherited trait {trait} in the last living sample.",
                _trait(trait),
            )
            for trait in KEY_TRAITS
        ),
    )
}


def measure_all(run: dict) -> dict[str, float]:
    return {key: outcome.measure(run) for key, outcome in OUTCOMES.items()}
