"""One organism in full: body, genes, senses, decision, brain and family.

Everything reported here was computed by the engine. Senses and the action are the ones of the
organism's most recent tick, and a neural organism's activations come from running its own
weights on exactly those senses. For an organism that acts from a table of action values, the
report shows the situation it was in, the values it compared, what it was born with and what
its own experience has changed. In a world with memory the report lists the places the
organism remembers, exactly as they are stored. Nothing is reconstructed for display.

A table says *what* an organism prefers in each situation, not why in any deeper sense: the
values are its running estimates of reward, and that is all the explanation there is.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from app.evolution.lineage import ALIVE
from app.evolution.predation import hunter_mask
from app.evolution.species import species_name
from app.genetics.genome import GENES
from app.learning.controller import TabularController
from app.learning.states import ACTION_COUNT, ACTIONS, ENERGY, FOOD, OTHER, STATE_COUNT, describe
from app.neural.network import activations, unpack
from app.organisms import memory
from app.organisms.controllers import EAT, THROTTLE, TURN
from app.organisms.sensors import sensor_names

if TYPE_CHECKING:
    from app.simulation.engine import Engine

ACTION_NAMES = ("turn", "throttle", "eat")


def _rounded(values: np.ndarray, decimals: int = 3) -> list:
    return np.round(np.asarray(values, dtype=np.float64), decimals).tolist()


def inspect_organism(engine: Engine, organism_id: int) -> dict:
    """Describe an organism, living or dead. Raises ``KeyError`` for an unknown id."""
    from app.simulation.engine import DEATH_CAUSES

    record = engine.lineage.describe(organism_id)
    children = engine.lineage.children_of(organism_id)
    alive_children = int((engine.lineage.column("death")[children] == ALIVE).sum())
    result = {
        "id": organism_id,
        "alive": record["death"] == ALIVE,
        "born": record["birth"],
        "died": None if record["death"] == ALIVE else record["death"],
        "cause": None if record["cause"] == ALIVE else DEATH_CAUSES[record["cause"]],
        "generation": record["generation"],
        "parent": record["parent"] if record["parent"] >= 0 else None,
        "founder": record["founder"],
        "children": record["children"],
        "children_alive": alive_children,
        "ancestors": engine.lineage.ancestors(organism_id, limit=24),
        "species": record["species"],
        "species_name": species_name(record["species"]),
        "body": None,
        "genes": None,
        "senses": None,
        "action": None,
        "network": None,
        "learning": None,
        "memory": None,
    }
    rows = np.flatnonzero(engine.population.id == organism_id)
    if rows.size:
        _describe_living(engine, int(rows[0]), result)
    return result


def _describe_living(engine: Engine, row: int, result: dict) -> None:
    pop, config = engine.population, engine.config
    capacity = float(pop.capacity(config.organisms.metabolism.energy_capacity)[row])
    species = int(pop.species[row])
    result["species"], result["species_name"] = species, species_name(species)
    result["body"] = {
        "x": round(float(pop.x[row]), 1),
        "y": round(float(pop.y[row]), 1),
        # Direction it faces, in radians from the +x axis towards +y.
        "heading": round(float(pop.heading[row]), 3),
        "speed": round(float(pop.speed[row]), 2),
        "energy": round(float(pop.energy[row]), 2),
        "capacity": round(capacity, 2),
        "health": round(float(pop.health[row]), 3),
        "age": int(pop.age[row]),
        "lifespan": round(float(pop.phenotype["lifespan"][row])),
        "digesting": round(float(pop.handling[row]), 1),
        "hunter": bool(hunter_mask(pop, config.predation)[row]),
    }
    mean = pop.genes.mean(axis=0)
    result["genes"] = [
        {
            "name": gene.name,
            "gene": round(float(pop.genes[row, i]), 3),
            "value": round(float(pop.phenotype[gene.name][row]), 3),
            "population": round(float(mean[i]), 3),
            "lo": gene.lo,
            "hi": gene.hi,
        }
        for i, gene in enumerate(GENES)
    ]
    if engine.remembers:
        remembering = config.organisms.memory
        result["memory"] = {
            "slots": remembering.slots,
            "radius": remembering.radius,
            # False for an organism of the line that was founded without memory.
            "remembers": bool(memory.marked(pop.lineage[row : row + 1], remembering.share)[0]),
            "places": memory.describe(
                pop.acquired["memory"][row],
                float(pop.x[row]),
                float(pop.y[row]),
                engine.tick,
                engine.geometry,
            ),
        }
    seen = np.flatnonzero(engine.last_ids == result["id"])
    if not seen.size:
        return  # born this very tick: it has not sensed or decided anything yet
    senses, action = engine.last_senses[seen[0]], engine.last_action[seen[0]]
    names = sensor_names(engine.remembers)
    result["senses"] = dict(zip(names, _rounded(senses), strict=True))
    result["action"] = {
        "turn": round(float(action[TURN]), 3),
        "throttle": round(float(action[THROTTLE]), 3),
        "eat": bool(action[EAT] > 0.5),
    }
    if isinstance(engine.controller, TabularController):
        result["learning"] = _describe_learning(engine, row, int(seen[0]))
    if engine.architecture is not None:
        weights = pop.weights[row : row + 1]
        layers = activations(weights, senses[None, :], engine.architecture)
        result["network"] = {
            "inputs": list(names),
            "outputs": list(ACTION_NAMES),
            "activations": [_rounded(layer[0]) for layer in layers],
            "weights": [_rounded(w[0]) for w, _ in unpack(weights, engine.architecture)],
        }


def _describe_learning(engine: Engine, row: int, seen: int) -> dict:
    """The table an organism acts from. ``row`` is its place now, ``seen`` in its last tick."""
    pop, controller = engine.population, engine.controller
    table = controller.table(pop)[row]
    inborn = pop.weights[row].reshape(STATE_COUNT, ACTION_COUNT) if controller.inherits else None
    state = int(controller.last_state[seen])
    report = {
        "kind": controller.kind,
        "learns": controller.learns,
        "inherits": controller.inherits,
        "food": list(FOOD),
        "energy": list(ENERGY),
        "other": list(OTHER),
        "actions": list(ACTIONS),
        "state": state,
        "situation": describe(state),
        "choice": int(controller.last_choice[seen]),
        "explored": bool(controller.last_explored[seen]),
        "epsilon": 0.0,
        "reward": None,
        "changed": None,
        # Unrounded: which action is valued most must read the same here as in the engine,
        # and two values that differ in the seventh decimal are not a tie.
        "table": table.tolist(),
        "inborn": None if inborn is None else inborn.tolist(),
    }
    if controller.learns:
        start = np.zeros_like(table) if inborn is None else inborn
        report["epsilon"] = round(float(controller.epsilon(pop.age[row : row + 1])[0]), 4)
        report["reward"] = round(float(pop.acquired["q_reward"][row]), 5)
        # In how many situations experience has moved a value away from what it was at birth.
        report["changed"] = int((np.abs(table - start).max(axis=1) > 1e-9).sum())
    return report
