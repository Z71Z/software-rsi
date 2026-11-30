# Language probe contract (disposable)

A deliberately small subset of `rsi.event/1` used only to compare implementation languages for [RSI-R003](../../RSI-R003-language-decision.md). Every implementation is a CLI with no third-party runtime dependencies, except where the language needs a JSON library. The existing Python prototype in `../evidence` is the semantic oracle for projections.

## Commands

| Command | Behaviour | Exit |
| --- | --- | --- |
| `version` | Print the implementation name. Used to measure startup. | 0 |
| `append LOG JSON` | Validate the event, take an exclusive lock, and repair a torn tail. If the ID is a byte-identical duplicate, print `duplicate`. Otherwise write the canonical line, fsync, then print `appended`. | 0, 2 invalid, 3 conflict, 4 lock timeout |
| `bulk LOG FILE` | Run `append` for each line of FILE inside one process, taking the lock and fsyncing for each event. Print the number appended. | as above; stops at the first error |
| `project LOG` | Load and validate every complete line, deduplicate, and print the canonical projection. | 0, 2 invalid or corrupt, 3 conflict |

## Validation (subset)

- The top-level keys are exactly `schema, event_id, type, ts, experiment_id, task_id, attempt, actor_role, payload`.
- `schema` is `rsi.event/1`.
- `type` is one of `task.declared`, `decision.recorded`, or `usage.reported`.
- IDs match `^[a-z0-9][a-z0-9._-]{0,63}$`.
- `attempt` is a JSON **integer literal** from 1 to 99. `1.0` and `true` are invalid.
- `actor_role` is one of `author`, `reviewer`, `coordinator`, `evaluator`, or `system`.
- `ts` matches `^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z$`. Fixtures avoid impossible calendar dates.
- `payload` is an object with exactly the required keys plus any `x_`-prefixed keys:
  - `task.declared`: `arm`, an ID, and `task_class`, matching `^[a-z][a-z0-9-]{0,30}$`
  - `decision.recorded`: `decision`, one of `accepted`, `rejected`, `inconclusive`, or `blocked`
  - `usage.reported`: `tokens`, `cost_usd`, and `wall_s`, each a non-negative number (not a boolean) or `"unknown"`, plus `source`, one of `host`, `self_report`, or `estimate`

## Canonical bytes

Use canonical JSON modelled on RFC 8785, with one deliberate difference: output is ASCII, with `\u` escapes for non-ASCII text, matching Python's `ensure_ascii`. Full RFC 8785 emits UTF-8. Keys are sorted, no whitespace is used, and string escapes follow Python's `json.dumps`. Numbers use ECMAScript formatting, so an integer-valued number prints without `.0`. Fixtures stay within magnitudes where the shortest round-trip forms agree. Language default serializers differ here: Python prints `15.0` and Go escapes `<`. **Each implementation must apply the rule explicitly.**

## Log and crash rules

- The log is UTF-8 JSONL with one canonical event per line, terminated by `\n`.
- A final fragment without `\n` is a **torn tail** from an interrupted append that was never acknowledged. `project` ignores it and reports `"torn_tail": true`. `append` truncates the fragment under the lock before writing.
- A complete line that fails validation is corruption: exit 2. Never skip it silently.

## Projection output

`{"coverage":{K:{"missing":n,"numeric":n,"unknown":n}},"events":n,"tasks":{task_id:{"arm","attempts_decided","final","first_pass","rework","task_class","cost_usd","tokens","wall_s"}},"torn_tail":bool}`

- `K` ranges over `cost_usd`, `tokens`, and `wall_s`.
- Usage sums per task. `unknown` is sticky. A task with no usage event reports `null`.
- `final` is the decision of the highest decided attempt, or `null` if none.
- `first_pass` means attempt 1 was accepted.
- `rework` is the number of decided attempts minus one, with a floor of 0.
- A task with no `task.declared` event, or one declared in two arms, is invalid: exit 2.
