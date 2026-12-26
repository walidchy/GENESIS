"""The deterministic fixed-timestep engine: one tick, many vectorized phases.

A tick advances the whole world in a fixed order of explicit phases, each a vectorized pass
over the population:

0. **events**     — start scheduled and triggered events; work out this tick's climate
1. **index**      — index food and organisms for nearest-neighbour queries
2. **sense**      — every organism reads its normalized senses
3. **decide**     — the controller turns senses into (turn, throttle, eat)
4. **move**       — turn, accelerate toward the throttle, step, bounce off walls and rocks
5. **metabolize** — pay maintenance, movement, thermal and eat-attempt energy; take damage; heal
6. **hunt**       — hunters in contact with a grazer strike it (only when predation is enabled)
7. **feed**       — organisms touching food eat it (one pellet per eater, one eater per pellet)
8. **remember**   — memories fade; where an organism ate or lost health becomes a memory
                    (only in a world whose organisms have memory)
9. **observe**    — a learning controller is told what each action led to (others ignore it)
10. **reproduce** — eligible organisms produce mutated offspring
11. **die**       — remove the killed, starved, fatally damaged and old, recording the cause
12. **advance**   — age organisms, tick down digestion and reproduction timers
13. **regrow**    — the food field regenerates

Every ``species.interval`` ticks the population is clustered into simulated species, and every
``metrics.sample_interval`` ticks a metrics record is appended to the history. Neither changes
what the organisms do.

Determinism: the same config and seed give byte-identical state, because every random draw
comes from a named stream and the phases run in this fixed order. Nothing is scripted to look
alive — movement, feeding and survival all follow from the rules above.
"""

from __future__ import annotations

import hashlib

import numpy as np
from numpy.typing import NDArray

from app.analytics.metrics import sample as sample_metrics
from app.environment.climate import Climate, climate_at
from app.environment.events import (
    CRATER_SHARE,
    INSTANT,
    ActiveEvent,
    apply_events,
    impact_injury,
    scorch,
)
from app.environment.resources import FoodField
from app.environment.terrain import build_terrain
from app.evolution.lineage import LineageRegistry
from app.evolution.predation import hunt, hunter_mask, plant_yield
from app.evolution.reproduction import reproduce
from app.evolution.species import SpeciesTracker
from app.genetics.genome import found as found_genes
from app.neural.network import init_weights
from app.organisms import memory
from app.organisms.controllers import EAT, THROTTLE, TURN, make_controller, neural_architecture
from app.organisms.physiology import (
    degrees_outside_band,
    environmental_damage,
    maintenance_cost,
    movement_cost,
    regenerate_health,
    thermal_cost,
)
from app.organisms.population import Population
from app.organisms.sensors import sense
from app.simulation.config import EventSpec, SimulationConfig
from app.simulation.geometry import Geometry, wrap_angle
from app.simulation.rng import RandomStreams
from app.simulation.spatial import NeighbourIndex, first_per_query

FloatArray = NDArray[np.float64]

DEATH_CAUSES = ("starvation", "damage", "old_age", "predation")


class Engine:
    """One simulation run. Create with a config, then call :meth:`step` or :meth:`run`."""

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        self.streams = RandomStreams(config.seed)
        world = config.world
        self.geometry = Geometry(world.width, world.height, world.boundary == "wrap")
        self.terrain = build_terrain(world, self.streams["world"])
        self.food = FoodField(config.resources, self.terrain)
        self.food.seed_initial(self.streams["resources"])
        self.controller = make_controller(config)
        neural = config.organisms.controller == "neural"
        self.architecture = neural_architecture(config) if neural else None

        self.tick = 0
        self.born_total = 0
        self.dead_total = 0
        self.lifetime_total = 0  # ticks lived by all organisms that have died
        self.blocked_total = 0
        self.immigrated_total = 0
        self.deaths_by_cause = dict.fromkeys(DEATH_CAUSES, 0)
        self._killed_ids = np.empty(0, dtype=np.int64)
        # What every organism sensed and did in the latest tick, for the inspector.
        self.last_ids = np.empty(0, dtype=np.int64)
        self.last_senses = np.empty((0, 0))
        self.last_action = np.empty((0, 0))
        # Where this tick's births and deaths happened, for display only: (x, y[, cause]).
        self.births_now: tuple[FloatArray, ...] = (np.empty(0), np.empty(0))
        self.deaths_now: tuple[FloatArray, ...] = (np.empty(0), np.empty(0), np.empty(0))
        self.active_events: list[ActiveEvent] = []
        self.event_log: list[dict] = []
        self.world_version = 0  # grows whenever the terrain itself changes
        self.queued_events: list[tuple[EventSpec, str]] = []
        self.climate: Climate = climate_at(0, config.climate)
        self.population = self._found_population()
        self.controller.prepare(self.population)
        self.remembers = config.organisms.memory.slots > 0  # does anyone here have memory
        if self.remembers:
            self.population.acquired["memory"] = memory.blank(
                len(self.population), config.organisms.memory.slots
            )
        self.species = SpeciesTracker(config.species)
        self.species.update(self.population, 0)
        self.lineage = LineageRegistry()
        self.lineage.record_births(self.population)
        self.history: list[dict] = []
        self._record_metrics()

    # -- founding -----------------------------------------------------------
    def _found_population(self) -> Population:
        org = self.config.organisms
        gen, spread = self.streams["founders"], org.founder_spread
        predation = self.config.predation
        genes = np.concatenate(
            [
                found_genes(gen, org.initial_population, org.founders, spread),
                found_genes(gen, predation.initial_hunters, predation.hunters, spread),
            ]
        )
        n = genes.shape[0]
        x, y = self._place(n)
        heading = gen.uniform(-np.pi, np.pi, n)
        pop = Population.initial(genes, x, y, heading, np.zeros(n), self._founder_brains(gen, n))
        pop.energy = org.initial_energy * pop.capacity(org.metabolism.energy_capacity)
        return pop

    def _founder_brains(self, gen: np.random.Generator, n: int) -> FloatArray | None:
        if self.architecture is None:
            return self.controller.founder_tables(gen, n)
        return init_weights(
            gen, n, self.architecture, self.config.organisms.neural.weight_init_scale
        )

    def _lethal(self, x: FloatArray, y: FloatArray) -> np.ndarray:
        """True where the ground wounds faster than any body can heal, e.g. fresh lava."""
        cfg = self.config.organisms.metabolism
        hazard = self.terrain.sample(x, y)[3]
        return hazard * cfg.hazard_scale > cfg.health_regen

    def _place(self, n: int) -> tuple[FloatArray, FloatArray]:
        """Random positions clear of obstacles and of ground nothing could survive on.

        Rejection sampling, O(n) per round: a few rounds, then accept what is left. Founders
        may still start somewhere too cold or too hot for *their* genes; that is selection.
        """
        gen = self.streams["founders"]
        x = gen.uniform(0, self.geometry.width, n)
        y = gen.uniform(0, self.geometry.height, n)
        for _ in range(8):
            bad = self.terrain.blocks(x, y, 3.0) | self._lethal(x, y)
            if not bad.any():
                break
            k = int(bad.sum())
            x[bad] = gen.uniform(0, self.geometry.width, k)
            y[bad] = gen.uniform(0, self.geometry.height, k)
        return x, y

    # -- events -------------------------------------------------------------
    def trigger(self, spec: EventSpec) -> None:
        """Queue an event by hand. It takes effect at the start of the next tick."""
        self.queued_events.append((spec, "manual"))

    def _begin_events(self) -> None:
        """Start everything due now and derive the climate of this tick."""
        due = [(spec, "scheduled") for spec in self.config.events if spec.tick == self.tick]
        due += self.queued_events
        self.queued_events = []
        for spec, source in due:
            self._start(spec, source)
        self.active_events = [event for event in self.active_events if event.ends > self.tick]
        self.climate = apply_events(climate_at(self.tick, self.config.climate), self.active_events)

    def _start(self, spec: EventSpec, source: str) -> None:
        gen = self.streams["events"]
        width, height = self.geometry.width, self.geometry.height
        # Always draw both coordinates: a chosen centre must not shift later random events.
        rx, ry = gen.uniform(0, width), gen.uniform(0, height)
        x = min(spec.x, width) if spec.x is not None else rx
        y = min(spec.y, height) if spec.y is not None else ry
        spec = spec.model_copy(update={"tick": self.tick, "x": float(x), "y": float(y)})
        effect: dict = {}
        if spec.kind == "meteor":
            effect = self._impact(spec)
        elif spec.kind == "migration":
            effect = self._migrate(spec)
        if spec.kind not in INSTANT:
            self.active_events.append(
                ActiveEvent(spec.kind, spec.strength, self.tick + spec.duration)
            )
        self.event_log.append({**spec.model_dump(), "source": source, "effect": effect})

    def _impact(self, spec: EventSpec) -> dict:
        pop, food = self.population, self.food
        center = np.float64(spec.x), np.float64(spec.y)
        injury = impact_injury(self.geometry.distance(pop.x, pop.y, *center), spec)
        pop.health = np.clip(pop.health - injury, 0.0, 1.0)
        crater = CRATER_SHARE * spec.radius
        burnt = self.geometry.distance(food.x, food.y, *center) <= crater
        food.remove(burnt)
        self.terrain = scorch(self.terrain, spec.x, spec.y, crater)
        food.set_terrain(self.terrain)
        self.world_version += 1
        return {
            "injured": int((injury > 0).sum()),
            "fatal": int((pop.health <= 0).sum()),
            "food_burnt": int(burnt.sum()),
        }

    def _migrate(self, spec: EventSpec) -> dict:
        """Unrelated newcomers with widely spread genes arrive. The population cap still holds."""
        org, pop = self.config.organisms, self.population
        n = min(spec.count, org.max_population - len(pop))
        if n <= 0:
            return {"arrived": 0}
        gen = self.streams["events"]
        genes = found_genes(gen, n, org.founders, max(0.15, 2 * org.founder_spread))
        x = np.clip(spec.x + gen.normal(0, spec.radius / 3, n), 1, self.geometry.width - 1)
        y = np.clip(spec.y + gen.normal(0, spec.radius / 3, n), 1, self.geometry.height - 1)
        clear = ~(self.terrain.blocks(x, y, 3.0) | self._lethal(x, y))
        genes, x, y = genes[clear], x[clear], y[clear]
        n = int(clear.sum())
        heading = gen.uniform(-np.pi, np.pi, n)
        pop.immigrate(genes, x, y, heading, self._founder_brains(gen, n), self.tick)
        self.controller.newborn(pop, len(pop) - n)
        arrivals = slice(len(pop) - n, None)
        full = pop.capacity(org.metabolism.energy_capacity)[arrivals]
        pop.energy[arrivals] = org.initial_energy * full
        self.immigrated_total += n
        return {"arrived": n}

    # -- the tick -----------------------------------------------------------
    def step(self) -> None:
        self._begin_events()
        self.births_now = (np.empty(0), np.empty(0))
        self.deaths_now = (np.empty(0), np.empty(0), np.empty(0))
        pop = self.population
        if len(pop) > 0:
            food = NeighbourIndex(self.geometry, self.food.x, self.food.y)
            others = NeighbourIndex(self.geometry, pop.x, pop.y)
            _, temperature, _, hazard = self.terrain.sample(pop.x, pop.y)
            temperature = temperature + self.climate.temperature
            capacity = pop.capacity(self.config.organisms.metabolism.energy_capacity)

            hunters = hunter_mask(pop, self.config.predation)

            senses = sense(pop, food, others, temperature, capacity, hunters, self.climate.vision)
            if self.remembers:
                recalled = memory.senses(
                    pop.acquired["memory"],
                    pop.x,
                    pop.y,
                    pop.heading,
                    pop.phenotype["sensor_range"],
                    self.config.organisms.memory.radius,
                    self.geometry,
                )
                recalled[~self._marked(pop)] = 0.0  # the other line has nothing to recall
                senses = np.hstack([senses, recalled])
            action = self.controller.decide(pop, senses, self.streams["controllers"])
            self.last_ids, self.last_senses, self.last_action = pop.id, senses, action
            energy_before, health_before = pop.energy.copy(), pop.health.copy()

            self._move(pop, action)
            self._metabolize(pop, action, temperature, hazard, capacity)
            killed = hunt(
                pop,
                hunters,
                action[:, EAT] > 0.5,
                capacity,
                self.config.predation,
                self.geometry,
                self.streams["predation"],
            )
            self._killed_ids = pop.id[killed]
            pop.health[killed] = 0.0
            fed = self._feed(pop, action, capacity, food)
            if self.remembers:
                self._remember(pop, senses, fed, health_before)
            # A learner is told what its action led to before anyone reproduces: the energy a
            # parent gives to its child is an investment, not a loss to be avoided.
            self.controller.observe(pop, energy_before, health_before, capacity)
            born, blocked = reproduce(pop, self.config, self.streams, self.geometry, self.tick + 1)
            self.controller.newborn(pop, len(pop) - born)
            self.born_total += born
            self.births_now = (pop.x[len(pop) - born :], pop.y[len(pop) - born :])
            self.blocked_total += blocked
            self.lineage.record_births(pop)
            self._die(pop)
            self._advance(pop)

        self.food.regenerate(self.streams["resources"], self.climate.growth)
        self.tick += 1
        if self.tick % self.config.species.interval == 0:
            self.species.update(pop, self.tick)
        if self.tick % self.config.metrics.sample_interval == 0:
            self._record_metrics()

    def run(self, ticks: int) -> None:
        for _ in range(ticks):
            if self.config.max_ticks is not None and self.tick >= self.config.max_ticks:
                break
            self.step()

    # -- phases -------------------------------------------------------------
    def _move(self, pop: Population, action: FloatArray) -> None:
        org = self.config.organisms
        size = pop.phenotype["size"]
        turn_rate = org.max_turn_rate / size
        pop.heading = wrap_angle(pop.heading + np.clip(action[:, TURN], -1, 1) * turn_rate)
        target = np.clip(action[:, THROTTLE], 0, 1) * pop.phenotype["max_speed"]
        pop.speed = np.clip(pop.speed + org.acceleration * (target - pop.speed), 0, None)
        nx = pop.x + pop.speed * np.cos(pop.heading)
        ny = pop.y + pop.speed * np.sin(pop.heading)
        nx, ny, pop.heading, _ = self.geometry.confine(nx, ny, pop.heading, pop.radius)
        # Rocks are solid: an organism that would enter one stays put and stops.
        blocked = self.terrain.blocks(nx, ny, pop.radius)
        pop.x = np.where(blocked, pop.x, nx)
        pop.y = np.where(blocked, pop.y, ny)
        pop.speed = np.where(blocked, 0.0, pop.speed)

    def _metabolize(
        self,
        pop: Population,
        action: FloatArray,
        temperature: FloatArray,
        hazard: FloatArray,
        capacity: FloatArray,
    ) -> None:
        cfg = self.config.organisms.metabolism
        p = pop.phenotype
        over = degrees_outside_band(temperature, p["thermal_optimum"], p["thermal_tolerance"])
        cost = maintenance_cost(
            p["size"],
            p["sensor_range"],
            p["max_speed"],
            p["lifespan"],
            p["thermal_tolerance"],
            p["metabolic_efficiency"],
            cfg,
        )
        cost = cost + movement_cost(p["size"], pop.speed, cfg) + thermal_cost(over, cfg)
        cost = cost + np.where(action[:, EAT] > 0.5, cfg.eat_attempt_cost, 0.0)
        cost = cost + self.controller.upkeep
        remembering = self.config.organisms.memory
        if remembering.slots:  # paid per slot, used or not, by those who have memory
            cost = cost + remembering.upkeep * remembering.slots * self._marked(pop)
        pop.energy = pop.energy - cost
        damage = environmental_damage(over, hazard, cfg)
        pop.health = np.clip(pop.health - damage, 0.0, 1.0)
        healed, spent = regenerate_health(pop.health, np.maximum(pop.energy, 0.0), cfg)
        pop.health = np.clip(healed, 0.0, 1.0)
        pop.energy = pop.energy - spent

    def _feed(
        self, pop: Population, action: FloatArray, capacity: FloatArray, food: NeighbourIndex
    ) -> NDArray[np.int64]:
        """Resolve who eats which pellet. Returns the rows of the organisms that ate."""
        nobody = np.empty(0, dtype=np.int64)
        wants = (action[:, EAT] > 0.5) & (pop.handling <= 0.0) & (pop.health > 0.0)
        if not wants.any() or self.food.count == 0:
            return nobody
        # Each hungry organism targets its nearest pellet; each pellet feeds its nearest organism.
        hungry = np.flatnonzero(wants)
        reach = pop.radius[hungry] + self.config.resources.food_radius
        near = food.nearest(pop.x[hungry], pop.y[hungry], reach)
        touching = near.found
        if not touching.any():
            return nobody
        eater, pellet = hungry[touching], near.index[touching]
        jitter = self.streams["conflicts"].random(pellet.size) * 1e-6
        winner = first_per_query(pellet, near.dist[touching] + jitter, self.food.count)
        taken = winner[winner >= 0]
        fed = eater[taken]
        pellets = pellet[taken]
        digested = plant_yield(pop.phenotype["carnivory"][fed], self.config.predation)
        gain = self.config.resources.food_energy * digested
        pop.energy[fed] = np.minimum(pop.energy[fed] + gain, capacity[fed])
        efficiency = pop.phenotype["metabolic_efficiency"][fed]
        pop.handling[fed] = self.config.organisms.metabolism.handling_time * (1.0 + efficiency)
        self.food.remove(np.unique(pellets))
        return fed

    def _marked(self, pop: Population) -> NDArray[np.bool_]:
        """Who belongs to the marked line: everyone, unless ``memory.share`` is below 1."""
        return memory.marked(pop.lineage, self.config.organisms.memory.share)

    def _remember(
        self,
        pop: Population,
        senses: FloatArray,
        fed: NDArray[np.int64],
        health_before: FloatArray,
    ) -> None:
        """Let memories fade, then store what this tick taught: a meal, or a loss of health.

        The order matters only within a tick: giving up and fading come first, so what was
        just experienced ends the tick at full strength.
        """
        cfg, store = self.config.organisms.memory, pop.acquired["memory"]
        has = self._marked(pop)
        fed = fed[has[fed]]
        saw_no_food = senses[:, 2] <= 0.0
        memory.give_up(
            store, pop.x, pop.y, saw_no_food, cfg.radius, cfg.disappointment, self.geometry
        )
        memory.fade(store, cfg.decay, cfg.forget_below)
        tick = self.tick + 1
        memory.record(
            store, fed, pop.x[fed], pop.y[fed], memory.FOOD, tick, cfg.radius, self.geometry
        )
        hurt = np.flatnonzero((pop.health < health_before) & has)
        memory.record(
            store, hurt, pop.x[hurt], pop.y[hurt], memory.DANGER, tick, cfg.radius, self.geometry
        )

    def _die(self, pop: Population) -> None:
        lifespan = pop.phenotype["lifespan"]
        killed = np.isin(pop.id, self._killed_ids)
        starved = pop.energy <= 0.0
        damaged = pop.health <= 0.0
        old = pop.age >= lifespan
        dead = killed | starved | damaged | old
        if not dead.any():
            return
        # One cause per death: the first that applies, in this order.
        cause = np.select([killed, starved, damaged], [3, 0, 1], default=2)[dead]
        for code, count in enumerate(np.bincount(cause, minlength=len(DEATH_CAUSES))):
            self.deaths_by_cause[DEATH_CAUSES[code]] += int(count)
        self.dead_total += int(dead.sum())
        self.lifetime_total += int(pop.age[dead].sum())
        self.deaths_now = (pop.x[dead], pop.y[dead], cause)
        self.lineage.record_deaths(pop.id[dead], self.tick + 1, cause)
        pop.keep(~dead)

    def _advance(self, pop: Population) -> None:
        pop.age = pop.age + 1.0
        pop.handling = np.maximum(pop.handling - 1.0, 0.0)
        pop.repro_timer = np.maximum(pop.repro_timer - 1.0, 0.0)

    # -- reporting ----------------------------------------------------------
    def _record_metrics(self) -> None:
        record = sample_metrics(
            self.population,
            self.food.count,
            self.tick,
            self.streams["analytics"],
            self.config.organisms.metabolism.energy_capacity,
            self.config.metrics.diversity_sample_size,
        )
        record["births"] = self.born_total
        record["deaths"] = self.dead_total
        record["mean_age_at_death"] = (
            self.lifetime_total / self.dead_total if self.dead_total else 0.0
        )
        record["deaths_by_cause"] = dict(self.deaths_by_cause)
        record["blocked_births"] = self.blocked_total
        record["immigrants"] = self.immigrated_total
        record["species"] = len(self.species.living)
        record["hunters"] = int(hunter_mask(self.population, self.config.predation).sum())
        # Mean number of places an organism remembers; 0 in a world without memory.
        held = self.population.acquired.get("memory")
        record["memories"] = (
            float((held[:, :, memory.KIND] != memory.EMPTY).sum(axis=1).mean())
            if held is not None and len(self.population)
            else 0.0
        )
        # Share of the living that belong to the marked line (1 when every founder is marked).
        record["marked_share"] = (
            float(self._marked(self.population).mean()) if len(self.population) else 0.0
        )
        self.history.append(record)

    @property
    def latest(self) -> dict:
        return self.history[-1]

    def state_hash(self) -> str:
        """A stable fingerprint of the live state, for determinism checks."""
        pop = self.population
        hasher = hashlib.sha256()
        hasher.update(np.int64(self.tick).tobytes())
        hasher.update(np.int64(self.food.count).tobytes())
        for array in (
            pop.id,
            pop.x,
            pop.y,
            pop.energy,
            pop.health,
            pop.age,
            pop.genes,
            pop.weights,
            *(pop.acquired[name] for name in sorted(pop.acquired)),
        ):
            hasher.update(np.ascontiguousarray(array).tobytes())
        return hasher.hexdigest()
