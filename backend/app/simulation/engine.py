"""The deterministic fixed-timestep engine: one tick, many vectorized phases.

A tick advances the whole world in a fixed order of explicit phases, each a vectorized pass
over the population:

1. **index**      — build spatial grids over food and organisms
2. **sense**      — every organism reads its normalized senses
3. **decide**     — the controller turns senses into (turn, throttle, eat)
4. **move**       — turn, accelerate toward the throttle, step, bounce off walls and rocks
5. **metabolize** — pay maintenance, movement, thermal and eat-attempt energy; take damage; heal
6. **feed**       — organisms touching food eat it (one pellet per eater, one eater per pellet)
7. **reproduce**  — eligible organisms produce mutated offspring
8. **die**        — remove the starved, the fatally damaged and the old, recording the cause
9. **regrow**     — the food field regenerates
10. **advance**   — age organisms, tick down digestion and reproduction timers

Determinism: the same config and seed give byte-identical state, because every random draw
comes from a named stream and the phases run in this fixed order. Nothing is scripted to look
alive — movement, feeding and survival all follow from the rules above.
"""

from __future__ import annotations

import hashlib

import numpy as np
from numpy.typing import NDArray

from app.analytics.metrics import sample as sample_metrics
from app.environment.resources import FoodField
from app.environment.terrain import build_terrain
from app.evolution.reproduction import reproduce
from app.genetics.genome import found as found_genes
from app.neural.network import init_weights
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
from app.simulation.config import SimulationConfig
from app.simulation.geometry import Geometry, wrap_angle
from app.simulation.rng import RandomStreams
from app.simulation.spatial import SpatialHashGrid, first_per_query

FloatArray = NDArray[np.float64]

DEATH_CAUSES = ("starvation", "damage", "old_age")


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
        self._neural = config.organisms.controller == "neural"
        self._arch = neural_architecture(config) if self._neural else None

        self.tick = 0
        self.born_total = 0
        self.dead_total = 0
        self.blocked_total = 0
        self.deaths_by_cause = dict.fromkeys(DEATH_CAUSES, 0)
        org = config.organisms
        self.population = self._found_population()
        self.history: list[dict] = []
        self._reach_dist = max(org.founders.sensor_range, config.world.terrain_cell_size, 60.0)
        self._record_metrics()

    # -- founding -----------------------------------------------------------
    def _found_population(self) -> Population:
        org = self.config.organisms
        n = org.initial_population
        genes = found_genes(self.streams["founders"], n, org.founders, org.founder_spread)
        x, y = self._place(n)
        heading = self.streams["founders"].uniform(-np.pi, np.pi, n)
        weights = (
            init_weights(
                self.streams["founders"],
                n,
                self._arch,
                self.config.organisms.neural.weight_init_scale,
            )
            if self._neural
            else None
        )
        pop = Population.initial(genes, x, y, heading, np.zeros(n), weights)
        pop.energy = org.initial_energy * pop.capacity(org.metabolism.energy_capacity)
        return pop

    def _place(self, n: int) -> tuple[FloatArray, FloatArray]:
        """Random positions clear of obstacles (a few resample rounds, then accept)."""
        gen = self.streams["founders"]
        x = gen.uniform(0, self.geometry.width, n)
        y = gen.uniform(0, self.geometry.height, n)
        for _ in range(6):
            blocked = self.terrain.blocks(x, y, 3.0)
            if not blocked.any():
                break
            k = int(blocked.sum())
            x[blocked] = gen.uniform(0, self.geometry.width, k)
            y[blocked] = gen.uniform(0, self.geometry.height, k)
        return x, y

    # -- the tick -----------------------------------------------------------
    def step(self) -> None:
        pop = self.population
        if len(pop) > 0:
            food_grid = self._grid(self.food.x, self.food.y)
            org_grid = self._grid(pop.x, pop.y)
            _, temperature, _, hazard = self.terrain.sample(pop.x, pop.y)
            capacity = pop.capacity(self.config.organisms.metabolism.energy_capacity)

            senses = sense(pop, food_grid, org_grid, self.geometry, temperature, capacity)
            action = self.controller.decide(pop, senses, self.streams["controllers"])

            self._move(pop, action)
            self._metabolize(pop, action, temperature, hazard, capacity)
            self._feed(pop, action, capacity)
            born, blocked = reproduce(
                pop, self.config, self.streams, self.geometry, self.tick + 1
            )
            self.born_total += born
            self.blocked_total += blocked
            self._die(pop)
            self._advance(pop)

        self.food.regenerate(self.streams["resources"])
        self.tick += 1
        if self.tick % self.config.metrics.sample_interval == 0:
            self._record_metrics()

    def run(self, ticks: int) -> None:
        for _ in range(ticks):
            if self.config.max_ticks is not None and self.tick >= self.config.max_ticks:
                break
            self.step()

    # -- phases -------------------------------------------------------------
    def _grid(self, x: FloatArray, y: FloatArray) -> SpatialHashGrid:
        grid = SpatialHashGrid(self.geometry, self._reach_dist)
        grid.build(x, y)
        return grid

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
            p["size"], p["sensor_range"], p["max_speed"], p["metabolic_efficiency"], cfg
        )
        cost = cost + movement_cost(p["size"], pop.speed, cfg) + thermal_cost(over, cfg)
        cost = cost + np.where(action[:, EAT] > 0.5, cfg.eat_attempt_cost, 0.0)
        pop.energy = pop.energy - cost
        damage = environmental_damage(over, hazard, cfg)
        pop.health = np.clip(pop.health - damage, 0.0, 1.0)
        healed, spent = regenerate_health(pop.health, np.maximum(pop.energy, 0.0), cfg)
        pop.health = np.clip(healed, 0.0, 1.0)
        pop.energy = pop.energy - spent

    def _feed(self, pop: Population, action: FloatArray, capacity: FloatArray) -> None:
        wants = (action[:, EAT] > 0.5) & (pop.handling <= 0.0)
        if not wants.any() or self.food.count == 0:
            return
        reach = pop.radius + self.config.resources.food_radius
        grid = self._grid(self.food.x, self.food.y)
        org_idx = np.flatnonzero(wants)
        pairs = grid.query(pop.x[org_idx], pop.y[org_idx], reach[org_idx])
        if len(pairs) == 0:
            return
        # Each hungry organism targets its nearest pellet; each pellet feeds its nearest organism.
        pick = first_per_query(pairs.query, pairs.dist, org_idx.size)
        have = pick >= 0
        rows = pick[have]
        eater = org_idx[np.flatnonzero(have)]
        pellet = pairs.point[rows]
        jitter = self.streams["conflicts"].random(pellet.size) * 1e-6
        winner = first_per_query(pellet, pairs.dist[rows] + jitter, self.food.count)
        taken = winner[winner >= 0]
        fed = eater[taken]
        pellets = pellet[taken]
        gain = self.config.resources.food_energy
        pop.energy[fed] = np.minimum(pop.energy[fed] + gain, capacity[fed])
        efficiency = pop.phenotype["metabolic_efficiency"][fed]
        pop.handling[fed] = self.config.organisms.metabolism.handling_time * (1.0 + efficiency)
        self.food.remove(np.unique(pellets))

    def _die(self, pop: Population) -> None:
        lifespan = pop.phenotype["lifespan"]
        starved = pop.energy <= 0.0
        damaged = pop.health <= 0.0
        old = pop.age >= lifespan
        dead = starved | damaged | old
        if not dead.any():
            return
        self.deaths_by_cause["starvation"] += int(starved.sum())
        self.deaths_by_cause["damage"] += int((damaged & ~starved).sum())
        self.deaths_by_cause["old_age"] += int((old & ~starved & ~damaged).sum())
        self.dead_total += int(dead.sum())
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
        record["deaths_by_cause"] = dict(self.deaths_by_cause)
        record["blocked_births"] = self.blocked_total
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
        for array in (pop.id, pop.x, pop.y, pop.energy, pop.health, pop.age, pop.genes):
            hasher.update(np.ascontiguousarray(array).tobytes())
        return hasher.hexdigest()
