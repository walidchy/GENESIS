"""Validated simulation configuration.

The configuration is the single source of truth for an experiment: together with the seed and
the sequence of external events it fully determines a run. Every field carries a description
and bounds; the API exposes the JSON schema so the Experiment Studio can render forms and
explain each parameter.

Units: distances are *world units* (u), time is *ticks*, energy is *energy units* (EU).
These are abstract simulation units, not physical ones.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

BoundaryMode = Literal["closed", "wrap"]
BiomeLayout = Literal["procedural", "uniform", "bands"]
BiomeKey = Literal["grassland", "forest", "desert", "wetland", "frozen", "volcanic"]
ControllerKind = Literal["random", "rule", "neural", "qlearning", "instinct", "hybrid"]
EventKind = Literal["drought", "bloom", "heatwave", "cold_snap", "meteor", "migration"]

CONFIG_VERSION = 1


class ConfigModel(BaseModel):
    """Base model: unknown keys are rejected so typos never pass silently."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class WorldConfig(ConfigModel):
    width: float = Field(1000.0, ge=200, le=5000, description="World width in world units.")
    height: float = Field(1000.0, ge=200, le=5000, description="World height in world units.")
    boundary: BoundaryMode = Field(
        "closed",
        description=(
            "'closed': edges are walls that organisms bump into. "
            "'wrap': a torus — leaving one edge re-enters at the opposite edge."
        ),
    )
    biome_layout: BiomeLayout = Field(
        "procedural",
        description=(
            "'procedural': biomes from seeded fractal noise. 'uniform': one biome everywhere "
            "(controlled experiments). 'bands': cold north → temperate → hot south."
        ),
    )
    uniform_biome: BiomeKey = Field("grassland", description="Biome used by the uniform layout.")
    terrain_cell_size: float = Field(
        20.0, ge=5, le=200, description="Resolution of the biome/temperature grid (u per cell)."
    )
    terrain_scale: float = Field(
        320.0, ge=50, le=5000, description="Typical size of biome patches (noise period, u)."
    )
    base_temperature: float = Field(
        18.0, ge=-30, le=50, description="Mean temperature of the world (abstract degrees)."
    )
    temperature_spread: float = Field(
        22.0,
        ge=0,
        le=80,
        description="Temperature difference between the coldest and hottest regions.",
    )
    obstacle_count: int = Field(8, ge=0, le=200, description="Number of circular rocks.")
    obstacle_radius_min: float = Field(14.0, ge=2, le=200, description="Smallest rock radius (u).")
    obstacle_radius_max: float = Field(42.0, ge=2, le=400, description="Largest rock radius (u).")

    @model_validator(mode="after")
    def _check_ranges(self) -> WorldConfig:
        if self.obstacle_radius_min > self.obstacle_radius_max:
            raise ValueError("obstacle_radius_min must not exceed obstacle_radius_max")
        return self


class ResourceConfig(ConfigModel):
    initial_food: int = Field(500, ge=0, le=20000, description="Food pellets at tick 0.")
    max_food: int = Field(
        1200, ge=1, le=50000, description="Carrying capacity K of the food field (pellets)."
    )
    regen_rate: float = Field(
        3.0,
        ge=0,
        le=500,
        description=(
            "Expected pellets spawned per tick when the field is empty. Spawning slows linearly "
            "as the pellet count approaches max_food: λ = regen_rate · (1 − F/K)."
        ),
    )
    food_energy: float = Field(30.0, gt=0, le=1000, description="Energy in one plant pellet (EU).")
    food_radius: float = Field(2.5, gt=0, le=20, description="Pellet radius for contact (u).")
    patchiness: float = Field(
        1.0,
        ge=0,
        le=6,
        description=(
            "How strongly new food follows the fertility of the ground: a cell is chosen with "
            "probability proportional to fertility raised to this power. 1: as the biomes "
            "say. 0: evenly everywhere. Above 1: growth gathers on the most fertile ground. "
            "The amount that grows is the same in every case; only where it grows changes."
        ),
    )


class ClimateConfig(ConfigModel):
    """Global cycles. Both are off (length 0) unless a world asks for them."""

    day_length: int = Field(
        0, ge=0, le=100_000, description="Ticks in a day-night cycle (0 = always day)."
    )
    night_vision: float = Field(
        0.45, ge=0.05, le=1, description="Fraction of the sensing range left at full night."
    )
    season_length: int = Field(0, ge=0, le=1_000_000, description="Ticks in a year (0 = none).")
    season_temperature: float = Field(
        8.0, ge=0, le=40, description="Temperature swing between mean and midsummer (degrees)."
    )
    season_growth: float = Field(
        0.6, ge=0, le=1, description="Swing of food regrowth over a year (fraction)."
    )


class EventSpec(ConfigModel):
    """One environmental event: scheduled in a config, or triggered while a run is live."""

    kind: EventKind
    tick: int = Field(0, ge=0, le=10_000_000, description="Tick at which the event starts.")
    duration: int = Field(400, ge=1, le=100_000, description="Ticks it lasts (lasting events).")
    strength: float = Field(0.8, ge=0, le=1, description="Severity from 0 to 1.")
    x: float | None = Field(None, ge=0, le=5000, description="Centre (u); random when omitted.")
    y: float | None = Field(None, ge=0, le=5000, description="Centre (u); random when omitted.")
    radius: float = Field(160.0, ge=10, le=2000, description="Blast or arrival radius (u).")
    count: int = Field(30, ge=1, le=1000, description="Newcomers in a migration.")


class FounderTraits(ConfigModel):
    """Phenotype of the founding population; founders vary around these values."""

    size: float = Field(1.0, ge=0.5, le=2.0, description="Body size (relative).")
    max_speed: float = Field(2.0, ge=0.5, le=4.0, description="Maximum speed (u/tick).")
    sensor_range: float = Field(60.0, ge=20, le=120, description="Sensing radius (u).")
    metabolic_efficiency: float = Field(
        0.5, ge=0, le=1, description="0 = fast pace of life, 1 = slow and frugal."
    )
    reproduction_threshold: float = Field(
        0.6, ge=0.3, le=0.95, description="Energy fraction required before reproducing."
    )
    offspring_investment: float = Field(
        0.4, ge=0.1, le=0.7, description="Fraction of current energy given to an offspring."
    )
    lifespan: float = Field(2500.0, ge=500, le=8000, description="Maximum age (ticks).")
    thermal_optimum: float = Field(18.0, ge=-15, le=45, description="Preferred temperature.")
    thermal_tolerance: float = Field(
        8.0, ge=2, le=25, description="Temperature deviation tolerated without stress."
    )
    pigment: float = Field(0.5, ge=0, le=1, description="Neutral colour marker (no effect).")
    carnivory: float = Field(
        0.0,
        ge=0,
        le=1,
        description=(
            "Diet: 0 = pure grazer, 1 = pure hunter. Better meat digestion means worse plant "
            "digestion. Has no effect while predation is disabled."
        ),
    )


class MetabolismConfig(ConfigModel):
    energy_capacity: float = Field(
        100.0,
        gt=0,
        le=10000,
        description="Maximum energy of a size-1 organism (EU); capacity scales with size².",
    )
    basal_rate: float = Field(
        0.03, ge=0, le=5, description="Basal energy cost per tick of a size-1 organism (EU)."
    )
    movement_rate: float = Field(
        0.01, ge=0, le=5, description="Movement cost coefficient: cost = c · size² · speed²."
    )
    sensor_rate: float = Field(
        0.02, ge=0, le=5, description="Cost per tick of maintaining 100 u of sensor range."
    )
    speed_capacity_rate: float = Field(
        0.004, ge=0, le=1, description="Cost per tick per unit of maximum speed capacity."
    )
    longevity_rate: float = Field(
        0.002,
        ge=0,
        le=1,
        description=(
            "Upkeep of a body built to last: cost per tick for each 1000 ticks of inherited "
            "lifespan, paid whether or not the organism lives that long."
        ),
    )
    tolerance_rate: float = Field(
        0.003,
        ge=0,
        le=1,
        description=(
            "Upkeep of thermal tolerance: cost per tick for each 10 degrees of inherited "
            "tolerance, paid whether or not the organism meets such temperatures."
        ),
    )
    eat_attempt_cost: float = Field(
        0.01, ge=0, le=5, description="Cost of an eat action in a tick (successful or not)."
    )
    thermal_rate: float = Field(
        0.02, ge=0, le=5, description="Energy cost per tick per 5 degrees outside tolerance."
    )
    thermal_damage_rate: float = Field(
        0.05, ge=0, le=10, description="Health damage per degree beyond 10° outside tolerance."
    )
    hazard_scale: float = Field(
        1.0, ge=0, le=10, description="Multiplier applied to biome hazard damage."
    )
    health_regen: float = Field(0.05, ge=0, le=5, description="Health recovered per tick.")
    health_regen_cost: float = Field(
        0.1, ge=0, le=10, description="Energy spent per health point recovered."
    )
    handling_time: int = Field(
        8,
        ge=0,
        le=200,
        description="Ticks needed to digest a pellet before eating again (scaled by efficiency).",
    )


class NeuralConfig(ConfigModel):
    """Architecture of the per-organism neural controller (used when controller='neural')."""

    hidden: tuple[int, ...] = Field(
        (12,),
        description="Hidden layer sizes. Each organism's weights are inherited and mutated.",
    )
    weight_init_scale: float = Field(
        0.8, gt=0, le=5, description="Std. deviation of initial founder weights."
    )

    @model_validator(mode="after")
    def _check_hidden(self) -> NeuralConfig:
        if not self.hidden:
            raise ValueError("at least one hidden layer is required")
        if any(h < 1 or h > 128 for h in self.hidden):
            raise ValueError("each hidden layer must have between 1 and 128 units")
        if len(self.hidden) > 4:
            raise ValueError("at most four hidden layers")
        return self


class ReproductionConfig(ConfigModel):
    """How offspring are produced and how genomes change across generations."""

    cooldown: int = Field(
        120, ge=0, le=10000, description="Ticks a parent must wait between reproductions."
    )
    reproduction_overhead: float = Field(
        0.05,
        ge=0,
        le=0.5,
        description="Extra energy fraction lost in the act, beyond what the offspring receives.",
    )
    gene_mutation_rate: float = Field(
        0.12, ge=0, le=1, description="Probability each trait gene mutates when inherited."
    )
    gene_mutation_sigma: float = Field(
        0.08, ge=0, le=1, description="Std. deviation of a Gaussian gene step (normalized units)."
    )
    gene_reset_prob: float = Field(
        0.1,
        ge=0,
        le=1,
        description="Fraction of gene mutations that resample uniformly instead of stepping.",
    )
    weight_mutation_rate: float = Field(
        0.08, ge=0, le=1, description="Probability each neural weight is perturbed when inherited."
    )
    weight_mutation_sigma: float = Field(
        0.15, ge=0, le=5, description="Std. deviation of a neural weight perturbation."
    )


class LearningConfig(ConfigModel):
    """Learning within one lifetime (controllers 'qlearning' and 'hybrid') and inborn tables.

    A tabular learner estimates, for each situation it can tell apart, how much reward each
    action leads to, and corrects the estimate after every tick. What it learns dies with it.
    """

    learning_rate: float = Field(
        0.2, ge=0, le=1, description="α: how far one experience moves an estimate (0 = never)."
    )
    discount: float = Field(
        0.95, ge=0, lt=1, description="γ: what a reward one tick later is worth, relative to now."
    )
    epsilon: float = Field(
        0.3, ge=0, le=1, description="Chance of a random action at birth (exploration)."
    )
    epsilon_min: float = Field(
        0.02, ge=0, le=1, description="Lowest chance of a random action, reached with age."
    )
    epsilon_decay: float = Field(
        0.995, gt=0, le=1, description="Factor applied to exploration at every tick of a life."
    )
    reward_energy: float = Field(
        1.0,
        ge=0,
        le=100,
        description="Reward for gaining a full energy capacity in a tick (losses count against).",
    )
    reward_health: float = Field(
        1.0, ge=0, le=100, description="Reward per unit of health gained (damage counts against)."
    )
    upkeep: float = Field(
        0.004, ge=0, le=5, description="Energy a learning organism spends per tick (EU)."
    )
    innate_scale: float = Field(
        0.02,
        ge=0,
        le=5,
        description="Spread of the founders' inborn action values ('instinct' and 'hybrid').",
    )
    innate_mutation_rate: float = Field(
        0.08,
        ge=0,
        le=1,
        description="Probability each inborn action value is perturbed when inherited.",
    )
    innate_mutation_sigma: float = Field(
        0.15,
        ge=0,
        le=5,
        description="Std. deviation of a perturbation of an inborn action value.",
    )

    @model_validator(mode="after")
    def _check_exploration(self) -> LearningConfig:
        if self.epsilon_min > self.epsilon:
            raise ValueError("epsilon_min must not exceed epsilon")
        return self


class MemoryConfig(ConfigModel):
    """Places an organism remembers during its life: where it ate, where it was hurt.

    Off unless ``slots`` is above 0. What is remembered is never inherited. The rules are in
    :mod:`app.organisms.memory`.
    """

    slots: int = Field(
        0, ge=0, le=8, description="Places one organism can remember at a time (0 = no memory)."
    )
    radius: float = Field(
        30.0,
        ge=5,
        le=500,
        description=(
            "Size of a remembered place (u). An experience this close to a remembered place of "
            "the same kind refreshes that memory instead of taking another slot, and an "
            "organism within this distance is at the place."
        ),
    )
    decay: float = Field(
        0.002, ge=0, le=1, description="Share of its strength every memory loses per tick."
    )
    disappointment: float = Field(
        0.03,
        ge=0,
        le=1,
        description=(
            "Further share of its strength a food memory loses on each tick its owner is at "
            "the place and sees no food there."
        ),
    )
    forget_below: float = Field(
        0.05, gt=0, lt=1, description="Strength under which a memory is erased."
    )
    upkeep: float = Field(
        0.001, ge=0, le=5, description="Energy spent per tick for each slot, used or not (EU)."
    )
    share: float = Field(
        1.0,
        gt=0,
        le=1,
        description=(
            "Share of the founders, and of later migrants, that belong to the marked line: "
            "they and their descendants have the memory described here, the others have none "
            "and pay nothing for it. Below 1 the two lines compete in one world. With no "
            "slots the mark has no effect at all, which makes it a control."
        ),
    )


class OrganismConfig(ConfigModel):
    initial_population: int = Field(100, ge=0, le=5000, description="Founders at tick 0.")
    max_population: int = Field(
        1000,
        ge=1,
        le=20000,
        description=(
            "Population cap. When reached, reproduction attempts are blocked and counted; "
            "no organism is ever removed to enforce the cap."
        ),
    )
    initial_energy: float = Field(
        0.6, gt=0, le=1, description="Founder energy as a fraction of capacity."
    )
    controller: ControllerKind = Field(
        "rule",
        description=(
            "'random': uniform random actions. 'rule': hand-written forager. "
            "'neural': per-organism neural network (weights in the genome). "
            "'qlearning': a table of action values learned in each lifetime, never inherited. "
            "'instinct': an inherited table that never changes in life. "
            "'hybrid': an inherited table adjusted by learning during life."
        ),
    )
    founder_spread: float = Field(
        0.05,
        ge=0,
        le=0.5,
        description="Std. deviation of founder genes around the template (normalized units).",
    )
    founders: FounderTraits = Field(default_factory=FounderTraits)
    metabolism: MetabolismConfig = Field(default_factory=MetabolismConfig)
    reproduction: ReproductionConfig = Field(default_factory=ReproductionConfig)
    neural: NeuralConfig = Field(default_factory=NeuralConfig)
    learning: LearningConfig = Field(default_factory=LearningConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    maturity_age: int = Field(
        150, ge=0, le=10000, description="Base age before reproduction (scaled by efficiency)."
    )
    max_turn_rate: float = Field(
        0.25, gt=0, le=3.14, description="Maximum turn per tick for size 1 (radians)."
    )
    acceleration: float = Field(
        0.25, gt=0, le=1, description="Fraction of the speed difference closed per tick."
    )

    def brain_mutation(self) -> tuple[float, float]:
        """Rate and spread of the mutation of what a controller inherits besides its genes.

        Network weights and inborn action values live on different scales, so each has its
        own pair: tuning one kind of mind never silently retunes the other.
        """
        if self.controller in ("instinct", "hybrid"):
            return self.learning.innate_mutation_rate, self.learning.innate_mutation_sigma
        return self.reproduction.weight_mutation_rate, self.reproduction.weight_mutation_sigma


def _hunter_founders() -> FounderTraits:
    return FounderTraits(
        size=1.35, max_speed=2.8, sensor_range=85.0, offspring_investment=0.35, carnivory=0.9
    )


class PredationConfig(ConfigModel):
    """Hunting between organisms. Diet itself is the heritable ``carnivory`` gene."""

    enabled: bool = Field(False, description="Whether organisms can hunt each other.")
    initial_hunters: int = Field(
        0, ge=0, le=2000, description="Founders added with the hunter traits below."
    )
    hunters: FounderTraits = Field(default_factory=_hunter_founders)
    hunter_threshold: float = Field(
        0.5, gt=0, le=1, description="Carnivory from which an organism strikes others."
    )
    plant_penalty: float = Field(
        0.9, ge=0, le=1, description="Plant energy lost by a full carnivore (fraction)."
    )
    meat_efficiency: float = Field(
        0.75, ge=0, le=1, description="Carcass energy a full carnivore can use (fraction)."
    )
    body_energy: float = Field(
        25.0, ge=0, le=1000, description="Energy in the body of a size-1 organism (EU)."
    )
    strike_success: float = Field(
        0.5, ge=0, le=1, description="Chance that a strike on an equal-sized target kills."
    )
    strike_cost: float = Field(0.4, ge=0, le=50, description="Energy spent per strike (EU).")
    handling_time: int = Field(
        60, ge=0, le=2000, description="Ticks a hunter digests before it can strike again."
    )


class SpeciesConfig(ConfigModel):
    """How genetic clusters ("simulated species") are told apart. Never affects the organisms."""

    interval: int = Field(50, ge=1, le=10_000, description="Ticks between species updates.")
    threshold: float = Field(
        0.45, gt=0, le=3, description="Genome distance beyond which an organism is a stray."
    )
    min_members: int = Field(
        6, ge=1, le=1000, description="Strays needed to recognise a new species."
    )


class MetricsConfig(ConfigModel):
    sample_interval: int = Field(10, ge=1, le=10000, description="Ticks between metric samples.")
    diversity_sample_size: int = Field(
        64, ge=2, le=2048, description="Organisms sampled for pairwise genetic distance."
    )


class SimulationConfig(ConfigModel):
    config_version: int = Field(CONFIG_VERSION, description="Schema version of this config.")
    name: str = Field("Untitled world", max_length=120)
    seed: int = Field(42, ge=0, le=2**32 - 1, description="Master random seed.")
    max_ticks: int | None = Field(
        None, ge=1, le=10_000_000, description="Stop automatically after this many ticks."
    )
    world: WorldConfig = Field(default_factory=WorldConfig)
    resources: ResourceConfig = Field(default_factory=ResourceConfig)
    organisms: OrganismConfig = Field(default_factory=OrganismConfig)
    predation: PredationConfig = Field(default_factory=PredationConfig)
    species: SpeciesConfig = Field(default_factory=SpeciesConfig)
    climate: ClimateConfig = Field(default_factory=ClimateConfig)
    events: list[EventSpec] = Field(
        default_factory=list, max_length=200, description="Environmental events to schedule."
    )
    metrics: MetricsConfig = Field(default_factory=MetricsConfig)

    @model_validator(mode="after")
    def _check_population(self) -> SimulationConfig:
        founders = self.organisms.initial_population + self.predation.initial_hunters
        if founders > self.organisms.max_population:
            raise ValueError("initial_population plus hunters must not exceed max_population")
        if self.predation.initial_hunters and not self.predation.enabled:
            raise ValueError("initial_hunters needs predation.enabled")
        if self.organisms.memory.slots and self.organisms.controller not in ("rule", "neural"):
            # The tabular learners tell situations apart by a fixed set of readings, and what
            # an organism remembers is not one of them; a random mover reads nothing at all.
            raise ValueError(
                "organisms.memory.slots needs a controller that reads memory: 'rule' or 'neural'"
            )
        return self

    def with_overrides(self, overrides: dict[str, Any]) -> SimulationConfig:
        """Return a validated copy with nested overrides applied (``{"world": {"width": 800}}``)."""
        merged = _deep_merge(self.model_dump(), overrides)
        return SimulationConfig.model_validate(merged)


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result
