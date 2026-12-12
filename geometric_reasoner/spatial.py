"""Static relative positions and constant-velocity displacements in one SI frame."""

import json
from collections import defaultdict, deque
from fractions import Fraction
from hashlib import sha256

from .model import Model, Vector, default_model

LENGTH = {
    "mm": Fraction(1, 1000),
    "cm": Fraction(1, 100),
    "m": Fraction(1),
    "km": Fraction(1000),
}
TIME = {"s": 1, "min": 60, "h": 3600}
SPEED = {"m/s": Fraction(1), "cm/s": Fraction(1, 100), "km/h": Fraction(5, 18)}
ZERO = (Fraction(0), Fraction(0))


def _number(x):
    if type(x) not in (int, str) or len(str(x)) > 64:
        raise ValueError("give an integer or a quoted decimal or rational number")
    try:
        if "e" in str(x).lower():
            raise ValueError("write the decimal explicitly")
        return Fraction(x)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("invalid exact quantity") from exc


def _point(x):
    if not isinstance(x, str) or not x or x.strip() != x:
        raise ValueError("a point needs a nonempty name without outer whitespace")
    return x


def _scale(unit, table):
    if not isinstance(unit, str) or unit not in table:
        raise ValueError(f"invalid unit {unit!r}, expected one of {list(table)}")
    return table[unit]


def displacement(edge: dict) -> Vector:
    if not isinstance(edge, dict):
        raise ValueError("each edge must be an object")
    if set(edge) == {"from", "to", "delta", "unit"}:
        values = edge["delta"]
        factor = _scale(edge["unit"], LENGTH)
    elif set(edge) == {"from", "to", "velocity", "unit", "duration", "time_unit"}:
        values = edge["velocity"]
        duration = _number(edge["duration"]) * _scale(edge["time_unit"], TIME)
        if duration < 0:
            raise ValueError("elapsed time must be nonnegative")
        factor = duration * _scale(edge["unit"], SPEED)
    else:
        raise ValueError("expected a displacement or constant-velocity edge with units")
    if not isinstance(values, list) or len(values) != 2:
        raise ValueError("expected two Cartesian components")
    return tuple(_number(v) * factor for v in values)


def _direction(x, y):
    return (
        ("N" if y > 0 else "S" if y < 0 else "")
        + ("E" if x > 0 else "W" if x < 0 else "")
    ) or "O"


def _path(parents, end):
    result = []
    while end in parents:
        end, edge = parents[end]
        result.append(edge)
    return result[::-1]


def locate(task: dict, *, model: Model | None = None) -> dict:
    """Return position(to) - position(from), with signed 1-based path witnesses."""
    if (
        not isinstance(task, dict)
        or set(task) != {"from", "to", "edges"}
        or not isinstance(task["edges"], list)
    ):
        raise ValueError("expected an object with from, to and edges")
    start, end = _point(task["from"]), _point(task["to"])
    model = model or default_model()
    graph = defaultdict(list)
    for i, edge in enumerate(task["edges"], 1):
        delta = displacement(edge)
        a, b = _point(edge["from"]), _point(edge["to"])
        graph[a].append((b, delta, i))
        graph[b].append((a, (-delta[0], -delta[1]), -i))
    meta = {
        "model_sha256": model.digest,
        "input_sha256": sha256(
            json.dumps(task, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
    }
    # Fix a local origin per queried component. Two independent origins cannot
    # determine a displacement between disconnected points.
    coordinates, parents = {}, {}
    for origin in (start, end):
        if origin in coordinates:
            continue
        coordinates[origin] = ZERO
        queue = deque([origin])
        while queue:
            a = queue.popleft()
            for b, delta, line in graph[a]:
                if b not in coordinates:
                    coordinates[b] = model.move(coordinates[a], delta)
                    parents[b] = (a, line)
                    queue.append(b)
                # Validate every edge, including tree edges, by direct subtraction.
                residual = tuple(
                    coordinates[b][k] - coordinates[a][k] - delta[k] for k in range(2)
                )
                if residual != ZERO:
                    if parents.get(b) == (a, line):
                        raise ArithmeticError("transport failed direct substitution")
                    return dict(
                        meta,
                        answer="Conflict",
                        origin=origin,
                        point=b,
                        paths=[_path(parents, b), _path(parents, a) + [line]],
                        residual_m=list(map(str, residual)),
                        inquiry="Reconcile the two paths before using this component.",
                    )
        if end in coordinates and origin == start:
            x, y = coordinates[end]
            return dict(
                meta,
                answer=_direction(x, y),
                delta_m=[str(x), str(y)],
                squared_distance_m2=str(x * x + y * y),
                path=_path(parents, end),
            )
    return dict(
        meta,
        answer="Unknown",
        inquiry="Supply a displacement connecting the two components.",
    )
