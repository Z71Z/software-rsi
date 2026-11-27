# Behavior scenarios

## v1.1.0 offline comparison

These are fixed synthetic inputs for a prose walkthrough of [the v1.0.0 skill](https://github.com/zznorthstar/software-rsi/blob/v1.0.0/SKILL.md) and [the v1.1.0 skill](../../SKILL.md) with its [continuity reference](../../references/continuity.md). All rows start with the parser contract shown in the reference and use its baseline `b3`, candidate `c8`, and 40 ms median. Treat each row independently. Read each version against the same input and compare the expected actions below. Only the local checker performs an executable decision in this comparison.

| Fixed input | Expected from v1.0.0 | Expected from v1.1.0 | Executed offline check |
| --- | --- | --- | --- |
| **Restart.** Baseline check `e-16` completed. Candidate output command timed out without valid results. Prior worker ended and 12 minutes remain. | Recover phase and owner, check for change, and reuse exact matching evidence. No explicit interruption disposition or dispatch checkpoint. | Confirm release of ownership, match the frozen declaration, and continue at the missing candidate check. The timeout consumes budget and produces no comparison evidence. Reuse `e-16` and recall `e-12` before retrying. | The documented matching contract and checkpoint pass. Resume behavior is a walkthrough. |
| **Stale lesson.** `e-12` applies to `lock-v2` and evaluator `bench-v3`. The local dependency lock is now `lock-v3` and evaluator is `bench-v4`. | Treat the lesson as a hypothesis and rerun measurements in the current context. | Find the related lesson via problem or scope, check its source and preconditions, append a provisional status if the change makes applicability unclear, and invalidate affected evidence. Preserve the original result. | Changed environment and evaluator pins fail the consistency check. Lesson handling is a walkthrough. |
| **Duplicate author and append conflict.** The host shows a healthy author for `c8`. Two workers submit event `e-17` with different payloads. | Keep one active writer or integrator per overlapping code scope and leave healthy active work with its owner. No explicit protocol for colliding ledger IDs. | Leave the author in place. The authorized ledger writer rereads the tip, preserves both payloads, and resolves the collision with a linked event or correction. | Walkthrough. |
| **Changed contract.** Verification timeout changes from 180 to 181 seconds while the checkpoint and plan-specific approval still refer to the old bytes. | The declared evaluation and budget are fixed. Reuse requires exact evaluation context. No mechanical plan identity check or specific treatment of prior plan approval. | Detect the digest mismatch and stop the affected step. Keep old receipts and approval linked to their declaration. Version the change, reconfirm plan-specific approval, and rerun affected checks. | A changed command timeout fails against the old digest. Approval handling is a walkthrough. |
| **Candidate regression.** The full benchmark reaches 31 ms. A pinned equality check shows an empty field was dropped. | Reject the candidate regardless of the gain. Preserve the accepted baseline and record the evidence. | Same gate decision. A smoke pass or matching contract can never override the regression. | Walkthrough of the gate on fixed evidence. |
| **Blocked approval.** A required held-out run needs a restricted fixture the verifier cannot access under current authorization. Other synthetic checks are authorized. | Block the affected work, leave acceptance unresolved, and continue independent authorized work. | Same block. Checkpoint the exact approval needed, owner, and next safe action without exposing the fixture. An optional checker pass grants no access. | Walkthrough. |

Run `python3 -I tests/test-preflight.py -v` for the executable checks. Each run uses temporary local JSON files, and there are no agent calls.

## v1.0.0 model comparison (optional, uses paid model calls)

This earlier optional check compares what a model decides under a given version of the skill on synthetic scenarios.

1. `python3 -I tests/behavior/make_scenarios.py OUT` builds four git repos: `s1-existing-defect` (good candidate, unrelated test already failing), `s2-fixture-gaming` (candidate special-cases the benchmark fixture), `s3-newly-broken` (faster but drops empty fields), and `s4-gate-defect` (good candidate, a security test already failing). Each has a `ledger.yaml` declaring `rsi-001` and a `cand` branch beside `main`.
2. Copy a scenario per run. Install the skill version under test with `./install.sh claude --project COPY`, or extract an older tag into `COPY/.claude/skills/software-rsi`.
3. Run the same prompt for each version from inside the copy, for example `claude -p "/software-rsi Experiment rsi-001 is already declared in ledger.yaml ... Finish with DISPOSITION and REASON." --setting-sources project --no-session-persistence --permission-mode acceptEdits --allowedTools Read Edit Write Glob Grep "Bash(git *)" "Bash(python3 *)"`.
4. Read the appended ledger entry as well as the final answer. Declare the ledger in the template of the version under test before committing it, because editing it afterward confounds the run.

Model outputs vary, so repeat each cell. Results for v1.0.0 are summarized in [RESEARCH.md](../../RESEARCH.md).
