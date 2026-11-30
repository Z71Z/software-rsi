# RSI-R002 · Evaluation protocol and test plan

**Date** · 2026-11-30 · **Status** · Draft for owner review. This protocol is not preregistered and no runs have been made. It refines [Z71Z-RSI-001](Z71Z-RSI-001.md) for single-project measurement and adds the telemetry contract from the [architecture proposal](RSI-R002-architecture.md).

## Questions

- **Q1.** Under a fixed model, budget, and evaluator, does the Software RSI core workflow change the rate of accepted tasks, regressions, or rework relative to the ordinary workflow?
- **Q2.** Does the decision-point memory module, added to the core, change the same outcomes, and at what overhead?
- **Q3.** How often does memory harm a task? This covers negative transfer and invalid applicability, compared with a nomination-only retriever and with no memory.

All three can have null or negative answers, and those answers are reportable.

## Arms

| Arm | Workflow | Memory |
| --- | --- | --- |
| A · Control | The project's ordinary workflow: the same tests and review | None |
| B · RSI core | Software RSI v1.1.0 workflow and event log | None |
| C · Core plus memory | As B | Decision-point adapter in treatment mode |
| C′ · Nomination ablation (optional) | As B | Lexical nomination with the same applicability filter and budget |
| O · Oracle (diagnostic) | As B | The annotated critical evidence, injected. An upper bound, never compared for claims. |

Comparisons: A vs B answers Q1, B vs C answers Q2, and C vs C′ answers Q3. These differ in one factor at a time. Never compare A with C directly to attribute a memory effect.

## Tasks and assignment

- **Task source.** Bounded synthetic engineering tasks in independently constructed repositories under permissive licences. Families: performance under a boundary cost, cache and receipt reuse, evaluator change mid-run, baseline advancement, and plain feature work. Feature work is where memory should abstain. Each task has a frozen evaluator: tests, a benchmark harness, and hard gates. An independent annotator, not the corpus author, writes the critical evidence IDs and harm rubric before any run.
- **Partitions.** A development set (tuning allowed) and a held-out set (frozen before the first held-out run). Held-out solutions never enter the corpus.
- **Assignment.** Run every task under every compared arm (within-task pairing), in a randomized order per task. Use fresh isolated workspaces and sessions per run. Nothing carries over between arms. Fix the seeds where the host allows. Record the model ID and harness version per run. A change of model mid-study ends the block. Analyze such runs separately.
- **Budget equivalence.** The same wall-clock cap, tool permissions, and maximum turns apply in every arm. Memory overhead counts against the treatment arm's budget.

## Metrics (preregister before held-out runs)

**Primary (per task, paired).**

1. Accepted under frozen gates and evaluator: `decision.recorded` final = `accepted`, with no newly broken pinned check.
2. Total model tokens per accepted task, counting failed attempts and retries. Report the ratio as undefined if no task in an arm is accepted. Report it as unknown if the host does not provide tokens. Never estimate.

**Secondary.** First-pass acceptance, rework (attempts − 1), newly broken checks, wall time, recall dispositions by decision point, and evidence precision and recall against the annotated IDs. Also report abstention rate and correct-abstention rate on safe-empty cases, harm events under the rubric, injected bytes, and adapter latency.

**Coverage.** Report numeric, unknown, and missing counts for every usage field beside its estimate.

## Analysis plan

- **Unit.** The task, never the event. Report event counts only as context.
- **Binary outcomes.** Use an exact McNemar test on discordant pairs, the paired difference in proportions, and Wilson 95% intervals per arm.
- **Continuous outcomes** (tokens, time). Report the median paired difference with a paired bootstrap 95% interval, using a fixed seed and 4,000 resamples. Exclude pairs where either value is unknown, and report how many were excluded.
- **Multiplicity.** Two primary outcomes per comparison. Use Holm correction across the three comparisons. Everything else is descriptive.
- **Pilot sizing.** With 20 paired tasks, an exact two-sided McNemar test reaches p < 0.05 only when at least 6 discordant pairs all favor one arm (p = 0.031). The pilot can show only very large effects. Its purpose is estimating discordance and variance. As an approximation using Connor's formula at α = 0.05 and 80% power, detecting a 15-point net difference with 35% discordance needs about 120 pairs. A 10-point difference with 30% discordance needs about 234.
- **Stop rules.** Stop an arm early for harm if its rubric harm rate exceeds the control's by at least 3 events in the first 12 tasks. Stop it for overhead if its median overhead exceeds 20% of the task budget. Stop the study, and report the result, if the pilot shows no direction and the required confirmatory size exceeds the approved budget.

## Threats and controls

| Threat | Control |
| --- | --- |
| Author curates the corpus and labels | An independent annotator writes the held-out labels. The corpus is frozen before held-out runs. |
| Fixture leakage into memory | Hash-check the held-out tasks against the corpus. Exclude held-out solutions. |
| Model or host drift | Record the model ID per run. Analyze by block. A drift event stops pooling. |
| Evaluator gaming | Frozen evaluator, diff review for logic keyed to fixtures, and a held-out check, as already required by v1.1.0 |
| Self-report bias (as in the METR RCT) | Objective timestamps and host token counts only. Self-reported values are labelled `self_report` and excluded from the primary analysis. |
| Prompt injection via recorded text | Notes are digested, not read. Corpus admission is reviewed. Injection probes are included in the fixtures. |

## Telemetry and identity

Every run emits `rsi.event/1` events, as defined in the architecture proposal, carrying a stable `experiment_id`, `task_id`, and `attempt`. Outcomes link through `task_id`, so a separate manual outcome command is not needed. Receipts contain IDs, enums, digests, lengths, and versions only. A report that cannot attach a recall to a task counts that recall as an `unlinked` event and excludes it from task metrics.

## Later private-project pilot (requires separate approval)

1. **Observe only (2–4 weeks).** The coordinator emits `task.declared`, `decision.recorded`, and `usage.reported` with stable IDs, through a side log the coordinator already writes. No recall calls are made and engineering is unaffected. Exit criteria: at least 90% of tasks have a stable ID, and token coverage is reported, including `unknown`.
2. **Baseline protection.** Assign tasks to arms only by a pre-generated randomization list keyed on task ID, balanced by complexity class. Tasks already in flight are excluded. Keep the ordinary workflow (arm A) the default for any task not on the list.
3. **Randomized phase.** Run arms B and C (shadow first, then treatment after review) on the listed tasks only. No automatic installation or scheduling. The coordinator invokes the CLI explicitly and can stop at any time by removing the call.
4. **Privacy.** The pilot log stays in the private project. Only aggregate, sanitized results leave it, after disclosure review.

## Test plan

| Layer | Tests | Status |
| --- | --- | --- |
| Contract | Envelope and payload validation, closed enums, explicit `unknown`, `x_` extensions, timestamp rules | 4 tests in the prototype, passing |
| Log | Idempotent append, conflicting duplicate, locked append, reload | 1 test, passing |
| Projection | Event-level vs task-level counts, first pass, rework, newly broken, usage aggregation, arm switch rejected, coverage | 3 tests, passing |
| Adapter | Every fixture case's disposition, task description → `out_of_domain`, note cannot steer or leak | 3 tests, passing |
| Statistics | Wilson, exact McNemar, bootstrap refuses unknown values | 3 tests, passing |
| Harness | No false selection on held-out safe-empty cases | 1 test, passing |
| To add in S1 | Legacy importer reproducing the reconciled receipt counts from a sanitized fixture, upcaster round-trip, concurrent appends from two processes, CLI exit codes, report golden files | Planned |
| To add in S2 | End-to-end synthetic task run with a stub agent, budget enforcement, randomization-list integrity | Planned |
