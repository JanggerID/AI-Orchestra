#!/usr/bin/env python3
"""Unit test otomatis untuk check_protect_attempts, record_attempt, dan check_approval."""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "ci" / "scripts"


def run_script(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script_name), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def init_git_repo(root: pathlib.Path) -> str:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "ci@test.local"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "CI Test"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=root, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()


def commit_all(root: pathlib.Path, msg: str) -> str:
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=root, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()


def seed_project(root: pathlib.Path) -> None:
    (root / ".ai").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "tasks").mkdir(parents=True, exist_ok=True)
    for name in ("TRACE.json", "enums.json", "STATE.json", "LEDGER.md", "attempts.json", "STACK_CONTRACT.md"):
        shutil.copy(REPO_ROOT / "templates" / "ai" / name, root / ".ai" / name)
    shutil.copy(REPO_ROOT / "templates" / "docs" / "PRD.md", root / "docs" / "PRD.md")
    shutil.copy(REPO_ROOT / "templates" / "docs" / "TECH_SPEC.md", root / "docs" / "TECH_SPEC.md")
    shutil.copy(REPO_ROOT / "templates" / "docs" / "TASKS-FEAT-xx.md", root / "docs" / "tasks" / "TASKS-FEAT-01.md")
    (root / "docs" / "openapi.yaml").write_text("openapi: 3.1.0\npaths: {}\n")


def make_aud(sha: str, verdict: str = "LOLOS", gate: str = "G2", target: str = "T-001", run_sha: str | None = None, cek_status: str = "LULUS") -> str:
    rsha = run_sha if run_sha is not None else sha
    rows = "\n".join(
        f"| {i}. Cek {i} | `{cek_status}` | `run: 123 @ {sha}` |" for i in range(1, 6)
    )
    return (
        f"VERDICT: {verdict} | GATE: {gate} | TARGET: {target} | SHA: {sha} | auditor_model: model-b\n"
        f"- builder_model: model-a | ci_run: 123 @ {rsha} | attempt: 1/2\n\n"
        f"## 1. Lima Cek Kilat\n| Cek | Status | Bukti |\n| :--- | :---: | :--- |\n{rows}\n"
    )


class TestProtectAttempts(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        seed_project(self.root)
        prd = (self.root / "docs" / "PRD.md").read_text().replace("<DRAFT|SIAP AUDIT G1|TERKUNCI>", "TERKUNCI")
        sc = (self.root / ".ai" / "STACK_CONTRACT.md").read_text().replace("<DRAFT|TERKUNCI>", "TERKUNCI")
        (self.root / "docs" / "PRD.md").write_text(prd)
        (self.root / ".ai" / "STACK_CONTRACT.md").write_text(sc)
        st = json.loads((self.root / ".ai" / "STATE.json").read_text())
        st["docs"]["TECH_SPEC"]["status"] = "TERKUNCI"
        (self.root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
        init_git_repo(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_locked_docs_require_cr_and_pass_with_cr(self) -> None:
        subprocess.run(["git", "checkout", "-qb", "role-01/FEAT-01"], cwd=self.root, check=True)
        (self.root / "docs" / "PRD.md").write_text((self.root / "docs" / "PRD.md").read_text() + "\n# edit\n")
        (self.root / ".ai" / "STACK_CONTRACT.md").write_text((self.root / ".ai" / "STACK_CONTRACT.md").read_text() + "\n# edit\n")
        (self.root / "docs" / "openapi.yaml").write_text("openapi: 3.1.0\ninfo: {title: x}\npaths: {}\n")
        commit_all(self.root, "tamper locked docs")

        res_fail = run_script(
            "check_protect_attempts.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "edit PRD", "--branch", "role-01/FEAT-01",
        )
        self.assertEqual(res_fail.returncode, 1)
        self.assertIn("docs/PRD.md", res_fail.stdout)
        self.assertIn(".ai/STACK_CONTRACT.md", res_fail.stdout)
        self.assertIn("docs/openapi.yaml", res_fail.stdout)

        res_ok = run_script(
            "check_protect_attempts.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "CR-001: revisi kontrak", "--branch", "role-01/FEAT-01",
        )
        self.assertEqual(res_ok.returncode, 0, res_ok.stdout)

    def test_circuit_breaker_all_gates_and_duplicate_hash(self) -> None:
        subprocess.run(["git", "checkout", "-qb", "role-01/PRD"], cwd=self.root, check=True)
        (self.root / "src_change.py").write_text("x = 1\n")
        commit_all(self.root, "change")
        diff_txt = subprocess.check_output(
            ["git", "diff", "main...HEAD", "--", ".", ":!.ai/*"], cwd=self.root, text=True
        )
        dhash = "sha256:" + hashlib.sha256(diff_txt.encode("utf-8")).hexdigest()
        att = json.loads((self.root / ".ai" / "attempts.json").read_text())
        att["G1:PRD"] = {"count": 2, "max": 2, "diff_hashes": [dhash], "status": "ESCALATED", "esc_id": "ESC-001"}
        att["G1B:TECH_SPEC"] = {"count": 2, "max": 2, "diff_hashes": [], "status": "ESCALATED", "esc_id": "ESC-002"}
        att["G2:T-001"] = {"count": 1, "max": 2, "diff_hashes": [dhash], "status": "OPEN", "esc_id": None}
        (self.root / ".ai" / "attempts.json").write_text(json.dumps(att, indent=2) + "\n")

        r1 = run_script(
            "check_protect_attempts.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "CR-001: PRD", "--branch", "role-01/PRD",
        )
        self.assertEqual(r1.returncode, 1)
        self.assertIn("[#14]", r1.stdout)
        self.assertIn("[#32]", r1.stdout)

        r1b = run_script(
            "check_protect_attempts.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "TECH_SPEC", "--branch", "role-03/TECH_SPEC",
        )
        self.assertEqual(r1b.returncode, 1)
        self.assertIn("G1B:TECH_SPEC", r1b.stdout)

        r2 = run_script(
            "check_protect_attempts.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "fix T-001", "--branch", "role-06/T-001",
        )
        self.assertEqual(r2.returncode, 1)
        self.assertIn("G2:T-001", r2.stdout)

    def test_attempts_json_non_bot_actor_blocked(self) -> None:
        subprocess.run(["git", "checkout", "-qb", "role-03/T-001"], cwd=self.root, check=True)
        (self.root / ".ai" / "attempts.json").write_text("{}\n")
        commit_all(self.root, "tamper attempts")
        res = run_script(
            "check_protect_attempts.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "T-001", "--branch", "role-03/T-001", "--actor", "dev-user",
        )
        self.assertEqual(res.returncode, 1)
        self.assertIn("hanya ditulis oleh GitHub Actions", res.stdout)


class TestRecordAttempt(unittest.TestCase):
    def test_increment_escalate_and_dec_reset(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_project(root)
            sha = init_git_repo(root)
            aud_dir = root / ".ai" / "audits"
            aud_dir.mkdir(parents=True)
            out = root / "out.json"

            # Attempt 1/2 on G2:T-001
            (aud_dir / "AUD-G2-001.md").write_text(make_aud(sha, verdict="PERLU REVISI", gate="G2", target="T-001"))
            r1 = run_script(
                "record_attempt.py", "--root", str(root), "--aud-file", ".ai/audits/AUD-G2-001.md",
                "--pr-number", "11", "--diff-hash", "sha256:aaa111", "--output-json", str(out),
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            d1 = json.loads(out.read_text())
            self.assertEqual((d1["count"], d1["escalated"]), (1, False))

            # Attempt 2/2 triggers ESC-001 & STATE.stage = ESKALASI
            (aud_dir / "AUD-G2-002.md").write_text(make_aud(sha, verdict="PERLU REVISI", gate="G2", target="T-001"))
            r2 = run_script(
                "record_attempt.py", "--root", str(root), "--aud-file", ".ai/audits/AUD-G2-002.md",
                "--pr-number", "12", "--diff-hash", "sha256:bbb222", "--output-json", str(out),
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            d2 = json.loads(out.read_text())
            self.assertEqual((d2["count"], d2["escalated"], d2["esc_id"]), (2, True, "ESC-001"))
            self.assertTrue((root / ".ai" / "escalations" / "ESC-001.md").exists())
            st = json.loads((root / ".ai" / "STATE.json").read_text())
            self.assertEqual(st["stage"], "ESKALASI")
            self.assertEqual(st["next"], "ROLE-00-ASISTEN ESC-001")

            # Merge DEC-002 referencing ESC-001 resets counter
            r3 = run_script(
                "record_attempt.py", "--root", str(root), "--merged", "--pr-number", "13",
                "--pr-title", "DEC-002: resolusi ESC-001", "--branch", "role-00/DEC-002", "--output-json", str(out),
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            d3 = json.loads(out.read_text())
            self.assertEqual(d3["action"], "reset")
            att = json.loads((root / ".ai" / "attempts.json").read_text())
            self.assertEqual(att["G2:T-001"]["count"], 0)
            self.assertIsNone(att["G2:T-001"]["esc_id"])
            self.assertIn("SELESAI VIA DEC-002", (root / ".ai" / "escalations" / "ESC-001.md").read_text())

            # Verify G1:PRD and G1B:TECH_SPEC normalization
            (aud_dir / "AUD-G1-001.md").write_text(make_aud(sha, verdict="PERLU REVISI", gate="G1", target="docs/PRD.md"))
            run_script("record_attempt.py", "--root", str(root), "--aud-file", ".ai/audits/AUD-G1-001.md", "--pr-number", "14")
            (aud_dir / "AUD-G1B-001.md").write_text(make_aud(sha, verdict="PERLU REVISI", gate="G1B", target="docs/TECH_SPEC.md"))
            run_script("record_attempt.py", "--root", str(root), "--aud-file", ".ai/audits/AUD-G1B-001.md", "--pr-number", "15")
            att = json.loads((root / ".ai" / "attempts.json").read_text())
            self.assertEqual(att["G1:PRD"]["count"], 1)
            self.assertEqual(att["G1B:TECH_SPEC"]["count"], 1)


class TestApproval(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        seed_project(self.root)
        self.sha = init_git_repo(self.root)
        self.aud_dir = self.root / ".ai" / "audits"
        self.aud_dir.mkdir(parents=True)
        self.comments = self.root / "comments.json"
        self.checks = self.root / "checks.json"
        self.checks.write_text(json.dumps([
            {"id": 1, "name": "size-syntax", "status": "completed", "conclusion": "success"},
            {"id": 2, "name": "approval", "status": "in_progress", "conclusion": None},
        ]))
        self.comments.write_text(json.dumps([
            {"user": {"login": "JanggerID"}, "body": f"SETUJU PR #5 | head: role-03/T-001 | sha: {self.sha}"}
        ]))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_empty_allowed_approvers_fails_closed(self) -> None:
        (self.aud_dir / "AUD-G2-001.md").write_text(make_aud(self.sha))
        res = run_script(
            "check_approval.py", "--root", str(self.root), "--mode", "project",
            "--sha", self.sha, "--pr-number", "5", "--branch", "role-03/T-001",
            "--require-approval", "--comments-json", str(self.comments), "--allowed-approvers", "",
        )
        self.assertEqual(res.returncode, 1)
        self.assertIn("fail-closed", res.stdout)

    def test_greedy_gagal_cek_kilat_and_bad_ci_run_fail(self) -> None:
        (self.aud_dir / "AUD-G2-001.md").write_text(
            f"VERDICT: LOLOS | GATE: G2 | TARGET: T-001 | SHA: {self.sha} | auditor_model: model-b\n"
            f"- builder_model: a | ci_run: 99 @ {self.sha} | attempt: 1/2\n"
            + "\n".join(f"| {i}. Cek {i} | `GAGAL` | pernah LULUS | LULUS |" for i in range(1, 6))
        )
        r1 = run_script(
            "check_approval.py", "--root", str(self.root), "--mode", "project",
            "--sha", self.sha, "--pr-number", "5", "--branch", "role-03/T-001",
            "--require-approval", "--comments-json", str(self.comments), "--allowed-approvers", "JanggerID",
        )
        self.assertEqual(r1.returncode, 1)
        self.assertIn("0/5", r1.stdout)

        (self.aud_dir / "AUD-G2-001.md").write_text(make_aud(self.sha, run_sha="b" * 40))
        r2 = run_script(
            "check_approval.py", "--root", str(self.root), "--mode", "project",
            "--sha", self.sha, "--pr-number", "5", "--branch", "role-03/T-001",
            "--require-approval", "--comments-json", str(self.comments), "--allowed-approvers", "JanggerID",
        )
        self.assertEqual(r2.returncode, 1)
        self.assertIn("ci_run", r2.stdout)

    def test_specialist_pass_fail_checkrun_and_exempt_roles(self) -> None:
        (self.aud_dir / "AUD-G2-001.md").write_text(make_aud(self.sha))
        r_ok = run_script(
            "check_approval.py", "--root", str(self.root), "--mode", "project",
            "--sha", self.sha, "--pr-number", "5", "--branch", "role-03/T-001",
            "--check-runs-json", str(self.checks), "--require-approval",
            "--comments-json", str(self.comments), "--allowed-approvers", "JanggerID",
        )
        self.assertEqual(r_ok.returncode, 0, r_ok.stdout)

        self.checks.write_text(json.dumps([{"id": 10, "name": "size-syntax", "status": "completed", "conclusion": "failure"}]))
        r_red = run_script(
            "check_approval.py", "--root", str(self.root), "--mode", "project",
            "--sha", self.sha, "--pr-number", "5", "--branch", "role-03/T-001",
            "--check-runs-json", str(self.checks), "--require-approval",
            "--comments-json", str(self.comments), "--allowed-approvers", "JanggerID",
        )
        self.assertEqual(r_red.returncode, 1)
        self.assertIn("[#33]", r_red.stdout)

        # role-00/ and role-02/ exempt from recursive AUD
        (self.aud_dir / "AUD-G2-001.md").unlink()
        self.checks.write_text(json.dumps([{"id": 1, "name": "size-syntax", "status": "completed", "conclusion": "success"}]))
        for br in ("role-00/DEC-001", "role-02/AUD-G1-001"):
            self.comments.write_text(json.dumps([
                {"user": {"login": "JanggerID"}, "body": f"SETUJU PR #6 | head: {br} | sha: {self.sha}"}
            ]))
            r_ex = run_script(
                "check_approval.py", "--root", str(self.root), "--mode", "project",
                "--sha", self.sha, "--pr-number", "6", "--branch", br,
                "--check-runs-json", str(self.checks), "--require-approval",
                "--comments-json", str(self.comments), "--allowed-approvers", "JanggerID",
            )
            self.assertEqual(r_ex.returncode, 0, f"{br}: {r_ex.stdout}")


if __name__ == "__main__":
    unittest.main()
