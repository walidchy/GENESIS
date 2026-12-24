"""The batched per-organism MLP: packing, a hand-checked pass, bounds and determinism."""

from __future__ import annotations

import numpy as np

from app.neural.network import Architecture, activations, forward, init_weights
from app.simulation.rng import RandomStreams


def test_weight_count_matches_the_layers() -> None:
    arch = Architecture(inputs=8, hidden=(12,), outputs=3)
    # 8·12 + 12  +  12·3 + 3
    assert arch.weight_count == 8 * 12 + 12 + 12 * 3 + 3
    multi = Architecture(inputs=4, hidden=(6, 5), outputs=2)
    assert multi.weight_count == (4 * 6 + 6) + (6 * 5 + 5) + (5 * 2 + 2)


def test_forward_shapes_and_bounds() -> None:
    arch = Architecture(8, (10,), 3)
    gen = RandomStreams(2)["controllers"]
    weights = init_weights(gen, 50, arch, scale=0.8)
    out = forward(weights, gen.normal(size=(50, 8)), arch)
    assert out.shape == (50, 3)
    assert out.min() >= -1.0
    assert out.max() <= 1.0


def test_matches_a_hand_computed_network() -> None:
    # One organism, no hidden layer: a single tanh(W·x + b).
    arch = Architecture(inputs=2, hidden=(), outputs=1)
    assert arch.weight_count == 2 * 1 + 1
    weights = np.array([[0.5, -0.5, 0.1]])  # W = [[0.5, -0.5]], b = [0.1]
    x = np.array([[2.0, 1.0]])
    expected = np.tanh(0.5 * 2.0 + -0.5 * 1.0 + 0.1)
    assert np.isclose(forward(weights, x, arch)[0, 0], expected)


def test_each_organism_uses_its_own_weights() -> None:
    arch = Architecture(inputs=2, hidden=(), outputs=1)
    weights = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])  # org0 reads x0, org1 reads x1
    x = np.array([[0.9, 0.1], [0.1, 0.9]])
    out = forward(weights, x, arch)
    assert np.isclose(out[0, 0], np.tanh(0.9))
    assert np.isclose(out[1, 0], np.tanh(0.9))


def test_activations_expose_every_layer() -> None:
    arch = Architecture(8, (10, 6), 3)
    gen = RandomStreams(5)["controllers"]
    weights = init_weights(gen, 4, arch, 0.8)
    layers = activations(weights, gen.normal(size=(4, 8)), arch)
    assert [layer.shape for layer in layers] == [(4, 8), (4, 10), (4, 6), (4, 3)]
    # The last activation equals forward()'s output exactly.
    assert np.array_equal(layers[-1], forward(weights, layers[0], arch))


def test_initialisation_is_deterministic() -> None:
    arch = Architecture(8, (12,), 3)
    a = init_weights(RandomStreams(7)["controllers"], 20, arch, 0.8)
    b = init_weights(RandomStreams(7)["controllers"], 20, arch, 0.8)
    assert np.array_equal(a, b)
    assert a.shape == (20, arch.weight_count)
