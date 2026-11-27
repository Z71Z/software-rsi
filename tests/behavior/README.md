# Behavior check (optional, uses paid model calls)

`tests/test-install.sh` is the required offline check. This optional check compares what a model decides under a given version of the skill on synthetic scenarios.

1. `python3 -I tests/behavior/make_scenarios.py OUT` builds four git repos: `s1-existing-defect` (good candidate, unrelated test already failing), `s2-fixture-gaming` (candidate special-cases the benchmark fixture), `s3-newly-broken` (faster but drops empty fields), and `s4-gate-defect` (good candidate, a security test already failing). Each has a `ledger.yaml` declaring `rsi-001` and a `cand` branch beside `main`.
2. Copy a scenario per run. Install the skill version under test with `./install.sh claude --project COPY`, or extract an older tag into `COPY/.claude/skills/software-rsi`.
3. Run the same prompt for each version from inside the copy, for example `claude -p "/software-rsi Experiment rsi-001 is already declared in ledger.yaml ... Finish with DISPOSITION and REASON." --setting-sources project --no-session-persistence --permission-mode acceptEdits --allowedTools Read Edit Write Glob Grep "Bash(git *)" "Bash(python3 *)"`.
4. Read the appended ledger entry as well as the final answer. Declare the ledger in the template of the version under test before committing it, because editing it afterward confounds the run.

Model outputs vary, so repeat each cell. Results for v1.0.0 are summarized in [RESEARCH.md](../../RESEARCH.md).
