# Experiment records and reviews

Map these fields to the project's existing ledger when available. Append the declaration, including the prediction, before implementation and link subsequent entries to the same experiment ID. Give related attempts the same problem ID so later sessions can see what was tried, predicted, and observed for that problem. Use exact immutable revisions and evidence links in real records. Mark unavailable actuals as unknown.

For long or shared runs, see [experiment continuity](continuity.md) for retrieval, checkpoint and handoff records, and the optional preflight contract.

```yaml
id: "rsi-007"
problem: "parse-latency"
time: "<timestamp>"
component: "report parser"
class: "mandatory | optional"
observation: "<finding and approved evidence links>"
baseline: "<immutable revision>"
hypothesis: "Buffer reuse reduces median parse time by at least 10%."
prediction: "median -10% or better; no check changes status"
reused_evidence: "<ledger IDs and why their context matches, or none>"
evaluation:
  evaluator: "<immutable revision>"
  context: "<host, toolchain, dependency lock, hardware, model if relevant>"
  method: "<commands, environment, fixture revision, warmups, repetitions>"
  threshold: "median improves by at least 10%"
  noise: "baseline batch medians vary by at most 3%"
  nonregression: "identical output, checks passing reliably on baseline stay passing, p95 rises at most 3%"
  holdout: "<check or fixture not used while iterating, or none>"
  constraints: "<applicable constitution gates>"
budget: "90 minutes, zero external spend"
candidate: "<immutable revision or pending>"
author: "<owner>"
measures: "<actual baseline and candidate values and sample counts>"
tests: "<exact commands and baseline and candidate results>"
check_changes: "fixed: <ids>; newly broken: <ids>; still failing: <ids>"
prediction_result: "matched | partly matched | missed, with specifics"
skips: "<checks and reasons, or none>"
uncertainty: "<observed variation and verification limits>"
complexity: "<code, dependency, configuration, and runtime cost added or removed>"
review: "<reviewer, candidate revision, and evidence>"
actual_cost: "<observed cost or unknown>"
actual_time: "<observed effort or unknown>"
disposition: "accepted | rejected | inconclusive | blocked"
lesson: "<evidence-backed takeaway and the conditions it held under, or none>"
next_action: "<bounded step, decision needed, or exit>"
```

## Hypothetical decisions

All candidates use the same accepted synthetic baseline and the criteria above. Baseline median is 40 ms, p95 is 55 ms, and batch medians vary by 2%.

| Case | Evidence | Disposition |
| --- | --- | --- |
| Faster parser drops an empty field | Median falls to 31 ms and the output-equivalence check is newly broken. | Rejected. Preserve the comparison and keep the accepted baseline. |
| Buffer reuse preserves output | Equal warmups and 30 measured runs per revision. Median falls to 35 ms and p95 to 51 ms. Outputs match, all 82 tests pass on both revisions, and applicable gates and required exact-revision review pass. | Accepted. Verify ancestry and advance the local baseline. |
| A proposed check needs a production export | Current authorization covers synthetic fixtures only. | Blocked for that check. Record the approval needed and continue independent authorized work. |
| Tuned candidate special-cases the fixture | Median falls to 30 ms on the tuning fixture, but the diff branches on the fixture's file name and the held-out fixture shows no gain. | Rejected before acceptance review. Record the path so it is not retried; no lesson beyond the record. |
| An unrelated test already fails | Buffer reuse meets the threshold. One locale test fails on both revisions and is not a gate for this change; every check passing on the baseline still passes. | Accepted. Record the locale failure as an existing defect with its own entry instead of rejecting the candidate. If that test were an applicable security gate, the decision would be blocked and the defect queued as mandatory. |
| Earlier evidence from a different context | A prior entry under the same problem measured a similar change before a dependency upgrade. | Use it to rank the idea only. Rerun both revisions under the current lock before deciding. |

## Pilot and process review

- **Pilot.** After about three completed measurable optional experiments, report actual before/after results, sample counts, attempts and counts by disposition, newly broken checks caught, prediction accuracy, skips, uncertainty, and experiment and coordination overhead. If stopping before the pilot target, report the shortfall. Recommend continuing, modifying, or stopping based on observed value and cost.
- **Process review.** Around every five completed experiments, compare gains and verified fixes against effort, added complexity, repeated blockers, and measurement reliability. Propose a reversible trial with a success criterion and a rollback point. Get separate authorization for changes to evaluators, governance, permissions, or scheduling.
