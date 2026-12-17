# Typed constraints and finite joint realizability

The same undirected triangle can express binary opposition, unrestricted distinctness, or different relations on different attributes. Geometry does not determine semantics. The existing claim closure in [semantics](semantics.md) checks derivation and saturation; a logically supported assertion is not necessarily part of a realizable assignment.

The optional, dependency-free [finite checker](../geometric_reasoner/realizability.py) is separate from the discovery and proof graph. It accepts caller-declared finite domains and directed allowed pairs, with a relation ID, kind and source. It never infers relation tables from words, merges identities by shared labels, or promotes a document's assertion into a true constraint. The caller must distinguish hypotheses from established requirements and preserve dates, source spans, assumptions and domain revisions externally.

```python
from geometric_reasoner.realizability import check, opposite_triangle
assert check(*opposite_triangle())["status"] == "unsatisfiable"
assert check(*opposite_triangle(("0", "1", "2")))["status"] == "satisfiable"
assert check(*opposite_triangle(), max_assignments=1)["status"] == "unknown"
```

The binary example has eight possible assignments. Each of the three pairs separately allows (0,1) and (1,0); a uniform law on either pair has the same uniform marginals on shared variables, but no joint law has all three pairs opposite. The sum of disagreement indicators is at most two pointwise. This is a support obstruction, not a general marginal-distribution solver. The third-value experiment changes the declared domain; it does not satisfy the old binary marginal specifications.

The receipt includes local pair feasibility (intersecting all tables on each unordered pair, respecting orientation and self-relations), a joint witness if found, an examined-assignment count, the total count and source-labeled relation IDs. Local feasibility is weaker than joint satisfiability. A finite exhaustive failure is conditional on supplied domains/tables; a capped global search returns unknown, never an impossibility verdict. Pair checking enumerates each pair's values separately and is not governed by the joint-search cap. Empty packets have the vacuous empty witness. This exhaustive baseline is not a scalable CSP/LP engine or a substitute for evidence assessment. A witness establishes neither truth nor authority.

```sh
python -m unittest tests.test_realizability -v
```

Eight focused synthetic tests cover the binary obstruction, wider domain, timeout, typed shared-label mapping, contradictory parallel edges, self-relations, malformed inputs, and vacuity. No historical extraction benchmark is changed.
