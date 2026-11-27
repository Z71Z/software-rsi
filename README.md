<p align="center">
  <img src="assets/software-rsi-logo.png" width="72" height="72" alt="">
</p>

<h1 align="center">Software RSI</h1>

<p align="center">
  <strong>A coding-agent workflow inspired by Google and DeepMind's recursive self-improvement research.</strong><br>
  Agents improve software through measurable experiments and shared memory of successes and failures.
</p>

<p>
  <img src="assets/software-rsi-hero.png" width="100%" alt="A cyan switchback track passes through an amber checkpoint.">
</p>

Software RSI (Recursive Software Improvement) lets successive coding agents build on each other's work instead of starting over. Each agent inherits the accepted codebase and a shared experiment ledger that records what was tried, what was predicted, what was measured, and why each change was accepted, rejected, or blocked, including the failed attempts. It then runs one bounded experiment against a fixed baseline and fixed acceptance gates. Only a change that passes joins the accepted codebase. Every outcome, pass or fail, goes into the ledger so the next agent does not repeat it. The loop improves project software. Model weights, prompts, capabilities, and authority are outside its scope.

**Inspired by research, not a validated result.** The design adapts ideas from published Google Cloud AI and Google DeepMind work on recursive self-improvement of agent harnesses and on evolutionary coding agents: memory grouped by recurring problem (SIM), regression-aware gating (GUARD), regularized and bounded edits (RRSI), and candidates selected by automated evaluation (AlphaEvolve). [RESEARCH.md](RESEARCH.md) links each source and states what was adapted and what was left out. Those papers report results on research benchmarks, mostly for agent harnesses, not for product software. Applying them to real codebases is an unvalidated adaptation, and in this project's small synthetic comparison with v0.1.0 no measurable improvement was found. Software RSI is an independent project, not affiliated with or endorsed by Google or DeepMind.

**What it needs.** The skill runs one bounded experiment at a time. Repeated cycles, where one agent hands off to the next, need an orchestrator you authorize: a person who starts each session, or a scheduler and agent facilities your project permits. The skill creates no schedules and grants no permissions. Gains are not guaranteed, and a cycle can end with a rejected, inconclusive, or blocked result, which is recorded too.

**Version 1.0.0** · [Source-available license](LICENSE) · [Skill instructions](SKILL.md) · [Experiment template](references/experiment.md) · [Research basis](RESEARCH.md) · [Changelog](CHANGELOG.md)

## Quickstart

1. Install the skill for your agent as described below.
2. In your project, specify the objective, scope, budget, accepted baseline revision, and required checks. Use the project's existing authorization and review rules.
3. Invoke the skill explicitly and start with one experiment.

In Claude Code, start the message with the slash command:

> /software-rsi Run one bounded experiment on this project. Use the current accepted revision and tests, stay within the approved scope and budget, and record the result.

In Codex:

> Use $software-rsi to run one bounded experiment on this project. Use the current accepted revision and tests, stay within the approved scope and budget, and record the result.

## Install

The package uses the Agent Skills layout. [`SKILL.md`](SKILL.md) is the single canonical skill for every host, [`references/`](references/experiment.md) holds the ledger template, and [`agents/openai.yaml`](agents/openai.yaml) supplies optional Codex metadata that disables implicit invocation.

Clone the repository at the `v1.0.0` tag, or download that release's source archive, and review [`install.sh`](install.sh). It copies files from the local checkout and performs no downloads, settings changes, or permission changes. From the checkout, run one of these commands in a POSIX shell. Running it with `sh` works even if an archive dropped the executable bit:

```sh
sh install.sh claude                       # ~/.claude/skills/software-rsi
sh install.sh claude --project /path/repo  # /path/repo/.claude/skills/software-rsi
sh install.sh codex                        # ~/.agents/skills/software-rsi
sh install.sh codex --project /path/repo   # /path/repo/.agents/skills/software-rsi
```

The installer copies `SKILL.md`, `LICENSE`, and `references/experiment.md`. For Claude Code it adds `disable-model-invocation: true` to the installed frontmatter, so Claude runs the skill only when you type `/software-rsi`. Per the Claude Code docs, the same setting also keeps a session-scoped scheduled task from running the skill as its prompt. The skill creates no schedules of its own. That key stays out of the canonical file because Codex's skill validator rejects keys it does not recognize. For Codex it also copies `agents/openai.yaml`. The installer refuses to touch an existing destination and refuses a project whose `.claude` or `.agents` entry is a symlink. To upgrade, move the old copy out of the skills directory yourself and rerun the installer. To uninstall, delete the installed `software-rsi` directory. Install in one scope per host, because both hosts also discover a same-named copy in the other scope. Claude Code then prefers the personal copy.

Without a POSIX shell, copy the same files into the destination by hand. For Claude Code, add `disable-model-invocation: true` before the closing `---` of the frontmatter.

| Host | Evidence (Linux, November 27, 2026) | Invocation |
| --- | --- | --- |
| Claude Code 2.1.332 | Loaded as a personal and a project skill in a disposable HOME and project, and `claude plugin validate --strict` passed. A headless `claude -p "/software-rsi ..."` run in a project install loaded the skill and answered from its text. With the manual-only setting, a natural-language request matching the description did not trigger the skill in 0 of 3 runs. Without the setting it did in 3 of 3. | `/software-rsi` works. |
| Codex CLI 0.172.0 | An offline app-server `skills/list` probe found the user-scoped copy from two unrelated directories and the repo-scoped copy in the project. `quick_validate.py` passes on the canonical and installed `SKILL.md`. A headless `codex exec "Use $software-rsi ..."` in a project install answered from the skill's text. | `$software-rsi` works. |
| Codex or Claude in T3 | Not separately verified. T3 uses each host's own discovery. | Untested |
| Antigravity and other hosts | Not verified. Point the agent at `SKILL.md` manually. | Manual |

These runs show that each host finds, loads, and follows the skill. They do not show that the loop improves a real project. See the [research basis](RESEARCH.md#validation-status) for what was and was not measured.

For manual use, keep the package accessible to the agent and use this prompt, substituting the actual path:

> Read Software RSI at `<absolute-path-to-SKILL.md>`. Use its workflow for one experiment within this project's approved scope and current constraints.

A Claude Code plugin or marketplace is not offered. A plugin would put the skill under a plugin namespace, and keeping the manual-only setting would require the Claude-only key in the shared `SKILL.md`. A plain skill directory is simpler and is supported by both hosts.

## The loop

```mermaid
flowchart LR
    A["Set constraints and pin baseline"] --> B["Observe and pick a hypothesis"]
    B --> C["Freeze evaluation criteria"]
    C --> D["Build one isolated candidate"]
    D --> E["Evaluate against baseline"]
    E --> F["Record decision and lesson"]
    F -->|"Accepted descendant"| A
    F -->|"Rejected, inconclusive, or blocked"| G["Keep baseline and reassess"]
    G -->|"Evidence and budget remain"| B
```

Hard gates include security, privacy, data integrity, approved behavior, and test integrity. A failed gate or a newly broken check that passed on the baseline rules out acceptance regardless of the measured gain. Checks that already failed on the baseline are recorded as existing defects instead of being blamed on the candidate. Use approved data, permissions, and review. Keep the project ledger append-only. Release actions follow the project's existing controls. The skill is opt-in guidance with no runtime dependencies or bundled scheduler. Stop when budget, evidence, or expected returns run out.

## Example experiment

All numbers are hypothetical. Each candidate is compared with the same 40 ms baseline before any baseline update.

| Step | Parser optimization |
| --- | --- |
| Hypothesis | Reusing a buffer can reduce median parse time by at least 10% while preserving output. |
| Baseline | Pin the accepted revision and a synthetic fixture. Median is 40 ms and p95 is 55 ms, with 2% baseline variation across batches. |
| Evaluation | Before editing, fix the fixture, evaluator revision, equal warmups, and 30 measured runs per revision. Require identical output, passing tests, at most 3% baseline variation, and at most a 3% p95 increase. |
| Accepted candidate | Buffer reuse reaches 35 ms median and 51 ms p95. Outputs match, all 82 tests pass on both revisions, and required review passes. Advance the local baseline after checking ancestry. |
| Rejected candidate | A shortcut reaches 31 ms median and drops an empty field. Record the output regression and preserve the prior accepted baseline. |
| Lesson | Compare equivalent outputs alongside timing. Carry forward only the measured gain that preserves behavior. |

The [research basis](RESEARCH.md) explains which safeguards come from recent harness self-improvement research, what was not adopted, and what remains unvalidated for product code.

See [contribution guidance](CONTRIBUTING.md) for proposing changes and [security reporting](SECURITY.md) for sensitive reports.

## License

Software RSI is source-available under the **MIT License with Commons Clause License Condition v1.0**. You can use and modify the skill for your own work, including commercial work, and build and sell distinct products that add their own value.

Separate permission is required to sell a product or service whose value comes entirely or substantially from Software RSI’s functionality. Examples include reselling a lightly rebranded copy, charging for hosting the skill as the product, or charging for support or consulting whose value is substantially derived from the skill. Preserve the copyright, attribution, and complete license notices when redistributing copies or substantial portions.

The licensor grants rights to the extent it has them. The license makes no claim over independently developed ideas. For separate commercial permission, open a repository issue to request contact and keep business details private. The [full license](LICENSE) governs.
