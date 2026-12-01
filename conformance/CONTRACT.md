# `rsi.event/1` strict contract and CLI conformance, version 1

**Status** · Draft for independent review (L1). It is normative for the development Go core in [`rsi/`](../rsi/README.md) and the Python reference in [`reference/`](reference/rsi_ref.py). **Not a release.** It tightens the [R002 contract](../research/RSI-R002-architecture.md#contract-1--evidence-event-rsievent1) without adding event types or envelope fields. Every deliberate difference from R002 is listed under [Divergences](#divergences-from-the-r002-prototype). The [corpus](v1/cases.json) and the [runner](run.py) decide conformance. Where this text and the corpus disagree, the disagreement is a defect to resolve in review. Neither one silently wins.

## 1. Bytes and JSON

- **Input encoding.** UTF-8, with no byte-order mark. Invalid UTF-8 is a parse error. This includes overlong forms and surrogates encoded directly in UTF-8. A `\uD800`-style escape that is not a correctly ordered high/low surrogate pair is also a parse error.
- **Grammar.** RFC 8259, exactly one value, optional surrounding JSON whitespace. The parser accepts no comments, no trailing commas, no `NaN` or `Infinity`, and no leading zeros. It rejects unescaped control characters in strings. Nesting is limited to depth 16, and deeper input is a parse error.
- **Duplicate object keys** are rejected (`E_DUP_KEY`). Keys are compared after unescaping, so `"a"` and `"a"` are duplicates. Grammar faults take precedence over duplicates: a document with both reports `E_PARSE`.
- **Numbers keep their literal text** until a field rule reads them. No implementation may round-trip through binary floating point.
  - **Integer fields** (`attempt`, `injected_bytes`, numeric `tokens`, integer extensions) must match `0|[1-9][0-9]{0,15}` with value ≤ 2^53 − 1. A fraction, an exponent, a sign, `1.0`, `1e2`, `-0`, and `true` are all invalid.
  - **Decimal fields** (`cost_usd`, `wall_s`) must match `(0|[1-9][0-9]{0,8})(\.[0-9]{1,6})?`. No exponent or sign is allowed. Implementations compute with exact millionths. The canonical form drops trailing fractional zeros and a bare point: `15.0` becomes `15`, and `0.250` becomes `0.25`.
  - Sums are exact. A sum beyond 2^63 − 1 (in millionths for decimals) is `E_RANGE`.
- **Canonical bytes.** Object members are sorted bytewise by key, with no whitespace. Numbers are written in the canonical forms above. Strings are written between quotes with no escapes. This is safe because every string a valid event can contain matches a printable-ASCII pattern below that excludes `"` and `\`. Free-text strings, and therefore non-ASCII text, cannot be valid.

## 2. Event envelope

An event is an object with exactly these nine keys. Checks run in this order, and the first failure is reported.

| Step | Rule | Error |
| --- | --- | --- |
| 1 | The value is an object with a `schema` key | `E_ENVELOPE` |
| 2 | `schema` is exactly the string `rsi.event/1`. Any other version, including `rsi.event/2` and `rsi.event/1.1`, is unsupported. | `E_SCHEMA` |
| 3 | The key set is exactly `schema, event_id, type, ts, experiment_id, task_id, attempt, actor_role, payload` | `E_ENVELOPE` |
| 4 | `event_id`: ID | `E_FIELD event_id` |
| 5 | `type`: one of the six types in §3 | `E_FIELD type` |
| 6 | `ts`: UTC timestamp | `E_FIELD ts` |
| 7 | `experiment_id`, then `task_id`: ID | `E_FIELD experiment_id`, `E_FIELD task_id` |
| 8 | `attempt`: integer from 1 to 99 | `E_FIELD attempt` |
| 9 | `actor_role`: one of `author`, `reviewer`, `coordinator`, `evaluator`, or `system`. A role, never a name. | `E_FIELD actor_role` |
| 10 | `payload`: object | `E_FIELD payload` |
| 11 | Every required payload key is present. Every other key matches `x_[a-z0-9_]{1,30}`, and there are at most 8 of them. | `E_PAYLOAD` |
| 12 | Required payload fields, in the §3 order | `E_FIELD payload.<key>` |
| 13 | Extension values, in ascending key order: `true`, `false`, an integer, or a token | `E_FIELD payload.<key>` |
| 14 | Cross-field rule for `recall.resolved`: `evidence_ids` is non-empty exactly when `disposition` is `selected` | `E_FIELD payload.evidence_ids` |

**Patterns.**

- **ID**: `[a-z0-9][a-z0-9._-]{0,63}`
- **Class**: `[a-z][a-z0-9-]{0,30}`
- **Token** (extension strings): `[a-z0-9][a-z0-9_.:-]{0,127}`. A token can hold a digest, a length, a label, or a version. It cannot hold a sentence, because it has no spaces, capitals, or punctuation beyond `_.:-`. Untrusted free text therefore has no field to live in. Only a digest and a length of it can be recorded, as R002 requires: for example `x_note_sha256` and `x_note_len`.
- **UTC timestamp**: `YYYY-MM-DDTHH:MM:SS[.f]Z`. The year runs from 1970 to 9999 and must form a real calendar date, including leap years. There are no leap seconds. The optional fraction has 1 to 6 digits and must not end in `0`, so each instant has exactly one spelling.

## 3. Payloads

| Type | Required fields, in validation order |
| --- | --- |
| `task.declared` | `arm` ID, `task_class` class |
| `recall.resolved` | `decision_point`: `null` or one of `baseline.pin`, `evaluator.change`, `evidence.reuse`, `baseline.advance`, `cache.reuse`, `perf.measure`. Then `disposition`: one of `selected`, `no_match`, `missing_context`, `conflict`, `out_of_domain`, `invalid_input`. Then `evidence_ids`: at most 16 IDs, strictly ascending. Then `policy` ID, `corpus` ID, and `injected_bytes` integer. |
| `check.recorded` | `check_id` ID, `revision` ID, `status`: one of `fixed`, `newly_broken`, `still_failing`, `still_passing` |
| `decision.recorded` | `decision`: one of `accepted`, `rejected`, `inconclusive`, `blocked`. An exit status is not a decision. |
| `usage.reported` | `tokens`: integer or `"unknown"`. `cost_usd` and `wall_s`: decimal or `"unknown"`. `source`: one of `host`, `self_report`, `estimate`. |
| `outcome.linked` | `recall_event` ID, `result`: one of the four decisions |

Every disposition other than `selected` is a normal abstention and is valid input. That includes `out_of_domain`, which is the correct result for a product-task description. A caller error is a CLI exit status, never a disposition. Decision points are the workflow's own steps. A task description is not a decision point.

## 4. Log

- A log is one project's single append-only authority. It holds one canonical event per line, each terminated by `\n`, at most 16 KiB per line and 256 MiB per file. The file must be a regular, owner-only (mode `0600`) file. It is opened without following symlinks. Any other file is `E_UNSAFE_LOG`.
- A final fragment without `\n` is a **torn tail**, the residue of an unacknowledged append. Readers ignore it and report `torn_tail: true`. The next append that writes truncates it under the lock first.
- A **complete** line that does not parse, does not validate, or does not equal its own canonical form is corruption: `E_CORRUPT line=N`, exit 5. Corruption is never skipped and never auto-repaired.
- Identical duplicate lines are tolerated, and the event counts once. A different line under an existing `event_id` is `E_CONFLICT`.
- **Append** reads the batch on stdin (one event per line, at most 1,000 events and 4 MiB). It validates the whole batch, then takes an exclusive lock and runs these steps:
  1. Validate the log.
  2. Treat events already present byte-for-byte as duplicates.
  3. Reject a differing event under an existing `event_id` (`E_CONFLICT`).
  4. Replay the log plus the new events through §5 and reject any rule violation.
  5. Repair a torn tail.
  6. Write all new lines in one write.
  7. `fsync` the file, and also the directory for a new log.

  Up to step 4 the batch is all-or-nothing, and nothing is written on error. A crash during the write can leave a prefix of the batch. That is safe, because retrying the same batch deduplicates the lines already written.
- **Readers** (`project`, `report`) take a shared lock and never modify the file.
- **Locking** uses `flock` on the log file, which the kernel releases when the process dies, so no lock is ever stale. A wait longer than `RSI_LOCK_TIMEOUT_MS` (default 5000) is `E_LOCK`. This is specified and tested for Linux only. Platforms without the lock refuse with `E_PLATFORM`.

## 5. Projection `rsi.projection/1` (rebuild)

The projection is a pure function of the set of unique events and the torn-tail flag. It is independent of line order: every rule whose result could depend on order is an error instead. Errors are checked in this order:

1. Per event, in log order:
   - A task's events must all share one `experiment_id`, otherwise `E_TASK_EXPERIMENT`.
   - A second `task.declared` must have the same `arm` and `task_class`, otherwise `E_TASK_REDECLARED`. This includes a switch of arm.
   - Only one `decision.recorded` is allowed per task and attempt, otherwise `E_DECISION_DUP`.
   - A usage sum must not overflow, otherwise `E_RANGE`.
2. By ascending `task_id`: a task with no `task.declared` is `E_UNDECLARED_TASK` if it has any event other than `recall.resolved`. Otherwise its recalls are counted as `unlinked_recalls`, and it is not a task.
3. By ascending `event_id` of `outcome.linked`: `recall_event` must name a `recall.resolved` event on the same task, and only one outcome is allowed per recall. Otherwise `E_LINK`.

Output: one canonical object with these keys.

- `schema`
- `events`: unique events
- `torn_tail`
- `unlinked_recalls`
- `coverage`: for each of `cost_usd`, `tokens`, and `wall_s`, task counts of `numeric`, `unknown`, and `missing`
- `tasks`: one row per declared task, keyed by `task_id`, with these fields:
  - `arm`, `task_class`, `experiment_id`
  - `attempts_decided`
  - `final`: the decision of the highest decided attempt, or `null`
  - `first_pass`: attempt 1 was accepted
  - `rework`: decided attempts − 1, with a floor of 0
  - `newly_broken`: `check.recorded` events with that status
  - `recalls`, `outcomes`
  - `tokens`, `cost_usd`, `wall_s`: an exact sum, or `"unknown"` if any contributing report is unknown, or `null` if the task has no usage report

## 6. Report `rsi.report/1`

`claims` is always `descriptive-only`. The report has these sections.

- **`events_level`**: total events, a count of every type, and a count of every decision, with zeros included. Each counts **events**.
- **`task_level`**: the total and, per arm, `tasks`, `decided`, `accepted` (final accepted), `first_pass`, `rework` (sum), and `newly_broken_tasks`. Each counts **tasks**.
- **`usage_coverage`**: as in the projection.
- **`recall`**: `events`, `linked` and `unlinked` counts, `outcomes`, `injected_bytes` (sum), and non-zero disposition counts per decision point, where `none` stands for `null`.

The report has no rates, estimates, or comparisons. Statistics belong to the evaluator, which is the Python research layer, under the [protocol](../research/RSI-R002-protocol.md).

## 7. Legacy import (read-only migration)

`rsi import-legacy LOG SOURCE --ts TS` reads `SOURCE`, a synthetic or exported `rsi.legacy-receipt/1` JSONL file. Each line has exactly these keys:

- `schema`
- `receipt`: an integer from 1 to 999999
- `path`: `canonical` or `cue`
- `label`
- `lesson_ids`: IDs, ascending
- `mode`: `shadow`
- `injected_bytes`: `0`

The importer appends one `recall.resolved` event per line through the normal append path. It never opens a database, and it writes nothing to `SOURCE`. Each event has these fields:

- `event_id` is `legacy.rNNNNNN`, so a re-import is idempotent.
- `experiment_id` and `policy` are `legacy-v1-2-1-exp`.
- `task_id` is `legacy-unlinked`. That task is never declared, so every imported recall counts as unlinked and stays out of task metrics.
- `attempt` is 1, `actor_role` is `system`, and `decision_point` is `null`.
- `ts` is the caller-stated recording time, not an observation time.
- The extensions are `x_provenance: legacy-untimed`, `x_legacy_label`, `x_legacy_path`, and `x_legacy_receipt`.

Label mapping: `selected`, `no_match`, `missing_context`, `conflict`, and `invalid_input` map to themselves. `no-match` maps to `no_match`. `unmapped` maps to `out_of_domain`. Any other label, such as `ambiguous`, fails the whole import with `E_LEGACY label`. Validation runs before anything is written. Stdout is canonical `{"appended","duplicate","labels":{label:count}}`, with labels counted per input line.

## 8. CLI

| Command | Stdout on success |
| --- | --- |
| `rsi version` | One line. Not compared. |
| `rsi validate < jsonl` | The canonical line of each event. Nothing is written to disk. |
| `rsi append LOG < jsonl` | `appended N duplicate M` |
| `rsi project LOG` | Canonical projection and `\n` |
| `rsi report LOG` | Canonical report and `\n` |
| `rsi import-legacy LOG SOURCE --ts TS` | Canonical summary and `\n` |

On error, stdout is empty and the last stderr line is `rsi: CODE[ DETAIL]`. `DETAIL` is a field path or `line=N`, never input text.

| Exit | Codes |
| --- | --- |
| 0 | Success |
| 2 | `E_PARSE`, `E_DUP_KEY`, `E_TOO_LARGE`, `E_SCHEMA`, `E_ENVELOPE`, `E_FIELD`, `E_PAYLOAD`, `E_TASK_EXPERIMENT`, `E_TASK_REDECLARED`, `E_DECISION_DUP`, `E_UNDECLARED_TASK`, `E_LINK`, `E_RANGE`, `E_LEGACY` |
| 3 | `E_CONFLICT` |
| 4 | `E_LOCK` |
| 5 | `E_CORRUPT` |
| 64 | `E_USAGE` |
| 74 | `E_IO`, `E_UNSAFE_LOG`, `E_PLATFORM` |

An empty input, or a blank line inside a batch, is `E_PARSE`. A line over 16 KiB is `E_TOO_LARGE`.

## Divergences from the R002 prototype

The R002 prototype [`rsi_evidence.py`](../research/prototypes/evidence/rsi_evidence.py) is kept unchanged as the semantic oracle. These differences are deliberate, and each needs reviewer acceptance.

| R002 prototype | This contract | Why |
| --- | --- | --- |
| Accepts duplicate JSON keys; floats for `tokens`; any `fromisoformat` timestamp ending in `Z` | Rejects all three; integer `tokens`; one fixed timestamp spelling | R003 found every probe parser accepted duplicate keys. Exact, single-spelling bytes are needed for conflict detection. |
| `x_` values of any JSON type, including free text | Boolean, integer, or token only | Enforces "digest and length only" for untrusted text |
| Later `decision.recorded` for the same attempt overwrites; redeclaring a task with the same arm and a different class overwrites | `E_DECISION_DUP`, `E_TASK_REDECLARED` | Order independence of the rebuild |
| Undeclared task of any kind is an error | Recall-only tasks are counted as `unlinked_recalls` | The [protocol](../research/RSI-R002-protocol.md#telemetry-and-identity) requires unlinked recalls to be counted and excluded, and legacy receipts have no task |
| No outcome link checking | `E_LINK` | Outcome-to-recall linkage and deduplication |
| Recall disposition list | Unchanged, closed. `unmapped` and `ambiguous` stay invalid labels. | `unmapped` is mapped explicitly at import only |
| `fcntl.flock`, any file mode | Same lock, owner-only regular file, no symlinks | R002 already required owner-only logs |

## Versioning and migration

- An unknown `schema` is `E_SCHEMA`, never a best-effort read. A future `rsi.event/2` ships with an upcaster, a pure function applied at read time, plus new corpus cases. Old logs are never rewritten.
- This corpus is `rsi.conformance/1`. Adding a case that an existing conformant implementation fails is a contract change. It needs review and a corpus version note.
