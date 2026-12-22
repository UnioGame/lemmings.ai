# Lemmings helper

A small standard-library Python tool (3.10+) for the operations an agent should not improvise. It keeps no task state and makes no decisions. Every command prints one JSON object and exits non-zero when `ok` is false.

```text
python .agents/skills/lemmings/scripts/run.py <command> [--repo PATH] ...
```

## doctor

`doctor` reports Python, Git, and which host CLIs (`codex`, `claude`, `agy`, `opencode`) are on PATH. It also lists the configured agents and flags agents whose host is missing, as well as native agent files that `agents sync` has not updated. `warnings` lists keys of `.agents/lemmings.json` that this version does not read (for example the removed `invocationBudgets`), so stale settings do not look like active limits.

## brief

- `brief template` prints an empty brief.
- `brief check <file|->` checks the projected brief. Size and shape warnings remain advisory (`contextPolicy.targetBytes` defaults to 4096 and `ceilingBytes` to 16384).
- `brief prepare <file|-> --agent <name> --manager codex` returns `spawn.agent_type`, `spawn.message`, `spawn.fork_turns` set to `none` for Codex and the UTF-8 `promptBytes` of that message. Supply a unique task name when spawning. Preparation launches nothing.
- After a successful native launch, `brief sent <file|-> --agent <name> --manager codex` records the byte count of that same message once. Use the unchanged brief or pipe the exact message. The result contains metadata only. A manager-confirmed send is counted separately from a completed CLI run.
- Check, prepare and dispatch extract one `## Brief` through the next level-one or level-two heading. A standalone plain brief works outside the journal or on stdin. Cards in the journal directory require a marked brief. Empty, ambiguous or malformed inputs fail without sending their contents.

## agents

- `agents list` shows every agent with its role, turn budget (`maxTurns`), host, model, `use`, default flag, escalation chain, and native subagent name.
- `agents sync [--check]` writes a native subagent definition for each configured agent that runs on Codex, Claude Code, or Antigravity. For Codex this is `.codex/agents/lemmings-<name>.toml` with `model` and `model_reasoning_effort`; for Claude Code it is `.claude/agents/lemmings-<name>.md` with `model`, configured `effort`, and `maxTurns` (the agent's own value, else 40 explorer, 60 reviewer, 150 worker; the same number is stated at the end of the agent's prompt); for Antigravity it is `.agents/agents/lemmings-<name>.md` with `subagent: true`, `mainAgent: false`, `commandExecutionPolicy: sandbox`, read-only or workspace-write `tools`, and `model` mapped to Antigravity's native subagent tier (`flash_lite`, `flash`, `pro`, or `inherit`). An agent's `instructions` text is appended to its role prompt in all three. Codex and Antigravity have no turn limit in their agent files; use the `dispatch` deadline there. It also removes stale generated files. Files it did not generate are never overwritten. The installer runs `agents sync` automatically; run it again after editing `.agents/lemmings.json`.

## workspace

| Command | Effect |
| --- | --- |
| `workspace estimate` | Tracked bytes plus the Unity `Library` a new copy will regenerate. |
| `workspace create <slug> [--clone] [--base REV] [--branch NAME] [--approve-large]` | Creates branch `task/<slug>` from `--base` in `<root>/<slug>` as a linked worktree (default) or a standalone clone. Refuses above the size limit unless the user approved it and you pass `--approve-large`. |
| `workspace list` | Registered workspaces with `exists`, `head`, and `dirty`. |
| `workspace remove <slug> [--keep-branch]` | Removes a clean workspace. For a worktree it uses `git worktree remove` and then deletes the task branch only if it is merged (`git branch -d`); an unmerged branch is kept and reported. For a clone, every local branch head must already exist in the primary repository, and there must be no stash. |

The default root is `../lemmings-worktrees`. The registry lives in `<git-common-dir>/lemmings/workspaces.json`. Integrate a clone by fetching its branch from the primary repository, for example `git fetch <clone-path> task/<slug>`.

## scope

```text
scope --base <sha> [--head HEAD | --worktree] --owned <path-or-glob>... [--forbidden <path-or-glob>...]
```

Lists every path touched between base and head (renames count on both sides; `--worktree` adds uncommitted and untracked files) and the paths that break the rules. A plain path owns itself and everything below it. `*`, `?`, and `**` are globs. Paths that escape the repository are rejected.

## dispatch

```text
dispatch (<worker|reviewer|explorer> | --agent <name>) --brief brief.md [--cwd <worktree>] [--host codex|claude|antigravity|opencode] [--model M] [--effort E] [--timeout 1800] [--dry-run]
```

Runs one agent (by name, or the role's default) in a fresh session of another host CLI, using that CLI's own login and configuration (no secrets are read or copied). The brief goes in on stdin after a short role preamble. Reviewers and explorers are read-only: Codex `--sandbox read-only`, Claude without Edit/Write, Antigravity `--mode plan --sandbox`, OpenCode without edit/bash. Workers get workspace-write in `--cwd` (Antigravity `--mode auto --sandbox`).

The result contains `status` (`completed`, `failed`, `model-mismatch`, `empty-report`, or `native` when the agent should run as a native subagent instead), `agent`, `report` (the agent's final answer), `verdict` (parsed from the reviewer's `VERDICT:` line), `observedModels`, `modelConfirmed`, `usage`, `elapsedSeconds`, `fallbackUsed`, and `runDir`. Treat `model-mismatch` as a routing error to report, not something to work around.

Each run stores `brief.md`, `output-N.log`, `report.md` and `result.json` under `<git-common-dir>/lemmings/runs/<id>/`. `briefBytes` measures the assignment, `promptBytes` includes the role preamble and `sentPromptBytes` sums launched attempts including retries. Each attempt records `stdinBytes` including any transport envelope. All sizes use UTF-8. Dry runs send zero bytes. These measurements exclude instructions added inside the host.

## Agents

Lemmings ships default agents in `skills/lemmings/defaults.json`, which works without any configuration:

- **Codex:** `codex-worker` (gpt-6.2-sol, medium) escalates to `codex-worker-strong` (gpt-6.2-sol, high). `codex-reviewer` uses gpt-6.2-sol, high. `codex-explorer` uses gpt-6-luna, medium.
- **Claude Code:** `claude-worker` (sonnet, medium) escalates to `claude-worker-strong` (opus, high). `claude-reviewer` uses opus, medium. `claude-explorer` uses haiku, medium.
- **Antigravity:** `antigravity-worker` (gemini-4-neon, medium) escalates to `antigravity-worker-strong` (gemini-4-neon, high). `antigravity-reviewer` uses gemini-4-neon, high. `antigravity-explorer` uses gemini-4-hydrogen, medium. Use Carbon only when the user explicitly requests it.

Each shipped agent serves only its own host (`for`). A manager on one host never depends on another host's CLI.

`.agents/lemmings.json` → `agents` adds agents or overrides shipped ones by name. A project agent with `default: true` replaces the shipped default of its role for the hosts in its `for`. `"defaults": false` drops the shipped agents entirely. Example that adds cheaper and specialized agents:

```json
{
  "agents": {
    "deepseek": {"role": "worker", "host": "codex", "profile": "byteplus", "model": "deepseek-v4-pro-260425",
                 "use": "Routine, well-specified implementation", "default": true, "escalateTo": "luna-max"},
    "luna-max": {"role": "worker", "host": "codex", "model": "gpt-6-luna", "effort": "max",
                 "use": "Hard or cross-cutting changes; takes over when a cheaper worker fails"},
    "sol":      {"role": "reviewer", "host": "codex", "model": "gpt-6.2-sol", "effort": "high", "default": true,
                 "escalateTo": "opus"},
    "opus":     {"role": "reviewer", "host": "claude", "model": "opus",
                 "use": "Security, concurrency, and data-loss risks",
                 "fallback": [{"host": "codex", "model": "gpt-6.2-sol"}]},
    "scout":    {"role": "explorer", "host": "native", "use": "Codebase questions"}
  },
  "workspace": {"root": "../lemmings-worktrees", "largeThresholdGiB": 10}
}
```

- **name**: lowercase words joined by hyphens, and not `worker`, `reviewer`, or `explorer`. The native subagent is called `lemmings-<name>`.
- **role**: `worker`, `reviewer`, or `explorer`.
- **for**: the manager hosts that may use this agent, `codex`, `claude`, and/or `antigravity` (default: all).
- **host**: `native`, `codex`, `claude`, `antigravity`, or `opencode`. `native` means the manager's own host on its default model, so it cannot pin a model. When the host equals the manager's host, the agent runs as a native subagent (for Antigravity, exact model slugs map to native subagent tiers `flash_lite`/`flash`/`pro`/`inherit`, while `dispatch` passes exact `--model`/`--effort` to `agy`). Any other host, or a Codex agent with a `profile`, runs through `dispatch`. OpenCode models use `provider/model`.
- **model**, **effort**: passed to the host (`--model`; Codex `model_reasoning_effort`, Claude and Antigravity `--effort`, OpenCode `--variant`). If omitted, the host's default is used.
- **profile**: optional Codex profile, for example another provider. Only `codex exec --profile` can apply it, so such an agent always runs through `dispatch`.
- **use**: what this agent is good at. The manager reads it to choose an agent for each brief.
- **default**: the role's first choice for the hosts in `for`. If a host has only one agent for a role, that agent becomes its default automatically. `dispatch <role>` needs `--manager codex|claude|antigravity` when several hosts have defaults.
- **escalateTo**: another agent of the same role. It takes over when the manager decides the current agent cannot finish the task. Chains are followed in order; cycles are rejected.
- **fallback**: routes tried automatically by `dispatch` only when a CLI is missing, fails, or times out. A fallback is never used after a model mismatch, and the result reports `fallbackUsed`. Passing `--host` or `--model` disables fallback. Escalation is the manager's quality decision; fallback is a transport retry.
