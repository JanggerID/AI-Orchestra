#!/usr/bin/env python3
"""Validator #4 (Context Drift / Scope) dan #30 (Transisi STATE.stage)."""
from __future__ import annotations

import argparse
import fnmatch
import json
import pathlib
import re
import subprocess
import sys

TARGET_ID_RE = re.compile(r"\b(?:FEAT|SCR|API|DB|CR|AUD|ESC|DEC|T)-\d+\b")
LIVE_ALLOWED = {".ai/STATE.json", ".ai/LEDGER.md", ".ai/TRACE.json"}
VALID_STAGES = {"INIT", "PRD", "G1", "TECH_SPEC", "G1B", "EXEC", "G2", "READY_MERGE", "ESKALASI"}
STAGE_TRANSITIONS: dict[str, set[str]] = {
    "INIT": {"INIT", "PRD"},
    "PRD": {"PRD", "G1"},
    "G1": {"G1", "PRD", "TECH_SPEC", "ESKALASI"},
    "TECH_SPEC": {"TECH_SPEC", "G1B"},
    "G1B": {"G1B", "TECH_SPEC", "EXEC", "ESKALASI"},
    "EXEC": {"EXEC", "G2"},
    "G2": {"G2", "EXEC", "READY_MERGE", "ESKALASI"},
    "READY_MERGE": {"READY_MERGE", "EXEC", "PRD", "INIT"},
    "ESKALASI": VALID_STAGES,
}
GATE_PREREQ = {
    ("G1", "TECH_SPEC"): "G1",
    ("G1B", "EXEC"): "G1B",
    ("G2", "READY_MERGE"): "G2",
}


def run_git(root: pathlib.Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout.strip()


def detect_mode(root: pathlib.Path, requested: str) -> str:
    if requested != "auto":
        return requested
    if (root / ".ai" / "STATE.json").exists():
        return "project"
    if (root / "ARCHITECTURE_MAP.md").exists() and (root / "core" / "UNIVERSAL.md").exists():
        return "brain"
    return "project"


def parse_task_scopes(root: pathlib.Path, task_id: str) -> list[str] | None:
    tasks_dir = root / "docs" / "tasks"
    if not tasks_dir.exists():
        return None
    for fp in sorted(tasks_dir.glob("TASKS-*.md")):
        for line in fp.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip().startswith("|"):
                continue
            cols = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cols) >= 3 and cols[0].strip("` ") == task_id:
                patterns = re.findall(r"`([^`]+)`", cols[2])
                return patterns or [p.strip() for p in cols[2].split(",") if p.strip()]
    return None


def matches_any(path_str: str, patterns: list[str]) -> bool:
    for pat in patterns:
        norm = pat.rstrip("/")
        if fnmatch.fnmatch(path_str, pat) or fnmatch.fnmatch(path_str, norm + "/*") or path_str == norm:
            return True
    return False


def check_brain(root: pathlib.Path, errors: list[str]) -> None:
    tpl_state = root / "templates" / "ai" / "STATE.json"
    if tpl_state.exists():
        data = json.loads(tpl_state.read_text(encoding="utf-8"))
        if data.get("stage") not in VALID_STAGES:
            errors.append(f"[#30] templates/ai/STATE.json memakai stage tidak dikenal: {data.get('stage')}")
    r0 = root / "roles" / "ROLE-00-ASISTEN.md"
    if r0.exists():
        txt = r0.read_text(encoding="utf-8")
        missing = sorted(s for s in VALID_STAGES if f"`{s}`" not in txt and s not in txt)
        if missing:
            errors.append(f"[#30] roles/ROLE-00-ASISTEN.md belum mencantumkan stage: {missing}")


def check_project(
    root: pathlib.Path, base_ref: str, head_ref: str, pr_title: str, branch: str, errors: list[str]
) -> None:
    ids_found = sorted(set(TARGET_ID_RE.findall(f"{pr_title} {branch}")))
    if pr_title or branch:
        if len(ids_found) == 0:
            errors.append(f"[#4] Judul PR / branch wajib memuat tepat 1 target ID (judul='{pr_title}', branch='{branch}')")
        elif len(ids_found) > 1 and not any(i.startswith("CR-") for i in ids_found):
            errors.append(f"[#4] PR memuat lebih dari 1 target ID sekaligus: {ids_found}")

    rc, changed_raw = run_git(root, "diff", "--name-only", f"{base_ref}...{head_ref}")
    changed = [c for c in changed_raw.splitlines() if c.strip()] if rc == 0 else []

    task_ids = [i for i in ids_found if i.startswith("T-")]
    if len(task_ids) == 1 and changed:
        scopes = parse_task_scopes(root, task_ids[0])
        if scopes is None:
            errors.append(f"[#4] Target tugas {task_ids[0]} tidak ditemukan di docs/tasks/TASKS-*.md")
        else:
            for fpath in changed:
                if fpath in LIVE_ALLOWED or fpath.startswith(".ai/audits/"):
                    continue
                if not matches_any(fpath, scopes):
                    errors.append(f"[#4] File '{fpath}' berada di luar scope {task_ids[0]}: {scopes}")

    cur_state_fp = root / ".ai" / "STATE.json"
    if not cur_state_fp.exists():
        errors.append("[#30] .ai/STATE.json wajib ada di repositori proyek")
        return
    cur_state = json.loads(cur_state_fp.read_text(encoding="utf-8"))
    new_stage = cur_state.get("stage")
    if new_stage not in VALID_STAGES:
        errors.append(f"[#30] STATE.json.stage tidak valid: '{new_stage}'")
        return

    rc_old, old_raw = run_git(root, "show", f"{base_ref}:.ai/STATE.json")
    if rc_old == 0 and old_raw:
        old_state = json.loads(old_raw)
        old_stage = old_state.get("stage", "INIT")
        allowed = STAGE_TRANSITIONS.get(old_stage, set())
        if new_stage not in allowed:
            errors.append(f"[#30] Transisi stage ilegal: {old_stage} -> {new_stage} (sah: {sorted(allowed)})")
        req_gate = GATE_PREREQ.get((old_stage, new_stage))
        if req_gate:
            verdict = cur_state.get("gates", {}).get(req_gate, {}).get("verdict")
            if verdict != "LOLOS":
                errors.append(f"[#30] Transisi {old_stage} -> {new_stage} mewajibkan gates.{req_gate}.verdict = LOLOS (saat ini: {verdict})")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=["auto", "brain", "project"], default="auto")
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--head-ref", default="HEAD")
    ap.add_argument("--pr-title", default="")
    ap.add_argument("--branch", default="")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    mode = detect_mode(root, args.mode)
    errors: list[str] = []
    if mode == "brain":
        check_brain(root, errors)
    else:
        check_project(root, args.base_ref, args.head_ref, args.pr_title, args.branch, errors)

    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        return 1
    print(f"[PASS] check_scope_stage ({mode}): validasi scope (#4) dan transisi stage (#30) lulus.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
