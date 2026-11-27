# Changelog

## 1.1.0 (2026-11-27)

- Retrieve a bounded set of relevant lessons by problem and scope. Verify source links and applicability, and append corrections, retirement, and supersession to the existing ledger.
- Checkpoint ownership, exact revisions, run status, and remaining budget before costly work. Resume valid evidence, preserve concurrent edits, and coordinate appends through existing project controls.
- Preflight frozen evaluation inputs before running checks. Add an optional local Python checker for JSON contract and checkpoint consistency, with no command execution.
- Install the continuity reference and checker on both hosts. Add a bounded quickstart, pinned public workflow comparisons, and offline test cases.

## 1.0.0 (2026-11-27)

First stable release. The skill text, the installer, and the evidence below are the tested state of this tag.

- Workflow: classify checks as fixed, newly broken, still failing, or still passing. A newly broken pinned or gate check rejects the candidate. A pre-existing failure is recorded as an existing defect, and if it fails an applicable gate the decision is blocked instead of rejected.
- Workflow: key memory to recurring problem IDs, record predictions before evaluation and compare them with outcomes, record evaluation context, and re-verify lessons when the host, model, toolchain, or evaluator changes.
- Workflow: reserve a held-out check when tuning against specific cases, screen diffs for logic keyed to evaluator inputs or fixtures, weigh complexity and runtime cost, allow scoped removal of unproductive components, switch problems or exit after two stalled attempts, reuse measurements only in an exactly matching context, and record lessons only when the evidence supports them.
- Install: add `install.sh` for Claude Code (`~/.claude/skills` or a project's `.claude/skills`, invoked with `/software-rsi`) and Codex (`~/.agents/skills` or a project's `.agents/skills`). It copies files locally, never overwrites, and adds Claude's `disable-model-invocation: true` only to the installed copy. Add offline installer checks in `tests/test-install.sh`.
- Docs: Claude Code and Codex quickstarts, an evidence matrix, and `RESEARCH.md` with sources, the research-to-change mapping, and validation limits.
- Tests: `tests/test-install.sh` (offline, required) now also checks that the skill, README, and changelog versions agree. `tests/behavior/` holds an optional synthetic decision check for model runs.
- Verified live in Claude Code 2.1.332 and Codex CLI 0.172.0 headless runs, and that the manual-only setting stops Claude from starting the skill on its own. Decision comparisons against v0.1.0 are small and showed no measured improvement; see RESEARCH.md.
- v0.1.0 and its tag are unchanged.

## 0.1.0

- Initial public package of Software RSI with an explicit opt-in workflow for bounded software experiments.
- Includes project constraints, immutable baselines, fixed acceptance gates, local decisions, and append-only experiment memory.
- Includes a ledger template, synthetic examples, pilot and process reviews, and optional Codex discovery metadata.
- Published under the MIT License with Commons Clause License Condition v1.0.
