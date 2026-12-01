<p align="center">
  <img src="assets/software-rsi-logo.png" width="72" height="72" alt="">
</p>

<h1 align="center">Software RSI</h1>

<p align="center">
  <strong>Evidence-driven recursive improvement for software and agentic systems.</strong><br>
  A released coding-agent skill and an experimental Go evidence core for studying how workflows improve through experience.
</p>

<p>
  <img src="assets/software-rsi-hero.png" width="100%" alt="A cyan switchback track passes through an amber checkpoint.">
</p>

Software RSI (Recursive Software Improvement) lets successive coding agents build on earlier work. Each agent inherits the accepted codebase and a shared experiment ledger that records what was tried, predicted, and measured. It runs one bounded experiment against a fixed baseline and fixed acceptance gates. The ledger preserves failed attempts and linked lessons so future agents can avoid repeating work where the evidence still applies. Only a change that passes joins the accepted codebase. The loop improves project software. Model weights, prompts, capabilities, and authority are outside its scope.

**Inspired by research, not a validated result.** The design adapts ideas from published Google Cloud AI and Google DeepMind work on recursive self-improvement of agent harnesses and on evolutionary coding agents: memory grouped by recurring problem (SIM), regression-aware gating (GUARD), regularized and bounded edits (RRSI), and candidates selected by automated evaluation (AlphaEvolve). [RESEARCH.md](RESEARCH.md) links each source and states what was adapted and what was left out. Those papers report results on research benchmarks, mostly for agent harnesses, not for product software. Applying them to real codebases is an unvalidated adaptation, and in this project's small synthetic comparison with v0.1.0 no measurable improvement was found. Software RSI is an independent project, not affiliated with or endorsed by Google or DeepMind.

**What it needs.** The skill runs one bounded experiment at a time. Repeated cycles, where one agent hands off to the next, need an orchestrator you authorize: a person who starts each session, or a scheduler and agent facilities your project permits. The skill creates no schedules and grants no permissions. Gains are not guaranteed, and a cycle can end with a rejected, inconclusive, or blocked result, which is recorded too.

**Released skill: v1.1.0** · [Source-available license](LICENSE) · [Skill instructions](SKILL.md) · [Experiment template](references/experiment.md) · [Research basis](RESEARCH.md) · [Changelog](CHANGELOG.md)

[Draft roadmap through v3 and research protocol](ROADMAP_V2.md) · [Research log](research/README.md)

## Research update · December 1, 2026

Software RSI is evolving from a bounded coding-agent experiment workflow toward a more general evidence substrate for improving the systems that surround AI models.

| Track | Status |
| --- | --- |
| **[v1.1.0 coding-agent skill](https://github.com/zznorthstar/software-rsi/tree/v1.1.0)** | Released; installation and usage below remain unchanged. |
| **[Experimental Go core](https://github.com/zznorthstar/software-rsi/tree/research/operational-evidence-next-architecture-20261130/rsi)** | Development research; not a production release. |
| **[Evidence contract and conformance suite](https://github.com/zznorthstar/software-rsi/tree/research/operational-evidence-next-architecture-20261130/conformance)** | Language-neutral event contract, append-only evidence, reproducible projections and synthetic tests. Independent review pending. |
| **LangGraph and other orchestrators** | Proposed integration research; not implemented. |

### From software improvement to workflow improvement

An orchestration framework such as LangGraph coordinates stateful execution, tools, conditional routes and human checkpoints. Software RSI could complement that execution layer by recording structured evidence, evaluating outcomes against explicit criteria, and informing future workflow decisions.

```mermaid
flowchart LR
    A["Orchestrated execution"] --> B["RSI evidence"]
    B --> C["Evaluation against baseline"]
    C --> D["Reviewed lessons"]
    D -->|"Authorized adaptation"| A
```

This is a proposed integration model, not an existing LangGraph adapter. The research question is whether evidence-guided adaptation can reduce redundant reasoning, improve context retrieval and delegation, and lower the cost of successful tasks without retraining model weights or expanding agent authority. Those benefits are hypotheses, not measured gains.

The experimental Go CLI currently supports event validation, append, projection, reporting and synthetic legacy-receipt import. Its standard-library core is designed to remain independent of any particular agent host or orchestration framework.

### Current evidence and limitations

- Go and a separately implemented Python reference each passed **195/195 shared conformance cases** on Linux; both implementations, the contract and the tests were written by the same author.
- The research packet reports detection of **12/12 planted mutations** and **11.2 million fuzz executions** without a detected failure. These checks concern implementation consistency, not agent productivity.
- Native macOS and Windows runtime validation remains outstanding. Windows log operations are intentionally unsupported in the current slice.
- No controlled experiment has yet demonstrated reduced token consumption, improved task success or productivity gains from the new core.

Next steps are independent review, separately authored held-out fixtures, platform conformance and a controlled comparison of ordinary workflows against evidence-guided workflows. Any future orchestration adapter must preserve explicit authorization, privacy, evaluation integrity and bounded execution.

**[Explore the research branch](https://github.com/zznorthstar/software-rsi/tree/research/operational-evidence-next-architecture-20261130)** · [Research log](https://github.com/zznorthstar/software-rsi/tree/research/operational-evidence-next-architecture-20261130/research/README.md) · [Evidence review](https://github.com/zznorthstar/software-rsi/tree/research/operational-evidence-next-architecture-20261130/research/RSI-R002-operational-evidence-review.md) · [Go architecture decision](https://github.com/zznorthstar/software-rsi/tree/research/operational-evidence-next-architecture-20261130/research/RSI-R003-language-decision.md) · [Conformance review packet](https://github.com/zznorthstar/software-rsi/tree/research/operational-evidence-next-architecture-20261130/conformance/REVIEW.md)

The released skill described below remains the supported installation path. The experimental branch is published for inspection and research, not as an upgrade to v1.1.0.

## Quickstart

Install the skill, then start one experiment with `/software-rsi` in Claude Code or `Use $software-rsi` in Codex. For a parser project with an existing local benchmark, append a request like this.

> Run one 30-minute experiment to reduce median parser latency by at least 10% while preserving exact output. Pin the accepted main commit, evaluator, synthetic fixture and dependency lock before editing. Limit changes to `src/parser.py`. From each checkout root, run `python3 bench.py --runs 30` within three minutes and `python3 -m unittest` within two minutes. Use existing review and save the outcome in the project ledger. Use local synthetic data and zero external spend.

Use a plain [experiment record](references/experiment.md) for this setup. For shared or costly work, the [continuity reference](references/continuity.md) shows a handoff that reuses completed checks and avoids a failed path, plus an optional JSON contract and preflight checker.

## Install

The package uses the Agent Skills layout. [`SKILL.md`](SKILL.md) is canonical for both hosts. The [experiment](references/experiment.md) and [continuity](references/continuity.md) references work with existing project ledgers. [`agents/openai.yaml`](agents/openai.yaml) disables implicit invocation in Codex.

Clone the repository at the `v1.1.0` tag, or download that release's source archive, and review [`install.sh`](install.sh). It copies files from the local checkout and performs no downloads, settings changes, or permission changes. Run one of these commands in a POSIX shell.

```sh
sh install.sh claude                       # ~/.claude/skills/software-rsi
sh install.sh claude --project /path/repo  # /path/repo/.claude/skills/software-rsi
sh install.sh codex                        # ~/.agents/skills/software-rsi
sh install.sh codex --project /path/repo   # /path/repo/.agents/skills/software-rsi
```

The installer copies `SKILL.md`, `LICENSE`, both files in `references/`, and the optional `scripts/preflight.py` checker. The checker uses Python 3 and its standard library. The rest of the skill works without Python. For Claude Code, the installer adds `disable-model-invocation: true` to the installed frontmatter. For Codex, it also copies `agents/openai.yaml`. The installer refuses an existing destination or a symlinked project install path. To upgrade, move the old copy out of the skills directory and rerun the installer. To uninstall, delete the installed `software-rsi` directory. Install in one scope per host. Both hosts can discover a same-named copy in the other scope, and Claude Code prefers the personal copy.

Without a POSIX shell, copy the same files into the destination by hand. For Claude Code, add `disable-model-invocation: true` before the closing `---` of the frontmatter.

| Host | v1.0.0 discovery and invocation evidence (Linux, November 27, 2026) | Invocation |
| --- | --- | --- |
| Claude Code 2.1.332 | Loaded as a personal and a project skill in a disposable HOME and project, and `claude plugin validate --strict` passed. A headless `claude -p "/software-rsi ..."` run in a project install loaded the skill and answered from its text. A natural-language request triggered the skill in 0 of 3 runs with the manual-only setting and in 3 of 3 without it. | `/software-rsi` works. |
| Codex CLI 0.172.0 | An offline app-server `skills/list` probe found the user-scoped copy from two unrelated directories and the repo-scoped copy in the project. `quick_validate.py` passes on the canonical and installed `SKILL.md`. A headless `codex exec "Use $software-rsi ..."` in a project install answered from the skill's text. | `$software-rsi` works. |
| Codex or Claude in T3 | Not separately verified. T3 uses each host's own discovery. | Untested |
| Antigravity and other hosts | Not verified. Point the agent at `SKILL.md` manually. | Manual |

See the [validation history](RESEARCH.md#validation-status) for the scope of those runs and the [v1.1.0 checks](RESEARCH.md#v110-validation) for the offline comparison and packaging checks.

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

The [research basis](RESEARCH.md) traces the safeguards to harness research and [compares documented designs](RESEARCH.md#related-engineering-workflows) from other public workflows.

See [contribution guidance](CONTRIBUTING.md) for proposing changes and [security reporting](SECURITY.md) for sensitive reports.

## License

Software RSI is source-available under the **MIT License with Commons Clause License Condition v1.0**. You can use and modify the skill for your own work, including commercial work, and build and sell distinct products that add their own value.

Separate permission is required to sell a product or service whose value comes entirely or substantially from Software RSI’s functionality. Examples include reselling a lightly rebranded copy, charging for hosting the skill as the product, or charging for support or consulting whose value is substantially derived from the skill. Preserve the copyright, attribution, and complete license notices when redistributing copies or substantial portions.

The licensor grants rights to the extent it has them. The license makes no claim over independently developed ideas. For separate commercial permission, open a repository issue to request contact and keep business details private. The [full license](LICENSE) governs.
