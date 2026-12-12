# GeometricReasoner evaluation protocol, version 1

This plan precedes the first implementation and the fresh evaluation. The task is to answer questions about explicit paths in a small controlled language. The earlier MiniBench inspection motivated the design. Known items count as regression tests.

## Model and boundaries

Parse one input at a time into typed facts and directed rules. Fit a shared integer threshold unit on the exhaustive active-premise counts for unary and binary deductions. Use the learned unit recurrently to pass evidence until saturation. Fit a linear displacement update on exact synthetic coordinates. Keep both sets of weights small enough to inspect. Use separate exact checks, state the policy for missing or conflicting evidence, and return the supporting premises. No external checkpoint, test answers or archived examples enter fitting. No search over random restarts. Every legal local activation pattern must match the reference before a checkpoint may run.

The physical domain is a fixed Cartesian frame, exact relative positions, and constant-velocity displacements with declared units. Check length and time dimensions, reverse edges and cycle sums. Separate inconsistency from underdetermination. No general language or empirical physical claims.

## Tests and decision rule

- **Known comparisons.** Score the earlier 240 targeted pairs and 32 one-word follow-ups separately from the frozen 3,000 MiniBench flips. Compare with the recorded Sophontic Phase 4b results. The evaluation-only MiniBench files remain upstream. Use an explicit compatibility policy for that benchmark.
- **Fresh logic comparison.** Generate 32 pairs each for branch rewiring, membership changes, interior order comparisons and irrelevant changes. Include new names, shuffled premises, balanced query direction or polarity, and independent goal labels from the construction. Evaluate each side in isolation. Compare the graph model, a prompt-only shortcut and the released Phase 4b step-1000 checkpoint on the same items. No tuning on fresh outcomes. Report every condition, omissions, abstentions and failures. A strict pair requires both answers correct. Count unknown, conflict, unsupported input or an invalid output as incorrect on these determinate tasks. Primary metric is total strict successes across all 128 pairs. Claim improvement on this set only if the model beats Phase 4b on that metric. Keep counts of paired wins and losses.
- **Fresh geometry check.** Generate 32 cases each for consistent relative displacements, inconsistent redundant constraints, disconnected queries and constant-velocity motion. Compare against independent constructed coordinates or known contradictions. Evaluate all 128, including required abstentions. This is a separate capability test without a language-model baseline.
- **Structural checks.** Exercise premise reordering, distractors, cycles, contradictions, missing evidence, negation, competing branches, translations, reversals, mixed units and malformed inputs. Compare against an independent reference on a bounded exhaustive family.

Freeze code and weights in git before opening the final seed. Its SHA-256 commitment over the ASCII hexadecimal seed without a newline is `25e4051d72cba5270ce35416b7c606902aebcbfe01c2282c62461b856e80308d`. Publish the seed, model digest, commands and outcomes with results. This is a self-administered prospective check. The test design is known and a single generated pool cannot establish generalization to arbitrary language. If a scoring or implementation defect is found after seeing outcomes, preserve the first result and label subsequent changes.

## Reference points

- [J. D. Michels, Geometric Reasoner, MiniBench release](https://github.com/SophonticAI/Geometric-Reasoner-124M/tree/df9caf53b5a0f43f6fa61e9fd96b1a74fd497b60)
- [QSD, completeness relative to named rival procedures](https://github.com/SophonticAI/Quantitative-Symbolic-Dynamics/blob/97bbd423779f41859f4a05fd47658cad5cb86269/lean/QSD/EpochI.lean#L507-L568)
