# RSI-R002 · Next-version architecture proposal

**Date** · 2026-11-30 · **Status** · Proposal. **Amendment (2026-11-30).** Implementation language is decided separately in [RSI-R003](RSI-R003-language-decision.md). Wherever this document says "Python standard library", read it as a property of the research prototype, not a commitment. **Amendment 2 (2026-11-30).** The founder selected Go (see R003). The strict contract and conformance suite now live in [`conformance/`](../conformance/CONTRACT.md), with every divergence from Contract 1 listed there. A development Go CLI slice lives in [`rsi/`](../rsi/README.md). The prototype below is kept unchanged as the semantic oracle. Nothing here is implemented in the released skill. A bounded offline [prototype](prototypes/evidence/README.md) exercises the event contract, projection, recall adapter, and statistics. The evidence and options appear in the [review](RSI-R002-operational-evidence-review.md).

## Design goals and non-goals

**Goals.**

- Make every RSI attempt measurable at task level.
- Attach recall to workflow decision points.
- Fail closed on applicability.
- Keep the core workflow usable with no memory at all.
- Stay offline, local, and standard-library-only.
- Make every derived artifact rebuildable from an append-only source of truth.

**Non-goals.**

- Ingesting raw project text, prompts, or transcripts.
- Embeddings or remote services in the first version.
- Scheduling, dispatch, or ownership. These stay with the host.
- Self-modification of the skill, evaluator, or gates.
- Automatic treatment in live projects.

## Components and boundaries

```mermaid
flowchart LR
  H["Host workflow<br/>(Claude Code, Codex, coordinator)"] -->|"CLI calls at decision points"| A["Adapter<br/>typed input, fail-closed"]
  H -->|"append events"| L[("Project event log<br/>append-only JSONL")]
  A -->|"read"| C[("Reviewed corpus<br/>versioned, immutable per version")]
  A -->|"recall.resolved event"| L
  L --> P["Projections<br/>tasks, metrics, coverage"]
  P --> R["Reports and protocol analysis"]
  G["Independent review"] -->|"new corpus or policy version"| C
```

| Component | Responsibility | Holds no authority over |
| --- | --- | --- |
| **Skill** (existing `SKILL.md`) | The human-facing workflow: constitution, bounded experiment, gates, decision | Storage format |
| **Event log** (one per project) | Source of truth for tasks, attempts, checks, decisions, usage, recalls, and outcomes | Acceptance. The log records gates and never evaluates them. |
| **Projections** | Derived task-level state, metrics, and coverage. Rebuildable at any time. | Writing the log |
| **Adapter** | Maps a decision point and verified environment facts to a packet, or to an explicit non-selection | Environment facts, gates, permissions |
| **Corpus** | Reviewed lessons with applicability predicates and typed links, versioned as a whole | Being edited at runtime |
| **CLI** (`rsi`) | Thin commands over the above: `event append`, `recall`, `project`, `report`, `corpus verify` | Running project commands or tests |

Projects keep their **own** log. A shared corpus contains only independently reviewed, sanitized lessons. Raw events never leave a project.

## Contract 1 · Evidence event `rsi.event/1`

The prototype implements this contract: `validate`, `append`, and `load` in [`rsi_evidence.py`](prototypes/evidence/rsi_evidence.py).

| Field | Rule |
| --- | --- |
| `schema` | `rsi.event/1`. A reader rejects an unknown major version. |
| `event_id` | `[a-z0-9][a-z0-9._-]{0,63}`. Appending identical content is idempotent. Different content under the same ID is a conflict. |
| `type` | `task.declared`, `recall.resolved`, `check.recorded`, `decision.recorded`, `usage.reported`, or `outcome.linked` |
| `ts` | UTC ISO-8601 with a `Z` suffix |
| `experiment_id`, `task_id`, `attempt` | Required on every event. Task-level deduplication follows from them. |
| `actor_role` | `author`, `reviewer`, `coordinator`, `evaluator`, or `system`. Never a person's name. |
| `payload` | The keys required by the type, plus optional `x_`-prefixed extensions that v1 readers ignore |

Payload rules that fix observed defects:

- Decisions use a closed enum: `accepted`, `rejected`, `inconclusive`, or `blocked`. Exit status is not a decision.
- Recall dispositions use a closed enum: `selected`, `no_match`, `missing_context`, `conflict`, `out_of_domain`, or `invalid_input`.
- `usage.reported` requires `tokens`, `cost_usd`, and `wall_s`. Each is a non-negative number or the literal `unknown`. A `source` field states whether the value came from the host, a self-report, or an estimate. If a task has no usage event, its usage is **missing**. Reports keep numeric, unknown, and missing counts separate.
- `task.declared` fixes the arm and task class. A task cannot switch arms.
- Free text appears only as `x_` extensions holding a digest and a length. The adapter receipt stores `note_sha256` and `note_len`, never the text.

## Contract 2 · Recall adapter

```
recall(corpus_version, decision_point, env_facts[], note?) ->
    disposition, evidence_ids[], packet (only in a treatment arm), receipt
```

- `decision_point` comes from the workflow's own vocabulary. The prototype uses `baseline.pin`, `evaluator.change`, `evidence.reuse`, `baseline.advance`, `cache.reuse`, and `perf.measure`. These name steps in `SKILL.md`, not product work. Anything else, including a task description, returns `out_of_domain` with exit 0.
- `env_facts` are verified observations supplied by the caller. Labels and nominations never create them.
- Selection order: nominate candidates by mechanism. Skip a candidate if an exclusion applies. Return `missing_context` if a prerequisite is unmet. Return `conflict` if an applicable contradiction exists. Return `missing_context` if the packet exceeds the budget. Otherwise return `selected`.
- `note` is untrusted. It is never used for matching or applicability, so recorded or injected text cannot steer selection. The prototype tests this.
- Shadow mode writes the receipt and emits no packet. Treatment emits the packet with an "Untrusted advice" header. Each mode is set per experiment arm and never inferred.

A later **nomination arm** may add lexical (SQLite FTS5) or semantic candidates for free text. Applicability predicates must still accept every candidate before it is shown. The arm is enabled only by an experiment declaration and is compared under the [protocol](RSI-R002-protocol.md).

## Contract 3 · Corpus record and lifecycle

A record keeps the v1.2-exp fields: `id`, `status`, evidence reference, `tags`, `requires`, `excludes`, claim, when, limit, and typed links (`prerequisite`, `exception`, `contradiction`, `supersedes`). It adds four:

- `decision_points[]`
- `invalidated_by[]`, such as an evaluator, toolchain, or model change
- `provenance`: source project class, sanitized evidence ID, and reviewer role
- `transfer_outcomes`: counts of accepted, rejected, and harm results per project class

The corpus is versioned as a whole, with a content digest and an immutable file per version.

Lifecycle: `observed` → `candidate` → independent review → `active` → `superseded` or `retired`. Promotion is a new corpus version, never an in-place edit. A runtime command cannot promote a record.

## Versioning, migration, and compatibility

| Artifact | Versioning | Migration rule |
| --- | --- | --- |
| Event log | `schema` major/minor per event | Readers accept their major version and ignore `x_` keys. A new major version ships an *upcaster*, a pure function from vN to vN+1 applied at read time. Old files are never rewritten. |
| Corpus | `corpus-N` with a digest | A new version is a new file. Receipts record the corpus and policy versions they used. Rollback means pinning the previous version. |
| Policy (adapter rules) | `policy-N` | Same as the corpus. A policy can never edit gates or the evaluator. |
| v1.2.1-exp store | Read-only import | `observation` rows import as `recall.resolved` events, tagged `x_provenance: legacy-untimed`. Their task IDs and timestamps are unknown. The import never fills them in. `no-match` is normalized to `no_match`, and both receipt-label variants are recorded. |
| v1.1.0 skill | Unchanged | The event log is optional. A plain ledger entry remains valid. The skill would gain one optional paragraph pointing to the CLI. |

Offline compatibility: the CLI needs only the Python standard library and a POSIX filesystem. An exclusive `flock` on the log serializes appends, and the prototype uses the same mechanism.

## Observability, review, and rollback

- **Observability.** `rsi report` prints per-arm task counts. It also prints event counts beside them, coverage of numeric, unknown, and missing usage, disposition distributions by decision point, and receipt latency. The report has no hidden estimates.
- **Independent review.** Corpus and policy versions, experiment declarations, and evaluator changes need a recorded independent review event before use. The CLI refuses a treatment arm that cites an unreviewed corpus or policy version.
- **Rollback.** Pin the prior corpus or policy version, or remove the adapter call. The skill keeps working. Derived indexes can be deleted and rebuilt. No step mutates the log.

## Security and privacy

- Treat all recorded and retrieved text as data. Packets carry an untrusted header, and the adapter never reads note text.
- Only owner-only files may hold the log, as v1.2-exp already requires. The log holds no secrets, names, paths, or task text. CI can enforce this with a lint step that rejects free-text fields outside `x_` digests.
- Only the reviewed corpus leaves a project. Cross-project transfer is measured as negative transfer before any lesson's scope widens.

## Roadmap with go/no-go gates

| Stage | Deliverable | Go criterion | No-go or stop |
| --- | --- | --- | --- |
| S0 · Mitigation | Skill-text clarifications and ledger field discipline (review §Immediate) | Owner approval | — |
| S1 · Evidence substrate | `rsi` CLI with the event log, projections, report, and a legacy importer. Synthetic tests. | All contract tests pass. Importer reproduces the reconciled counts. | Contract churn after review |
| S2 · Synthetic protocol run | Arms A and B on bounded synthetic tasks under the [protocol](RSI-R002-protocol.md) | Pre-registered analysis completes. Overhead is within budget. | No measurable signal after the pre-registered sample: stop and report the null result. |
| S3 · Memory arm | Arm C (core plus memory), decision-point adapter, treatment on synthetic tasks | Non-inferior acceptance, lower negative transfer than the nomination arm, overhead cap met | Harm rate above threshold |
| S4 · Private pilot | Observational telemetry first, then randomized tasks, in a private project after separate approval | Owner approval; baseline uncontaminated | Any disruption to engineering |
| S5 · Shared corpus | Cross-project transfer with reviewed promotion | Measured forward transfer without excess harm | Negative transfer |

Each stage needs separate owner approval. No stage installs automatically or creates scheduled work.
