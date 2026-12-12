"""Test construction only. Labels come from chosen paths and latent coordinates."""

import itertools
from fractions import Fraction
from random import Random

PROPERTIES = ("red", "blue", "smooth", "heavy", "warm", "happy", "transparent", "cold")
NAMES = ("Ari", "Juno", "Elin", "Bo", "Rowan", "Dee", "Uma", "Kai", "Zoe", "Luz")
RELATIONS = ("older", "taller", "faster", "heavier", "bigger")


def logic_cases(seed: str):
    rng = Random("graph-v1/" + seed)

    def types(n):
        # Artificial nouns, separate draws for every world.
        return rng.sample(
            [
                a + b + c
                for a in "bdfghklmnrstvz"
                for b in ("er", "or", "ar", "in", "um")
                for c in ("k", "p", "l", "t")
            ],
            n,
        )

    def pair(kind, i, parts):
        rng.shuffle(parts)
        (p, a), (q, b) = parts
        return {
            "condition": kind,
            "index": i,
            "prompts": [p, q],
            "expected": [str(a), str(b)],
        }

    def tag(neg):
        return "not " if neg else ""

    for i in range(32):
        for kind in ("rewire", "membership", "irrelevant"):
            left = rng.choice(NAMES)
            length = rng.randint(2, 5)
            nodes = types(2 * (length + 1))
            a, b = nodes[: length + 1], nodes[length + 1 :]
            prop, other = rng.sample(PROPERTIES, 2)
            negated, left_neg = bool(i & 1), bool(i & 2)
            switch_at = rng.randrange(length)
            order = rng.sample(range(2 * length + 2), 2 * length + 2)
            items = []
            for change in (False, True):
                edges = []
                for j in range(length):
                    flip = kind == "rewire" and change and j == switch_at
                    edges += [
                        f"Every {a[j]} is a {b[j + 1] if flip else a[j + 1]}.",
                        f"Every {b[j]} is a {a[j + 1] if flip else b[j + 1]}.",
                    ]
                irrelevant = kind == "irrelevant"
                edges += [
                    f"Every {a[-1]} is {tag(left_neg)}{prop}.",
                    f"Every {b[-1]} is {tag(change if irrelevant else not left_neg)}{other if irrelevant else prop}.",
                ]
                subject = b[0] if change and kind == "membership" else a[0]
                facts = " ".join(edges[j] for j in order)
                p = f"{facts} {left} is a {subject}. True or false: {left} is {tag(negated)}{prop}."
                # Exactly one crossing or reassignment exchanges which terminal applies.
                actual_neg = left_neg ^ (change and not irrelevant)
                items.append((p, actual_neg == negated))
            yield pair(kind, i, items)

        seq = types(rng.randint(6, 11))
        rel = rng.choice(RELATIONS)
        first, last = rng.sample(NAMES, 2)
        facts = [
            f"{x.capitalize()}s are {rel} than {y}s."
            for x, y in itertools.pairwise(seq)
        ]
        rng.shuffle(facts)
        u = rng.randrange(1, len(seq) - 3)
        v = rng.randrange(u + 2, len(seq) - 1)
        # The same question and edges are used on both sides. Both types have
        # incoming and outgoing links. Reverse the query for half the worlds.
        x, y = (last, first) if i % 2 else (first, last)
        items = []
        for j, k in [(u, v), (v, u)]:
            p = (
                " ".join(facts)
                + f" {first} is a {seq[j]}. {last} is a {seq[k]}. True or false: {x} is {rel} than {y}."
            )
            items.append((p, (j < k) == (x == first)))
        yield pair("interior", i, items)


def geometry_cases(seed: str):
    rng = Random("plane-v1/" + seed)
    labels = (("SW", "S", "SE"), ("W", "O", "E"), ("NW", "N", "NE"))
    for i in range(32):
        for category in ("consistent", "conflict", "disconnected", "motion"):
            points = [
                (rng.randint(-200, 200), rng.randint(-200, 200))
                for _ in range(rng.randint(5, 12))
            ]
            # Force equal coordinates and all nine direction classes into the sample.
            ax, ay = points[0]
            dx = (i % 3 - 1) * rng.randint(1, 150)
            dy = ((i // 3) % 3 - 1) * rng.randint(1, 150)
            points[-1] = ax + dx, ay + dy
            n = len(points)
            path = [(j, j + 1) for j in range(n - 1)]
            if category == "disconnected":
                del path[n // 2 - 1]
            else:
                path.append((0, n - 2))
            edges = []
            for ix, (a, b) in enumerate(path):
                if rng.getrandbits(1):
                    a, b = b, a
                delta = [y - x for x, y in zip(points[a], points[b], strict=False)]
                if category == "conflict" and ix == n - 1:
                    delta[0] += 1
                edge = {"from": f"p{a}", "to": f"p{b}"}
                if category == "motion":
                    seconds = rng.randint(1, 120)
                    velocity = [str(Fraction(d * 18, seconds * 5)) for d in delta]
                    edge.update(
                        velocity=velocity, unit="km/h", duration=seconds, time_unit="s"
                    )
                else:
                    factor = rng.choice((1, 100))
                    edge.update(
                        delta=[d * factor for d in delta],
                        unit="m" if factor == 1 else "cm",
                    )
                edges.append(edge)
            rng.shuffle(edges)
            task = {"from": "p0", "to": f"p{n - 1}", "edges": edges}
            if category in ("consistent", "motion"):
                expected = {
                    "answer": labels[(i // 3) % 3][i % 3],
                    "delta_m": [str(dx), str(dy)],
                    "squared_distance_m2": str(dx**2 + dy**2),
                }
            else:
                expected = {
                    "answer": "Conflict" if category == "conflict" else "Unknown"
                }
            yield {
                "index": i,
                "condition": category,
                "task": task,
                "expected": expected,
            }
