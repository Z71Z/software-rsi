# Software RSI research log

This index records exploratory experiments and the evidence they support. The draft [Z71Z-RSI-001 protocol](Z71Z-RSI-001.md) defines a separate controlled study. The [roadmap](../ROADMAP_V2.md) describes proposed next stages and the [research basis](../RESEARCH.md) records sources and design constraints.

## Experiments

| Date (UTC) | Stable ID | Question | Evidence |
| --- | --- | --- | --- |
| 2026-11-29 | [RSI-E001](experiments/RSI-E001-fingerprint-resolver.md) | Can reviewed cues map more fixed synthetic queries to complete decision packets? | Exploratory, paired synthetic fixtures |
| 2026-11-30 | [RSI-R002](RSI-R002-operational-evidence-review.md) | Why did a private shadow pilot produce no usable signal, and what architecture and protocol would make benefit measurable? | Sanitized operational audit (uncontrolled), literature review, [architecture proposal](RSI-R002-architecture.md), [protocol](RSI-R002-protocol.md), offline synthetic [prototype](prototypes/evidence/README.md) |
| 2026-11-30 | [RSI-R003](RSI-R003-language-decision.md) | Which implementation language best fits the next-version evidence core? | ADR with weighted criteria, and a matched four-language synthetic [probe](prototypes/lang-probe/README.md) covering conformance, concurrency, crash, and measurement |
| 2026-11-30 | [RSI-S1-L1](../conformance/REVIEW.md) | Can the `rsi.event/1` contract be made strict, language-neutral, and executable in the founder-selected Go core? | Normative [contract](../conformance/CONTRACT.md), author-written corpus and runner, development Go CLI in [`rsi/`](../rsi/README.md), Python reference, Linux results. Not independent evidence and not a release. |

Keep experiment IDs stable. Record corrections as dated amendments, preserve prior results in history, and distinguish fixture checks, operational smoke checks, and any future controlled results.
