#!/usr/bin/env python3
"""Unit test otomatis untuk seluruh perbaikan PR #5 (AUD-G2-009 s.d. AUD-G2-019)."""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "ci" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_size_syntax  # noqa: E402


def run_script(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script_name), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def init_git(root: pathlib.Path) -> str:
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


class TestWorkflowsAndDocsPR5(unittest.TestCase):
    def test_script_dir_order_base_ref_and_hooks(self) -> None:
        wf_dir = REPO_ROOT / ".github" / "workflows"
        expected_dir = 'if [ -d ".ai-orchestra-ci/ci/scripts" ]; then SCRIPT_DIR=".ai-orchestra-ci/ci/scripts"; else SCRIPT_DIR="ci/scripts"; fi'
        for wf in sorted(wf_dir.glob("ci-*.yml")):
            txt = wf.read_text(encoding="utf-8")
            self.assertIn(expected_dir, txt, f"{wf.name} missing SCRIPT_DIR priority")
            data = yaml.safe_load(txt)
            on_block = data.get("on") or data.get(True)
            wcall = on_block["workflow_call"]["inputs"]
            if "base_ref" in wcall:
                self.assertEqual(wcall["base_ref"]["default"], "", wf.name)
        loc_data = yaml.safe_load((wf_dir / "ci-locale-security.yml").read_text(encoding="utf-8"))
        loc_on = loc_data.get("on") or loc_data.get(True)
        self.assertIn("audit_command", loc_on["workflow_call"]["inputs"])
        self.assertIn("sast_command", loc_on["workflow_call"]["inputs"])
        gate_data = yaml.safe_load(
            (REPO_ROOT / "templates" / "github" / "workflows" / "ai-orchestra-gate.yml").read_text(encoding="utf-8")
        )
        loc_with = gate_data["jobs"]["locale-security"]["with"]
        self.assertIn("audit_command", loc_with)
        self.assertIn("sast_command", loc_with)
        self.assertIn("test_command masih kosong", (wf_dir / "ci-locale-security.yml").read_text(encoding="utf-8"))

    def test_docs_sync_and_line_limits(self) -> None:
        arch = (REPO_ROOT / "ARCHITECTURE_MAP.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(arch.splitlines()), 180)
        self.assertIn(".github/workflows/ci-*.yml", arch)
        for wf in ("ci-size-syntax.yml", "ci-scope-stage.yml", "ci-ids-contract.yml", "ci-locale-security.yml", "ci-protect-attempts.yml", "ci-record-attempt.yml", "ci-approval-visual.yml"):
            self.assertIn(wf, arch)
        r0 = (REPO_ROOT / "roles" / "ROLE-00-ASISTEN.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(r0.splitlines()), 180)
        self.assertIn('"docs": {', r0)
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertGreater(len(readme.splitlines()), 20)
        self.assertIn("SETUJU PR #", readme)

    def test_visual_triad_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            scr = root / "design" / "stitch" / "SCR-01"
            scr.mkdir(parents=True)
            (scr / "index.html").write_text("<div/>\n")
            r_fail = run_script("check_approval.py", "--root", str(root), "--check-visual-triad")
            self.assertEqual(r_fail.returncode, 1)
            self.assertIn(".png", r_fail.stdout)
            self.assertIn("DESIGN.md", r_fail.stdout)
            (scr / "screen.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (scr / "DESIGN.md").write_text("# Design\n")
            r_ok = run_script("check_approval.py", "--root", str(root), "--check-visual-triad")
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)


class TestSizeSyntaxPR5(unittest.TestCase):
    def test_stack_contract_backtick_and_jsonc_and_ast(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / ".ai").mkdir()
            (root / ".ai" / "STACK_CONTRACT.md").write_text("Batas `<= 5` baris fisik dan `<= 2` KB\n")
            self.assertEqual(check_size_syntax.read_stack_limits(root), (5, 2))
            (root / "tsconfig.json").write_text(
                '{\n  // comment\n  /* block */\n  "compilerOptions": { "url": "https://example.com", "strict": true, },\n}\n'
            )
            (root / ".next").mkdir()
            (root / ".next" / "bad.json").write_text("{broken")
            (root / "bad_py.py").write_text("def broken(:\n")
            (root / "strict.json").write_text('{"a": 1, // bad\n}\n')
            res = run_script("check_size_syntax.py", "--root", str(root))
            self.assertEqual(res.returncode, 1)
            self.assertNotIn("tsconfig.json", res.stdout)
            self.assertNotIn(".next/bad.json", res.stdout)
            self.assertIn("bad_py.py", res.stdout)
            self.assertIn("strict.json", res.stdout)


class TestLocaleSecurityPR5(unittest.TestCase):
    def test_comments_ignored_for_locale_not_secret_and_sql_timestamp(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_project(root)
            init_git(root)
            (root / "ok.sql").write_text(
                "-- tampilkan dalam Asia/Jakarta\nCREATE TABLE t (a TIMESTAMPTZ, b TIMESTAMP(6) WITH TIME ZONE, total_rp BIGINT);\n"
            )
            ts_comment = "// Jangan pakai " + "FL" + "OAT untuk harga_" + "rp"
            (root / "ok.ts").write_text(f"{ts_comment}\nconst url = 'https://example.com'; // ok\n")
            (root / "asset.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00")
            commit_all(root, "ok locale")
            r_ok = run_script("check_locale_security.py", "--root", str(root), "--mode", "project", "--base-ref", "HEAD~1")
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)

            fake_aws = "AK" + "IA" + "1234567890ABCDEF"
            (root / "bad.sql").write_text(
                f"-- {fake_aws}\nCREATE TABLE b (c1 TIMESTAMP NOT NULL, c2 DATETIME);\n"
            )
            commit_all(root, "bad sql and comment secret")
            r_bad = run_script("check_locale_security.py", "--root", str(root), "--mode", "project", "--base-ref", "HEAD~1")
            self.assertEqual(r_bad.returncode, 1)
            self.assertIn("[#21]", r_bad.stdout)
            self.assertIn("[#39]", r_bad.stdout)

            r_git_err = run_script("check_locale_security.py", "--root", str(root), "--mode", "project", "--base-ref", "nonexistent-ref")
            self.assertEqual(r_git_err.returncode, 1)
            self.assertIn("fail-closed", r_git_err.stdout)


class TestProtectAndScopePR5(unittest.TestCase):
    def test_ledger_prefix_and_fail_closed_diff(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_project(root)
            (root / ".ai" / "LEDGER.md").write_text("| Waktu | Peran |\n| 1 | ROLE-00 |")
            init_git(root)
            (root / ".ai" / "LEDGER.md").write_text("| Waktu | Peran |\n| 1 | ROLE-00 |\n| 2 | ROLE-01 |\n")
            commit_all(root, "append without base trailing nl")
            r_ok = run_script(
                "check_protect_attempts.py", "--root", str(root), "--mode", "project",
                "--base-ref", "HEAD~1", "--head-ref", "HEAD",
            )
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)

            (root / ".ai" / "LEDGER.md").write_text("| SISIP | ROLE-99 |\n| Waktu | Peran |\n| 1 | ROLE-00 |\n| 2 | ROLE-01 |\n")
            commit_all(root, "insert at top")
            r_ins = run_script(
                "check_protect_attempts.py", "--root", str(root), "--mode", "project",
                "--base-ref", "HEAD~1", "--head-ref", "HEAD",
            )
            self.assertEqual(r_ins.returncode, 1)
            self.assertIn("awal/tengah", r_ins.stdout)

            r_err = run_script(
                "check_protect_attempts.py", "--root", str(root), "--mode", "project",
                "--base-ref", "nonexistent-ref", "--head-ref", "HEAD",
            )
            self.assertEqual(r_err.returncode, 1)
            self.assertIn("fail-closed", r_err.stdout)

    def test_cr_back_transition_eskalasi_dec_and_task_status_update(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_project(root)
            st = json.loads((root / ".ai" / "STATE.json").read_text())
            st["stage"] = "EXEC"
            (root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
            init_git(root)

            # EXEC -> TECH_SPEC requires CR-xxx
            subprocess.run(["git", "checkout", "-qb", "role-00/CR-001"], cwd=root, check=True)
            st["stage"] = "TECH_SPEC"
            (root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
            commit_all(root, "back transition")
            r_no_cr = run_script(
                "check_scope_stage.py", "--root", str(root), "--mode", "project",
                "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "ubah FEAT-01", "--branch", "role-00/FEAT-01",
            )
            self.assertEqual(r_no_cr.returncode, 1)
            self.assertIn("CR-xxx", r_no_cr.stdout)
            r_with_cr = run_script(
                "check_scope_stage.py", "--root", str(root), "--mode", "project",
                "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "CR-001: ubah TECH_SPEC FEAT-01", "--branch", "role-00/CR-001",
            )
            self.assertEqual(r_with_cr.returncode, 0, r_with_cr.stdout)

            # ESKALASI exit requires DEC-xxx
            subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True)
            st["stage"] = "ESKALASI"
            (root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
            commit_all(root, "stage eskalasi")
            subprocess.run(["git", "checkout", "-qb", "role-00/FEAT-01-exit"], cwd=root, check=True)
            st["stage"] = "EXEC"
            (root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
            commit_all(root, "exit eskalasi")
            r_no_dec = run_script(
                "check_scope_stage.py", "--root", str(root), "--mode", "project",
                "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "lanjut FEAT-01", "--branch", "role-00/FEAT-01-exit",
            )
            self.assertEqual(r_no_dec.returncode, 1)
            self.assertIn("DEC-xxx", r_no_dec.stdout)
            r_dec = run_script(
                "check_scope_stage.py", "--root", str(root), "--mode", "project",
                "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "DEC-002: resolusi ESC-001", "--branch", "role-00/DEC-002",
            )
            self.assertEqual(r_dec.returncode, 0, r_dec.stdout)

            # Task status-only update in TASKS-FEAT-01.md allowed; scope edit rejected
            subprocess.run(["git", "checkout", "-qb", "role-03/T-001", "main"], cwd=root, check=True)
            tfp = root / "docs" / "tasks" / "TASKS-FEAT-01.md"
            orig_t = tfp.read_text(encoding="utf-8")
            tfp.write_text(orig_t.replace("| `READY` |", "| `IN_PROGRESS` |"), encoding="utf-8")
            commit_all(root, "update T-001 status")
            r_t_ok = run_script(
                "check_scope_stage.py", "--root", str(root), "--mode", "project",
                "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "feat: T-001", "--branch", "role-03/T-001",
            )
            self.assertEqual(r_t_ok.returncode, 0, r_t_ok.stdout)
            tfp.write_text(orig_t.replace("`tests/<m>/*`", "`tests/hack/*`"), encoding="utf-8")
            commit_all(root, "tamper T-001 scope")
            r_t_bad = run_script(
                "check_scope_stage.py", "--root", str(root), "--mode", "project",
                "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", "feat: T-001", "--branch", "role-03/T-001",
            )
            self.assertEqual(r_t_bad.returncode, 1)


class TestIdsContractPR5(unittest.TestCase):
    def test_openapi_enum_subset_schema_breaking_and_multidigit_ids(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_project(root)
            (root / "docs" / "openapi.yaml").write_text(
                "openapi: 3.1.0\npaths:\n  /v1/orders:\n    post:\n      responses:\n        '200': {description: ok}\n"
                "components:\n  schemas:\n    Order:\n      type: object\n      properties:\n"
                "        id: {type: string}\n        status: {type: string, enum: [DRAFT, MENUNGGU]}\n"
            )
            init_git(root)
            r_ok = run_script("check_ids_contract.py", "--root", str(root), "--mode", "project", "--base-ref", "main")
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)

            (root / "docs" / "openapi.yaml").write_text(
                "openapi: 3.1.0\npaths:\n  /v1/orders:\n    post:\n      responses:\n        '200': {description: ok}\n"
                "components:\n  schemas:\n    Order:\n      type: object\n      properties:\n"
                "        status: {type: string, enum: [DRAFT, LIAR]}\n"
            )
            (root / "docs" / "PRD.md").write_text(
                (root / "docs" / "PRD.md").read_text(encoding="utf-8") + "\n- Ref: FR-1000 API-100 ENUM-100\n"
            )
            commit_all(root, "breaking openapi and multidigit ids")
            r_bad = run_script("check_ids_contract.py", "--root", str(root), "--mode", "project", "--base-ref", "HEAD~1")
            self.assertEqual(r_bad.returncode, 1)
            for needle in ("LIAR", "Properti skema OpenAPI 'Order' dihapus", "FR-1000", "API-100", "ENUM-100"):
                self.assertIn(needle, r_bad.stdout)


if __name__ == "__main__":
    unittest.main()
