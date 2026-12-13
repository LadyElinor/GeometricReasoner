# Challenger and the opportunity to escalate

Run `python -m cases.challenger` from the checkout. The JSON contains every run, witness numbers keyed to each run’s premises, unchanged findings after source withdrawals and the change when Boisjoly’s notes enter. Run `python -m unittest tests.test_challenger` for boundary checks.

The [packet](../cases/challenger.json) is a human reading of selected passages. The [replay](../cases/challenger.py) passes signed claims and explicit rules through the open solver. This is an exposed case for testing reasoning. It provides no estimate of automatic extraction accuracy.

## What the records establish

1. [Thiokol's chart, upper section](https://www.nasa.gov/history/rogersrep/v5p940.htm) uses 53 °F as a prior experience boundary for the O-ring. It gives a wait recommendation. That figure is neither an established failure threshold nor a binding NASA rule.
2. [Lovingood’s annotations on that sheet](https://www.nasa.gov/history/rogersrep/v5p940.htm) record the oral reversal. His [attachment key, pp. 942–943](https://ntrs.nasa.gov/api/citations/19860019505/downloads/19860019505.pdf#page=125) distinguishes the contemporary writing from later recollection. These are two voices on one artifact.
3. [Kilminster’s signed chart](https://www.nasa.gov/history/rogersrep/v5p941.htm) recommends proceeding while acknowledging predictive uncertainty. The competing signs of `basis_sufficient` encode whether the evidence justified proceeding below the boundary. They interpret recommendations under a single decision question. The historical recommendations occurred in sequence and both can be true. The model derives `launch_acceptable` from issuance plus that disputed judgment. Its **Conditional** status describes the argument for going. It cannot establish physical safety.
4. [Chapter V](https://www.nasa.gov/history/rogersrep/v1ch5.htm) records McDonald retrieving the fax at Kennedy, continued opposition and the morning meeting. Receipt at that site establishes no senior official’s understanding. [Aldrich, pp. 1019–1020 and 1025–1026](https://www.nasa.gov/history/rogersrep/v5part2.htm) describes his management role, the call and his route to Moore. [Chapter II](https://www.nasa.gov/history/rogersrep/v1ch2.htm) separates the T−9 hold poll from liftoff at 11:38 EST. [Chapter IV, finding 6a](https://www.nasa.gov/history/rogersrep/v1ch4.htm) estimates 28 ± 5 °F at the right aft joint’s cold point. Even 33 °F is below 53 °F. This comparison uses a joint estimate as a proxy, distinct from ambient 36 °F and from direct O-ring thermometry. No later estimate enters the awareness calculation.
5. [Boisjoly’s February 13 recollection](https://www.nasa.gov/history/rogersrep/v4p681.htm) and [typed copy, second sheet](https://www.nasa.gov/history/rogersrep/v4p684.htm) reopen the scope of the internal poll. The selected passages now support a four-manager poll alongside continued engineering objections. Chapter V already reports dissent and quotes Boisjoly. The extra detail comes from the same participant. The order of admission deliberately differs from publication chronology.

## A route that went unused

On January 27, Mulloy and Reinartz reached mission management chair Aldrich around 23:30 EST. Aldrich said the dispute was omitted. He could bring issues to Moore, who had final say when present. The morning review around 09:00 on January 28 gives approximately **570 minutes** from contact to a documented review opportunity. The graph tests organizational access. It grants no unilateral veto to a contractor or to the chair. A route used for other issues might have carried this warning.

The actual intervention duration and last actionable commitment instant are missing. The replay therefore returns **Unknown** for completion in time. For a sensitivity test, pass a timezone-aware hypothetical commit datetime and a nonnegative duration in minutes to `assess(RECORDS, duration, commit=...)`. The clock starts at the observed contact, after awareness. The earlier interval is already spent. Equality counts as fitting. The morning meeting and liftoff are each distinct from the missing cutoff.

The residual is an explicit review policy. Once launch under the disputed condition is supported, preserve the duty to account for the decision and check corrective action. This bounded packet cannot adjudicate subsequent fulfillment or legal liability.

## Withdrawing evidence

| Evidence retained | What survives |
|---|---|
| January charts and annotations alone | Initial objection, oral reversal, signed go and conditional rationale. Written receipt and launch remain unknown. |
| Add Boisjoly, omit packet 4 | Continuing dissent and poll detail also survive. The authority route and outcome lack support. |
| Also retain Aldrich, omit Commission narrative and findings | The authority route and omission on the call survive. The model lacks the review timestamp, fax receipt and cold launch. |
| Full packet | Receipt, poll, launch and the cold condition have separate witnesses. The rationale remains conditional. |
| Remove everything hosted in this Commission archive | No supported findings remain. |

Withdrawal removes records together. The review reuses exhibits and testimony. Counting repeated claims as independent votes would overstate their strength. Unknown means the retained selection cannot answer the question.
