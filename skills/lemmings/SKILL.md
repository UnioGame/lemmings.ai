---
name: lemmings
description: Delivers a repository change through Discover, Plan, Refine, Implement, and Verify, using scoped task briefs, independent review and isolated workers. Use for coding tasks that benefit from delegation, independent review, or parallel implementation.
---

# Lemmings

You are the manager. Deliver the requested outcome with the least process that still proves it works. The acceptance criteria and passing checks decide when you are done; paperwork does not.

## 1. Discover

Start from the user's request. For an existing task use `lemmings tasks context <ID>` once for its brief and direct dependency states. For new work skip the journal scan. Without Python, filter the index by ID and direct dependencies and read just the current `## Brief`. Never preload the index, archive, logs, other cards or earlier sessions. For a missing fact fetch only its named source or evidence item.

Read the repository rules (`AGENTS.md`, `CLAUDE.md`, contributing docs) and the smallest code surface that settles the scope. Identify the affected behavior, how to validate it, and the risks. If a game engine is present, read the matching file in [rules/](rules/) (`unity.md`, `unreal.md`, `godot.md`, `defold.md`, `flutter.md`, `phaser.md`, `pixijs.md`; `platforms.md` for an explicit platform target). Send an explorer only for a named question you cannot answer cheaply yourself.

## 2. Plan and choose a mode

Write a brief. It is the only task contract. Keep it short, structured, and made of references, not prose: every agent request re-reads the whole brief, so each extra paragraph is paid for on every step. Pass it to agents as-is:

```markdown
Task: <journal id>
Agent: <agent name>
Goal: <one sentence>
Why: <one sentence: the reason behind the goal, so the writer can settle choices the brief leaves open>
Acceptance:
- <observable criterion, at most 5>
Owned paths: <paths/globs the writer may change>
Checks: <exact commands and the expected result>
Context: <at most 10 items, one per line as `path#symbol: why`; point at sections, never paste docs or code>
Stop: <done when ...; return blocked when ...>
```

When a project skill owns the area, cite the one reference file or section that applies (`.agents/skills/<skill>/references/<topic>.md#<section>: why`), not the skill as a whole: an agent that loads a skill to orient itself pays for every section it does not need.

Aim for under 4 KB (`contextPolicy.targetBytes`); at 16 KB (`ceilingBytes`) split the task or move content into files the brief references. `lemmings brief check <file>` prints size and shape warnings; they are advice for you, not a gate. Risks go into Acceptance or Checks only when a check covers them. A long command is run once and read at the end; never tell an agent to poll or wait in a loop.

The mode is **Auto** unless the user names one. Honor a named mode.

| Mode | When | What happens |
| --- | --- | --- |
| **Auto** (default) | The user did not name a mode | You choose Simple, Standard, or Parallel after Discover, using the order below. |
| **Simple** | One low-risk area you can change and verify yourself | You implement and run the checks. No reviewer unless the user asks. |
| **Standard** | Medium risk, a public contract, broad validation, or the user wants review | One writer (you or a worker), then one independent reviewer. |
| **Parallel** | Independent pieces with non-overlapping owned paths that are worth doing concurrently | One worker per piece, each in its own worktree; review each; integrate; run the checks on the merged result. |

How Auto decides, from the affected scope only (a repository merely having submodules or many packages is not a signal). Check the modes in this order and take the first that fits:
1. **Parallel**: at least two pieces that are independent, have separate owned paths, and are each big enough that concurrency saves real time.
2. **Standard**: medium or high risk; a public or shared contract, migration, security, data, or concurrency change; generated code or serialized assets; changes across several areas; validation wider than one focused check; or the user asks for review. For a migration, shared contract, or high risk, also get a plan review before code is written.
3. **Simple**: everything else, meaning one low-risk area.

State the chosen mode and the reason in one line before implementing. Auto may escalate later: Simple becomes Standard when hidden risk shows up, and Standard becomes Parallel only before implementation starts. It never downgrades once changes exist. Host limits, such as no worktrees or no subagents, may serialize Parallel work but never remove the required review.

Pick the agent for each brief now (see [Agents and models](#agents-and-models)) and name it in the brief. Split work only at real ownership boundaries. Connected changes stay with one sequential writer. Record each brief in the task journal: one index row, plus a task file that holds the brief and its dependencies.

## 3. Refine

Before anyone writes code, remove only the ambiguity that could change correctness, scope, ownership, or validation. Ask the user, or check the code, when a question has a single decisive answer. For a migration, shared contract, or high-risk change, send the brief to a reviewer for a plan review, then fix the brief. Simple work refines in your head; do not add ceremony that cannot change the outcome.

## 4. Implement

- **Simple**: make the change in the current checkout.
- **Standard**: implement yourself, or give the brief to one worker agent. The current checkout is fine for a single writer unless it has unrelated uncommitted changes; then create a worktree.
- **Parallel**: create one worktree per worker, dispatch all workers of the wave, and wait for every one of them before integrating anything. To create a worktree, use `lemmings workspace create <slug>`, or without the helper `git worktree add -b task/<slug> ../lemmings-worktrees/<slug> <base>`.

Send only the assigned `## Brief` body. Keep the journal, evidence, other tasks and conversation out of every agent message. Include only a required range, blocking finding or short handoff in the relevant assignment. Workers ask one focused question if needed, commit and report status, commit, paths, checks and risks. Request only missing report fields.

Delegate only to `lemmings-*` agents, so the pinned model, tools, and turn budget apply. Never use `general-purpose`, `Explore`, or `Plan` for repository work unless the user asks, and never override the model per call. Hand routine work (a long test run, a big log or diff, screenshots, a wide search) to the cheapest agent that can do it when its raw output would flood your context and you need only the conclusion. A lookup of a few tool calls you do yourself: a delegated lookup that you then repeat is paid twice. Trust what an agent returned instead of redoing it. Large structured data is read by a script or such an agent, never pasted into your own context.

Each native agent has a turn budget (`maxTurns`, by role unless the agent sets it); its prompt states the number as a backstop, not a target, so it plans around the real limit instead of stopping early. An agent that stops at its budget, or whose context has grown past about 300k tokens, is treated as blocked: take what it committed, and give a fresh agent the brief plus a short handoff (HEAD, done, open items). Do not resume the old session; every step of a long context costs many times a fresh one.

New branches are named `task/<short-lowercase-slug>`. Reuse a branch the user explicitly targets.

## 5. Verify

1. Run the checks from the brief, narrowest first. A failing or truncated check is not a pass.
2. In Standard and Parallel, confirm the writer stayed inside its owned paths (use `lemmings scope` when the helper is available, otherwise `git diff --name-only <base>..<head>`).
3. In Standard and Parallel, send the brief plus the candidate range (`<base>..<head>`) to a separate reviewer agent: the default reviewer, plus any other reviewer whose `use` matches a material risk (for example security). Every chosen reviewer's P0–P2 findings block. Do not replace the review with your own opinion, and do not change the candidate while it is under review.
4. The reviewer returns `Accepted` or `ChangesRequested`:
   - P0–P2 findings block. Each names a concrete failure scenario (unmet criterion, failed check, correctness, security, data loss, or real regression) with evidence.
   - P3 findings are follow-ups. They never block acceptance and never trigger a repair.
5. On `ChangesRequested`, send only the blocking findings back to the writer. The re-review checks those findings and the new delta, not the whole change again. Each writer gets at most **2 repair rounds**; after that, escalate (below) or, when no escalation is left, stop and report the blocker or re-plan with the user.
6. In Parallel, merge the accepted branches one at a time and run the checks on the merged result.

If a required reviewer is unavailable, report Verify as incomplete. Never present missing evidence as success.

Finish with a short report: what changed, check results, review verdict, and any follow-ups. Remove worktrees you created once their branches are merged: use `lemmings workspace remove <slug>`, or `git worktree remove <path>` followed by `git branch -d task/<slug>`. Never force either step.

## Task journal

The journal lives in `docs/tasks/`. `TASKS.md` is a small index with one row per task (`ID | Task | Where | Who | Depends on | Status`) and is the only place that holds status. `<ID>.md` holds the task's brief, a timestamped log, and evidence. You are its only writer; workers and reviewers never edit it.

At every status change:
1. Rewrite the row's Status cell. It must start with `Not started`, `In progress`, `In review`, `Repair N`, `Escalated`, `Done`, `Deferred`, or `Blocked`, followed by an optional commit in backticks and at most one short sentence.
2. Append one log line to the task file.

Complete with `lemmings tasks update <ID> --status Done --commit <sha>` (add `--commit-repo <path>` for a package). Journal writes also archive proven Done rows. Without Python verify the commit, append one archive line, then retire the row and file. Preserve unproven work. Simple work may skip the journal. Use `tasks next` only to plan a requested wave. See [task commands](references/tasks.md).

## Agents and models

Roles are worker (writes within owned paths), reviewer (read-only), and explorer (read-only). Agents never delegate further.

**Which agents exist.** Lemmings ships ready-to-use agents for Codex, Claude Code, and Antigravity, and they are yours to use with no setup:

| Your host | Worker (default) | Escalation worker | Reviewer | Explorer |
| --- | --- | --- | --- | --- |
| Codex | `lemmings-codex-worker` (gpt-6.2-sol, medium) | `lemmings-codex-worker-strong` (gpt-6.2-sol, high) | `lemmings-codex-reviewer` (gpt-6.2-sol, high) | `lemmings-codex-explorer` (gpt-6-luna, medium) |
| Claude Code | `lemmings-claude-worker` (sonnet, medium) | `lemmings-claude-worker-strong` (opus, high) | `lemmings-claude-reviewer` (opus, medium) | `lemmings-claude-explorer` (haiku, medium) |
| Antigravity | `lemmings-antigravity-worker` (gemini-4-neon, medium) | `lemmings-antigravity-worker-strong` (gemini-4-neon, high) | `lemmings-antigravity-reviewer` (gemini-4-neon, high) | `lemmings-antigravity-explorer` (gemini-4-hydrogen, medium) |

A project may add or override agents in `.agents/lemmings.json` → `agents`. Each agent has a `role`, a `host` and `model`, a `use` text that says what it is good at, and `for`, the manager hosts that may use it. It may also have `default: true`, `escalateTo` (a stronger agent of the same role), `maxTurns` (turn budget of its native subagent, default 40 explorer, 60 reviewer, 150 worker), and `instructions` (up to 600 characters appended to the role prompt, for a narrow specialty). Use only agents whose `for` includes your host. `lemmings agents list` prints the effective set. Without the helper, read `defaults.json` in this skill and `.agents/lemmings.json` yourself: project agents override shipped ones by name, and `"defaults": false` drops the shipped ones.

Use an Astra or Carbon model only when the user explicitly requests it, including during escalation.

**Choosing.** For each brief, pick the agent whose `use` best fits the work; otherwise use the role's default for your host. Name the chosen agent in the brief and in your report. Never swap in a different model silently; if the chosen agent cannot run, say so.

**Running.**
- An agent on `native` or the manager's host without a Codex `profile` runs as `lemmings-<name>`. Prepare with `lemmings brief prepare <file> --agent <name> --manager <host>`. Use only `spawn.message` for the assignment. After successful launch, run `lemmings brief sent <file> --agent <name> --manager <host>` once on the exact same assignment for metrics.
- For every Codex worker, reviewer, explorer and escalation use `spawn_agent` with `fork_turns="none"` explicitly and a unique task name. Never inherit turns or reuse a session across assignments. Without Python pass only the brief with the same isolation. If isolation is unavailable use a fresh CLI dispatch for the same agent or report the limitation.
- For other routes run `lemmings dispatch --agent <name> --brief <file>`. For exact Antigravity model and effort use `dispatch`. If a model is unavailable ask which model to assign. See [helper](references/helper.md).
- **Without Python:** the shipped agents are already installed as native subagents, either through the plugin's `agents/` directory or through copied agent files, so the default pipeline runs unchanged. A project agent needs its file from `agents sync`; if that file is missing, and for any agent that needs `dispatch`, tell the user and ask which installed agent to use instead.

**Escalation.** Escalate when the current agent cannot finish: it reports blocked, the same check or finding survives two repair rounds without progress, or it keeps failing to run.
1. Stop the current agent.
2. Give its `escalateTo` agent a fresh session in the same worktree and branch. Send the brief plus a short handoff: HEAD, what was tried, the failing checks, and the open findings. Never send the previous agent's transcript.
3. The new agent gets its own two repair rounds.
4. Escalate a reviewer the same way when it cannot deliver a verdict.
5. Report every escalation. When the chain ends, stop and report the blocker.

## Optional helper

The skill works without Python. When Python 3.10+ is available, `python <this skill>/scripts/run.py <command>` (or `lemmings <command>` if installed) provides:

- `doctor`: host CLIs and configured role routes;
- `workspace create|list|remove|estimate`: isolated worktrees or clones with safe removal;
- `scope`: changed paths against owned and forbidden rules;
- `dispatch`: a role on Codex, Claude Code, Antigravity, or OpenCode with a deadline, a run log, and a model identity check.

Details: [references/helper.md](references/helper.md). Large game repositories: [references/game-projects.md](references/game-projects.md).

## Safety

Preserve unrelated changes in a dirty checkout. Never force-push, reset, or clean without the user's explicit request. Ask before creating any workspace estimated above 10 GiB. Without the helper, estimate the size of the tracked files plus any engine cache that a new copy rebuilds, such as Unity `Library`. Security, sandbox, and approval rules of the host always apply.

When a repeated process looks like it deserves its own skill, see [references/skill-reuse.md](references/skill-reuse.md).
