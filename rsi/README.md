# `rsi`: Software RSI evidence core (Go, development)

**Status** · Development slice of S1. **Not released**, not installed by `install.sh`, not wired into any host or live project. The public v1.1.0 skill is unchanged and does not depend on this directory. Go is the founder-selected language ([R003 § Founder decision](../research/RSI-R003-language-decision.md#founder-decision-2026-11-30)). The [`conformance/`](../conformance/CONTRACT.md) contract and corpus are normative. This code is one implementation of them.

## What it does

An offline CLI and Go library over one append-only JSONL evidence log per project. There is no network access, no database, and no command execution.

| Command | Effect |
| --- | --- |
| `rsi validate < events.jsonl` | Strictly parse and validate events, then print their canonical bytes. Writes nothing. |
| `rsi append LOG < events.jsonl` | Idempotent, locked, all-or-nothing batch append. Repairs a torn tail. Rejects conflicts and replay-rule violations. Uses fsync. |
| `rsi project LOG` | Deterministic, order-independent task-level rebuild (`rsi.projection/1`) |
| `rsi report LOG` | Descriptive report (`rsi.report/1`) with event-level and task-level counts kept apart |
| `rsi import-legacy LOG SOURCE --ts TS` | Read-only migration of exported v1.2.1-exp receipts (`rsi.legacy-receipt/1`). Tested with a synthetic fixture only. |

Package layout:

- `evidence/json.go` holds the strict parser and the canonical encoder.
- `evidence/event.go` holds the contract.
- `evidence/store.go` holds the log, append, and limits.
- `evidence/project.go` holds the projection and report.
- `evidence/legacy.go` holds the importer.
- `evidence/lock_unix.go` takes `flock` locks and refuses symlinked and non-owner-only logs. `evidence/lock_other.go` refuses on other platforms with `E_PLATFORM`.
- `fault_on.go` holds synthetic fault points and is compiled in only with `-tags rsifault`. `fault_off.go` is the default.

## Build and test (offline)

```sh
cd rsi
export GOTOOLCHAIN=local GOPROXY=off GOFLAGS=-mod=mod CGO_ENABLED=0   # never download a toolchain or module
go vet ./... && go test ./...
go test ./evidence -run '^$' -fuzz FuzzEvent -fuzztime 60s          # optional fuzzing
go build -trimpath -o /tmp/rsi ./cmd/rsi
cd .. && python3 -I conformance/run.py --impl all                   # builds both variants itself
python3 -I conformance/mutation_check.py                            # the corpus must catch 12 planted bugs
```

The module has no dependencies (`go.mod` lists none) and uses the standard library only. It does not use `encoding/json`, which appears only as a test-time comparator, and it does not use `golang.org/x/sys`.

## Verified on

- Linux x86-64 (kernel 7.0.0, ext4), Go 1.25.0, Python 3.14.4. Two full conformance runs are recorded in [`conformance/results/`](../conformance/results/).
- `GOOS=windows` and `GOOS=darwin GOARCH=arm64` builds **compile**. Nothing has been executed on Windows or macOS. On Windows every log command refuses with `E_PLATFORM` by design. macOS should take the Unix path, but this is **unverified**.

## Known limits (development only)

- **The JSON parser is hand-written.** Its correctness rests on the shared corpus, a fuzz target cross-checked against `encoding/json.Valid`, and N-version agreement with the Python reference. It has not yet had independent review.
- **Durability is tested at the process level only.** Tests cover a partial write followed by SIGKILL, a kill after taking the lock, a kill after the write but before fsync, and external SIGKILL at random times. Power loss and fsync semantics are not testable here. A crash during a batch can leave a whole-line prefix of the batch, and retrying the batch completes it.
- **A rejected append can leave a new empty log file** when the log did not exist. The file is created before conflict and replay checks run. An empty file is a valid empty log.
- **Each append rereads and replays the whole log.** Appending 1,000 events to a 5,000-event log took about 0.13 s here for Go and 0.40 s for the Python reference. An index is gate L4 and is only justified by a measured need.
- **No recall adapter or corpus commands yet.** Those belong to S3. Statistics stay in the Python evaluator.
