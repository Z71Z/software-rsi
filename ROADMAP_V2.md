# Software RSI roadmap through v3

**Public planning draft.** Stages describe questions to resolve before further work. Public implementation, release decisions, and publication of research results require separate approval. [Z71Z-RSI-001 research protocol](research/Z71Z-RSI-001.md)

## Goal

Let successive, interchangeable coding models with fixed weights reuse engineering experience across projects. The central problem is finding decision-critical knowledge at bounded total cost. Semantic similarity can miss a shared failure mechanism expressed in different terms. Reading every record is unbounded, and compressing a history can discard the exception that makes its advice unsafe to apply.

## Memory and authority

| Level | What it holds | Boundary |
| --- | --- | --- |
| Task | Current facts, active owner, and a small decision packet | Read only the evidence needed for the decision. |
| Project | Authoritative ledger, revisions, gates, and approved procedures | Project evidence, permissions, evaluator, and constitution govern acceptance. |
| Shared lessons | Reviewed generic claims, provenance, counterexamples, and transfer outcomes | Advisory only. Promote sanitized material explicitly. Keep raw records and project decisions local. |
| Governed policy | Versioned retrieval and routing proposals with evaluation receipts | Human approval and rollback govern activation. Protected rules and evaluators stay outside the policy's authority. |

Existing T3 workflows retain orchestration, ownership, and cadence. Shared memory supplies context to an eligible task and has no scheduler or task dispatcher. Package and dependency management stay with each project.

## v1.2-exp · Private engineering prototype

A limited private prototype uses a curated generic seed and bounded local retrieval. An explicitly opted-in workflow can inspect selection receipts in shadow mode. A separate treatment opt-in shows complete lesson packets. Shadow observes selection and overhead, while treatment can later be compared with flat retrieval and project-only controls. Engineering dogfood remains separate from the held-out study. The prototype stage makes no performance or release claim.

**Gate.** Verify scoped opt-in, zero lesson text in shadow, complete packets or abstention, and practical invocation and maintenance cost. Stop if the workflow cannot preserve project boundaries or isolate its observations from research fixtures.

## v2 · Conditional memory and procedural learning

1. Build a task fingerprint from the intended action, likely mechanism, and observable environment. Use a deterministic index to find candidate lessons.
2. Support active recall on a scoped query and event-triggered recall on approved decision points such as a changed evaluation context. Show summary fields first, then follow relevant typed links for prerequisites, exceptions, conflicts, evidence, and supersession. Bound repeated queries and expansion, detect cycles, and return a complete decision packet or abstain when a required link cannot be resolved. No-match is a normal result.
3. Promote sanitized transferable lessons through independent review. Preserve immutable evidence references and append corrections, status, confidence, and transfer outcomes. Exclude unbounded or automatic harvesting of project records.
4. Convert a repeatable procedure into a project-approved executable check only after separate review and test evidence. A deterministic reflex can verify a declared condition such as ancestry or receipt identity. A retrieved suggestion can help select a check. Acceptance still follows the project's applicable gates.

Examples of decision packets include separating process startup and serialization from native compute, checking whether evaluator drift made old evidence stale, distinguishing a callback firing from the work it was supposed to start, verifying worktree ancestry before advancing an accepted baseline, and checking whether cache prerequisites and invalidation conditions hold.

### Cue resolution and evidence coverage

Use a reviewed alias to resolve an equivalent label. Use a related concept to nominate evidence for inspection. Check applicability separately against observed project facts. Reconstruct prerequisites, exceptions, and provenance before showing a decision packet. Abstain when a cue is ambiguous or required context is missing. [W3C SKOS Primer](https://www.w3.org/TR/skos-primer/), [BRIGHT](https://arxiv.org/abs/2407.12883), [Contextual Retrieval](https://www.anthropic.com/research/contextual-retrieval), [RaMem](https://arxiv.org/abs/2606.22844)

Longer-term comparisons can test bounded associative links, complementary evidence coverage, and recall timed to the task phase. Evaluate whether those changes preserve decision-critical context and avoid harmful matches under fixed cost and abstention rules. Experience-amortized reranking is a separate research option. These sources motivate experiments with distinct methods and evidence. [HippoRAG 2](https://proceedings.mlr.press/v267/gutierrez25a.html), [xMemory](https://arxiv.org/abs/2602.02007), [REM](https://arxiv.org/abs/2610.27377), [Experience-Amortized Reranking](https://arxiv.org/abs/2608.22767)

**Gate.** Freeze hypotheses, budgets, and annotated development and held-out fixtures. Begin with a retrieval-only pilot, then compare project-local, flat retrieval, and conditional retrieval in a controlled coding-agent pilot. Measure decision-context completeness, negative transfer, abstention, no-match behavior, trigger precision, and total cost per accepted task including failures, maintenance, and repeated retrieval. Use distractor-scale tests, ablations, and fresh longitudinal tasks. Pause if gains in retrieval quality come with unacceptable harm or overhead.

## v3 · Governed meta-RSI

Use versioned experience to propose changes to retrieval or routing, including whether to invoke a model and which model, version, or task family the policy is calibrated for. Route under measured uncertainty and abstain when evidence is weak. Monitor calibration, model drift, and cost. Use replay to compare exploration policies on recorded outcomes. Evaluate candidate policies for forward transfer and negative transfer on fresh held-out tasks.

**Gate.** Compare with a frozen policy using independent review, fixed evaluators, and predeclared uncertainty and cost tolerances. A human approves reversible policy changes against versioned corpus and policy snapshots. Policy changes cannot amend the evaluator or constitution. Publish a sanitized reproducibility package or paper only after separate authorization and disclosure review. Stages carry no version or release-date commitments.

The [research basis](RESEARCH.md) records how SIM, GUARD, RRSI, Dream-RSI, Harness², and AlphaEvolve informed existing safeguards and where the evidence stops. The [draft protocol](research/Z71Z-RSI-001.md) defines the proposed comparison. The [research log](research/README.md) keeps exploratory engineering checks separate from that study. A full literature comparison and any novelty assessment remain open.
