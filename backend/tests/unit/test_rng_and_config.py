import json

import numpy as np
import pytest
from pydantic import ValidationError

from app.simulation.config import SimulationConfig
from app.simulation.rng import STREAM_NAMES, RandomStreams


class TestRandomStreams:
    def test_same_seed_same_sequence(self) -> None:
        a, b = RandomStreams(7), RandomStreams(7)
        for name in STREAM_NAMES:
            np.testing.assert_array_equal(a[name].random(5), b[name].random(5))

    def test_different_seeds_differ(self) -> None:
        assert not np.allclose(
            RandomStreams(1)["world"].random(8), RandomStreams(2)["world"].random(8)
        )

    def test_streams_are_independent(self) -> None:
        """Extra draws in one subsystem must not shift another subsystem's numbers."""
        quiet, noisy = RandomStreams(11), RandomStreams(11)
        noisy["mutation"].random(1000)
        np.testing.assert_array_equal(quiet["resources"].random(10), noisy["resources"].random(10))

    def test_streams_are_mutually_distinct(self) -> None:
        streams = RandomStreams(3)
        first_draws = {name: streams[name].random() for name in STREAM_NAMES}
        assert len(set(first_draws.values())) == len(STREAM_NAMES)

    def test_state_round_trip_is_json_serialisable(self) -> None:
        streams = RandomStreams(5)
        streams["conflicts"].random(17)
        state = json.loads(json.dumps(streams.state()))
        expected = streams["conflicts"].random(4)
        restored = RandomStreams(999)
        restored.restore(state)
        np.testing.assert_array_equal(restored["conflicts"].random(4), expected)

    def test_negative_seed_rejected(self) -> None:
        with pytest.raises(ValueError):
            RandomStreams(-1)


class TestSimulationConfig:
    def test_defaults_are_valid(self) -> None:
        config = SimulationConfig()
        assert config.organisms.initial_population <= config.organisms.max_population

    def test_unknown_keys_rejected(self) -> None:
        with pytest.raises(ValidationError):
            SimulationConfig.model_validate({"world": {"widht": 100}})

    def test_bounds_enforced(self) -> None:
        with pytest.raises(ValidationError):
            SimulationConfig.model_validate({"world": {"width": 10}})

    def test_population_consistency(self) -> None:
        with pytest.raises(ValidationError):
            SimulationConfig.model_validate(
                {"organisms": {"initial_population": 50, "max_population": 10}}
            )

    def test_obstacle_radius_order(self) -> None:
        with pytest.raises(ValidationError):
            SimulationConfig.model_validate(
                {"world": {"obstacle_radius_min": 50, "obstacle_radius_max": 10}}
            )

    def test_with_overrides_merges_nested_values(self) -> None:
        config = SimulationConfig().with_overrides({"world": {"width": 800}, "seed": 9})
        assert config.world.width == 800
        assert config.world.height == SimulationConfig().world.height
        assert config.seed == 9

    def test_json_round_trip(self) -> None:
        config = SimulationConfig(seed=123)
        assert SimulationConfig.model_validate_json(config.model_dump_json()) == config

    def test_schema_documents_every_world_field(self) -> None:
        schema = SimulationConfig.model_json_schema()
        world = schema["$defs"]["WorldConfig"]["properties"]
        assert all("description" in prop for prop in world.values())
