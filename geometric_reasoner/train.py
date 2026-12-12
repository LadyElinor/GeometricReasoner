"""Fit local messages from small synthetic events, without importing any benchmark."""

import argparse
from fractions import Fraction
from itertools import product
from pathlib import Path

from .model import Model


def fit_gate():
    # Each family gets every possible predecessor state. Keep the smallest
    # integer separator with signed margin >= 1. Break ties lexicographically.
    events = [
        (sum(bits), size, 1 if all(bits) else -1)
        for size in (1, 2)
        for bits in product((0, 1), repeat=size)
    ]
    candidates = (
        w
        for w in product(range(-4, 5), repeat=3)
        if all(y * (w[0] * n + w[1] * k + w[2]) >= 1 for n, k, y in events)
    )
    return min(candidates, key=lambda w: (sum(map(abs, w)), w))


def fit_transport():
    # Synthetic observations of (initial point, displacement, final point).
    # Fit a coupled 2x4 linear map by exact least squares with two RHS columns.
    rows = [(x, y, u, v, x + u, y + v) for x, y, u, v in product((-1, 0, 1), repeat=4)]
    m = [[Fraction(sum(r[i] * r[j] for r in rows)) for j in range(6)] for i in range(4)]
    for i in range(4):
        pivot = next((k for k in range(i, 4) if m[k][i]), None)
        if pivot is None:
            raise ArithmeticError("rank-deficient training inputs")
        m[i], m[pivot] = m[pivot], m[i]
        m[i] = [a / m[i][i] for a in m[i]]
        for k in range(4):
            if k != i:
                m[k] = [a - m[k][i] * b for a, b in zip(m[k], m[i], strict=True)]
    if any(z.denominator != 1 for r in m for z in r[4:]):
        raise ArithmeticError("transport fit is not integral")
    return tuple(tuple(int(row[j]) for row in m) for j in (4, 5))


def fit() -> Model:
    return Model(fit_gate(), fit_transport())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model = fit()
    args.output.write_bytes(model.encode().encode())
    print(model.digest)
