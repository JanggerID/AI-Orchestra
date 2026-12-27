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


def check_brain(root: pathlib.Path, errors: list[str]) -> None:
    tpl = root / "templates/ai/attempts.json"
    if tpl.exists():
        check_attempts_schema(tpl, errors)
    print("[SKIP] Mode brain repo: .ai/LEDGER.md dan dokumen TERKUNCI proyek tidak berada di root repo otak.")


def check_project(
    root: pathlib.Path, base_ref: str, head_ref: str, pr_title: str, branch: str, actor: str, errors: list[str]
) -> None:
    rc, changed_raw = run_git(root, "diff", "--name-only", f"{base_ref}...{head_ref}")
    changed = [c.strip() for c in changed_raw.splitlines() if c.strip()] if rc == 0 else []

    if ".ai/LEDGER.md" in changed:
        _, diff_txt = run_git(root, "diff", "-U0", f"{base_ref}...{head_ref}", "--", ".ai/LEDGER.md")
        removed = [l for l in diff_txt.splitlines() if l.startswith("-") and not l.startswith("---")]
        if removed:
            errors.append(f"[#31] .ai/LEDGER.md wajib append-only murni; ditemukan {len(removed)} baris lama diubah/dihapus")

    has_cr = bool(re.search(r"\bCR-\d+\b", pr_title))
    for path_rel in changed:
        if not path_rel.startswith("docs/"):
            continue
        rc_old, old_txt = run_git(root, "show", f"{base_ref}:{path_rel}")
        if rc_old == 0 and re.search(r"Status:\s*`?TERKUNCI`?", old_txt) and not has_cr:
            errors.append(f"[#31] Dokumen TERKUNCI '{path_rel}' diubah tanpa ID CR-xxx pada judul PR")

    if ".ai/attempts.json" in changed and actor and actor not in BOT_ACTORS:
        errors.append(f"[#14/#31] .ai/attempts.json hanya ditulis oleh GitHub Actions (aktor PR: '{actor}')")

    att_fp = root / ".ai" / "attempts.json"
    if not att_fp.exists():
        return
    attempts = check_attempts_schema(att_fp, errors)

    is_revisi = branch.startswith("role-06/") or "ROLE-06" in pr_title.upper() or "AUD-G2" in pr_title.upper()
    if is_revisi:
        m = re.search(r"\b(T-\d+|PRD|TECH_SPEC)\b", f"{branch} {pr_title}")
        if m:
            key = f"G2:{m.group(1)}"
            entry = attempts.get(key)
            if entry:
                if entry["count"] >= entry["max"]:
                    errors.append(f"[#14] Putaran {key} sudah mencapai batas keras {entry['count']}/{entry['max']}; wajib eskalasi ESC-xxx")
                _, code_diff = run_git(root, "diff", f"{base_ref}...{head_ref}", "--", ".", ":!.ai/*")
                diff_hash = "sha256:" + hashlib.sha256(code_diff.encode("utf-8")).hexdigest()
                if diff_hash in entry.get("diff_hashes", []):
                    errors.append(f"[#32] Hash diff ROLE-06 ({diff_hash[:19]}...) identik dengan percobaan sebelumnya pada {key}")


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
