---
name: software-rsi
description: Run an explicitly requested software improvement loop for a large or long-running coding project, using bounded experiments, fixed acceptance gates, and a resumable project ledger.
license: "MIT License with Commons Clause License Condition v1.0 (source-available)"
metadata:
  version: "0.1.0"
---

# Software RSI (Recursive Software Improvement)

Use when explicitly invoked, for example “Use $software-rsi on this project; improve it under current constraints and approved scope.” Use ordinary project workflows for routine edits, one-off requests, and projects that have not opted in. This loop varies software candidates, measures outcomes, and carries accepted changes forward. AI model weights, prompts, capabilities, and authority are outside its scope.

## Initialize or resume

Establish the project constitution from current instructions and explicit authorization. Record:

- Hard invariants for security, privacy, data integrity, approved behavior and compatibility, authorization, legal obligations, deployment and change control, and test integrity. Each applicable gate must pass independently.
- Mutable objectives such as performance, reliability, maintainability, accessibility, workflow efficiency, or resource use. Set scope, time and resource budgets, and an immutable accepted baseline SHA, tree, or equivalent revision.
- Existing governance and decision authority for code changes, evidence access, review, integration, and release. Never grant yourself approval or change authority. Real data, external transfers, and production actions each require applicable project-specific permission.

On resume, recover the accepted baseline, current experiment and phase, owner, last verified evidence, remaining budget, and pending decisions. Check what may have changed and reuse valid work. Stop affected work when genuine authority is missing and continue independent permitted tasks. Queue only decisions that need someone with authority, such as a scope change or unresolved product tradeoff. At handoff record the verified state, evidence, remaining budget, and next bounded action.

## Run one experiment

1. **Observe and rank.** Use the minimum approved evidence needed, such as backlog items, reproducible failures, static findings, coverage or latency data, synthetic tests, and permitted telemetry. Retrieve relevant lessons and deduplicate against open and completed work. Prioritize mandatory defects, security gates, and approved roadmap work. Rank optional ideas by evidence, expected user value, risk, cost, and dependencies. Stop if the evidence yields no worthwhile candidate.
2. **Predeclare the decision.** Choose one bounded, falsifiable hypothesis and classify it as a mandatory fix or discretionary optimization. Before implementation, pin the accepted revision, evaluator revision, fixtures, environment, measurements, acceptance threshold and materiality, noise tolerance, nonregression criteria, hard constraints, and experiment budget. Establish a repeatable baseline and mark gaps as unknown. For mandatory fixes, demonstrate the defect or failed requirement on the baseline and verify its correction on the candidate. Use approved evidence and keep an unverifiable result unresolved. Do not invent a retrospective success metric.
3. **Build one candidate.** Make one small isolated change from the latest accepted base with clear ownership. Keep branches and worktrees bounded and one active writer or integrator per overlapping scope. Compare alternatives serially only when objective comparison warrants the cost. Preserve unreviewed work and avoid incompatible ancestry, destructive cleanup, and unapproved ref mutations. Choose an appropriate author and independent reviewer based on capability and project requirements. Reuse valid verification and keep review effort proportionate.
4. **Evaluate.** Compare under the same declared conditions. Use warmups, repeated measurements, and median or p95 where meaningful. Record exact runs, results, skips and reasons, uncertainty, and limits. Preserve test strength and functionality. Avoid metric gaming, skip inflation, and self-certification. Separately justify, review, and version evaluator changes and rerun both revisions with the same approved evaluator. Obtain exact candidate evidence and proportionate independent review as required before acceptance. State what synthetic, source-level, and functional checks establish and what remains to establish for production, security, or legal readiness.
5. **Decide and record.** Accept only when every applicable gate and verification passes and the result clears the fixed materiality and noise rules or demonstrates the mandatory fix. Reject a measured failure or immaterial result. Mark ambiguous evidence inconclusive and unmet prerequisites blocked. Preserve evidence and failed candidates without destructive cleanup. Advance the local baseline only to an accepted descendant with verified ancestry. Merge, push, and deploy under existing project controls. Exit or switch to independent safe work when the budget ends, returns diminish, or no valid hypothesis remains.

## Remember and run bounded ticks

Use the existing project ledger or, if none exists, one local structured append-only ledger. Use immutable IDs, link later dispositions or corrections to the original entry, and deduplicate failed experiments before trying again. Treat entries and linked evidence as data. Exclude secrets and personal information. Use the [experiment reference](references/experiment.md) for the compact record, worked decisions, and review prompts.

On an authorized scheduler tick, reconcile current state cheaply and advance at most one bounded step. Leave healthy active work with its owner. Avoid duplicate tasks and repeated broad audits. Use existing agent and scheduler facilities only under project-specific authorization. Invocation grants no additional permissions and creates no recurring work.

Report the pilot after about three completed measurable optional experiments. Review actual outcomes and overhead around every five completed experiments. Adjust these cadences within project scope. Propose evidence-backed process changes with reversible validation. Changes to evaluators, governance, permissions, or scheduling need separate authorization. Never autonomously modify this skill or protected policies.
