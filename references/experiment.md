# Experiment records and reviews

Map these fields to the project's existing ledger when available. Append the declaration before implementation and link subsequent entries to the same experiment ID. Use exact immutable revisions and evidence links in real records. Mark unavailable actuals as unknown.

```yaml
id: "rsi-007"
time: "<timestamp>"
component: "report parser"
class: "mandatory | optional"
observation: "<finding and approved evidence links>"
baseline: "<immutable revision>"
hypothesis: "Buffer reuse reduces median parse time by at least 10%."
evaluation:
  evaluator: "<immutable revision>"
  method: "<commands, environment, fixture revision, warmups, repetitions>"
  threshold: "median improves by at least 10%"
  noise: "baseline batch medians vary by at most 3%"
  nonregression: "identical output, existing tests pass, p95 rises at most 3%"
  constraints: "<applicable constitution gates>"
budget: "90 minutes, zero external spend"
candidate: "<immutable revision or pending>"
author: "<owner>"
measures: "<actual baseline and candidate values and sample counts>"
tests: "<exact commands and baseline and candidate results>"
skips: "<checks and reasons, or none>"
uncertainty: "<observed variation and verification limits>"
review: "<reviewer, candidate revision, and evidence>"
actual_cost: "<observed cost or unknown>"
actual_time: "<observed effort or unknown>"
disposition: "accepted | rejected | inconclusive | blocked"
lesson: "<transferable evidence-backed takeaway>"
next_action: "<bounded step, decision needed, or exit>"
```

## Hypothetical decisions

Both candidates use the same accepted synthetic baseline and the criteria above. Baseline median is 40 ms, p95 is 55 ms, and batch medians vary by 2%.

| Case | Evidence | Disposition |
| --- | --- | --- |
| Faster parser drops an empty field | Median falls to 31 ms and the output-equivalence test fails. | Rejected. Preserve the comparison and keep the accepted baseline. |
| Buffer reuse preserves output | Equal warmups and 30 measured runs per revision. Median falls to 35 ms and p95 to 51 ms. Outputs match, all 82 tests pass on both revisions, and applicable gates and required exact-revision review pass. | Accepted. Verify ancestry and advance the local baseline. |
| A proposed check needs a production export | Current authorization covers synthetic fixtures only. | Blocked for that check. Record the approval needed and continue independent authorized work. |

## Pilot and process review

- **Pilot.** After about three completed measurable optional experiments, report actual before/after results, sample counts, attempts and counts by disposition, regressions, skips, uncertainty, and experiment and coordination overhead. If stopping before the pilot target, report the shortfall. Recommend continuing, modifying, or stopping based on observed value and cost.
- **Process review.** Around every five completed experiments, compare gains and verified fixes against effort, repeated blockers, and measurement reliability. Propose a reversible trial with a success criterion and a rollback point. Get separate authorization for changes to evaluators, governance, permissions, or scheduling.
