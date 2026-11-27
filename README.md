<p align="center">
  <img src="assets/software-rsi-logo.png" width="72" height="72" alt="">
</p>

<h1 align="center">Software RSI</h1>

<p align="center">
  <strong>Recursive Software Improvement for coding agents.</strong><br>
  Run bounded experiments, measure each change against a fixed baseline, and carry forward what passes.
</p>

<p>
  <img src="assets/software-rsi-hero.png" width="100%" alt="A cyan switchback track passes through an amber checkpoint.">
</p>

Large codebases accumulate improvement ideas faster than teams can verify them. Software RSI gives coding agents a repeatable way to prioritize real defects and worthwhile optimizations, test small candidates, and keep the evidence for the next session. The loop improves project software. Model weights, prompts, capabilities, and authority are outside its scope.

**Version 0.1.0** · [Source-available license](LICENSE) · [Skill instructions](SKILL.md) · [Experiment template](references/experiment.md) · [Changelog](CHANGELOG.md)

## Quickstart

1. Install the skill or open its instructions using the manual option below.
2. In your project, specify the objective, scope, budget, accepted baseline revision, and required checks. Use the project's existing authorization and review rules.
3. In Codex, invoke the skill explicitly. Start with one experiment.

> Use $software-rsi to run one bounded experiment on this project. Use the current accepted revision and tests, stay within the approved scope and budget, and record the result.

## Install

The package uses the Agent Skills layout. [`SKILL.md`](SKILL.md) is the entry point, [`references/`](references/experiment.md) holds the ledger template, and [`agents/openai.yaml`](agents/openai.yaml) supplies optional Codex metadata and disables implicit invocation.

Download the [v0.1.0 source](https://github.com/zznorthstar/software-rsi/releases/tag/v0.1.0) and unpack it. From the source directory, run this in a POSIX shell to install into Codex's user-scoped skill directory:

```sh
skill_dir="$HOME/.agents/skills/software-rsi"
mkdir -p "$HOME/.agents/skills" &&
  mkdir "$skill_dir" &&
  mkdir "$skill_dir/agents" "$skill_dir/references" &&
  cp SKILL.md LICENSE "$skill_dir/" &&
  cp agents/openai.yaml "$skill_dir/agents/openai.yaml" &&
  cp references/experiment.md "$skill_dir/references/experiment.md"
```

The command stops if the destination already exists. Start from the package root with the required files present. Open a fresh Codex session from your project and use the quickstart prompt.

| Environment | Discovery evidence and usage |
| --- | --- |
| Codex CLI 0.172.0 on Linux | An offline `skills/list` probe found the installed public package as an enabled user-scoped skill from two unrelated working directories. |
| Codex in T3 v0.1.10 | The bundled implementation uses Codex's discovery API. Live picker behavior and invocation have yet to be verified. |
| Claude, Antigravity, and other hosts | Automatic discovery has yet to be verified. Use the manual option if your agent can read local files and follow project instructions. |

For manual use, keep the package accessible to the agent and use this prompt, substituting the actual path:

> Read Software RSI at `<absolute-path-to-SKILL.md>`. Use its workflow for one experiment within this project's approved scope and current constraints.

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

Hard gates include security, privacy, data integrity, approved behavior, and test integrity. A failed gate rules out acceptance regardless of the measured gain. Use approved data, permissions, and review. Keep the project ledger append-only. Release actions follow the project's existing controls. The skill is opt-in guidance with no runtime dependencies or bundled scheduler. Stop when budget, evidence, or expected returns run out.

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

See [contribution guidance](CONTRIBUTING.md) for proposing changes and [security reporting](SECURITY.md) for sensitive reports.

## License

Software RSI is source-available under the **MIT License with Commons Clause License Condition v1.0**. You can use and modify the skill for your own work, including commercial work, and build and sell distinct products that add their own value.

Separate permission is required to sell a product or service whose value comes entirely or substantially from Software RSI’s functionality. Examples include reselling a lightly rebranded copy, charging for hosting the skill as the product, or charging for support or consulting whose value is substantially derived from the skill. Preserve the copyright, attribution, and complete license notices when redistributing copies or substantial portions.

The licensor grants rights to the extent it has them. The license makes no claim over independently developed ideas. For separate commercial permission, open a repository issue to request contact and keep business details private. The [full license](LICENSE) governs.
