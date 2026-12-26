"""Curated starting points, each a world with a scientific question to explore.

A preset is a named, validated :class:`SimulationConfig` paired with the question it was built
to probe. They give the CLI and the Experiment Studio a shelf of ready worlds — balanced,
scarce, harsh, crowded, neural — without anyone editing raw parameters first.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.simulation.config import SimulationConfig


@dataclass(frozen=True)
class Preset:
    slug: str
    title: str
    question: str
    config: SimulationConfig


def _config(seed: int = 42, **overrides) -> SimulationConfig:
    return SimulationConfig.model_validate({"seed": seed, **overrides})


# Hunting tuned for lean, slowly digested meat. In a scan of three settings (one seed each,
# 4,000 ticks) this one kept grazers and hunters together; see docs/research/predator-prey.md.
_LEAN_HUNTING = {
    "enabled": True,
    "initial_hunters": 12,
    "meat_efficiency": 0.5,
    "handling_time": 100,
}

# The three learning worlds are one and the same world, so that they can be compared by eye,
# and its food is thin on purpose. Where food is plentiful every kind of controller fills the
# world and the size of the population only shows what a body costs to run; how well food is
# found matters once there is little of it. In a trial of this world (three seeds, 3,000 ticks
# each, engine 0.3.0) all three kinds stayed alive and well below the population cap.
_THIN_WORLD = {
    "world": {"width": 700, "height": 700, "obstacle_count": 4},
    "resources": {"initial_food": 80, "max_food": 80, "regen_rate": 1.2},
}

_DEFS: tuple[Preset, ...] = (
    Preset(
        "living-planet",
        "Living planet",
        "With days, seasons and hunters, which ways of life persist?",
        _config(
            name="Living planet",
            world={"width": 1100, "height": 1100, "obstacle_count": 14, "temperature_spread": 30},
            resources={"initial_food": 700, "max_food": 1300, "regen_rate": 5.5},
            organisms={"initial_population": 200, "max_population": 1200, "controller": "rule"},
            predation=_LEAN_HUNTING,
            climate={"day_length": 900, "season_length": 5400},
        ),
    ),
    Preset(
        "predator-prey",
        "Predator and prey",
        "Do hunters and grazers settle, cycle, or drive each other extinct?",
        _config(
            name="Predator and prey",
            world={"width": 800, "height": 800, "obstacle_count": 6},
            resources={"initial_food": 400, "max_food": 800, "regen_rate": 4.0},
            organisms={"initial_population": 130, "max_population": 1200, "controller": "rule"},
            predation=_LEAN_HUNTING,
        ),
    ),
    Preset(
        "first-life",
        "First life",
        "In a balanced world, does a founding population settle around a stable size?",
        _config(
            name="First life",
            world={"width": 1000, "height": 1000, "obstacle_count": 8},
            resources={"initial_food": 500, "max_food": 1200, "regen_rate": 4.0},
            organisms={"initial_population": 120, "max_population": 1500, "controller": "rule"},
        ),
    ),
    Preset(
        "scarcity",
        "Scarcity",
        "When food is thin, how small a population can the world support?",
        _config(
            name="Scarcity",
            resources={"initial_food": 150, "max_food": 300, "regen_rate": 1.5},
            organisms={"initial_population": 150, "max_population": 1500, "controller": "rule"},
        ),
    ),
    Preset(
        "abundance",
        "Abundance",
        "With plentiful food, does the population grow until it hits the cap?",
        _config(
            name="Abundance",
            resources={"initial_food": 900, "max_food": 3000, "regen_rate": 18.0},
            organisms={"initial_population": 100, "max_population": 1200, "controller": "rule"},
        ),
    ),
    Preset(
        "harsh-climate",
        "Harsh climate",
        "Under a wide temperature gradient, do organisms concentrate in comfortable regions?",
        _config(
            name="Harsh climate",
            world={"biome_layout": "bands", "base_temperature": 10.0, "temperature_spread": 60.0},
            resources={"initial_food": 500, "max_food": 1400, "regen_rate": 6.0},
        ),
    ),
    Preset(
        "archipelago",
        "Archipelago",
        "Do many obstacles fragment the population and slow mixing between regions?",
        _config(
            name="Archipelago",
            world={"obstacle_count": 90, "obstacle_radius_min": 18, "obstacle_radius_max": 60},
            resources={"initial_food": 500, "max_food": 1400, "regen_rate": 6.0},
        ),
    ),
    Preset(
        "neural-minds",
        "Neural minds",
        "Starting from random brains, does selection improve foraging over generations?",
        _config(
            name="Neural minds",
            resources={"initial_food": 600, "max_food": 1600, "regen_rate": 7.0},
            organisms={"initial_population": 150, "max_population": 1500, "controller": "neural"},
        ),
    ),
    Preset(
        "torus",
        "Torus",
        "On a wrap-around world with no walls, how does spatial structure differ?",
        _config(
            name="Torus",
            world={"boundary": "wrap", "obstacle_count": 10},
            resources={"initial_food": 500, "max_food": 1300, "regen_rate": 6.0},
        ),
    ),
    Preset(
        "founder-bottleneck",
        "Founder bottleneck",
        "Can a handful of founders repopulate a world, and what happens to diversity?",
        _config(
            name="Founder bottleneck",
            resources={"initial_food": 400, "max_food": 1200, "regen_rate": 7.0},
            organisms={"initial_population": 10, "max_population": 1200, "controller": "rule"},
        ),
    ),
    Preset(
        "long-lived",
        "Long-lived",
        "When lifespans are long, does the age structure shift toward older organisms?",
        _config(
            name="Long-lived",
            resources={"initial_food": 500, "max_food": 1400, "regen_rate": 6.0},
            organisms={"founders": {"lifespan": 6000}, "initial_population": 100},
        ),
    ),
    Preset(
        "great-drought",
        "The great drought",
        "Which traits survive when food stops growing for a long time?",
        _config(
            name="The great drought",
            resources={"initial_food": 500, "max_food": 1200, "regen_rate": 5.0},
            organisms={"initial_population": 140, "max_population": 1200, "controller": "rule"},
            events=[{"kind": "drought", "tick": 1200, "duration": 900, "strength": 0.9}],
        ),
    ),
    Preset(
        "mass-extinction",
        "Mass extinction",
        "After a catastrophe, does the world refill with the same kinds of organism?",
        _config(
            name="Mass extinction",
            resources={"initial_food": 500, "max_food": 1200, "regen_rate": 5.0},
            organisms={"initial_population": 140, "max_population": 1200, "controller": "rule"},
            events=[
                {"kind": "meteor", "tick": 1500, "x": 420, "y": 480, "radius": 520, "strength": 1},
                {"kind": "cold_snap", "tick": 1500, "duration": 600, "strength": 0.7},
            ],
        ),
    ),
    Preset(
        "lifetime-learning",
        "Lifetime learning",
        "Born knowing nothing, can organisms learn to feed themselves before they starve?",
        _config(
            name="Lifetime learning",
            **_THIN_WORLD,
            organisms={"initial_population": 110, "max_population": 900, "controller": "qlearning"},
        ),
    ),
    Preset(
        "inherited-instinct",
        "Inherited instinct",
        "Can selection alone write working reflexes into a genome, with no learning at all?",
        _config(
            name="Inherited instinct",
            **_THIN_WORLD,
            organisms={"initial_population": 110, "max_population": 900, "controller": "instinct"},
        ),
    ),
    Preset(
        "instinct-and-learning",
        "Instinct and learning",
        "Do organisms that inherit instincts and also learn do better than with either alone?",
        _config(
            name="Instinct and learning",
            **_THIN_WORLD,
            organisms={"initial_population": 110, "max_population": 900, "controller": "hybrid"},
        ),
    ),
    # The world of the experiment "Memory in competition" (docs/research/memory.md). Over twelve
    # runs of 6,000 ticks the remembering line ended at 0.93 of the population on average. One
    # run is not that average: with this preset's own seed (engine 0.3.0) the line falls to a
    # quarter of the population by tick 6,000 and is back at three quarters by tick 15,000.
    Preset(
        "remembered-places",
        "Remembered places",
        "Half of the founders remember where they ate. Does their line take over?",
        _config(
            name="Remembered places",
            world=_THIN_WORLD["world"],
            resources={**_THIN_WORLD["resources"], "patchiness": 3.0},
            organisms={
                "initial_population": 110,
                "max_population": 900,
                "controller": "rule",
                "memory": {"slots": 4, "share": 0.5},
            },
        ),
    ),
    Preset(
        "random-walk",
        "Random walk",
        "How does a population of purely random movers fare against foragers? (a baseline)",
        _config(
            name="Random walk",
            resources={"initial_food": 600, "max_food": 1600, "regen_rate": 8.0},
            organisms={"initial_population": 150, "max_population": 1500, "controller": "random"},
        ),
    ),
)

PRESETS: dict[str, Preset] = {preset.slug: preset for preset in _DEFS}


def list_presets() -> list[Preset]:
    return list(_DEFS)


def get_preset(slug: str) -> Preset:
    try:
        return PRESETS[slug]
    except KeyError as exc:
        raise KeyError(f"unknown preset {slug!r}; choices: {sorted(PRESETS)}") from exc
