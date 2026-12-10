# AGENTS.md

## Scope

- This repository is the Lemmings skill (a Codex and Claude Code plugin, also packaged for Unity as `unigame.ai.lemmings`), its optional Python helper, and the optional telemetry package.
- Do not add Unity Runtime or Editor assemblies unless a task explicitly requires them.

## Sources of truth

- `skills/lemmings/SKILL.md` owns the entire workflow. Keep it complete and short (under 150 lines). The skill must work without Python.
- `skills/lemmings/references/` holds details that are needed only for specific operations: the helper, game projects, and skill reuse.
- `skills/lemmings/roles/*.md` are the role prompts. `agents/*` (the default Claude and Codex agents) and `.agents/agents/*` (the default Antigravity agents) are generated from them by `scripts/build_agents.py`, and per-agent native files by `lemmings agents sync`. Never edit generated files by hand.
- `packages/lemmings-telemetry/` is optional. The skill and helper must never import it.

## Design rules

- AI-first: the model makes decisions and does the work. Python only does what an agent cannot do reliably (worktree lifecycle, scope checks from the real diff, launching other host CLIs, verifying model identity). Do not add task state machines, JSON protocol artifacts, or runtime enforcement by default. A budget, a limit, or a hook is allowed only with measured benefit (for example a token-usage report) and the lightest form that works: a field in a native agent definition or a line in `SKILL.md` before any code; hooks stay out of the package. The manager decides what advisory output means; helpers print facts and warnings, they do not gate.
- Never silently substitute a model the user or config assigned.
- The reviewer is independent and read-only. P3 findings never block.
- Every new task branch is named `task/<slug>`.
- The helper uses only the standard library and supports Python 3.10+.

## Validation

- `python -m pytest -q` (tests must be hermetic: no dependence on the developer's HOME or provider environment variables).
- `python scripts/build_agents.py --check`
- `git diff --check`
- Forward-test material workflow changes with a fresh agent on a small real task.
