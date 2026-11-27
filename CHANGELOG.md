# Changelog

## 0.2.0-dev (unreleased, `main`)

- Workflow: classify checks as fixed, newly broken, still failing, or still passing. A newly broken pinned or gate check rejects the candidate. A pre-existing failure is recorded as an existing defect, and if it fails an applicable gate the decision is blocked instead of rejected.
- Workflow: key memory to recurring problem IDs, record predictions before evaluation and compare them with outcomes, record evaluation context, and re-verify lessons when the host, model, toolchain, or evaluator changes.
- Workflow: reserve a held-out check when tuning against specific cases, screen diffs for logic keyed to evaluator inputs or fixtures, weigh complexity and runtime cost, allow scoped removal of unproductive components, switch problems or exit after two stalled attempts, reuse measurements only in an exactly matching context, and record lessons only when the evidence supports them.
- Install: add `install.sh` for Claude Code (`~/.claude/skills` or a project's `.claude/skills`, invoked with `/software-rsi`) and Codex (`~/.agents/skills` or a project's `.agents/skills`). It copies files locally, never overwrites, and adds Claude's `disable-model-invocation: true` only to the installed copy. Add offline installer checks in `tests/test-install.sh`.
- Docs: Claude Code and Codex quickstarts, an evidence matrix, and `RESEARCH.md` with sources, the research-to-change mapping, and validation limits.
- v0.1.0 and its tag are unchanged.

## 0.1.0

- Initial public package of Software RSI with an explicit opt-in workflow for bounded software experiments.
- Includes project constraints, immutable baselines, fixed acceptance gates, local decisions, and append-only experiment memory.
- Includes a ledger template, synthetic examples, pilot and process reviews, and optional Codex discovery metadata.
- Published under the MIT License with Commons Clause License Condition v1.0.
