"""A batched multi-layer perceptron: one distinct network per organism.

Unlike an ordinary MLP that shares one weight matrix across a batch, here every organism has
its *own* weights, carried in its genome. A forward pass therefore evaluates N different
networks at once with ``einsum`` — layer ``l`` multiplies each organism's ``(out, in)`` weight
block by its own input vector. This is what makes the brain heritable: mutate the weight vector
and the behaviour changes.

Weights for the whole population are a single ``(N, W)`` array, where ``W`` is fixed by the
architecture (:meth:`Architecture.weight_count`). Layers are packed in order, each as a
flattened matrix followed by its bias. Hidden and output layers use ``tanh``, so every action
output lands in ``[-1, 1]``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class Architecture:
    inputs: int
    hidden: tuple[int, ...]
    outputs: int

    @property
    def sizes(self) -> tuple[int, ...]:
        return (self.inputs, *self.hidden, self.outputs)

    @property
    def layers(self) -> tuple[tuple[int, int], ...]:
        s = self.sizes
        return tuple((s[i], s[i + 1]) for i in range(len(s) - 1))

    @property
    def weight_count(self) -> int:
        return sum(in_ * out + out for in_, out in self.layers)


def init_weights(
    gen: np.random.Generator, count: int, arch: Architecture, scale: float
) -> FloatArray:
    """Founder weights: Gaussian, scaled by ``1/√fan_in`` per layer for stable activations."""
    if count == 0:
        return np.empty((0, arch.weight_count), dtype=np.float64)
    blocks = []
    for in_, out in arch.layers:
        std = scale / np.sqrt(in_)
        blocks.append(gen.normal(0.0, std, size=(count, in_ * out)))
        blocks.append(np.zeros((count, out)))  # biases start at zero
    return np.concatenate(blocks, axis=1)


def _unpack(weights: FloatArray, arch: Architecture):
    """Yield ``(W, b)`` per layer; ``W`` is ``(N, out, in)`` and ``b`` is ``(N, out)``."""
    n = weights.shape[0]
    cursor = 0
    for in_, out in arch.layers:
        w = weights[:, cursor : cursor + in_ * out].reshape(n, out, in_)
        cursor += in_ * out
        b = weights[:, cursor : cursor + out]
        cursor += out
        yield w, b


def activations(weights: FloatArray, inputs: FloatArray, arch: Architecture) -> list[FloatArray]:
    """Every layer's activations, input first. The last entry is the action output ``(N, O)``."""
    x = np.asarray(inputs, dtype=np.float64)
    layers = [x]
    for w, b in _unpack(weights, arch):
        x = np.tanh(np.einsum("noi,ni->no", w, x) + b)
        layers.append(x)
    return layers


def forward(weights: FloatArray, inputs: FloatArray, arch: Architecture) -> FloatArray:
    """The action output ``(N, O)`` in ``[-1, 1]`` for the whole population."""
    if weights.shape[0] == 0:
        return np.empty((0, arch.outputs), dtype=np.float64)
    return activations(weights, inputs, arch)[-1]


def mutate_weights(
    weights: FloatArray, gen: np.random.Generator, rate: float, sigma: float
) -> FloatArray:
    """Neuroevolution step: perturb each inherited weight with probability ``rate`` by N(0, σ)."""
    child = np.array(weights, dtype=np.float64, copy=True)
    if child.size == 0:
        return child
    hit = gen.random(child.shape) < rate
    child[hit] += gen.normal(0.0, sigma, size=child.shape)[hit]
    return child
