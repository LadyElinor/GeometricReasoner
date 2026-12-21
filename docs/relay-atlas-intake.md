# Relay Evidence Atlas: dated consequential-decision intake (v1)

This is an opt-in, **review-only sidecar** format for a single decision/case and
a selected review cutoff. It does not import or alter the underlying archive,
deduplicate original documents, adjudicate identities, or validate a historical
accusation. The 44,520 GEC/DHS/USAID records have not been run through it.

Run from the checkout:

```sh
python -m geometric_reasoner review-evidence examples/decision-ancestry.json
```

## Packet contract

Use the existing `claims`, `reports`, `receipt`, and `decision` fields plus
`ancestry`. The latter has exactly three keys: `through` (ISO calendar date),
`evidence` (list of dated lineage declarations), and `control` (separate list
of institutional-control declarations). Include an empty list when the axis
has no research. The cutoff is **reviewer knowledge time**, not document event
time or a finding about what a decision-maker knew.

Each report has `claim`, `origin` (exact ancestry subject ID, not necessarily an
original witness), `position` (`supports` or `opposes`), `locator` (precise page,
span, message ID or comparable stable pointer), and `admitted` (date when the
report was available to this review, or null). Rows admitted after the cutoff
or with unknown admission are excluded from that snapshot; the result records
only exclusion counts, not their hidden stances or locators.
For Atlas intake also provide `source_ref`:

```json
{"record_id":"atlas:opaque-record-version-id","sha256":"0000000000000000000000000000000000000000000000000000000000000000"}
```

This value is a synthetic placeholder; use the SHA-256 of the exact archived
source bytes and the immutable archive record/version ID in real sidecars.
The checker validates reference shape, not hash authenticity; verify the digest
against the archived bytes before admitting a report. Keep the original and
sidecar in separate locations. Use separate claim-scoped subject IDs for
distinct observations in a single document if their sources differ. Do not
infer a match from a name, identical text, institutional affiliation, or a hash
alone. A hash identifies bytes, not epistemic independence.

Each ancestry declaration has exactly the following fields:

| Field | Meaning |
| --- | --- |
| id | Opaque subject or intermediate node ID, unique within the relevant axis |
| admitted | Date the specific ancestry declaration was available, not when its underlying event occurred |
| parents | Exact IDs of declared dependencies; empty for a known terminal root |
| root | Exact declared terminal evidence-origin or control-origin label, or null |
| complete | Whether the curator claims this node's ancestry is complete; default operational practice is false until documented |
| basis | Stable source locator for this specific lineage declaration; retain source version and page/span |

A declared root cannot also have parents. Omit unknown parents or explicitly
reference an unknown node, mark incomplete, and document the limitation in
the basis. A record missing at the cutoff never leaks its future parents,
root or basis. A known reference to that record ID may still be withdrawn as
a node. Missing, incomplete, rootless and cyclic declarations remain unresolved.
A day-level cutoff is not a within-day chronology. For two revisions of an
ancestry declaration, retain both source versions and build explicitly versioned
case snapshots; the checker rejects duplicate IDs instead of selecting a winner.

## Reading the result

- `origins` and `declared_origin_count` are counts of exact visible declaration
  labels (legacy callers retain the former result). They are not counts of
  witnesses, true claims, independent corroborations or effective sample sizes.
- `ancestry.evidence` and `ancestry.control` expose each subject's dated trace
  (roots, unresolved reasons, bases and reached node IDs), known root count,
  per-stance root sets, and the root-to-origin mapping for shared roots.
  Shared roots can coexist with unresolved branches. Distinct known roots
  are not a lower bound on independent sources. A common controller is a risk
  to investigate, not evidence that the controller directed a specific act.
- `without` preserves direct-only legacy diagnostics. Use
  `ancestry.withdrawals.evidence_node` and `evidence_root` for propagation.
  Node IDs and terminal root labels are separate namespaces; identical spellings
  are not merged. Withdrawing a known parent or root removes all dependent
  reports for that claim, in both positions. If a report combines several known
  inputs, withdrawal of any input excludes the whole report as a conservative
  sensitivity test; split a report by claim-scoped observation only when its
  underlying basis permits that distinction.
- Withdrawal is not correction, deletion, or another adjudication. The baseline
  continues to show every admitted report, its stance and locator, even when
  a shared root produces conflicting reports. A surviving report with unknown
  ancestry remains flagged; survival never establishes independence.
- `timing` retains the existing single receipt/decision interval comparison.
  The date cutoff filters reviewer evidence, not the actor's delivery clock.
  Choose the same clock for both intervals; unknown/overlapping intervals
  remain unresolved. Prior opportunity alone cannot establish consideration
  or causal influence. Represent causal influence as its own claim with basis.
- `independence_established` is always false in this checker: external evidence
  and human review are necessary. No source weighting, proof, authorization,
  identity merge or Atlas finding is changed.

## Intake sequence for a corpus review

1. Freeze the archive manifest and exact version IDs; retain digests and locators.
2. Select a specific consequential decision, claim and review cutoff; retain
   objections on equal terms. Separate documentary occurrence of testimony from
   its underlying event.
3. Propose dated, source-linked dependency declarations: forwards, quotations,
   shared source reports, records of independent observations and control
   chains. Do not infer shared lineage merely from similarity.
4. Run the checker on a sidecar; compare early and later snapshots, the
   evidence/control traces, and propagated withdrawals. Review missing branches
   and possible conflicting provenance before using any corroboration label.
5. Attach the packet, checker commit, cutoff, result digest and curator
   notes to the Atlas review ledger. Corrections create a new sidecar/version.
   Preserve original records and previous results. Do not publish sensitive
   locators or identities without separate review.

The implementation reuses an indexed, iterative ancestry walk and caches traces
by exact subject for each axis within a packet. It does not enumerate all
report pairs. Large-case output can still grow with lineage reachability and
withdrawal diagnostics; partition the corpus by decision and proposition rather
than treating all 44,520 archive entries as one case. Synthetic tests do not
measure corpus-wide accuracy, throughput, or causal attribution.
