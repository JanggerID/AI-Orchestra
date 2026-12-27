#!/usr/bin/env python3
"""Unit test otomatis untuk check_size_syntax, check_scope_stage, check_ids_contract, dan check_locale_security."""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "ci" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_ids_contract  # noqa: E402
import check_size_syntax  # noqa: E402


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


def seed_template_project(root: pathlib.Path) -> None:
    (root / ".ai").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "tasks").mkdir(parents=True, exist_ok=True)
    for name in ("TRACE.json", "enums.json", "STATE.json", "LEDGER.md", "attempts.json", "STACK_CONTRACT.md"):
        shutil.copy(REPO_ROOT / "templates" / "ai" / name, root / ".ai" / name)
    shutil.copy(REPO_ROOT / "templates" / "docs" / "PRD.md", root / "docs" / "PRD.md")
    shutil.copy(REPO_ROOT / "templates" / "docs" / "TECH_SPEC.md", root / "docs" / "TECH_SPEC.md")
    shutil.copy(REPO_ROOT / "templates" / "docs" / "TASKS-FEAT-xx.md", root / "docs" / "tasks" / "TASKS-FEAT-01.md")


class TestSizeSyntax(unittest.TestCase):
    def test_brain_repo_passes(self) -> None:
        res = run_script("check_size_syntax.py", "--root", str(REPO_ROOT))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        import yaml  # noqa: PLC0415

        def check_expr(obj: object, label: str) -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    check_expr(v, f"{label}.{k}")
            elif isinstance(obj, list):
                for i, v in enumerate(obj):
                    check_expr(v, f"{label}[{i}]")
            elif isinstance(obj, str) and "${{" in obj:
                self.assertEqual(obj.count("${{"), obj.count("}}"), f"Unbalanced expr at {label}: {obj!r}")

        wf_paths = sorted(
            list((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
            + list((REPO_ROOT / "templates" / "github" / "workflows").glob("*.yml"))
        )
        for wf in wf_paths:
            check_expr(yaml.safe_load(wf.read_text(encoding="utf-8")), wf.name)

    def test_multiline_yaml_passes_and_broken_yaml_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td)
            valid = p / "valid.yaml"
            valid.write_text("openapi: 3.1.0\npaths:\n  /v1/orders:\n    get:\n      tags: [\n        orders\n      ]\n")
            errs: list[str] = []
            check_size_syntax.check_yaml_file(valid, "valid.yaml", errs)
            self.assertEqual(errs, [])
            broken = p / "broken.yaml"
            broken.write_text("bad: [unclosed\n")
            check_size_syntax.check_yaml_file(broken, "broken.yaml", errs)
            self.assertTrue(any("[#27]" in e for e in errs))

    def test_yaml_fails_closed_when_pyyaml_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fp = pathlib.Path(td) / "a.yaml"
            fp.write_text("ok: true\n")
            errs: list[str] = []
            with mock.patch.object(check_size_syntax, "yaml", None):
                check_size_syntax.check_yaml_file(fp, "a.yaml", errs)
            self.assertTrue(any("fail-closed" in e for e in errs))

    def test_unclosed_fence_and_oversized_state_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td)
            (p / ".ai").mkdir()
            (p / "doc.md").write_text("# Judul\n```python\nprint(1)\n")
            (p / ".ai" / "STATE.json").write_text("{\n" + "\n".join(f'  "k{i}": {i},' for i in range(42)) + '\n  "x": 0\n}\n')
            res = run_script("check_size_syntax.py", "--root", str(p))
            self.assertEqual(res.returncode, 1)
            self.assertIn("[#27]", res.stdout)
            self.assertIn("[#1]", res.stdout)


class TestScopeStage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        seed_template_project(self.root)
        st = json.loads((self.root / ".ai" / "STATE.json").read_text())
        st["stage"] = "G1"
        (self.root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
        init_git_repo(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_complementary_target_ids_pass(self) -> None:
        cases = [
            ("audit: AUD-G1-001 PRD", "role-02/AUD-G1-001"),
            ("feat(T-003): ekstrak SCR-01", "role-04/T-003"),
            ("DEC-002: selesaikan ESC-001", "role-00/DEC-002"),
        ]
        for title, branch in cases:
            res = run_script(
                "check_scope_stage.py", "--root", str(self.root), "--mode", "project",
                "--base-ref", "main", "--head-ref", "HEAD", "--pr-title", title, "--branch", branch,
            )
            self.assertEqual(res.returncode, 0, f"{title} / {branch}: {res.stdout}")

    def test_multitask_with_cr_and_out_of_scope_blocked(self) -> None:
        subprocess.run(["git", "checkout", "-qb", "role-03/T-001"], cwd=self.root, check=True)
        (self.root / "rogue.txt").write_text("luar scope\n")
        commit_all(self.root, "rogue change")
        res_multi = run_script(
            "check_scope_stage.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD",
            "--pr-title", "CR-001: ubah T-001 dan T-002", "--branch", "role-03/T-001",
        )
        self.assertEqual(res_multi.returncode, 1)
        self.assertIn("[#4]", res_multi.stdout)
        res_scope = run_script(
            "check_scope_stage.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD",
            "--pr-title", "CR-001: update T-001", "--branch", "role-03/T-001",
        )
        self.assertEqual(res_scope.returncode, 1)
        self.assertIn("luar scope", res_scope.stdout)

    def test_gates_ownership_and_old_state_prereq(self) -> None:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        subprocess.run(["git", "checkout", "-qb", "role-03/FEAT-01"], cwd=self.root, check=True)
        st = json.loads((self.root / ".ai" / "STATE.json").read_text())
        st["stage"] = "TECH_SPEC"
        st["gates"]["G1"] = {"verdict": "LOLOS", "sha": sha, "aud": "AUD-G1-001"}
        (self.root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
        commit_all(self.root, "self approve")
        res_bad = run_script(
            "check_scope_stage.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD",
            "--pr-title", "feat: TECH_SPEC FEAT-01", "--branch", "role-03/FEAT-01",
        )
        self.assertEqual(res_bad.returncode, 1)
        self.assertIn("role-02/", res_bad.stdout)
        self.assertIn("old_state", res_bad.stdout)

        # Valid role-02/ audit PR updates gates.G1
        subprocess.run(["git", "checkout", "-q", "main"], cwd=self.root, check=True)
        subprocess.run(["git", "checkout", "-qb", "role-02/AUD-G1-001"], cwd=self.root, check=True)
        aud_dir = self.root / ".ai" / "audits"
        aud_dir.mkdir(parents=True)
        (aud_dir / "AUD-G1-001.md").write_text(
            f"VERDICT: LOLOS | GATE: G1 | TARGET: PRD | SHA: {sha} | auditor_model: model-b\n"
        )
        (self.root / ".ai" / "STATE.json").write_text(json.dumps(st, indent=2) + "\n")
        st2 = json.loads((self.root / ".ai" / "STATE.json").read_text())
        st2["stage"] = "G1"
        (self.root / ".ai" / "STATE.json").write_text(json.dumps(st2, indent=2) + "\n")
        commit_all(self.root, "AUD-G1-001 LOLOS")
        res_aud = run_script(
            "check_scope_stage.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD",
            "--pr-title", "audit: AUD-G1-001 FEAT-01", "--branch", "role-02/AUD-G1-001",
        )
        self.assertEqual(res_aud.returncode, 0, res_aud.stdout)
        # Merge into main, then role-03 transitions G1 -> TECH_SPEC validly
        subprocess.run(["git", "checkout", "-q", "main"], cwd=self.root, check=True)
        subprocess.run(["git", "merge", "--no-ff", "-q", "role-02/AUD-G1-001"], cwd=self.root, check=True)
        subprocess.run(["git", "checkout", "-qb", "role-03/FEAT-01-tech"], cwd=self.root, check=True)
        st3 = json.loads((self.root / ".ai" / "STATE.json").read_text())
        st3["stage"] = "TECH_SPEC"
        (self.root / ".ai" / "STATE.json").write_text(json.dumps(st3, indent=2) + "\n")
        commit_all(self.root, "advance to TECH_SPEC")
        res_ok = run_script(
            "check_scope_stage.py", "--root", str(self.root), "--mode", "project",
            "--base-ref", "main", "--head-ref", "HEAD",
            "--pr-title", "feat: TECH_SPEC FEAT-01", "--branch", "role-03/FEAT-01-tech",
        )
        self.assertEqual(res_ok.returncode, 0, res_ok.stdout)


class TestIdsContract(unittest.TestCase):
    def test_fresh_template_project_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_template_project(root)
            init_git_repo(root)
            res = run_script("check_ids_contract.py", "--root", str(root), "--mode", "project", "--base-ref", "main")
            self.assertEqual(res.returncode, 0, res.stdout)

    def test_orphan_duplicate_missing_file_and_extra_docs_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_template_project(root)
            tr = json.loads((root / ".ai" / "TRACE.json").read_text())
            tr["nodes"]["FR-999"] = {"type": "FR", "file": "docs/GHOST.md", "status": "DRAFT"}
            tr["edges"].append(tr["edges"][0])
            (root / ".ai" / "TRACE.json").write_text(json.dumps(tr, indent=2) + "\n")
            (root / "docs" / "STITCH_BRIEF.md").write_text("# Brief\nRef: `SCR-99`\n")
            (root / "docs" / "tasks" / "TASKS-FEAT-01.md").write_text(
                (root / "docs" / "tasks" / "TASKS-FEAT-01.md").read_text() + "\n| `T-099` | `ROLE-03` | `src/*` | `AC-001` | `—` | `PENDING` |\n"
            )
            init_git_repo(root)
            res = run_script("check_ids_contract.py", "--root", str(root), "--mode", "project", "--base-ref", "main")
            self.assertEqual(res.returncode, 1)
            for marker in ("Node yatim", "Edge duplikat", "docs/GHOST.md", "SCR-99", "T-099"):
                self.assertIn(marker, res.stdout)

    def test_openapi_fails_closed_without_pyyaml(self) -> None:
        errs: list[str] = []
        with mock.patch.object(check_ids_contract, "yaml", None):
            check_ids_contract.extract_openapi_ops("openapi: 3.1.0\npaths: {}\n", errs)
        self.assertTrue(any("fail-closed" in e for e in errs))


class TestLocaleSecurity(unittest.TestCase):
    def test_float_rp_and_secret_fail_and_clean_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            seed_template_project(root)
            init_git_repo(root)
            (root / "001_clean.sql").write_text("CREATE TABLE t (total_rp BIGINT, created_at TIMESTAMPTZ);\n")
            commit_all(root, "clean sql")
            res_ok = run_script("check_locale_security.py", "--root", str(root), "--mode", "project", "--base-ref", "HEAD~1")
            self.assertEqual(res_ok.returncode, 0, res_ok.stdout)
            bad_col = "harga_" + "rp " + "DEC" + "IMAL(12,2)"
            fake_aws = "AK" + "IA" + "1234567890ABCDEF"
            (root / "bad.sql").write_text(f"CREATE TABLE b ({bad_col});\n")
            (root / "leak.py").write_text(f'KEY = "{fake_aws}"\n')
            commit_all(root, "bad commit")
            res_bad = run_script("check_locale_security.py", "--root", str(root), "--mode", "project", "--base-ref", "HEAD~1")
            self.assertEqual(res_bad.returncode, 1)
            self.assertIn("[#21]", res_bad.stdout)
            self.assertIn("[#39]", res_bad.stdout)


if __name__ == "__main__":
    unittest.main()
