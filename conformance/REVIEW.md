# Conformance review packet (L1)

**Status** · Ready for founder and independent review. Nothing here has been independently reviewed yet.

## Evidence level, stated plainly

- **One author wrote everything here:** the contract, the 195 static cases and their expected bytes, both implementations (Go and the Python reference), the runner, the mutation check, and the synthetic legacy fixture. That author is Claude Opus 5.5, working in this repository.
- Agreement between Go, the Python reference, and the corpus is an **N-version consistency check by a single author**. It is not independent held-out evidence. A misreading of the contract shared by all three would pass.
- What lowers that risk without removing it:
  - The expected values are hand-written in [`v1/make_cases.py`](v1/make_cases.py), which imports no implementation.
  - The unchanged R002 prototype agrees on task semantics.
  - 12 planted mutants are all detected.
  - 11.2 million fuzz executions found no divergence from `encoding/json.Valid` and no unstable canonical form.
- **Synthetic data only.** No private ledger, store, or UnitUp data was read or reproduced. The legacy fixture reproduces only the **published aggregate counts** from R002.

## Reviewer checklist

Mark each item accept, reject, or change.

**Contract decisions**

1. Strict JSON:
   - duplicate keys are rejected after unescaping
   - grammar faults take precedence over duplicates
   - nesting depth is limited to 16
   - lone surrogates and invalid or overlong UTF-8 are rejected
   - a BOM is rejected
2. Numbers:
   - integers stop at 2^53 − 1 and allow no sign or fraction, so `1.0`, `1e0`, and `-0` are rejected
   - decimals allow at most 9 integer digits and 6 fractional digits, with no exponent
   - arithmetic is in exact millionths
   - a sum overflow is `E_RANGE`
3. `tokens` must be an integer, a deliberate break from R002, which accepted floats.
4. Timestamps:
   - one spelling per instant (no trailing-zero fraction, uppercase `Z`)
   - years run from 1970 to 9999
   - no leap seconds
5. Extension values must be a boolean, an integer, or a lowercase token. Free text, Unicode, nulls, objects, and arrays all fail. Is the token alphabet `[a-z0-9_.:-]` right for digests and labels?
6. Recall rule: `evidence_ids` is non-empty exactly when the disposition is `selected`. The IDs must be strictly ascending.
7. Order independence by rejection: `E_DECISION_DUP`, `E_TASK_REDECLARED`, `E_LINK` (one outcome per recall, on the same task), and `E_TASK_EXPERIMENT` (each task belongs to one experiment). Should a correction mechanism exist instead, for example a `decision.superseded` event in a future minor version?
8. Recall-only undeclared tasks count as `unlinked_recalls` rather than raising an error, as the protocol requires. All other undeclared events are errors.
9. Append replays the full log plus the batch through the projection rules before writing, so the log can never become unprojectable.
10. Legacy mapping: `unmapped` → `out_of_domain` and `no-match` → `no_match`. `ambiguous`, `ok`, and any other label fail the whole import. Imported events go to the never-declared task `legacy-unlinked`, and `ts` is the recording time.
11. Exit codes and error codes (CONTRACT §8). Diagnostics never echo input text.
12. Owner-only regular files only, opened without following symlinks.

**Implementation review (Go)**

13. Read `rsi/evidence/json.go` against RFC 8259 §§2–8. Focus on the string and escape handling, the surrogate pairs, and the number grammar.
14. Check that `fault_on.go` cannot appear in a default build. The build tag is `rsifault && unix`.
15. Check that no path writes without the exclusive lock. Check that readers take the shared lock and never truncate.
16. Decide whether to replace the hand-written parser with `encoding/json/v2` once a Go ≥ 1.27 toolchain is approved.

**Process**

17. Confirm that R002's `rsi_evidence.py`, its tests, and `harness-results.json` are unchanged: `git diff 2823b4e -- research/prototypes/evidence` is empty.
18. Confirm the public v1.1.0 files are unchanged (`SKILL.md`, `references/`, `scripts/`, `install.sh`) and `sh tests/test-install.sh` passes.

## Independently authored fixture plan (not yet executed)

The goal is held-out evidence that does not share the author's reading of the contract.

1. **Author.** A person or agent that has not seen `v1/make_cases.py`, `run.py`, or either implementation. They read only `CONTRACT.md` and the R002 documents. Record their identity as a role, never as a name.
2. **Location.** Write in a new directory, `conformance/v1-heldout/`, in the same case format with `rsi.conformance/1` steps and an expect object. Before any implementation runs, record the directory's SHA-256 in a commit message, so the fixtures are frozen first.
3. **Minimum coverage.** Write at least 60 cases covering:
   - each §2 step
   - each §3 field
   - each projection error
   - torn and corrupt logs
   - two legacy edge cases
   - at least 10 adversarial cases that the author designs to break the parser: escapes, numbers, and whitespace
4. **Run.** Point `run.py --impl all` at the held-out set. Generalizing the runner's case path is a one-line change. Report every disagreement. Resolve each by fixing the implementation or by amending the contract with a dated note. **Never edit a held-out expectation to make it pass.** If the author made a real mistake, record it as a separately reviewed erratum.
5. **Platforms.** Run the same corpus natively on macOS (arm64) and Windows. The Windows run requires an approved `LockFileEx` implementation. Until then every Windows log command is expected to fail with `E_PLATFORM`.
6. **Fuzz differential.** An independent reviewer may add a differential fuzz harness that runs the Go and Python implementations on the same random inputs. It was not built in this package.

## Remaining gates

| Gate | State | Next concrete step |
| --- | --- | --- |
| **L1** language-neutral corpus | Built. Go and the Python reference each pass 195 static cases on Linux. Go also passes 9 dynamic scenarios and the Python reference 8, since it has no fault build. Both pass 2 cross-implementation scenarios. | Independent review and the held-out set above |
| **L2** distribution decision | Open. Go is selected, but no binary channel is approved. | Founder decision on binary distribution and release process. Nothing is published until then. |
| **L3** production Go CLI | The development slice exists. Not release-ready. | After L1 and L2: a reviewed Windows lock, native CI on Linux, macOS, and Windows, the parser decision (item 16), and signed checksums |
| **S1** evidence substrate | Contract tests pass, and the importer reproduces the reconciled counts from the synthetic fixture. | Accept the contract. Then build a read-only exporter from a copy of the real legacy store to `rsi.legacy-receipt/1`. That needs separate approval: private data stays outside the repository, and only aggregate counts may be reported. |
| **S2** synthetic protocol run | Not started, by design | Starts only after the contract is accepted. Needs synthetic task repositories, a stub agent, a randomization list, and budget enforcement. No model-benefit claim is made before it runs. |
