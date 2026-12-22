# Lemmings

![Lemmings package icon](assets/icon.png)

Lemmings turns a coding request into a checked repository change. You describe the outcome to your agent. The agent acts as the manager: it scopes the work, implements it or hands it to workers, has an independent reviewer check the result when the risk calls for it, and reports the evidence. Small changes stay small.

The whole process lives in one skill, [`skills/lemmings/SKILL.md`](skills/lemmings/SKILL.md), and works without Python. An optional standard-library helper covers what an agent should not improvise: isolated worktrees, scope checks, and running a role on another host CLI.

## How it works

The manager (the agent you talk to) runs every task through five stages. Each stage exists to prevent a specific failure, and each is only as heavy as the task needs.

```mermaid
flowchart TD
  U(["You describe the result<br/>and how to check it"]) --> D
  D["1 · Discover<br/>rules, affected code, checks, risks"] --> P
  P["2 · Plan<br/>brief · Auto picks the mode · agents"] --> R
  R["3 · Refine<br/>resolve blocking ambiguity<br/>plan review for risky work"] --> MODE{Mode}
  MODE -->|Simple| S["4 · Implement<br/>manager edits directly"]
  MODE -->|Standard| W["4 · Implement<br/>one worker agent"]
  MODE -->|Parallel| PW["4 · Implement<br/>one worker per worktree<br/>wait for the whole wave"]
  S --> C["5 · Verify<br/>run the checks"]
  W --> V["5 · Verify<br/>checks, scope, independent review<br/>(loop below)"]
  PW --> V
  V --> INT["Integrate<br/>merge one branch at a time<br/>re-run checks on the result"]
  C --> REP(["Report: changes, checks,<br/>verdict, follow-ups"])
  INT --> REP
```

Verify, repair, and escalation for each writer in Standard and Parallel modes:

```mermaid
flowchart LR
  CAND["Candidate<br/>base..head"] --> CHK["Checks + scope"]
  CHK --> REV{"Reviewer<br/>P0–P2 block<br/>P3 = follow-up"}
  REV -->|Accepted| OK(["To integration"])
  REV -->|ChangesRequested| FIX["Same writer fixes<br/>blocking findings only"]
  FIX -->|"≤ 2 rounds, progress"| CHK
  FIX -->|stuck| ESC{"escalateTo?"}
  ESC -->|yes| NEW["Stronger agent, fresh session<br/>same worktree + handoff"]
  NEW --> CHK
  ESC -->|no| BLK(["Report blocker"])
```

| Stage | What the manager does | What it prevents |
| --- | --- | --- |
| **1. Discover** | Reads repository rules (`AGENTS.md`, `CLAUDE.md`) and engine rules, finds the affected code, available checks, and material risks. Sends an explorer only for a named question. | Changing the wrong thing, or missing how it is validated. |
| **2. Plan** | Writes the brief (goal, acceptance, owned paths, checks, risks, context). Auto chooses the mode. Picks an agent for each brief and splits work only at real ownership boundaries. | Vague tasks, overlapping writers, and too much or too little process. |
| **3. Refine** | Removes only the ambiguity that could change correctness, scope, ownership, or validation, by asking the user or checking the code. Migrations, shared contracts, and high-risk work get a reviewer's plan review first. | Building the wrong solution confidently. |
| **4. Implement** | Simple: the manager edits directly. Standard: one worker agent. Parallel: one worker per worktree on `task/<slug>`, with the whole wave finished before integration. Workers get the brief, not the conversation, and commit plus report. | Context overload and writers interfering with each other. |
| **5. Verify** | Runs the checks (a failing or truncated check is not a pass) and confirms owned paths. An independent reviewer checks the commit range: P0–P2 findings block, P3 are follow-ups. Repairs address blocking findings only, with at most 2 rounds per agent, then escalation or a blocker report. Parallel merges accepted branches one at a time and rechecks. | Unverified success, endless polishing, and silent failures. |

| Mode | Use it for | Process |
| --- | --- | --- |
| **Auto** (default) | Any request without a named mode | The manager chooses Simple, Standard, or Parallel after Discover. It checks Parallel, then Standard, then Simple, and states the choice and reason. It may escalate later but never downgrades once changes exist. |
| **Simple** | One low-risk area | The manager changes the code and runs the checks. |
| **Standard** | Medium risk, a public contract, or wider validation | One writer, then one independent read-only reviewer. |
| **Parallel** | Independent pieces with separate owned paths | One worker per worktree, a complete wave, review of each piece, and checks on the merged result. |

The reviewer blocks only on P0–P2 findings, each with a concrete failure scenario. P3 findings are follow-ups. Each writer gets at most two repair rounds; then the manager escalates to the agent's `escalateTo` agent or reports the blocker.

### Tasks and assignment

Every task is a short Markdown **brief** that the manager writes and keeps in the task journal:

```markdown
Task: <journal id>
Agent: <agent name>
Goal: <one sentence>
Why: <one sentence: the reason behind the goal, so the writer can settle choices the brief leaves open>
Acceptance:
- <observable criterion, at most 5>
Owned paths: <paths/globs the writer may change>
Checks: <exact commands and the expected result>
Context: <at most 10 items, one per line as `path#symbol: why`; references, not prose>
Stop: <done when ...; return blocked when ...>
```

A brief is re-read by the agent on every step, so it stays short (under 4 KB by default; `contextPolicy` in `.agents/lemmings.json` sets `targetBytes` and `ceilingBytes`) and points at sections instead of pasting them. `lemmings brief check` gives the manager size and shape warnings; the manager decides what to do with them. The `Task:` line ties each agent's token use to its task in `lemmings-telemetry usage`.

The manager assigns each brief to an agent:

- **Simple**: the manager does the work itself.
- **Standard**: one worker implements. A separate reviewer then gets the brief and the commit range `<base>..<head>`.
- **Parallel**: each worker gets its own brief, branch `task/<slug>`, and worktree.

Which agent (host and model) runs a brief comes from the shipped defaults and `.agents/lemmings.json` (see [Agents, models, and escalation](#agents-models-and-escalation)). Workers get the brief, not the conversation. They commit on their branch and report the status, commit, changed paths, check results, and risks. Reviewers answer `VERDICT: Accepted` or `VERDICT: ChangesRequested` with findings.

### Task journal

The manager, and only the manager, records every task in `docs/tasks/`. The journal is committed so the whole team sees it. A small index keeps each task to one short row:

| ID | Task | Where | Who | Depends on | Status |
| --- | --- | --- | --- | --- | --- |
| NCORE-13 | Compact delta wire format | `unigame.staticecs.network` | W (codex-worker) | 11 | Done (`50fc170`): 44 → 16 B/entity — details |
| NCORE-15b | Cells: CPU cost and scope-change errors | network + server | W (custom-worker → custom-worker-strong) | 15 | In review (`864161b`) — details |

- **Index.** `TASKS.md` is the only place with status. A status starts with `Not started`, `In progress`, `In review`, `Repair N`, `Escalated`, `Done`, `Deferred`, or `Blocked`. `Done` always names a commit and archives the task: its row and file are removed and one line goes to `ARCHIVE.md`, so the journal holds only live work.
- **Task file.** `tasks context <ID>` returns one `## Brief` body and direct dependency states. The log and evidence stay in the journal. Successful writes also archive earlier Done rows with a verified completion SHA. Use `--commit-repo` for a package completion.
- **Next wave.** Dependencies drive the next wave: the not-started tasks whose dependencies are Done.
- **Resuming.** Select only the requested task ID. Prepare a native assignment with `lemmings brief prepare <file> --agent codex-worker --manager codex`. Pass its `spawn` fields and a unique task name to `spawn_agent`. Always use `fork_turns="none"` on Codex, including reviews and escalations.
- **Without Python**, the journal is plain Markdown edits. With Python, `lemmings tasks context|add|update|archive|next|list|check` makes the edits deterministic and validates ids, dependencies, statuses, commits, and index–log consistency. See [references/tasks.md](skills/lemmings/references/tasks.md).

### Decomposition and execution

The manager decomposes the work in the Plan stage, following the rules in `SKILL.md`:

- Split only at real ownership boundaries. Connected changes (shared files or a shared contract) stay with one sequential writer.
- Run pieces in parallel only when their owned paths do not overlap. Each piece gets its own brief, branch, and worktree.
- Resolve any ambiguity that could change correctness or scope before code is written, by asking the user or by sending the plan to a reviewer.

A Parallel run, for example two independent modules:

1. `lemmings workspace create slug` and `lemmings workspace create money` create worktrees on `task/slug` and `task/money`.
2. The manager dispatches both workers (one wave) and waits for **every** worker before integrating anything.
3. For each branch: `lemmings scope --base <sha> --owned ...`, then an independent review. On `ChangesRequested`, only the blocking findings go back to the same worker, for at most two rounds.
4. Accepted branches are merged one at a time. The checks run on the merged result, and the worktrees are removed.

Standard is the same flow with one writer. Simple skips delegation and review.

## Install

### Claude Code plugin

```text
claude plugin marketplace add UnioGame/unigame.ai.lemmings
claude plugin install lemmings@unigame-ai
```

For a local checkout, use `claude --plugin-dir .`. The plugin provides `/lemmings:lemmings` and the `lemmings-worker`, `lemmings-reviewer`, and `lemmings-explorer` agents.

### Codex, Antigravity, or a repository-local install

From this package, with Python 3.10+:

```text
python skills/lemmings/scripts/install.py --repo <your-repository>
./scripts/install.sh --repo <your-repository>
./scripts/install.ps1 -Repo <your-repository>
```

This copies the skill to `<repo>/.agents/skills/lemmings` and syncs native agent definitions to `<repo>/.codex/agents/`, `<repo>/.claude/agents/`, and `<repo>/.agents/agents/` (which Antigravity discovers automatically in the App, IDE, and `agy` CLI). If the install fails, it restores the previous files. Without Python, copy `skills/lemmings/` and the matching files from `agents/` (Codex/Claude) or `.agents/agents/` (Antigravity) yourself.

## Using it

Ask your agent to use Lemmings and state the result you want, with observable acceptance criteria. You can name a mode ("use Lemmings Parallel"). Otherwise Auto chooses one, following the rules in [SKILL.md](skills/lemmings/SKILL.md#2-plan-and-choose-a-mode).

Optional helper commands:

```text
python .agents/skills/lemmings/scripts/run.py doctor
python .agents/skills/lemmings/scripts/run.py agents list
python .agents/skills/lemmings/scripts/run.py workspace create <slug>
python .agents/skills/lemmings/scripts/run.py scope --base <sha> --owned src/feature
python .agents/skills/lemmings/scripts/run.py dispatch --agent opus --brief brief.md
```

See [references/helper.md](skills/lemmings/references/helper.md) for details.

## Agents, models, and escalation

Lemmings works right after installation with these shipped agents (`skills/lemmings/defaults.json`). Each host uses only its own agents, so neither host needs the other's CLI:

| Your host | Worker (default) | Escalation worker | Reviewer | Explorer |
| --- | --- | --- | --- | --- |
| Codex | gpt-6.2-sol, medium | gpt-6.2-sol, high | gpt-6.2-sol, high | gpt-6-luna, medium |
| Claude Code | sonnet, medium | opus, high | opus, medium | haiku, medium |
| Antigravity | gemini-4-neon, medium | gemini-4-neon, high | gemini-4-neon, high | gemini-4-hydrogen, medium |

To change or extend them, add agents to `.agents/lemmings.json`, where project agents override shipped ones by name. Set `"defaults": false` to drop the shipped set entirely.

The Codex worker escalates to `codex-worker-strong`, and the Antigravity worker escalates to `antigravity-worker-strong`. Use Astra (Codex) or Carbon (`gemini-4-carbon`, Antigravity) only when the user explicitly requests them, including during escalation.

In Antigravity, native subagents in `.agents/agents/lemmings-<name>.md` use Antigravity's supported subagent tiers (`gemini-4-neon` → `pro`, `gemini-4-hydrogen` → `flash`) so the host loader accepts them directly; when exact `agy` `--model`/`--effort` pinning is needed (or for an explicitly requested Carbon run), use `lemmings dispatch --agent <name>`.

You can also define several named agents per role in `.agents/lemmings.json`, each with its own host and model, a `use` note that says what it is good at, and an optional `escalateTo` agent that takes over when it fails:

```json
{
  "agents": {
    "deepseek": {"role": "worker", "host": "codex", "profile": "byteplus", "model": "deepseek-v4-pro-260425",
                 "use": "Routine, well-specified implementation", "default": true, "escalateTo": "luna-max"},
    "luna-max": {"role": "worker", "host": "codex", "model": "gpt-6-luna", "effort": "max",
                 "use": "Hard or cross-cutting changes; takes over when a cheaper worker fails"},
    "sol":      {"role": "reviewer", "host": "codex", "model": "gpt-6.2-sol", "effort": "high", "default": true},
    "opus":     {"role": "reviewer", "host": "claude", "model": "opus", "use": "Security and concurrency risks"}
  }
}
```

- **Choosing.** For each brief, the manager picks the agent whose `use` fits the work, or the role's `default`, and names it in the brief and in the report. Reviewers work the same way: the default reviewer, plus any reviewer whose `use` matches a material risk.
- **Escalation.** When an agent reports blocked, fails to resolve the same check or finding after two repair rounds, or keeps failing to run, the manager stops it. The `escalateTo` agent then gets a fresh session in the same worktree, with the brief and a short handoff (HEAD, what was tried, failing checks, open findings). Every escalation is reported, and the task stops with a blocker when the chain ends. In the example, if `deepseek` cannot finish, `luna-max` takes over.
- **Pinned models for native subagents.** `lemmings agents sync` writes `.codex/agents/lemmings-<name>.toml` (with `model` and `model_reasoning_effort`), `.claude/agents/lemmings-<name>.md` (with `model` and configured `effort`), and `.agents/agents/lemmings-<name>.md` (Antigravity custom subagents with `model` mapped to Antigravity's native tiers `flash_lite`/`flash`/`pro`/`inherit`) for agents that run on the manager's own host. The installer runs it, and `doctor` warns when the files are out of date.
- **Other hosts.** An agent on another host, a Codex agent with a `profile`, or an Antigravity agent requiring exact `--model`/`--effort` pinning runs through `lemmings dispatch --agent <name>`. It starts a fresh `codex exec`, `claude -p`, `agy`, or `opencode run` session with that CLI's own login. Reviewers and explorers are read-only, and every run has a deadline and is recorded under `<git-common-dir>/lemmings/runs/`. The helper checks which model actually answered and reports a mismatch as an error. The per-agent `fallback` routes are only a transport retry, used when a CLI is missing, fails, or times out.

`lemmings agents list` shows every agent, its default flag, and its escalation chain. Full reference: [references/helper.md](skills/lemmings/references/helper.md#agents).

## Game projects

Engine rules for Unity, Unreal, Godot, Defold, Flutter, Phaser, and PixiJS live in [`skills/lemmings/rules/`](skills/lemmings/rules/). `workspace estimate` includes the Unity `Library` that a new copy will rebuild. Workspaces above 10 GiB need your approval. See [game-projects.md](skills/lemmings/references/game-projects.md).

## Telemetry

Telemetry is offline and optional. It never runs during the task and never adds a per-tool-call cost.

| Source | Recorded in | Read by |
| --- | --- | --- |
| Cross-host runs (`lemmings dispatch`) | `<git-common-dir>/lemmings/runs/<id>/result.json`: role, host, requested and observed model, verdict, tokens, time, fallback | `lemmings-telemetry` |
| Native subagents (the default) | Prepared message size and available host telemetry | `brief prepare` and `lemmings-telemetry usage` for Claude |
| Task journal | `docs/tasks/TASKS.md` and `<ID>.md` logs: status, repairs, escalations, lead time | `lemmings-telemetry`, `lemmings tasks list` |
| Benchmark runs | `observation.json` in the benchmark repository | `lemmings_bench report` |

[`packages/lemmings-telemetry`](packages/lemmings-telemetry/) summarizes two sources:
- **dispatch run logs**, grouped by role, host, and model: runs, failures, model mismatches, fallbacks, verdicts, time, and tokens;
- **the task journal**: tasks per status, repair rounds, escalations, and median lead time from `In progress` to `Done`.

```text
pip install ./packages/lemmings-telemetry
lemmings-telemetry --repo . --days 30
```

Dispatch reports record the brief size, full prompt size and bytes sent over all attempts. Offline reports count missing measurements separately. Native preparation returns the message size. After a successful spawn use `brief sent` on the same assignment to record its size without storing the text. The usage report measures available Claude agent prompts. Native Codex host-added context and token use are outside these measurements.

## Development

```text
python -m pytest -q
python scripts/build_agents.py        # regenerate agents/* and .agents/agents/* from skills/lemmings/roles/*.md
```

Release notes: [Documentation~/releases](Documentation~/releases/).
