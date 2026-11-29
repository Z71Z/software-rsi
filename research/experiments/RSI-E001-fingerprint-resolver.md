# RSI-E001 · Bounded fingerprint resolution

**Date** · 2026-11-29

**Status** · Exploratory engineering fixtures. No preregistration or confirmatory experiment under the [draft protocol](../Z71Z-RSI-001.md).

## Question and design

A strict vocabulary can reject an otherwise useful generic query before retrieval starts. The hypothesis was that reviewed aliases and related cues could improve evidence recall on fixed synthetic cases without producing evidence on cases that should stay empty. A cue can nominate a mechanism. Verified environment facts still determine applicability, and prerequisite, exception, conflict, and budget checks still govern packet selection.

The baseline was private v1.2-exp strict canonical recall. The comparison used the v1.2.1-exp shadow-only cue path on the same frozen 16-record seed. The seed had ten provisional engineering patterns, five synthetic fixtures, and one retained superseded record. These are evidence categories within the fixture corpus. The experiment did not establish that any lesson generalizes.

The case list, expected evidence sets, comparison method, and cost threshold were set before implementation. It contains six development cases and twelve additional frozen checks. The author knew both groups and curated the vocabulary. There is no independently sampled held-out set. Each pair represents the same intended query under the two input formats. A strict vocabulary error is counted as a rejected query and contributes zero selected evidence. Cue mode can accept an unmapped query while returning an empty result. Neither admission nor assembly of a candidate packet measures task success.

## Fixture data and procedure

[Paired results CSV](RSI-E001-fixtures.csv) publishes the eighteen sanitized descriptions, expected evidence sets, and observed exit and selection outcomes. The abstract IDs represent the expected boundary-cost lesson (F01), cache assessment (F02), its prerequisite (F03), its exception (F04), and the current delivery-signal lesson (F05). Multiple cases can count the same ID once per case. The CSV calls cases D01–D06 development and F07–F18 frozen checks. Evidence and case IDs occupy separate fields.

1. Initialize disposable copies of the same versioned seed and use untouched baseline strict recall and the variant cue path in shadow mode. Supply environment assertions only where a case specifies them.
2. Record exit success, disposition, and selected evidence IDs for each arm. Treat a pre-retrieval rejection or an empty selection as an empty evidence set. Verify empty lesson output in shadow mode. Replay the canonical inputs using the variant for compatibility.
3. For each pair, intersect selected and expected sets to obtain matched evidence. Sum matches and divide by expected selections for recall, or by observed selections for precision. Separately count any nonempty selection on a safe-empty case. Count accepted and evidence-bearing queries separately out of the eighteen pairs.
4. Time a separate local subprocess harness from process launch to output capture. Include interpreter startup, cue mapping where relevant, SQLite lookup, receipt handling, and output capture.

The published data support checking the arithmetic and inspecting the fixture coverage. The resolver, exact executable fixture harness, and complete seed corpus are private, so this record does not support an exact rerun. The descriptions and abstract IDs can guide a reimplementation of the evaluation. Private source artifacts consisted of the frozen case declaration, paired receipt-derived results, subprocess timing summaries, and independent review records. [Public research roadmap](../../ROADMAP_V2.md#cue-resolution-and-evidence-coverage)

## Results

| Measure | Strict | Cue |
| --- | ---: | ---: |
| Accepted queries (exit zero) | 9/18 | 16/18 |
| Queries with selected evidence | 3/18 | 6/18 |
| Expected evidence recall (per-case IDs pooled) | 5/8 | 8/8 |
| Evidence precision (per-case IDs pooled) | 5/5 | 8/8 |
| Safe-empty cases with any evidence | 0/12 | 0/12 |
| Shadow lesson bytes injected | 0 | 0 |

The cue path selected evidence in six cases. Its twelve empty cases were two unmapped, two ambiguous, two no-match, two missing-context, one conflict, one budget, and two invalid-input results. The invalid inputs exited nonzero. Unavailable context and stale or conflicting evidence remained decision constraints. In particular, the unsupported concept produced no evidence under either arm. The difference was rejection before retrieval versus an accepted unmapped result.

In the initial serial harness, twelve calls per arm covered an equivalent mechanism, an unsupported concept, and a dependency packet, with four repetitions per class and alternating arm order. Baseline end-to-end p95 was **86.9 ms**. A focused run of the corrected variant repeated the same classes with twelve calls and yielded **87.4 ms** p95 against the **250 ms** fixture target. The p95 is nearest-rank, so it is the maximum for twelve samples. The corrected run was separate and the two values do not establish a latency effect. Unsupported cues write bounded metadata where the strict rejection wrote no receipt. No retrieval inference calls ran in the harness. Tokenizer or model context overhead in a deployed workflow, total cost per accepted task, and maintenance cost remain unmeasured.

## Review and correction log

- **2026-11-29 · Initial check.** Independent review of the original v1.2.1-exp candidate was conditional. A repeated single-value canonical option could replace an earlier conflicting value before cue validation.
- **2026-11-29 · Correction and verification.** The revised cue path rejects repeated task, action, mechanism, mode, and budget options. Strict canonical precedence remains compatible. The revised checks passed the 18 canonical replays, six resolver tests including five repeated-option probes, fourteen legacy memory fixtures, and skill metadata validation. Seven preflight fixtures passed for the byte-identical preflight checker.
- **2026-11-29 · Revised acceptance.** Independent review passed for the exact corrected artifact. Sixteen focused repeated-option probes rejected before indexed retrieval. Canonical compatibility, explicit environment gating, metadata privacy, zero shadow injection, and old receipt and schema compatibility passed in disposable fixtures.
- **2026-11-29 · Private activation.** The v1.2.1-exp package was installed and verified against its accepted manifest. Two generic synthetic smoke calls exercised a selected cue and an unmapped cue with zero lesson injection. Prior store records were preserved. The operational smoke calls are separate from the eighteen paired fixtures and the timing sample.

## Limits and sources

The result measures a small, deliberately selected set of cues and known edge cases on one corpus. Vocabulary and fixture selection favor covered mechanisms. Empty cases exercise specific safeguards and provide no estimate of operational false-positive rates. There was no agent task benchmark, independent held-out generalization, causal field comparison, significance test, or novelty assessment. Future work can register new tasks and independent labels before evaluating broader cue coverage and negative transfer.

Controlled-vocabulary distinctions motivate alias and associative handling. Reasoning-intensive retrieval and contextual evidence work motivate testing broader relevance separately from applicability and packet reconstruction. The resolver does not implement those research systems. [SKOS Primer](https://www.w3.org/TR/skos-primer/), [BRIGHT](https://arxiv.org/abs/2407.12883), [HippoRAG 2](https://proceedings.mlr.press/v267/gutierrez25a.html), [RaMem](https://arxiv.org/abs/2606.22844)
