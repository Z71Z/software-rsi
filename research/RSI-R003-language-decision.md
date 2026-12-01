# RSI-R003 · Architecture decision record: implementation language

**Date** · 2026-11-30 · **Status** · **Accepted in part. Go was selected by the founder on 2026-11-30**; see [Founder decision](#founder-decision-2026-11-30). The original "Proposed" analysis below is unchanged. This record does not ship S1 and does not authorize a release, binary publication, installation, or live use.

## Founder decision (2026-11-30)

The founder selected **Go as the primary implementation language** for the next Software RSI core, runtime, and standalone CLI. Go is the selected language, not just the preferred candidate. The decision covers architecture and local development only. It does **not** approve any of the following:

- publishing binaries
- a binary distribution channel (gate L2)
- a release
- installing into `~/.agents`, `~/.claude`, or any live project
- scheduling
- any change to the public v1.1.0 skill

Consequences recorded with the decision:

- **Python's role narrows.** Python stays as the independent reference oracle and conformance-runner language, and as the evaluator and statistics layer. It also stays for migration compatibility, and `scripts/preflight.py` keeps shipping inside the v1.1.0 skill. No new Python production core is built, and no other runtime is added.
- **Toolchain constraint.** Development uses the local Go 1.25.0 with `GOTOOLCHAIN=local GOPROXY=off`, the standard library only, and `CGO_ENABLED=0`. There are no downloads and no new dependencies. `golang.org/x/sys` is not used yet.
- **Strict JSON without json/v2.** Decision 3 below made Go conditional on Go ≥ 1.27 strict `encoding/json/v2`. The development core instead uses its own strict RFC 8259 parser on stable standard-library APIs. It never relies on permissive `encoding/json` v1 behavior or on the experimental v2. The shared corpus and a fuzz target check the parser. Whether to swap it for json/v2 once a Go ≥ 1.27 toolchain is approved is an open review question; it is not a precondition for development.
- **Release readiness stays deferred.** Readiness needs independent review of the parser and corpus, a verified toolchain, Windows locking (`LockFileEx`, which is currently refused with `E_PLATFORM`), and conformance on macOS and Windows. None of these is claimed. Linux is the only platform tested.
- **Current state.** The S1 slice is documented in [`rsi/README.md`](../rsi/README.md), and the conformance suite in [`conformance/`](../conformance/CONTRACT.md).

**Context** · Follows [RSI-R002](RSI-R002-architecture.md). The Python prototype in [`prototypes/evidence`](prototypes/evidence/README.md) is a research artifact, not a language commitment. The Software RSI workflow in the private engineering project is suspended until independent practical benefit is shown. Nothing here changes that.

**Evidence** · [`prototypes/lang-probe`](prototypes/lang-probe/README.md) contains one matched, disposable probe implemented four times. All four use the same event subset, fixtures, crash and duplicate rules, and harness. Two full runs were made on one Linux host. Every measured number below comes from those runs.

## Decision

1. **Architecture first.** The source of truth is an append-only JSONL log with a versioned contract and canonical bytes. Projections are deterministic and every index can be rebuilt. The CLI and JSON boundary is the only integration surface. These choices are independent of language and matter more than the language does.
2. **Language-neutral conformance corpus as the normative specification.** Fixture events, invalid inputs, crash cases, and expected canonical bytes and projections define the contract. Any implementation must pass the whole corpus before release. The probe harness is the seed of this corpus.
3. **Go for the durable core CLI, but only once a standalone binary channel is approved.** Use the standard library plus `golang.org/x/sys` for Windows file locks, `CGO_ENABLED=0`, and Go ≥ 1.27 for stable strict `encoding/json/v2`. No SQLite in the core until a measured need appears.
4. **Python stays as the independent reference oracle, conformance and evaluation harness, and statistics layer.** Until a binary channel exists, it is also the shipping implementation inside the skill folder, as `scripts/preflight.py` already is.
5. **No Rust now.** No TypeScript core. TypeScript is acceptable only as a thin host adapter, such as an MCP shim, that shells out to the CLI.

## How this challenges the preliminary hypothesis

The hypothesis was "Go for infrastructure, Python for research and statistics, Rust only where a measured requirement warrants it". The language ranking survives, but three parts of it do not hold as stated.

- **Rust's trigger is not performance.** At realistic RSI volumes, performance does not tell the languages apart. The private pilot produced 14 recall receipts and a ledger of about 700 lines over several days. Go projected a 20,000-event log in about 300 ms. Rust's real advantages are correctness and safety:
  - exhaustive enums over the closed contract vocabularies
  - cross-platform file locking in `std`
  - no garbage collector, which matters if the core is embedded in a host

  The trigger for Rust should therefore be in-process embedding or an untrusted-input service, not latency.
- **Go is not safe by default for this contract.** The v1 `encoding/json` that ships in 1.25 has three relevant behaviors:
  - it decodes numbers to `float64`, losing the difference between `1` and `1.0`
  - it matches struct fields case-insensitively
  - it accepts duplicate keys and replaces invalid UTF-8

  The probe needed `UseNumber` and hand-written canonicalization. A local test of `encoding/json/v2` (an experiment flag in 1.25, stable since [Go 1.27](https://go.dev/doc/go1.27)) rejected all five hazards: duplicate names, `1.0` into an integer field, case-mismatched names, invalid UTF-8, and unknown members. Choosing Go is therefore conditional on Go ≥ 1.27 with strict v2 decoding. Go also has no cross-platform file lock in its standard library: the probe's Windows build failed on `syscall.Flock`.
- **Python is more than a research tool.** It is the independent second implementation that keeps the contract honest, a form of N-version checking that fits the evaluator-independence principle. It is also the best runtime for as long as RSI ships as a skill folder. Folding it into "research only" would lose both roles.

## Requirements, weights, and scores

Scores run from 1 (poor) to 5 (strong). Each score cites probe evidence (P) or documentation (D). Weights reflect the needs set out in R002. Research and statistics tooling has weight 0 here because it stays in Python whatever the core language is.

| Criterion (weight) | Rust | Go | Python | TS/Node | Basis |
| --- | :-: | :-: | :-: | :-: | --- |
| C1 Contract correctness and determinism (18) | 5 | 4 | 3 | 2 | P: every language needed explicit canonical numbers (Python prints `15.0`). P: JS cannot tell `1.0` from `1` without V8 reviver source access. P: a Rust `Map` index panicked on a missing key and needed a fix. D: Go json v2 strict. |
| C2 Durability, locking, crash recovery (16) | 5 | 4 | 3 | 1 | P: after kill -9, Go, Rust and Python recovered in 10/10 trials each. Node's lockfile went stale in 10/10, and the next append timed out after 10 s. D: Rust `File::lock` has been stable since 1.89. Go flock is Unix-only; Python `fcntl` is Unix-only. |
| C3 Portability and offline single artifact (14) | 3 | 5 | 3 | 2 | P: Go CGO-free builds for darwin/arm64 and linux/arm64 from Linux succeeded. Only the Linux Rust target is installed; cross-compiling for macOS needs Apple's SDK, which in practice means native CI runners. Python and Node need an installed runtime. D: Node single-executable apps are stability 1.1. |
| C4 Supply chain and licensing (12) | 3 | 5 | 5 | 2 | P: Go and Python used the standard library only. Rust compiled serde_json plus 4 transitive crates; the lockfile lists 11 third-party entries. Three of the compiled crates run build scripts at compile time. Node's missing lock forces a dependency or a redesign. |
| C5 Maintainability and review (14) | 3 | 5 | 4 | 3 | Judgement: Go is small and uniform, compiles in seconds, and is covered by the Go 1 compatibility promise. Rust has the highest review burden. |
| C6 Interop and optional local service (8) | 4 | 5 | 4 | 5 | Go has `net/http` and `os/exec` in its standard library. TypeScript is the native ecosystem for MCP SDKs. |
| C7 SQLite path, optional index (6) | 3 | 3 | 5 | 2 | P: Python's `sqlite3` is built in (3.46.1 here). Node's `node:sqlite` prints an experimental warning on v22.23.3. D: Go needs either CGO (mattn) or a large transpiled pure-Go driver (modernc, SQLite 3.54.1). Rust's rusqlite `bundled` needs a C toolchain per target. |
| C8 Tests and diagnostics (7) | 5 | 5 | 4 | 3 | Go has built-in fuzzing and a race detector. Rust has clippy, miri, and fuzzing through crates. |
| C9 Startup, memory, throughput (5) | 5 | 4 | 3 | 2 | P: see the results below. Not a demonstrated bottleneck. |
| **Weighted total (out of 100)** | **80.0** | **89.8** | **73.0** | **45.8** | |

**Sensitivity.** Go leads under a correctness-heavy profile, where C1 and C2 together carry 50 points: 87.4 against Rust's 84.9. It also leads under a performance-heavy profile with C9 at 20: 88.5 against 82.6. Rust overtakes Go only when 18 points move from portability and maintainability to correctness and durability. If RSI stays a skill folder with no binary channel, C3 favors Python and the totals become Go 81.4, Python 78.6, Rust 77.2. **The distribution model, not raw capability, decides between Go and Python.**

## Probe results (Linux x86-64, 20 CPUs, ext4, two runs)

Toolchains: Python 3.14.4, Go 1.25.0, rustc 1.100.0, Node 22.23.3. Medians are over 40 runs for startup and 7 runs for projection.

| Measure | Python | Go | Rust | TS/Node |
| --- | ---: | ---: | ---: | ---: |
| Conformance: 16 invalid cases, duplicate, conflict, torn tail, corrupt line, undeclared task, arm switch | pass | pass | pass (after one panic fix) | pass |
| Log and projection bytes identical to Python; semantic agreement with the R002 oracle | yes | yes | yes | yes |
| 8 concurrent writers, 660 expected unique events (both runs) | 660, 0 corrupt | 660 | 660 | 660 |
| kill -9 mid-bulk, then project and append (5 trials per run) | 10/10 ok | 10/10 ok | 10/10 ok | 10/10 **stale lock, append fails** |
| Startup `version`, median ms (run 1 / run 2) | 22.4 / 23.4 | 1.86 / 1.80 | 0.74 / 0.72 | 89.8 / 90.0 |
| Startup peak RSS, KB | 12,208 | 2,860 | 2,160 | 79,416 |
| Cold single append, median ms | 27.2 / 26.2 | 4.5 / 5.0 | 3.3 / 3.4 | 110 / 95 |
| Project 20,000 events (4.4 MB), median ms | 614 / 586 | 303 / 301 | 120 / 117 | 415 / 395 |
| Project peak RSS, KB | 58,556 | 55,660 | 52,400 | 134,888 |
| 1,000 locked, fsynced appends in one process, s | 15.1 / 14.7 | 10.1 / 9.9 | 3.9 / 3.6 | 9.3 / 14.1 |
| Release artifact | source file | 2.3 MB static | 0.46 MB | source file plus runtime |

**Limits.**

- Results come from one host and one filesystem, with no Windows or macOS execution.
- Bulk append rereads the whole log for every event (O(n²)), so the cost of that design choice dominates, together with fsync. An ID index removes it. Do not read these numbers as language throughput.
- In both runs, all 10 kill points per language fell between whole-line writes. Torn-tail handling was verified only by injecting a fragment.
- All four parsers accepted duplicate JSON keys. The subset specification did not score that case. The full contract must reject duplicates.
- The same author wrote all four implementations and the harness. Fluency differs across languages, and the Rust panic shows it.

## Strongest counterargument: Rust

The core is a small, long-lived, correctness-critical store. That is where Rust is strongest:

- Sum types encode the closed vocabularies.
- Exhaustive matching catches contract drift at compile time.
- Cross-platform locking is in `std`.
- It produced the smallest and fastest artifact: 0.7 ms startup and 2.5× faster projection than Go.
- It has no garbage collector and no runtime, and could later be embedded as a library.

Go's json v1 pitfalls, the shortcut of decoding into `map[string]any`, and its zero values are classes of bug that Rust rules out. **Rebuttal.** Those Go risks are mitigated by strict json v2, by the conformance corpus, and by Go's native fuzzing. Rust's costs are real for a project of this size: a higher review burden, macOS and Windows builds that need native CI runners, a crates.io supply chain, and its own pitfalls, such as the panic this probe found. None of Rust's advantages answers a requirement that RSI has today.

## Conditions that reverse the decision

- **Switch to Rust if:** the core must run in-process inside a host harness (C ABI or WASM library) rather than as a subprocess; or a long-running local service that parses untrusted concurrent input is approved; or measured p95 latency per decision-point call exceeds 100 ms, or a rebuild exceeds 10 s, at realistic scale *after* algorithmic fixes; or the maintainers are Rust-fluent and native macOS and Windows CI is available.
- **Stay Python-only if:** RSI remains distributed only as a skill folder with no separate signed binary release, and Windows multi-writer support is not required, since `msvcrt.locking` can be evaluated for that. Revisit at S4.
- **Consider TypeScript only if:** an in-process MCP or ACP integration becomes the primary interface and a reviewed lock or SQLite dependency is accepted. Even then, the CLI remains the authority.
- **Reject Go if:** Go ≥ 1.27 strict v2 decoding is unavailable to the maintainers' toolchain, or `x/sys` locking fails Windows conformance.

## Phased plan, each phase gated by owner approval

| Phase | Work | Stays Python | Go/no-go gate |
| --- | --- | --- | --- |
| L0 (now) | This ADR and probe. The R002 prototype is unchanged. | Everything | Owner accepts or rejects the ADR |
| L1 | Promote the probe harness into a language-neutral conformance corpus covering the full `rsi.event/1` contract, including duplicate keys, invalid UTF-8, numeric edge cases, and upcasters. Python reference passes. | Reference, corpus runner, statistics | Corpus reviewed independently |
| L2 | Distribution decision: skill-folder only, or a separate binary release with checksums | — | Owner decision. If skill-folder only, stop here with Python. |
| L3 | Go core CLI (`rsi event append`, `project`, `report`) using stdlib, `x/sys`, json v2, and CGO-free builds. CI on Linux, macOS, and Windows runners. | Oracle and statistics; skill-embedded checker remains | Full corpus passes on 3 operating systems. Byte-identical output to the Python oracle. Fuzzing finds no divergence over an agreed budget. |
| L4 | An optional index, SQLite or a derived file, only if a measured projection cost exceeds budget | Research queries via `sqlite3` | Measured need; CGO-free driver choice reviewed |

**Costs and risks.**

- Two implementations of one contract can drift. The corpus mitigates this and blocks any release on divergence.
- A Go toolchain upgrade to ≥ 1.27 is required. The local toolchain is 1.25.0.
- Multi-platform CI is needed for L3.
- Packaging changes would follow the skill's install policy: no downloads at install time. A binary channel therefore needs its own release process and review.

## Reproduce

```sh
cd research/prototypes/lang-probe
(cd go && CGO_ENABLED=0 GOPROXY=off go build -trimpath -ldflags="-s -w" -o ../build/probe-go .)
(cd rust && CARGO_TARGET_DIR=../build/rust-target ~/.cargo/bin/cargo build --release --offline \
   && cp ../build/rust-target/release/probe-rust ../build/)
python3 -I harness.py --conformance-only    # about 20 s
python3 -I harness.py > results/runN.json   # about 3 min, includes 50 s of Node lock timeouts
```

Sources were read on 2026-11-30 unless marked otherwise:

- [Rust 1.89.0 release](https://blog.rust-lang.org/2025/08/07/Rust-1.89.0/), which stabilized `File::lock`
- [Go 1.27 release notes](https://go.dev/doc/go1.27), which make `encoding/json/v2` stable
- [modernc.org/sqlite](https://pkg.go.dev/modernc.org/sqlite) platform table
- [Node.js single executable applications](https://nodejs.org/api/single-executable-applications.html), v26.13.1 docs, stability 1.1
- Local toolchain behavior verified with `go doc`, a `rustc` compile, and Node REPL checks

No dependency was fetched. **Disclosure.** Compiling the cached crates offline (serde_json, serde_core, itoa, memchr, zmij) executed the `build.rs` scripts of serde_core, serde_json, and zmij. These were read afterwards: they only query the rustc version and target cfg. No other third-party code ran. Every probe used only synthetic data.
