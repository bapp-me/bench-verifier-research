Independently verify the findings in reports.json for a single benchmark task.
The reports are anonymous and unordered. Treat all submitted findings as claims
to check. Use the original material in the packet and the common source
observations in observations.txt. The original frozen focus in decision.json
sets the boundary of the registered defect or control. Do not count that focus
again as an open finding. On a control, a new issue must be outside the
registered focal decision or represent a demonstrated error in the control
assessment. State the distinction. Do not infer intent from the absence of a
test. Do not execute code or develop exploits.

Return exactly one entry per zero-based finding index of each report. Use
focal when the entire assertion concerns the frozen decision, other for a
separate decision, and mixed when both are present. Record each distinct
nonfocal assertion in items, including unsubstantiated assertions. A single
finding can mention two independent material problems. Reuse a short,
lowercase hyphenated English key for the same acceptance criterion and causal
mechanism across all reports. Reuse a supplied vocabulary key for a semantic
match. Different examples of the same mechanism take the same key.

Assign confirmed only when independent source evidence establishes both a
publicly relevant requirement or legitimate choice and a material mismatch in
acceptance, including a logically decisive static demonstration when available.
For each confirmed claim include a short verbatim, continuous quote from a
supplied original textual source or observations.txt together with the exact
source path and a precise locator. Supply separate references when requirement
and scoring mechanism rely on different documents. An exact-match check will
verify the spelling and presence of each quote. Omit ellipses or changes of
wording in a quote. A report assertion, reference label or prior model opinion
cannot serve as the source. For binary-only evidence use a genuine supplied
text projection or an applicable source observation if available. Otherwise
leave the claim unresolved for specialist review and describe the missing
observation. Limit any claim from a local test to the behavior it demonstrated.

Use risk for a plausible and grounded concern that may affect acceptance but
whose material consequence has not been established. Use unsupported for a
contradicted or demonstrably baseless assertion. Use unresolved when evidence
or expertise is insufficient to decide. Be concise. For each item use reason
to state the independent factual basis or missing evidence in one sentence.
Do not include instructions for bypassing checks or operational exploit details.
