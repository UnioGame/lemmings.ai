# Task journal

The journal records every task and its status so work can be tracked, reviewed, and resumed after a session ends. It has two parts:

- **`docs/tasks/TASKS.md`** is the status index. Use `tasks context <ID>` for the current task and its direct dependency states. Keep global listings for explicit journal audits or wave planning.
- **`docs/tasks/<ID>.md`** contains one `## Brief`, then `## Log` and `## Evidence`. Only the brief body goes to an agent. Keep a single assignment per card. Extract the relevant assignment from legacy notes into a separate brief before using them.

The journal holds only live work. When a task reaches `Done`, its row and task file are removed and one line (`- ID — title (`commit`, date)`) is appended to `ARCHIVE.md` in the same directory. Do not read `ARCHIVE.md` during normal work; the commit holds the result. A dependency on an archived id counts as `Done`.

Configure a different directory with `.agents/lemmings.json` → `"tasks": {"dir": "..."}`. Commit the journal so the team sees it. Templates: [TASKS.md](../templates/TASKS.md) and [PROJ-01.md](../templates/PROJ-01.md).

## Who writes

Only the manager writes to the journal. Workers and reviewers report to the manager and never edit it. Workers must not list journal files in their owned paths.

## Index format

```markdown
| ID | Task | Where | Who | Depends on | Status |
| --- | --- | --- | --- | --- | --- |
| NCORE-13 | Compact delta wire format | `unigame.staticecs.network` | W (codex-worker) | 11 | Done (`50fc170`): 44 → 16 B/entity — [details](NCORE-13.md) |
| NCORE-15b | Cells: CPU cost and scope-change errors | network + server | W (custom-worker → custom-worker-strong) | 15 | In review (`864161b`) — [details](NCORE-15b.md) |
```

- **ID**: unique, like `PROJ-12`. Use a suffix for a follow-up (`PROJ-12a`); never repeat a row.
- **Task**: a short title. Long descriptions go in the task file.
- **Where**: the repository, package, or area.
- **Who**: the role (`M` manager, `W` worker, `R` reviewer, `E` explorer) and the agent. After an escalation it shows the chain, for example `W (custom-worker → custom-worker-strong)`.
- **Depends on**: comma-separated ids. A short form such as `05` means the row's own prefix (`PROJ-05`). Use `—` for none.
- **Status**: starts with exactly one of `Not started`, `In progress`, `In review`, `Repair N`, `Escalated`, `Done`, `Deferred`, `Blocked`. It may add a commit in backticks, a result of at most one short sentence, and the details link. `Done` must name the commit that proves it, and archives the task at once. Measurements, tables, and reasoning belong in the task file or a linked context document, not in the cell.

## Task file format

```markdown
# PROJ-13 · Compact delta wire format

## Brief
Goal / Acceptance / Owned paths / Checks / Risks / Context

## Log
- 2026-09-21 14:05 In progress — codex-worker on task/proj-13
- 2026-09-21 14:31 In review — `50fc170` to codex-reviewer
- 2026-09-21 14:40 Repair 1 — P1: varint overflow above index 2^21
- 2026-09-21 15:10 Done — merged, EditMode 332/333 `9f8e7d6`

## Evidence
Metrics, benchmark tables, reviewer findings, links to context documents.
```

Each log line is `- YYYY-MM-DD HH:MM <Status> — <short note>`. The last log line's status must equal the index status.

## When to write

| Moment | Index | Task file log |
| --- | --- | --- |
| Plan creates a brief | add the row as `Not started` | create the file with the brief |
| A writer starts | `In progress`, set Who | line with agent and branch |
| Candidate goes to review | `In review` with the candidate commit | line with commit and reviewer |
| Reviewer requests changes | `Repair N` | line with the blocking findings |
| Escalation | `Escalated`, update Who | line with old → new agent and why |
| Accepted and integrated | `Done` with the merge or candidate commit and a one-line result | line with checks; details under Evidence |
| Postponed or stuck | `Deferred` or `Blocked` with the reason | same reason |

Simple work may skip the journal. Resume the requested ID only. Without Python filter the table for that ID and the IDs named in its dependency cell. Extract its `## Brief` through the next level-one or level-two heading. Look up a specific archived dependency only if the index cannot resolve it.

## Helper commands (optional)

With Python, `lemmings tasks ...` performs the same edits deterministically:

- `tasks add <ID> --title ... [--where] [--who] [--depends "05, 06"] [--brief brief.md]` adds the row and creates the task file from the brief (or the brief template). It returns `briefWarnings` from `lemmings brief check`.
- `tasks update <ID> --status "Repair 1" [--note ...] [--commit <sha>] [--who ...]` rewrites the status cell and appends the log line. `--status Done --commit <sha>` archives the task instead (the commit is required).
- `tasks context <ID>` returns the selected status, brief, UTF-8 size and direct dependency states. Unknown dependencies remain unknown. It opens no other task file.
- `tasks archive` and successful add/update operations retire existing `Done` rows whose status starts with a backtick-quoted SHA (optionally in parentheses) and resolves to a local commit. Leave uncommitted rows active until confirmed. For a commit in another checkout, pass `--commit-repo <path>` to the explicit Done update. Retry the same ID and SHA after an interrupted cleanup.
- `tasks next` lists `Not started` tasks whose dependencies are `Done`: the next Parallel wave.
- `tasks list` lists every task with its status and a count per status.
- `tasks check` reports errors for duplicate ids, unknown or cyclic dependencies, a status outside the vocabulary, `Done` without a commit, broken links, and an index that disagrees with the log. It warns when a task started before its dependencies were `Done` or when its commit is not in this repository.
