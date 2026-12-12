"""Small recurrent graph model. Only the two local updates are learned."""

import json
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import cache
from hashlib import sha256
from importlib.resources import files
from pathlib import Path

Vector = tuple[Fraction, Fraction]


@dataclass(frozen=True)
class Model:
    gate: tuple[int, int, int]
    transport: tuple[tuple[int, ...], tuple[int, ...]]

    def __post_init__(self):
        if (
            len(self.gate) != 3
            or len(self.transport) != 2
            or any(len(row) != 4 for row in self.transport)
            or any(
                type(w) is not int for row in (self.gate, *self.transport) for w in row
            )
        ):
            raise ValueError("invalid checkpoint dimensions or coefficient types")
        # Exhaustive on the allowed local counting domain. Never replace a bad model.
        for arity in (1, 2):
            for count in range(arity + 1):
                if self.fires(count, arity) != (count == arity):
                    raise ValueError("checkpoint fails the deduction test")
        # Two linear maps that agree on a basis agree over all rational inputs.
        for i in range(4):
            e = tuple(Fraction(i == j) for j in range(4))
            if self.move(e[:2], e[2:]) != (e[0] + e[2], e[1] + e[3]):
                raise ValueError("checkpoint fails the translation test")

    def fires(self, active: int, arity: int) -> bool:
        a, b, bias = self.gate
        return a * active + b * arity + bias > 0

    def move(self, start: Vector, offset: Vector) -> Vector:
        inputs = (*start, *offset)
        return tuple(
            sum(w * x for w, x in zip(row, inputs, strict=True))
            for row in self.transport
        )

    def encode(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":")) + "\n"

    @property
    def digest(self):
        return sha256(self.encode().encode()).hexdigest()


@cache
def default_model() -> Model:
    return load(files(__package__).joinpath("checkpoint.json"))


def load(path: Path) -> Model:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or set(obj) != {"gate", "transport"}:
        raise ValueError("invalid checkpoint fields")
    try:
        return Model(tuple(obj["gate"]), tuple(tuple(row) for row in obj["transport"]))
    except TypeError as exc:
        raise ValueError("invalid checkpoint structure") from exc
