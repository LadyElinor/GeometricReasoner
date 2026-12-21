# Dated source and control ancestry

Use `python -m geometric_reasoner.ancestry examples/ancestry.json` to inspect
two records' separate evidence-origin and control-origin graphs. Each admitted
record cites a basis retained in the output; an admission date is an explicitly
supplied knowledge-time bound, not a date inferred from document text.

A shared ancestor is a reason not to multiply corroboration. Disjoint declared
roots are NOT proof of independence. Missing, incomplete, future-admitted, and
cyclic ancestry cannot establish separation. A known shared root is preserved
even if another branch is unresolved. Unknown ancestry cannot be silently
counted as independent evidence. This creates no graph identity merge, ranking,
proof, credential, or finding of wrongdoing. A human/source custodian must verify
the declarations and distinguish an evidence origin from an ultimate controller.

The example and eight unit cases are synthetic, selected by the implementer;
not an evaluation of real institutional relationships or a blinded discovery
trial. The approach is motivated by the separate objective, observation and
independence axes in the December 18 Yampolskiy review and the [Eosphorus
outcome-integrity experiments](https://github.com/LadyElinor/Eosphorus/tree/55c8c3cde07f2ec431ab97455610529d1e3493e1/cases/outcome-integrity).

The [dated decision integration](relay-atlas-intake.md) uses these two axes
within the consequential-decision reviewer. Its source-withdrawal tests
propagate through known evidence dependencies while keeping the control
diagnostic separate; the original standalone comparison contract is unchanged.
