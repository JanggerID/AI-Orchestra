#!/usr/bin/env python3
"""Validator #14 (Circuit Breaker 2/2), #31 (Append-Only & Kunci), dan #32 (Anti-Diff Identik)."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

BOT_ACTORS = {"github-actions[bot]", "github-actions", "dependabot[bot]"}
LOCKED_STATUS_RE = re.compile(r"\*{0,2}Status:\*{0,2}\s*`?TERKUNCI`?")


def run_git(root: pathlib.Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout


def detect_mode(root: pathlib.Path, requested: str) -> str:
    if requested != "auto":
        return requested
    if (root / ".ai" / "LEDGER.md").exists() or (root / ".ai" / "attempts.json").exists():
        return "project"
    if (root / "ARCHITECTURE_MAP.md").exists() and (root / "core" / "UNIVERSAL.md").exists():
        return "brain"
    return "project"


def check_attempts_schema(fp: pathlib.Path, errors: list[str]) -> dict:
    data = json.loads(fp.read_text(encoding="utf-8"))
    for key, entry in data.items():
        req = {"count", "max", "diff_hashes", "status", "esc_id"}
        if not isinstance(entry, dict) or not req.issubset(entry.keys()):
            errors.append(f"[#14] Entri attempts.json '{key}' belum memuat kunci wajib {sorted(req)}")
        elif entry.get("max") != 2:
            errors.append(f"[#14] Batas keras max pada '{key}' wajib bernilai 2 (ditemukan: {entry.get('max')})")
    return data


def is_state_locked(path_rel: str, base_docs: dict) -> bool:
    if path_rel == "docs/PRD.md":
        return (base_docs.get("PRD") or {}).get("status") == "TERKUNCI"
    if path_rel in {"docs/TECH_SPEC.md", "docs/openapi.yaml"}:
        return (base_docs.get("TECH_SPEC") or {}).get("status") == "TERKUNCI"
    if path_rel.startswith("docs/tasks/TASKS-"):
        return (base_docs.get("TASKS") or {}).get("status") == "TERKUNCI"
    if path_rel == ".ai/STACK_CONTRACT.md":
        return (base_docs.get("STACK_CONTRACT") or {}).get("status") == "TERKUNCI"
    return False


def active_attempt_keys(branch: str, pr_title: str, changed: list[str]) -> list[str]:
    low_branch = branch.lower()
    if low_branch.startswith(("role-00/", "role-02/")):
        return []
    keys: list[str] = []
    if low_branch.startswith("role-01/") or "docs/PRD.md" in changed:
        keys.append("G1:PRD")
    spec_files = {"docs/TECH_SPEC.md", "docs/openapi.yaml", ".ai/enums.json"}
    has_spec_change = bool(spec_files.intersection(changed)) or any(
        p.startswith("docs/tasks/TASKS-") for p in changed
    )
    has_task_in_branch = bool(re.search(r"\bT-\d+\b", branch))
    if (low_branch.startswith("role-03/") and (has_spec_change or "TECH_SPEC" in f"{branch} {pr_title}")) and not has_task_in_branch:
        keys.append("G1B:TECH_SPEC")
    m_task = re.search(r"\b(T-\d+)\b", f"{branch} {pr_title}")
    if m_task:
        keys.append(f"G2:{m_task.group(1)}")
    return list(dict.fromkeys(keys))


def check_brain(root: pathlib.Path, errors: list[str]) -> None:
    tpl = root / "templates/ai/attempts.json"
    if tpl.exists():
        check_attempts_schema(tpl, errors)
    print("[SKIP] Mode brain repo: .ai/LEDGER.md dan dokumen TERKUNCI proyek tidak berada di root repo otak.")


def check_project(
    root: pathlib.Path, base_ref: str, head_ref: str, pr_title: str, branch: str, actor: str, errors: list[str]
) -> None:
    rc, changed_raw = run_git(root, "diff", "--name-only", f"{base_ref}...{head_ref}")
    if rc != 0:
        errors.append(f"[#31] git diff gagal (rc={rc}) untuk rentang {base_ref}...{head_ref} (fail-closed)")
        return
    changed = [c.strip() for c in changed_raw.splitlines() if c.strip()]

    if ".ai/LEDGER.md" in changed:
        rc_led, old_ledger = run_git(root, "show", f"{base_ref}:.ai/LEDGER.md")
        if rc_led == 0:
            ledger_fp = root / ".ai" / "LEDGER.md"
            if not ledger_fp.exists():
                errors.append("[#31] .ai/LEDGER.md tidak boleh dihapus")
            else:
                old_lines = old_ledger.splitlines()
                new_lines = ledger_fp.read_text(encoding="utf-8", errors="replace").splitlines()
                if len(new_lines) < len(old_lines) or new_lines[: len(old_lines)] != old_lines:
                    errors.append(
                        "[#31] .ai/LEDGER.md wajib append-only murni; baris lama diubah, dihapus, atau disisipkan di awal/tengah"
                    )

    base_docs: dict = {}
    rc_st, old_st_raw = run_git(root, "show", f"{base_ref}:.ai/STATE.json")
    if rc_st == 0 and old_st_raw.strip():
        try:
            base_docs = (json.loads(old_st_raw).get("docs")) or {}
        except json.JSONDecodeError:
            base_docs = {}

    has_cr = bool(re.search(r"\bCR-\d+\b", pr_title))
    for path_rel in changed:
        if not (path_rel.startswith("docs/") or path_rel == ".ai/STACK_CONTRACT.md"):
            continue
        rc_old, old_txt = run_git(root, "show", f"{base_ref}:{path_rel}")
        header_locked = rc_old == 0 and bool(LOCKED_STATUS_RE.search(old_txt))
        if (header_locked or is_state_locked(path_rel, base_docs)) and not has_cr:
            errors.append(f"[#31] Dokumen TERKUNCI '{path_rel}' diubah tanpa ID CR-xxx pada judul PR")

    if ".ai/attempts.json" in changed and actor and actor not in BOT_ACTORS:
        errors.append(f"[#14/#31] .ai/attempts.json hanya ditulis oleh GitHub Actions (aktor PR: '{actor}')")

    att_fp = root / ".ai" / "attempts.json"
    if not att_fp.exists():
        return
    attempts = check_attempts_schema(att_fp, errors)

    keys_to_check = active_attempt_keys(branch, pr_title, changed)
    if not keys_to_check:
        return
    rc_diff, code_diff = run_git(root, "diff", f"{base_ref}...{head_ref}", "--", ".", ":!.ai/*")
    if rc_diff != 0:
        errors.append(f"[#31/#32] git diff kode gagal (rc={rc_diff}) untuk rentang {base_ref}...{head_ref} (fail-closed)")
        return
    diff_hash = (
        "sha256:" + hashlib.sha256(code_diff.encode("utf-8")).hexdigest() if code_diff.strip() else ""
    )
    for key in keys_to_check:
        entry = attempts.get(key)
        if not isinstance(entry, dict):
            continue
        if entry["count"] >= entry["max"]:
            errors.append(
                f"[#14] Putaran {key} sudah mencapai batas keras {entry['count']}/{entry['max']}; wajib eskalasi ESC-xxx"
            )
        if diff_hash and diff_hash in entry.get("diff_hashes", []):
            errors.append(
                f"[#32] Hash diff ({diff_hash[:19]}...) identik dengan percobaan sebelumnya pada {key}"
            )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=["auto", "brain", "project"], default="auto")
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--head-ref", default="HEAD")
    ap.add_argument("--pr-title", default="")
    ap.add_argument("--branch", default="")
    ap.add_argument("--actor", default="")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    mode = detect_mode(root, args.mode)
    errors: list[str] = []
    if mode == "brain":
        check_brain(root, errors)
    else:
        check_project(root, args.base_ref, args.head_ref, args.pr_title, args.branch, args.actor, errors)

    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        return 1
    print(f"[PASS] check_protect_attempts ({mode}): validasi append-only (#31), batas 2/2 (#14), dan anti-loop (#32) lulus.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
