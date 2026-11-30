# RSI-R003 language probe (disposable)

One matched probe implemented in Python, Go, Rust, and TypeScript on Node. All four follow the same [contract subset](SPEC.md), fixtures, and crash and duplicate rules. The probe is evidence for the [language ADR](../../RSI-R003-language-decision.md), not a start on S1. The [R002 prototype](../evidence/README.md) is unchanged and acts as the semantic oracle.

| Path | Contents |
| --- | --- |
| `py/probe.py` | Python 3 standard library only, `fcntl` lock |
| `go/main.go` | Go standard library only, Unix `syscall.Flock` (Windows needs `x/sys`) |
| `rust/` | `std` plus `serde_json =1.0.151` from the offline cargo cache; `std::fs::File::lock` |
| `ts/probe.ts` | Node 22 with native type stripping, standard library only, `O_EXCL` lockfile because Node has no lock API |
| `harness.py` | Conformance, concurrency, crash, and measurement harness |
| `results/run1.json`, `results/run2.json` | Raw output of two full runs |

## Method

- **Conformance.** Apply the same 10-event sequence through each CLI. Check:
  - identical-duplicate idempotence and conflict rejection
  - 16 invalid inputs
  - torn-tail tolerance and repair
  - rejection of a corrupt line, an undeclared task, and an arm switch
  - byte equality of the log and projection with Python
  - semantic agreement with `rsi_evidence.project`
- **Concurrency.** 8 processes each append 100 events, including 20 identical shared events, to one log at once. An independent Python reader validates every line.
- **Crash.** SIGKILL a 4,000-event bulk append at 0.4 to 1.0 s. The same implementation must then project and append. Five kill points per run.
- **Measurement.** Wall time from Python `perf_counter` around `subprocess.run`. Peak RSS from GNU `time -f %M`. Startup is the `version` command (40 runs). Projection uses a 20,000-event, 4.4 MB canonical log (7 runs). Bulk is 1,000 locked, fsynced appends in one process.

Two complete runs agree within about 5% for startup, RSS, and projection. Fsync-bound bulk times are noisier: Node took 9.3 s and 14.1 s.

## What it does not show

- No Windows or macOS execution. Go was only cross-built for darwin/arm64 and linux/arm64, and its windows/amd64 build fails on `syscall.Flock` as expected.
- Bulk append rereads the log for every event, so its cost is O(n²) and reflects that design choice, not the language. A real core would keep an ID index.
- In both runs, all 10 kill points per language landed between line writes. Torn tails were tested only by injection.
- All four parsers accepted duplicate JSON keys. The full contract must reject them.
- One author wrote all four implementations, with uneven fluency across languages.

## Rebuild and run

See the commands in [RSI-R003 § Reproduce](../../RSI-R003-language-decision.md#reproduce). Build outputs go to `build/`, which git ignores.
