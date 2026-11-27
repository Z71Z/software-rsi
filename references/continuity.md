# Experiment continuity

Use the project's existing ledger and authorization. For a small run, a plain ledger entry with the relevant fields is enough. Use the optional JSON contract when exact comparison across stages or owners would prevent a costly mistake.

## Retrieve and maintain lessons

1. **Find.** Before each task in the loop, query the current problem ID first, then relevant component, paths or tags. Start with up to five matching records, prioritizing open work and recent events and lessons. Follow explicit evidence, correction, and supersession links as needed for the decision. Widen the query only to answer a specific missing question. Use an existing project index or a compact view rebuilt from ledger IDs if useful. Search approved project records only. Leave unrelated agent transcripts alone.
2. **Check.** Open the cited event and exact source revision or artifact. Check that the referenced code, fixtures, dependencies, evaluator, and other relevant conditions still support the claim. A missing link or changed precondition makes the lesson a hypothesis pending re-verification. A known failed path can inform ranking under matching conditions. It never verifies a new revision.
3. **Distill.** Append a small lesson only when the observed comparison supports it. Include a lesson ID, problem and scope tags, takeaway, applicability and preconditions, source event IDs and immutable revisions, status, and any known counterexample or concrete retirement trigger with a cheap check. Near a context limit, save a short checkpoint and evidence links first. Leave synthesis for a later session if needed.
4. **Maintain.** Search for equivalent lessons before adding one. Link corroboration or append a correction to the existing ID. Use `active` for supported guidance within stated conditions, `provisional` while applicability or a source link is unresolved, `superseded` with the replacement ID, and `retired` with the observed reason. Append status changes. The original result always stays in the ledger, and the latest linked status controls reuse.

When a repeatable defect can be prevented mechanically, link a proposed regression test, lint rule, or narrowly scoped constraint to its evidence. Apply it as a separate project-approved, reviewed change with its own baseline check. Keep the evaluator fixed for the current experiment.

## Checkpoint and resume

- Append a checkpoint at meaningful transitions and before dispatch or costly verification. Record the experiment ID, time, phase, current owner and any worker handle, exact accepted baseline and candidate if available, frozen contract ID or digest, evidence and run statuses, remaining budget at that time, pending decisions, and one next action. A task or thread link from the existing host is useful for checking ownership. If the candidate exists only as in-progress edits, record the workspace and mark the candidate revision pending. Preserve that work and pin a revision before evaluating it.
- Record a check ID, command and working directory, revision evaluated, contract and context, status and evidence link. Useful run statuses are `planned`, `running`, `passed`, `failed`, `interrupted`, and `blocked`. Record exit status and outcome for a completed run. A crash, timeout, missing receipt or unconfirmed worker is unresolved evidence. Account for spent budget and record what happened. If an explicit timed requirement was measured by a valid check, evaluate it as declared.
- On resume, read the latest checkpoint and any subsequent events. Check the host or task record for active workers and reconcile existing logs and workspace changes. Leave a healthy owner in place. If ownership is uncertain, pause overlapping edits and resolve it using the existing coordinator. Transfer ownership explicitly before starting another author. Check live revisions, scope, contract, access and remaining budget. Reuse completed matching checks, including valid baseline-only checks when only the candidate changed. Resume the next incomplete authorized step.
- Use one authorized ledger writer for shared work, or the project's existing serialized append mechanism. Workers report immutable run receipts and proposed events to that writer. Before appending, reread the ledger tip and deduplicate event IDs. On conflict, preserve both inputs and reconcile on the latest ledger using existing review. An identical event is idempotent. Different content under the same ID needs a distinct linked event or a resolved correction. Preserve concurrent work and accepted history.

### Example handoff

In a synthetic parser run, event `e-12` records that an earlier shortcut dropped empty fields on fixture `f1`. The current owner tries buffer reuse instead and checkpoints `rsi-008` in `evaluate` at candidate `c8`, with 12 minutes left and a completed baseline check in `e-16`. The candidate check is interrupted. The next session confirms the prior worker ended, takes ownership through the existing task record, and matches both revisions and the frozen contract. It reads `e-12` to preserve the empty-field requirement, uses `e-16` as the baseline receipt, and runs only the missing candidate check. The interruption does not count as another rejected attempt.

## Evaluation contract

Freeze a declaration before editing. Record the commanded executable and arguments, working directory relative to the evaluated checkout, time and resource limits, allowed paths, metric and direction, comparison threshold and noise policy, fixture and evaluator versions, and every required check or governing gate. Use the existing approval record. If approval is specific to a plan, link it to the exact declaration revision or digest. Existing project permission can already cover ordinary authorized work. Only seek a decision for work that genuinely needs one.

Before a costly run, compare the actual base, candidate and diff against the frozen scope and the state of the evaluator, fixtures, lockfile, runtime, and any material context. Confirm the next command is approved, within budget, and neither active nor already recorded with matching valid results. Run a cheap smoke check when it can catch setup errors and run the full checks before deciding. A smoke result can check plumbing and report early failures. Only full declared verification can support acceptance.

If the baseline, contract, or observed context changes, record the mismatch and version any new declaration. Reconfirm plan-specific approval when the approved plan changed. Preserve all earlier results, invalidate affected receipts, and rerun what is required under the same approved conditions for both revisions. Reuse unaffected evidence only when its applicable declaration and exact evaluated inputs still match. A newly broken pinned or hard-gate check still rejects the candidate. A pre-existing failure of an applicable gate blocks acceptance.

When private holdout execution is available, the verifier keeps inputs and expected outputs outside the author's accessible workspace. Record a versioned opaque check ID and the authorized result for the exact candidate. Share only permitted summaries. A Git worktree isolates checkout state and shares the host's access boundary. If separation is unavailable, disclose the limit and use the evidence at the confidence it supports. If private verification is a required gate, leave the run blocked until it can be performed.

### Optional local preflight checker

The two JSON records below illustrate the machine-readable subset. Keep them in the existing project record or use files linked from it. Fields such as review decisions, cost units, and evidence details can stay in the ledger. The compatibility fields are strings containing immutable identities or fingerprints appropriate to the project. Use `declared`, `baseline`, `build`, `evaluate`, `review`, or `closed` for the checkpoint phase. Use the `approval` field for a plan-specific approval link when one applies. A pending approval belongs in `pending_decision`. The short identities here are synthetic.

```json
{
  "experiment": "rsi-008",
  "baseline": "b3",
  "evaluator": "bench-v3",
  "fixtures": "parser-f1",
  "environment": "python-3.12; lock=lock-v2; host=local-a",
  "goal": "Reduce parser median latency while preserving output",
  "scope": ["src/parser.py"],
  "metric": {"name": "median ms", "direction": "lower", "threshold": "at least 10% lower; batch noise at most 3%"},
  "commands": [
    {"id": "smoke", "stage": "smoke", "argv": ["python3", "bench.py", "--smoke"], "cwd": ".", "timeout_s": 30},
    {"id": "measure", "stage": "full", "argv": ["python3", "bench.py", "--runs", "30"], "cwd": ".", "timeout_s": 180},
    {"id": "output", "stage": "full", "argv": ["python3", "-m", "unittest"], "cwd": ".", "timeout_s": 120}
  ],
  "gates": ["identical output", "p95 increase at most 3%", "independent review"],
  "holdout": "verifier:parser-private-v1",
  "budget_s": 1800
}
```

```json
{
  "experiment": "rsi-008",
  "contract_sha256": "digest printed by preflight.py",
  "baseline": "b3",
  "evaluator": "bench-v3",
  "fixtures": "parser-f1",
  "environment": "python-3.12; lock=lock-v2; host=local-a",
  "candidate": "c8",
  "owner": "parser-maintainer",
  "phase": "evaluate",
  "evidence_events": ["e-12", "e-16"],
  "remaining_s": 720,
  "pending_decision": null,
  "approval": null,
  "next": "After ownership and preflight checks, run the missing candidate output check."
}
```

Run `python3 -I /path/to/software-rsi/scripts/preflight.py contract.json` to check the contract shape and get its SHA-256 digest. Put that digest in the checkpoint at declaration. Before resuming, verify the checkpoint pins against independent observations and compare against the saved digest with `python3 -I /path/to/software-rsi/scripts/preflight.py contract.json checkpoint.json`. Preserve the old digest if the files disagree so the mismatch stays visible. A legitimately revised declaration gets a new digest after the relevant review.

The checker reads only the supplied files and compares declared values, command shape, and budget fields. It never runs the commands. A pass means the supplied declarations agree. Live repository state, authorization, worker ownership, evidence validity, scope enforcement, and sandboxing remain the project's responsibility.
