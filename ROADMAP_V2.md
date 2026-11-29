# Software RSI v2 roadmap

**November 29, 2026 · Public planning draft.** Implementation, experiments, and publication of research results require a later explicit founder go-ahead. [Z71Z-RSI-001 research protocol](research/Z71Z-RSI-001.md)

## Goal

Let successive, interchangeable coding models with fixed weights reuse engineering experience across projects. The central problem is finding decision-critical knowledge at bounded total cost. Semantic similarity can miss a shared failure mechanism expressed in different terms. Reading every record is unbounded, and compressing a history can discard the exception that makes its advice unsafe to apply.

Each project's ledger remains authoritative for its evidence and decisions. Shared memory offers advisory lessons. Package and dependency management, permissions, acceptance, and governance stay with the project. Shared memory has no authority to change the constitution that governs it.

## Proposed design

1. Build a task fingerprint from the intended action, likely mechanism, and observable environment. Use a deterministic index to find candidate lessons.
2. Follow only relevant typed links for prerequisites, exceptions, conflicts, evidence, and supersession. Track visited IDs and cap expansion. Reconstruct a small decision packet with the claim, conditions, limitations, and provenance. If the necessary context exceeds the budget or cannot be verified, abstain and use current project evidence.
3. Promote sanitized, transferable lessons through independent review. Record conditions, counterexamples, confidence and status, and subsequent transfer outcomes. Keep project-specific decisions and raw evidence local. Project rules and tests take precedence over retrieved claims.

Examples of decision packets include separating process startup and serialization from native compute, checking whether evaluator drift made old evidence stale, distinguishing a callback firing from the work it was supposed to start, verifying worktree ancestry before advancing an accepted baseline, and checking whether cache prerequisites and invalidation conditions hold.

## Proposed phases

1. Verify related work and the research gap. Freeze the protocol, comparison arms, measures, and budgets before evaluation.
2. Build independently annotated synthetic fixtures and run a retrieval-only pilot. Check whether complete packets fit the budget before committing to coding-agent runs.
3. Run a controlled coding-agent pilot with frozen tests and isolated sessions.
4. Add controlled distractors and test scale, negative transfer, and the effects of removing filters or typed links.
5. Measure longitudinal accumulation on fresh tasks with reviewed memory updates between rounds.
6. Evaluate higher-order changes to retrieval policy separately. Require independent evaluation and approval, with versioned snapshots for rollback. The constitution and evaluator stay outside the policy's write authority.
7. Prepare a sanitized reproducibility package and a report of positive, null, or negative outcomes. Release the package or a paper only after explicit authorization and review.
