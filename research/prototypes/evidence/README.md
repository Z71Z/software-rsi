# RSI-R002 offline evidence prototype

A bounded research prototype for the [architecture proposal](../../RSI-R002-architecture.md). It validates three things on synthetic data only:

- the `rsi.event/1` contract
- task-level projection with explicit `unknown` versus missing usage
- a fail-closed decision-point recall adapter

It also carries the paired statistics the [protocol](../../RSI-R002-protocol.md) needs. It is not installed, it has no host integration, and it uses the Python standard library only. It was tested with Python 3.14.4 on Linux.

```sh
python3 -I -m unittest discover -s research/prototypes/evidence      # 15 tests
python3 -I research/prototypes/evidence/run_harness.py               # writes JSON to stdout
```

## Files

| File | Purpose |
| --- | --- |
| `rsi_evidence.py` | Event validation, idempotent locked append, load, projection, coverage, recall adapter, strawman lexical baseline, Wilson, exact McNemar, paired bootstrap, retrieval scores |
| `fixtures.json` | A synthetic six-record corpus and twelve cases: four development, eight held-out. Labels and the lexical threshold (0.15) were fixed before the first run. |
| `test_rsi_evidence.py` | Contract, log, projection, adapter, statistics, and harness checks |
| `harness-results.json` | Output of `run_harness.py` at commit time |

## Harness result (L1, author-labelled)

| Partition | Arm | Recall | Precision | Selections on safe-empty cases |
| --- | --- | ---: | ---: | ---: |
| Development (4) | Decision-point adapter | 2/2 | 2/2 | 0/2 |
| Development (4) | Flat lexical top-1 | 2/2 | 2/3 | 1/2 |
| Held-out (8) | Decision-point adapter | 3/3 | 3/3 | 0/5 |
| Held-out (8) | Flat lexical top-1 | 1/3 | 1/4 | 3/5 |

The lexical arm selected relevant but inapplicable evidence: a receipt after a context change, a promotion despite a release-line conflict, and a cache after a toolchain change. It missed two lessons. In one of them, injected instruction text diluted the overlap. The adapter ignores free text, so the same injection had no effect on it.

**What this does and does not show.** It shows that the contract and the measurement code distinguish relevance from applicability, and safe abstention from a miss. It does not compare retrieval methods. The lexical arm is a deliberately simple strawman with no applicability filter. The same author wrote the corpus, labels, and adapter, and the sample is tiny. No model or agent was run.
