# RSI-R002 · Operational evidence review and next-architecture options

**Date** · 2026-11-30 · **Base** · `main` at `a0966284` (public release v1.1.0 unchanged)

**Status** · Research synthesis. No release, install, or public claim changes. The companion [architecture proposal](RSI-R002-architecture.md) and [evaluation protocol](RSI-R002-protocol.md) follow from this review. A bounded offline [prototype](prototypes/evidence/README.md) validates the proposed contracts and measurement code on synthetic fixtures only.

## Summary

A private shadow-mode pilot of the v1.2.1-exp memory module produced **no usable retrieval signal and no outcome feedback**. Of 14 recall receipts, 12 were empty. The 2 non-empty receipts were synthetic smoke calls, and no receipt has a linked outcome. The dominant failure is a **category mismatch**, not validator strictness. Callers described the product task being built, while the memory indexes Software RSI *process* mechanisms such as boundary cost, cache validity, receipt reuse, and ancestry. The surrounding engineering ledger also cannot support a productivity comparison. It has no numeric token or cost values, uses inconsistent task identity and timestamps, and records only event-level, heterogeneous outcome fields.

The evidence supports this order of work:

1. **Measurement before retrieval.** Give the workflow a typed, versioned evidence-event contract with stable task and experiment IDs, explicit `unknown` values, and outcome linkage. No retrieval change can be evaluated without it.
2. **Typed recall attached to workflow decision points.** Replace free-form cues with decision points the RSI workflow already defines, such as an evaluator change, receipt reuse, or advancing a baseline. Classify product-task descriptions as `out_of_domain`, which is a normal result and not an error. Keep applicability fail-closed.
3. **Grow the system only when measurements justify it.** Use a small standard-library CLI and library over an append-only log first. Add lexical or semantic nomination only as an evaluated comparison arm, and never let it decide applicability.

The core RSI workflow, meaning bounded experiments, frozen gates, and the ledger, stays separate from the optional memory module. Nothing here shows that RSI, memory, or the conventional workflow caused any engineering gain or loss.

## Evidence levels used

| Level | Meaning | Examples here |
| --- | --- | --- |
| L0 | Design intent or source reading | Validator rules read from source |
| L1 | Synthetic fixture result, author-labelled | RSI-E001, this review's prototype harness |
| L2 | Uncontrolled operational observation | Shadow receipts and engineering-ledger records |
| L3 | Controlled comparison with frozen evaluator and independent held-out labels | None exists yet |

## Sanitized operational audit

The private audit, with exact rows, mapping, and commands, is kept outside the repository. The aggregates below were recomputed from read-only copies of the store and ledger. Store access used SQLite `mode=ro` and `query_only`. No recall or outcome command was executed against the live store.

### Recall receipts (L2)

| Disposition | Count | Notes |
| --- | ---: | --- |
| `selected` | 2 | Both synthetic smoke calls, both the same lesson. Not operational retrieval. |
| `no_match` | 1 | Canonical-path smoke call |
| `unmapped` | 3 | Exit 0 with an empty result. The coordinator ledger recorded two of these as `ok`. |
| `missing_context` | 1 | The only operational call that reached a lookup |
| `invalid_input` | 7 | Exit 1. Six fall in the latest eight receipts. |
| **Total** | **14** | All shadow, 0 lesson bytes injected, 0 outcome rows |

**Reconciliation.** An earlier audit summary reported six invalid inputs. Store rows show seven. Six of the seven are on ledger rows tagged with the benchmark cohort, and the seventh is on an adjacent untagged row. The two figures use different denominators. Neither summary stated its denominator.

**Telemetry defects found in the store.** Receipts carry no timestamp, task ID, or ledger link. Linking depended on the coordinator copying receipt numbers into ledger text, which happened for 10 of 14 receipts. The canonical path records `no-match` while the cue path records `no_match`. Invalid canonical calls exit without writing a receipt, while invalid cue calls write one. As a result, invalid-input rates are not comparable across paths.

### Engineering-ledger benchmark fields (L2)

The cohort holds 74 records tagged with the benchmark cohort, out of 699 at snapshot, and 56 of them carry a benchmark block.

| Field | Earlier summary | Recomputed | Correction |
| --- | --- | --- | --- |
| Tokens | 3/56 reported | **0/56 numeric**; 3 are the literal string `unknown`; 53 null | A non-null value is not a reported value. |
| Cost | 3/56 | **0/56 numeric**, with the same pattern | Same |
| Active time | 1/56 | **0/56 numeric**; 1 `unknown` under each of two field names | Same |
| Elapsed | 2/56 | 2/56 under the field `elapsedSeconds`. 20/56 have some numeric elapsed-like value under **15 different keys**, which measure different spans. | Not comparable across records |
| First-pass | 4 true, 15 false, 35 missing, 2 pending | 4 true, 15 false, 32 key absent + 3 null, 2 pending. Two alternative key names, never both present. | Event-level only |
| Integrated events | 14 | 14 events: 8 carry a usable task key and are distinct, 6 carry none | Task-level deduplication is impossible for 6/14. |
| Blocked or hold events | 7 | 7, none with a task key, plus 1 event combining a passed verification with a held promotion | Same |

Only 13 of 74 records carry an experiment ID. Timestamps appear on 37 of 74 records under two field names. There are 29 distinct phase strings and 13 distinct model labels. Complexity is free text. These are heterogeneous records of events, not task outcomes. Model, cadence, task mix, and review practice changed during the window, so no causal comparison in either direction is possible.

### Root cause of the representative rejection (L0 and L1)

A recent recall used an action outside the reviewed vocabulary (`implement`) and a 69-character natural-language description of the product feature. Twelve probes against a disposable copy of the store and a reading of the source established the following:

- **Each fault alone is sufficient.** In cue mode, any canonical tag outside the vocabulary, or any cue over 48 characters, returns `invalid_input`. The nine reviewed actions are cache, dispatch, format, inspect, merge, profile, resume, review, and verify.
- **Fixing both faults still returns `unmapped`.** Splitting the description into three short cues returns `ambiguous`, because a hyphenated "read-only" normalizes to the token "only", which is on the negation-qualifier list.
- **Even a perfect mapping finds nothing.** The 16-record seed contains no lesson about building product features. It indexes process mechanisms.

Loosening the validator would turn `invalid_input` into `unmapped` or `no_match` and still return no evidence. It would also weaken a deliberate privacy control: the controlled phrases keep task text, names, and paths out of the store. The defect sits upstream of the validator. The caller was asked to describe its task, while the memory can only answer questions about workflow steps.

## Failure-mode taxonomy

| Failure mode | Observed evidence | Level | Durable remedy class |
| --- | --- | --- | --- |
| Vocabulary and natural-language mismatch | 7/14 invalid; length and action both reject; "read-only" read as a negation | L2, L1 | Typed decision-point input. Free text is recorded as a digest and never matched. |
| Category mismatch (task intent vs process mechanism) | Feature description vs process-only corpus | L0 | Recall triggered at RSI decision points; `out_of_domain` as a first-class result |
| Sparse coverage | 16 records (10 patterns, 5 fixtures, 1 superseded); 0 operational selections | L2 | Measure demand by decision point before growing the corpus; record misses by point. |
| Relevance vs applicability | Lexical arm selected stale, conflicting, or prerequisite-missing evidence in 4 of 7 safe-empty prototype cases | L1 | Applicability predicates enforced after nomination, fail-closed |
| Missing outcome attribution | 0 outcome rows; receipts have no task ID or time | L2 | Outcome linked through a stable task ID in the same event log, never by a separate manual command |
| Feedback-loop starvation | Shadow emits nothing and treatment never ran, so no signal can accrue | L2 | An explicit experiment protocol with a treatment arm on synthetic tasks first |
| Input quality and label drift | `ok` vs `unmapped`; `no-match` vs `no_match`; 15 elapsed keys; 2 first-pass keys | L2 | Closed enums, schema version, rejection of un-namespaced fields |
| Context selection and budget | Byte caps set without measured model-token cost | L0 | Report host-measured tokens or `unknown`; never estimate silently |
| Stale or conflicting evidence | Handled in fixtures (conflict, supersession) but untested operationally | L1 | Keep typed links. Add an evaluator, toolchain, or model change as an invalidation trigger. |
| Telemetry gaps | 0/56 numeric tokens and cost | L2 | Usage events require each value as a number or `unknown`; coverage is reported separately. |
| Manual invocation and adoption | Every call was issued by hand; 14 receipts in the store's lifetime | L2 | A host adapter calls recall at decision points. Opt-in and off by default stay unchanged. |
| State consistency | Receipt numbers copied by hand into ledger text | L2 | One append-only log with idempotent IDs; the index is derived and rebuildable. |
| Evaluator and authority boundaries | Intact: shadow injected 0 bytes, and no automatic treatment or evaluator change occurred | L2 | Preserve. Memory and policy remain advisory and cannot alter gates. |

## What the literature transfers, and what it does not

Sources were checked on 2026-11-30 unless marked otherwise. The GUARD, SIM, RRSI, Dream-RSI, Harness², and AlphaEvolve readings in [RESEARCH.md](../RESEARCH.md) from 2026-11-27 are reused. GUARD's abstract was re-read today.

| Work | Relevant finding | Transfers to product software | Does not transfer |
| --- | --- | --- | --- |
| [GUARD](https://arxiv.org/abs/2611.23476) (arXiv, Nov 2026) | Directional regret separates newly broken checks from unsolved ones. Gated promotion. | Check classification already in v1.1.0; atomic checks as evidence events | Grader-free self-checks as acceptance; Soft-HURT trade-off |
| [SIM](https://arxiv.org/abs/2611.18856) (Nov 2026) | Memory keyed by recurring problem with predictions and context; disjoint evolve and held-out sets | Problem keys, prediction vs outcome, and context in the event contract; held-out separation in the protocol | Benchmark-scale optimizer loop; results are coding-harness, not product software |
| [RRSI](https://arxiv.org/abs/2609.24972) (Sep–Oct 2026) | History of every evaluated candidate, including rejected ones; cost-aware acceptance | Record rejected and inconclusive attempts as first-class events; cost fields | Finite evolve-set hyperparameters |
| [ReasoningBank](https://arxiv.org/abs/2509.25140) (Google; ICLR 2026) | Distils strategies from self-judged successes and failures. Retrieval and integration at test time. | Learning from failures; strategy-level records | Self-judged success as the label. Here labels must come from frozen gates. |
| [ACE](https://arxiv.org/abs/2510.04618) (Oct 2025) | "Context collapse" under iterative rewriting; incremental structured updates | Append-only deltas, never rewritten summaries | Unlabelled online adaptation without gates |
| [Darwin Gödel Machine](https://arxiv.org/abs/2505.22954) (May 2025) | Archive of self-modifying coding agents validated on benchmarks | Archive of attempts with lineage | Self-modification of the agent or the evaluator, which stays out of scope |
| [Experience-following](https://arxiv.org/abs/2505.16067) (May 2025) | Agents copy retrieved experiences; error propagation and misaligned replay | Negative transfer as a primary measured harm; quality gate on admission | — |
| [AgentPoison](https://arxiv.org/abs/2407.12784) (NeurIPS 2024) | Poisoned memory or RAG entries are retrieved by trigger phrases | Free text never drives matching; reviewed admission; untrusted-data framing | — |
| [METR RCT](https://arxiv.org/abs/2507.09089) (Jul 2025) | 246 randomized tasks: developers forecast a 24% speed-up and were 19% slower; self-reports were wrong | Randomize at task level; objective timing; never infer benefit from perception or self-report | Human-developer setting; tool generation |
| SWE-Exp, Agent Workflow Memory, ExpeL, Dynamic Cheatsheet, Mem0, MemGPT, A-MEM | Experience or workflow memory for agents | Prior art for experience reuse. Any novelty claim must be tested against these. | Cited from the ReasoningBank reference list; abstracts not re-read here |

The following are cited from standing knowledge and were not re-fetched today: W3C PROV-O (2013 Recommendation), event sourcing (Fowler, 2005), Kohavi, Tang and Xu, *Trustworthy Online Controlled Experiments* (2020), the OpenTelemetry GenAI semantic conventions (development status), and the MCP specification. They inform provenance, log design, experiment hygiene, and optional interop. No code from any source was executed or copied.

**Prior-art position.** Experience memory for agents, lesson distillation from failures, retrieval with typed links, and gated self-improvement all have extensive prior art. The combination proposed here could be distinctive: decision-point-scoped recall with fail-closed applicability, governed by frozen project gates, for product software. That has not been shown, and no novelty claim is made.

## Architecture options

| Option | Description |
| --- | --- |
| **A. Improved skill and typed adapter** | Keep the Agent Skill. Publish the reviewed vocabulary and decision points in the skill text. Add a thin adapter that maps a decision point to canonical tags. Fix receipt labels, timestamps, and task IDs in the existing store. |
| **B. Structured ingestion with open vocabulary** | Ingest ledger and task text, index it lexically or semantically with an open vocabulary, and apply fail-closed applicability predicates after nomination. |
| **C. Local evidence library and CLI** | A versioned append-only event log as the source of truth, with a derived index, a typed recall adapter, an experiment runner contract, and metrics. Host integrations are optional. The skill remains the human-facing workflow. |
| **D. Service or MCP server** | A long-running local service or MCP server exposing recall and evidence to hosts |

### Decision matrix

Ratings are qualitative judgements from this review: ● good, ◐ partial, ○ poor. The matrix assumes the evidence above and no new measurements.

| Criterion | A | B | C | D |
| --- | :-: | :-: | :-: | :-: |
| Fixes the observed root cause (category mismatch) | ◐ | ○ | ● | ● |
| Enables outcome attribution and controlled measurement | ◐ | ◐ | ● | ● |
| Privacy (no task text stored; no raw ingestion) | ● | ○ | ● | ◐ |
| Prompt-injection and poisoning exposure | ● | ○ | ● | ◐ |
| Offline, no new dependencies | ● | ◐ | ● | ◐ |
| Integration burden for a host | ● | ◐ | ◐ | ○ |
| Maintenance cost | ● | ○ | ◐ | ○ |
| Long-term extensibility (multiple arms, cross-project) | ○ | ◐ | ● | ● |
| Rollback simplicity | ● | ◐ | ● | ◐ |

B fails mainly on privacy and injection. Arbitrary task text would enter shared storage and steer matching, which is the attack surface demonstrated by AgentPoison. It would also raise recall without evidence of applicability. D adds a process lifecycle, authentication, and a host protocol before any measured benefit, and nothing observed requires a daemon. A is the cheapest, but it leaves the telemetry substrate inside a store that was not designed for outcome linkage.

### Recommendation

Adopt **A now as a mitigation and C as the next architecture**, staged so that every step can be stopped. Treat B's lexical or semantic nomination and D's protocol surface as **later, measured options**:

- Nomination by lexical or semantic retrieval enters only as an experimental arm under the protocol. It can propose candidates and can never establish applicability.
- An MCP or ACP surface is justified only if a host cannot invoke a local CLI at decision points. That is an integration question to answer after the first pilot, not before it.

## Immediate low-risk mitigations (separate approval; no live change made here)

1. In the private skill text, state the nine actions, the 48-character limit, and that recall is **skipped for product-feature tasks**. Tell coordinators to record the store's disposition verbatim, never `ok`.
2. Stop issuing recall calls for tasks outside the mechanism vocabulary. The current evidence says they cost a subprocess call and produce nothing.
3. In the engineering ledger, add one stable task ID and one timestamp field name per event. Record tokens and cost as a number or `unknown`, never `null`.
4. Keep shadow mode and zero injection. Do not loosen the validator.

## Limitations

- The operational sample is 14 receipts and 74 ledger records from one private project. Timestamped ledger records span 2026-11-27 to 2026-11-30. It covers one host family.
- Prototype fixtures, labels, adapter, and lexical baseline were all written by the same author. The lexical arm is a strawman flat retriever with no applicability filter. Its weaker numbers demonstrate the measurement, not a finding about retrieval methods.
- No agent task was run and no model tokens were measured. Nothing in this review measures productivity.
