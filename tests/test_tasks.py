import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from support import ROOT, HermeticTest, git

from lemmings import tasks
from lemmings.gitutil import HelperError

RUN = [sys.executable, str(ROOT / "skills" / "lemmings" / "scripts" / "run.py")]


class TaskJournalTests(HermeticTest):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        self.dir = self.repo / "docs" / "tasks"

    def journal(self):
        return tasks.Journal(self.dir)

    def test_context_reads_no_other_card_or_unneeded_archive(self):
        journal = self.journal()
        journal.add("P-1", "Secret", "", "", "", "Goal: OTHER")
        journal.add("P-2", "Current", "", "", "1", "Task: P-2\nGoal: выбранная")
        journal.add("P-3", "Outside", "", "", "", "Goal: HIDDEN")
        for name in ("P-1", "P-3", "ARCHIVE"):
            (self.dir / f"{name}.md").write_bytes(b"\xff")
        with (self.dir / "P-2.md").open("a", encoding="utf-8") as out:
            out.write("PRIVATE\n" * 5000)
        got = tasks.context(self.dir, "P-2")
        self.assertEqual({"id": "P-2", "status": "Not started", "brief": "Task: P-2\nGoal: выбранная",
                          "briefBytes": len("Task: P-2\nGoal: выбранная".encode()),
                          "dependencies": {"P-1": "Not started"}}, got)
        with self.assertRaises(HelperError):
            tasks.context(self.dir, "../P-2")

    def test_context_resolves_only_direct_archived_and_unknown_ids(self):
        self.journal().add("P-1", "A", "", "", "", "")
        self.journal().add("P-2", "B", "", "", "1, P-9", "Task: P-2\nGoal: target")
        self.journal().update("P-1", "Done", commit=git(self.repo, "rev-parse", "HEAD"))
        self.assertEqual({"P-1": "Done", "P-9": "Unknown"}, tasks.context(self.dir, "P-2")["dependencies"])

    def test_mutations_archive_only_proven_canonical_done_rows(self):
        sha = git(self.repo, "rev-parse", "--short", "HEAD")
        journal = self.journal()
        for i in range(1, 5):
            journal.add(f"P-{i}", "Work", "", "", "", "")
        for row, status in zip(journal.rows, (f"Done (`{sha}`)", f"Done, not committed: `{sha}`", "Done `deadbee`", "Done")):
            journal.lines[row["line"]] = journal.lines[row["line"]].rsplit("|", 2)[0] + f"| {status} |"
        journal._write()
        got = self.journal().add("P-5", "New", "", "", "1", "")
        self.assertEqual(["P-1"], got["autoArchived"])
        self.assertEqual(["P-2", "P-3", "P-4", "P-5"], [r["id"] for r in self.journal().rows])
        self.assertTrue(all((self.dir / f"P-{i}.md").exists() for i in range(2, 6)))
        self.assertEqual([], self.journal().archive_done())
        with self.assertRaises(HelperError):
            self.journal().update("P-3", "Done", commit="deadbee")
        package = self.make_repo("package", {"other.txt": "other"})
        other = git(package, "rev-parse", "HEAD")
        with self.assertRaises(HelperError):
            self.journal().update("P-4", "Done", commit=other)
        self.journal().update("P-4", "Done", commit=other, commit_repo=package)
        self.assertFalse((self.dir / "P-4.md").exists())

    def test_hex_branch_or_blob_cannot_prove_completion(self):
        git(self.repo, "branch", "deadbee")
        blob = git(self.repo, "rev-parse", "HEAD:README.md")
        journal = self.journal()
        journal.add("P-1", "Work", "", "", "", "")
        for invalid in ("deadbee", blob):
            with self.assertRaises(HelperError):
                journal.update("P-1", "Done", commit=invalid)
        journal.lines[-1] = "| P-1 | Active | x | M | — | Done (`deadbee`) |"
        journal._write()
        self.assertEqual([], self.journal().archive_done())
        self.assertTrue((self.dir / "P-1.md").is_file())
        self.assertEqual("P-1", self.journal().find("P-1")["id"])

    def test_external_journal_sweeps_against_configured_project(self):
        directory = self.tmp / "outside"
        (self.repo / ".agents").mkdir()
        (self.repo / ".agents/lemmings.json").write_text(json.dumps({"tasks": {"dir": str(directory)}}), encoding="utf-8")
        sha = git(self.repo, "rev-parse", "--short", "HEAD")
        for action in ("add", "update", "archive"):
            def run(*args):
                return json.loads(subprocess.check_output([*RUN, "tasks", *args, "--repo", str(self.repo)]))
            run("add", f"T-{action}", "--title", "External")
            journal = tasks.Journal(directory, self.repo)
            journal.lines[-1] = f"| T-{action} | Done | x | M | — | Done (`{sha}`) |"
            journal._write()
            result = (run("add", "T-live", "--title", "Live") if action == "add" else
                      run("update", "T-live", "--status", "In progress") if action == "update" else run("archive"))
            self.assertEqual([f"T-{action}"], result.get("autoArchived", result.get("archived")))
            self.assertFalse((directory / f"T-{action}.md").exists())

    def test_archive_failures_are_recoverable(self):
        sha = git(self.repo, "rev-parse", "HEAD")
        journal = self.journal()
        journal.add("P-1", "Work", "", "", "", "")
        card = self.dir / "P-1.md"
        archive = self.dir / "ARCHIVE.md"
        archive.mkdir()
        with self.assertRaises(OSError):
            journal.update("P-1", "Done", commit=sha)
        self.assertTrue(card.is_file())
        self.assertEqual("P-1", self.journal().find("P-1")["id"])
        archive.rmdir()
        with patch.object(Path, "replace", side_effect=OSError("index locked")), self.assertRaises(OSError):
            journal.update("P-1", "Done", commit=sha)
        self.assertTrue(card.is_file())
        self.assertEqual("P-1", self.journal().find("P-1")["id"])
        unlink = Path.unlink
        def locked(path, **kwargs):
            if path == card:
                raise OSError("file locked")
            return unlink(path, **kwargs)
        with patch.object(Path, "unlink", locked), self.assertRaises(OSError):
            self.journal().update("P-1", "Done", commit=sha)
        self.assertEqual([], self.journal().rows)
        self.assertTrue(card.is_file())
        self.journal().update("P-1", "Done", commit=sha)
        self.assertFalse(card.exists())
        self.assertEqual(1, archive.read_text(encoding="utf-8").count("- P-1 —"))

    def test_add_update_and_next_wave(self):
        brief = self.tmp / "brief.md"
        brief.write_text("Goal: compact wire format\nAcceptance:\n- 16 B per entity", encoding="utf-8")
        self.journal().add("NCORE-00", "Fix P0", "superproject", "M", "", "")
        self.journal().add("NCORE-01", "Perf pipeline", "Unity", "W (codex-worker)", "00", "")
        self.journal().add("NCORE-02", "Histogram", "worktree", "W", "00", brief.read_text(encoding="utf-8"))
        self.journal().add("NCORE-05", "Baseline", "stand", "M", "01, 02", "")
        self.assertEqual(["NCORE-00"], [item["id"] for item in tasks.ready(self.journal())])
        sha = git(self.repo, "rev-parse", "--short", "HEAD")
        self.journal().update("NCORE-00", "Done", "P0 fixed", sha)
        self.assertEqual(["NCORE-01", "NCORE-02"], [item["id"] for item in tasks.ready(self.journal())])
        self.assertEqual(["NCORE-01", "NCORE-02"], self.journal().dependencies(self.journal().find("NCORE-05")))
        self.journal().update("NCORE-01", "Repair 1", "P1 overflow", who="W (custom-worker -> custom-worker-strong)")
        row = self.journal().find("NCORE-01")
        self.assertEqual("Repair", tasks.status_word(row["status"]))
        self.assertEqual("W (custom-worker -> custom-worker-strong)", row["who"])
        log = self.journal().log("NCORE-01")
        self.assertEqual(["Not started", "Repair 1"], [entry["status"] for entry in log])
        self.assertIn("Goal: compact wire format", (self.dir / "NCORE-02.md").read_text(encoding="utf-8"))
        outcome = tasks.check(self.journal(), self.repo)
        self.assertEqual([], outcome["errors"])
        summary = tasks.summary(self.journal())
        self.assertEqual({"Repair": 1, "Not started": 2}, summary["counts"])
        self.assertEqual(1, summary["archived"])

    def test_done_leaves_the_journal_and_keeps_one_archive_line(self):
        self.journal().add("NCORE-00", "Fix P0", "x", "M", "", "")
        self.journal().add("NCORE-01", "Next", "x", "W", "00", "")
        with self.assertRaises(HelperError):
            self.journal().update("NCORE-00", "Done", "no proof")
        sha = git(self.repo, "rev-parse", "--short", "HEAD")
        outcome = self.journal().update("NCORE-00", "Done", "P0 fixed", sha)
        self.assertTrue(outcome["archived"])
        self.assertEqual(["NCORE-01"], [row["id"] for row in self.journal().rows])
        self.assertFalse((self.dir / "NCORE-00.md").exists())
        archive = (self.dir / "ARCHIVE.md").read_text(encoding="utf-8")
        self.assertIn(f"- NCORE-00 — Fix P0 (`{sha}`", archive)
        self.assertEqual(["NCORE-01"], [item["id"] for item in tasks.ready(self.journal())])
        self.assertEqual([], tasks.check(self.journal(), self.repo)["errors"])

    def test_archive_sweeps_rows_that_were_already_done(self):
        self.dir.mkdir(parents=True)
        sha = git(self.repo, "rev-parse", "--short", "HEAD")
        (self.dir / "TASKS.md").write_text(
            "| ID | Task | Where | Who | Depends on | Status |\n| --- | --- | --- | --- | --- | --- |\n"
            f"| A-1 | Old | x | M | — | Done (`{sha}`) |\n| A-2 | Live | x | W | 1 | Not started |\n", encoding="utf-8")
        (self.dir / "A-1.md").write_text("# A-1\n", encoding="utf-8")
        self.assertEqual(["A-1"], self.journal().archive_done())
        self.assertFalse((self.dir / "A-1.md").exists())
        self.assertEqual(["A-2"], [row["id"] for row in self.journal().rows])
        self.assertEqual(["A-2"], [item["id"] for item in tasks.ready(self.journal())])

    def test_existing_hand_written_table_is_preserved(self):
        self.dir.mkdir(parents=True)
        (self.dir / "TASKS.md").write_text(
            "# Network core\n\nIntro text.\n\n| ID | Task | Where | Who | Depends on | Status |\n| --- | --- | --- | --- | --- | --- |\n"
            "| NCORE-00 | Fix P0 | superproject | M | — | Not started |\n\n## Notes\n\nKeep me.\n", encoding="utf-8")
        self.journal().add("NCORE-01", "Next | step", "x", "W", "00", "")
        text = (self.dir / "TASKS.md").read_text(encoding="utf-8")
        self.assertIn("Intro text.", text)
        self.assertIn("## Notes\n\nKeep me.", text)
        self.assertIn("Next \\| step", text)
        rows = self.journal().rows
        self.assertEqual(["NCORE-00", "NCORE-01"], [row["id"] for row in rows])
        self.assertEqual("Next | step", rows[1]["task"])

    def test_check_finds_journal_defects(self):
        self.dir.mkdir(parents=True)
        (self.dir / "TASKS.md").write_text(
            "| ID | Task | Where | Who | Depends on | Status |\n| --- | --- | --- | --- | --- | --- |\n"
            "| P-01 | A | x | W | 03 | Done |\n"
            "| P-02 | B | x | W | 99 | Almost done |\n"
            "| P-03 | C | x | W | 01 | In progress — [details](P-03.md) |\n"
            "| P-04 | E | x | W | — | Done (`deadbee`) |\n"
            "| P-05 | F | x | W | — | In review |\n"
            "| P-04 | Duplicate | x | W | — | Not started |\n", encoding="utf-8")
        (self.dir / "P-05.md").write_text("# P-05\n\n## Log\n\n- 2026-09-21 10:00 In progress — started\n", encoding="utf-8")
        outcome = tasks.check(self.journal(), self.repo)
        text = "\n".join(outcome["errors"])
        for expected in ("P-04: duplicate id", "P-01: Done needs at least one commit", "P-02: status must start",
                         "P-02: unknown dependency 99", "P-03: link target P-03.md does not exist",
                         "dependency cycle", "P-05: index says In review but the last log entry says In progress"):
            self.assertIn(expected, text)
        self.assertTrue(any("none of deadbee" in item for item in outcome["warnings"]))
        self.assertTrue(any("P-01: Done while dependencies are not Done: P-03" in item for item in outcome["warnings"]))

    def test_invalid_inputs(self):
        with self.assertRaisesRegex(HelperError, "task id"):
            self.journal().add("12 bad", "x", "", "", "", "")
        self.journal().add("P-01", "A", "", "", "", "")
        with self.assertRaisesRegex(HelperError, "already exists"):
            self.journal().add("P-01", "A", "", "", "", "")
        with self.assertRaisesRegex(HelperError, "status must be one of"):
            self.journal().update("P-01", "Finished")
        with self.assertRaisesRegex(HelperError, "no task"):
            self.journal().update("P-09", "Done")
        with self.assertRaisesRegex(HelperError, "hex SHA"):
            self.journal().update("P-01", "Done", commit="HEAD")

    def test_cli_round_trip(self):
        def run(*args):
            process = subprocess.run([*RUN, "tasks", *args, "--repo", str(self.repo)], capture_output=True,
                                     text=True, encoding="utf-8")
            return process.returncode, json.loads(process.stdout)

        self.assertEqual(0, run("add", "T-01", "--title", "First", "--who", "W")[0])
        self.assertEqual(0, run("update", "T-01", "--status", "In progress", "--note", "codex-worker on task/t-01")[0])
        code, current = run("context", "T-01")
        self.assertEqual((0, "In progress", {}), (code, current["status"], current["dependencies"]))
        self.assertNotIn("## Log", current["brief"])
        code, listing = run("list")
        self.assertEqual({"In progress": 1}, listing["counts"])
        code, outcome = run("check")
        self.assertEqual((0, []), (code, outcome["errors"]))

    def test_configured_directory(self):
        (self.repo / ".agents").mkdir()
        (self.repo / ".agents" / "lemmings.json").write_text(json.dumps({"tasks": {"dir": "plans"}}), encoding="utf-8")
        subprocess.run([*RUN, "tasks", "add", "T-01", "--title", "First", "--repo", str(self.repo)], check=True,
                       capture_output=True)
        self.assertTrue((self.repo / "plans" / "TASKS.md").is_file())
