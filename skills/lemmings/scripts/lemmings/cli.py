"""Command line for the Lemmings helper. Every command prints one JSON object."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import __version__, agents, brief, dispatch, scope, tasks, workspace
from .gitutil import CONFIG_PATH, HelperError, git, load_config, toplevel


KNOWN_CONFIG_KEYS = {"agents", "defaults", "tasks", "worktreeRoot", "workspace", "contextPolicy"}


def _version(command: list[str]) -> str | None:
    executable = shutil.which(command[0])
    if not executable:
        return None
    try:
        process = subprocess.run([executable, *command[1:]], capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable"
    lines = (process.stdout or process.stderr).strip().splitlines()
    return lines[0] if lines else "unknown"


def doctor(repo: Path) -> dict[str, Any]:
    repo = toplevel(repo)
    config = load_config(repo)
    hosts = {name: _version([executable, "--version"]) for name, executable in dispatch.HOST_EXECUTABLES.items()}
    result: dict[str, Any] = {"version": __version__, "python": sys.version.split()[0],
                              "git": git(repo, "--version").stdout.strip(), "repo": str(repo),
                              "config": CONFIG_PATH if (repo / CONFIG_PATH).is_file() else None, "hosts": hosts}
    try:
        configured = agents.load_agents(config)
    except HelperError as error:
        return {"ok": False, **result, "error": str(error)}
    rows = agents.describe(configured)
    problems = []
    for row in rows:
        needed = [row["host"], *[item["host"] for item in configured.get(row["name"], {}).get("fallback") or []]]
        missing = [dispatch.HOST_EXECUTABLES.get(host, host) for host in needed if host != "native" and not hosts.get(host)]
        if missing:
            problems.append(f"agent {row['name']} needs {', '.join(missing)} on PATH")
    unknown = sorted(set(config) - KNOWN_CONFIG_KEYS)
    warnings = [f"{CONFIG_PATH}: key {key!r} is not read by Lemmings {__version__}; remove it" for key in unknown]
    stale = agents.sync(repo, configured, check=True)["stale"]
    if stale:
        problems.append("native agent definitions are out of date; run `agents sync`")
    return {"ok": not problems, **result, "agents": rows, "problems": problems, "warnings": warnings}


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo", default=".", help="repository (default: current directory)")
    parser = argparse.ArgumentParser(prog="lemmings", description="Deterministic helpers for the Lemmings skill")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("doctor", parents=[common], help="check Python, Git, host CLIs, and configured role routes")

    ws = commands.add_parser("workspace", help="isolated task worktrees and clones").add_subparsers(dest="action", required=True)
    create = ws.add_parser("create", parents=[common], help="create task/<slug> in a new worktree (or clone)")
    create.add_argument("slug")
    create.add_argument("--clone", action="store_true", help="standalone clone instead of a linked worktree")
    create.add_argument("--base", default="HEAD")
    create.add_argument("--branch", help="reuse this existing branch instead of creating task/<slug>")
    create.add_argument("--approve-large", action="store_true", help="the user approved a workspace above the size limit")
    ws.add_parser("estimate", parents=[common], help="estimate the size of a new workspace")
    ws.add_parser("list", parents=[common], help="list Lemmings workspaces with their status")
    remove = ws.add_parser("remove", parents=[common], help="remove a clean workspace and its merged task branch")
    remove.add_argument("slug")
    remove.add_argument("--keep-branch", action="store_true")

    team = commands.add_parser("agents", help="named workers, reviewers, and explorers").add_subparsers(dest="action", required=True)
    team.add_parser("list", parents=[common], help="agents, defaults, escalation chains, and native subagent names")
    sync = team.add_parser("sync", parents=[common], help="write native Codex/Claude/Antigravity subagent files for configured agents")
    sync.add_argument("--check", action="store_true", help="only report files that are out of date")

    journal = commands.add_parser("tasks", help="task journal: index table plus one file per task").add_subparsers(
        dest="action", required=True)
    context = journal.add_parser("context", parents=[common], help="current brief and direct dependency states only")
    context.add_argument("id")
    add = journal.add_parser("add", parents=[common], help="add a Not started row and its task file")
    add.add_argument("id")
    add.add_argument("--title", required=True)
    add.add_argument("--where", default="")
    add.add_argument("--who", default="")
    add.add_argument("--depends", default="", help="comma-separated ids; short forms like 05 use the row's prefix")
    add.add_argument("--brief", help="Markdown brief file to put into the task file")
    update = journal.add_parser("update", parents=[common], help="change a task's status and append to its log")
    update.add_argument("id")
    update.add_argument("--status", required=True, help=", ".join(tasks.STATUSES) + " (e.g. 'Repair 2')")
    update.add_argument("--note", default="", help="short result or reason")
    update.add_argument("--commit", help="commit SHA that proves the step")
    update.add_argument("--commit-repo", help="Git repository containing the completion commit")
    update.add_argument("--who", help="replace the Who cell, e.g. 'W (custom-worker -> custom-worker-strong)'")
    journal.add_parser("archive", parents=[common], help="move rows already marked Done into ARCHIVE.md and delete their task files")
    journal.add_parser("check", parents=[common], help="validate ids, dependencies, statuses, commits, and logs")
    journal.add_parser("next", parents=[common], help="Not started tasks whose dependencies are Done")
    journal.add_parser("list", parents=[common], help="all tasks with their status and a count per status")

    draft = commands.add_parser("brief", help="the brief format").add_subparsers(dest="action", required=True)
    verify = draft.add_parser("check", parents=[common], help="advisory size and shape check of a brief; never blocks")
    verify.add_argument("file", help="Markdown brief file, or - for stdin")
    for action, help_text in (("prepare", "prepare a fresh native agent's message"),
                              ("sent", "record the exact native assignment after a successful launch")):
        native = draft.add_parser(action, parents=[common], help=help_text)
        native.add_argument("file", help="Markdown brief file, or - for stdin")
        native.add_argument("--agent", required=True)
        native.add_argument("--manager", choices=agents.MANAGERS, default="codex")
    draft.add_parser("template", help="print an empty brief")

    check = commands.add_parser("scope", parents=[common], help="check changed paths against owned/forbidden rules")
    check.add_argument("--base", required=True)
    check.add_argument("--head", default="HEAD")
    check.add_argument("--worktree", action="store_true", help="compare base with the working tree, including untracked files")
    check.add_argument("--owned", nargs="*", default=[])
    check.add_argument("--forbidden", nargs="*", default=[])

    run = commands.add_parser("dispatch", parents=[common], help="run a worker, reviewer, or explorer on another host CLI")
    run.add_argument("role", nargs="?", choices=agents.ROLES, help="use the role's default agent")
    run.add_argument("--agent", help="a named agent (shipped defaults or .agents/lemmings.json)")
    run.add_argument("--manager", choices=agents.MANAGERS, help="your host, to pick the role's default agent")
    run.add_argument("--brief", required=True, help="Markdown brief file, or - for stdin")
    run.add_argument("--cwd", help="checkout the role works in (default: --repo)")
    run.add_argument("--host", choices=dispatch.HOSTS[1:])
    run.add_argument("--model")
    run.add_argument("--effort")
    run.add_argument("--timeout", type=int, default=dispatch.DEFAULT_TIMEOUT)
    run.add_argument("--dry-run", action="store_true", help="print the command lines without running them")
    return parser


def read_brief(file: str, repo: Path) -> str:
    if file == "-":
        return brief.extract(sys.stdin)
    path = Path(file).resolve()
    root = toplevel(repo)
    directory = tasks.tasks_dir(root, load_config(root)).resolve()
    with path.open(encoding="utf-8-sig") as stream:
        return brief.extract(stream, journal=path.parent == directory and path.suffix.lower() == ".md")


def run(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo)
    if args.command == "doctor":
        return doctor(repo)
    if args.command == "workspace":
        if args.action == "create":
            return {"ok": True, **workspace.create(repo, args.slug, clone=args.clone, base=args.base,
                                                   branch=args.branch, approve_large=args.approve_large)}
        if args.action == "estimate":
            root = toplevel(repo)
            return {"ok": True, **workspace.estimate(root, load_config(root))}
        if args.action == "list":
            return {"ok": True, "workspaces": workspace.list_workspaces(repo)}
        return {"ok": True, **workspace.remove(repo, args.slug, keep_branch=args.keep_branch)}
    if args.command == "agents":
        root = toplevel(repo)
        configured = agents.load_agents(load_config(root))
        if args.action == "list":
            return {"ok": True, "agents": agents.describe(configured)}
        outcome = agents.sync(root, configured, check=args.check)
        return {"ok": not outcome["stale"], **outcome}
    if args.command == "tasks":
        root = toplevel(repo)
        directory = tasks.tasks_dir(root, load_config(root))
        if args.action == "context":
            return {"ok": True, **tasks.context(directory, args.id)}
        journal = tasks.Journal(directory, root)
        if args.action == "add":
            text = read_brief(args.brief, repo) if args.brief else brief.template(args.id)
            outcome = journal.add(args.id, args.title, args.where, args.who, args.depends, text)
            return {"ok": True, **outcome, "briefWarnings": brief.check(text, load_config(root))["warnings"]}
        if args.action == "update":
            return {"ok": True, **journal.update(args.id, args.status, args.note, args.commit, args.who,
                                                  Path(args.commit_repo) if args.commit_repo else root)}
        if args.action == "archive":
            return {"ok": True, "archived": journal.archive_done()}
        if args.action == "check":
            outcome = tasks.check(journal, root)
            return {"ok": not outcome["errors"], **outcome}
        if args.action == "next":
            return {"ok": True, "ready": tasks.ready(journal)}
        return {"ok": True, **tasks.summary(journal)}
    if args.command == "brief":
        if args.action == "template":
            return {"ok": True, "template": brief.template()}
        text = read_brief(args.file, repo)
        config = load_config(toplevel(repo))
        if args.action == "sent":
            return dispatch.record_native(toplevel(repo), args.agent, args.manager, text)
        if args.action == "prepare":
            return dispatch.prepare_native(config, args.agent, args.manager, text)
        return brief.check(text, config)
    if args.command == "scope":
        root = toplevel(repo)
        paths = scope.changed_paths(root, args.base, args.head, worktree=args.worktree)
        violations = scope.check_scope(paths, args.owned, args.forbidden)
        return {"ok": not violations, "changedPaths": paths, "violations": violations}
    text = read_brief(args.brief, repo)
    if not args.role and not args.agent:
        raise HelperError("dispatch needs a role or --agent")
    return dispatch.dispatch(repo, args.role, text, agent=args.agent, manager=args.manager, cwd=Path(args.cwd) if args.cwd else None, host=args.host,
                             model=args.model, effort=args.effort, timeout=args.timeout, dry_run=args.dry_run)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        result = run(args)
    except (HelperError, OSError) as error:
        result = {"ok": False, "error": str(error)}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1
