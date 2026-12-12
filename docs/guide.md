# Asking a question

## Controlled English

Write one or more facts or rules separated by periods, followed by one question. A question alone is valid. Words contain ASCII letters, digits and underscores and begin with a letter. Matching ignores case, whitespace differences and the last period. Use one word for each person, class and property.

| Meaning | Example premise |
| --- | --- |
| Positive or negative membership | `Ira is a pilot.` or `Ira is not a pilot.` |
| Positive or negative property | `Ira is calm.` or `Ira is not calm.` |
| Inclusion or exclusion | `Every pilot is a traveler.` or `Each pilot is not a robot.` |
| Class property | `Every traveler is curious.` or `Each traveler is not cold.` |
| Membership with a property | `If a pilot is calm then it is a guide.` or `Every calm pilot is a guide.` |
| Two required classes | `Every thing that is both a pilot and a guide is attentive.` |
| Alternative plural form | `Things that are both pilots and guides are not cold.` |
| Order between people | `Ira is taller than Mina.` |
| Order between classes | `Pilots are taller than guides.` |

Use `a` or `an` before a class. The article distinguishes membership from a property. Prefer the singular forms. The plural shortcut accepts `Pilots are travelers.` and `Pilots are calm.`. It assumes plurals add `s`, with `us` becoming `uses`. On a positive plural rule, a final `s` marks a class unless the word ends with `us`, `ss` or `is`. Irregular inflection, ambiguous English, multiword names, quantifier scope and general pronoun resolution are outside this grammar.

End with a question in one of these forms. Each allows `not` after `is`.

- `True or false: Ira is calm.`
- `True or false: Ira is a guide.`
- `True or false: Ira is taller than Mina.`

Order words are `taller`, `bigger`, `older`, `heavier` and `faster`. Each denotes its own strict transitive relation. Use class edges or named edges for the queried relation. A mix is rejected. A class edge defines a relation between classes, so paths through intermediate classes are allowed even without named members. A positive path back to either queried person yields `Conflict`. A person cannot outrank themself. An unrelated cycle need not invalidate the query.

## Evidence and competing claims

The default `open` policy distinguishes four outcomes. A supported proposition is `True`, support for its opposite yields `False`, support for neither yields `Unknown`, and support for both yields `Conflict`. Negative questions exchange the first two results. The solver does forward deduction only. It never reasons by contraposition or infers arbitrary claims from a contradiction. A supported positive premise remains usable even if its opposite also has support. A conclusion therefore states what follows under these rules, without certifying the truth of the premises.

Read the displayed `finding` alongside the raw `answer`. Suppose two records disagree about Ada's receipt of notice, and receipt plus delegated authority would let her order a review. The raw answer to whether she could order a review can be `True`. Its finding is **Conditional** because every derivation uses the disputed receipt. Removing the record that denies receipt changes the finding to **Supported** while the raw answer stays `True`. If a separate record directly establishes the opportunity, the finding can cite that independent derivation even while the receipt dispute continues.

| Finding status | Interpretation under the supplied rules and records |
| --- | --- |
| Supported | At least one derivation of the displayed answer avoids all disputed claims and strict-order edges on cycles. An irreflexive comparison with oneself also follows directly from the strict-order rule. |
| Conditional | Every derivation of the displayed answer needs at least one dispute. Different derivations may depend on different disputes. |
| Conflict | The records support opposing answers to the question, or a recorded path returns to a queried person in a strict order. |
| Unknown | The supplied evidence leaves the query unresolved under the open policy. |
| Policy default | The benchmark policy assigns a binary answer to an unresolved query. |
| Policy override | The benchmark policy assigns priority to a two-class rule that conflicts with the ordinary evidence. |

`finding.text` gives the qualification in words. `finding.steps` shows an independent proof when one exists. Entries in `finding.disputes` identify evidence on both sides and show where a disputed claim is used. `finding.premises` maps the witness line numbers back to their text. The solver checks competing derivations across the full set of applicable rules. Reordering the premises preserves the finding status and can change the selected witness paths and line numbers.

When reproducing MiniBench, use `--policy minibench`. It treats absence as false for the positive claim. For property questions it gives a supported two-class rule precedence over ordinary evidence at the final answer. The suppressed ordinary conclusions remain visible in `overridden`. Opposed two-class conclusions still conflict. This policy was chosen to match the benchmark.

`steps` contains one supporting derivation per selected conclusion. `premise` is a one-based sentence index, or `null` for a built-in relation step. `ira/pilot` denotes membership, `ira!/pilot` exclusion, `ira+calm` and `ira-calm` the two signs, and `ira&+calm` a two-class conclusion. `ira>taller>guide` denotes reachability and `ira:taller:mina` a grounded comparison. The input and checkpoint hashes identify the request and fitted coefficients.

`--investigate` removes each numbered premise in turn across all its uses and recomputes the answer. `changes_on_removal` records changes to the raw answer. `finding_changes_on_removal` records changes to the answer or its qualification. If one source supplies several premises, testing the loss of that source requires removing them together. A step in a displayed proof may be dispensable when another path exists. Multiple jointly necessary deletions can escape this check. This intervention concerns the supplied rules and conveys no causal claim about the world.

## Geometry and motion

Pass `locate` a JSON object containing `from`, `to` and a list named `edges`. Each point is a case-sensitive string. Positions and velocities share a fixed Cartesian frame, with east positive x and north positive y. Every directed edge states how to get from its first position to its second. Use one of the following two forms.

```json
{"from":"pier","to":"boat","delta":["1/3",2],"unit":"m"}
```

```json
{"from":"boat","to":"buoy","velocity":[18,0],"unit":"km/h","duration":"0.5","time_unit":"min"}
```

| Quantity | Units |
| --- | --- |
| Displacement | `mm`, `cm`, `m`, `km` |
| Constant velocity | `cm/s`, `m/s`, `km/h` |
| Elapsed time | `s`, `min`, `h` |

Use integers or quoted fractions or decimals of at most 64 characters. Floats, scientific notation, missing units, negative durations and extra fields are rejected. A motion edge means displacement equals velocity times elapsed time. Nodes represent positions or events. Use distinct names for the same object at different times. Time synchronization, acceleration, forces, measurement noise and moving frames are outside this model.

The solver assigns the source a local origin. It checks all edges in the queried components by substitution, including redundant edges. Exact strings in `delta_m` and `squared_distance_m2` avoid rounding. Direction gives the signs of the two components, with `O` for zero displacement. There is no angular threshold. A signed step of `-2` traverses edge two in reverse.

- Two consistent, disconnected query components yield `Unknown`. Each could be translated independently.
- Inconsistent paths in either queried component yield `Conflict`, with two signed paths from the same origin to the same point. `residual_m` is the first displacement minus the second.
- A conflict in an unrelated component has no bearing on this answer. Malformed edges anywhere fail input validation.

## Running several questions

```sh
python -m geometric_reasoner batch < examples/requests.jsonl
```

Each line is an independent JSON object, either a position task or an object with `prompt` and optional `policy` and `investigate` fields. The batch process writes one JSON object per line. A malformed request produces `Unsupported` and processing continues. The final exit status is 2 if any request failed. Single requests fail with a diagnostic. The Python API raises `ValueError` for unsupported input.

## Model and verifier

The parser grounds rules at the people in the query. Each node enters the agenda at most once. Each premise slot sends one message. For a rule of arity $k$ with $n$ active slots, the fitted gate tests $2n-2k+1>0$. The trainer searches integer triples in $[-4,4]^3$ for a minimum absolute sum at unit signed margin and breaks ties lexicographically. Facts are seeds. Both input slots are required for a join.

The verifier first checks that every derived node has an allowed justification whose parents were already known. Then it checks that every applicable rule has fired or its conclusion is already present. This rules out both unsupported cycles and missing deductions. The agenda and verification take linear time in the grounded program size under ordinary hash-table assumptions. To check for an independent proof, the solver removes both signs of every disputed claim and all strict-order edges that belong to a cycle, then computes the closure once more. A claim survives exactly when some finite proof avoids those disputes. A search for strongly connected components identifies the cyclic order edges. These graph passes visit a linear number of nodes and rule slots regardless of the number of proof paths. Rendering the witnesses adds work per reported dispute, including a reverse-path search for each disputed order edge shown. Investigation repeats the calculation per withheld premise.

The trainer also fits a two-output linear map by exact least squares on all four-component vectors in $\{-1,0,1\}^4$. The recovered map is $(x,y,u,v)\mapsto(x+u,y+v)$. Coordinates are stored as rational numbers. Graph traversal is linear in visited edges and vertices, with arithmetic costs depending on number size.

[Lean statements](../formal/Local.lean) prove the gate condition, the least-closure criterion, the coordinate map, translation invariance, signed path sums, the conflict witness and independent shifts across a disconnected cut. These proofs assume the input rules or edges. They do not certify the English parser, label policies, compiled Python or the evaluation data.
