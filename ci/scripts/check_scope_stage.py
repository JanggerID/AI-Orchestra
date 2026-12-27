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

TARGET_ID_RE = re.compile(
    r"\b(?:AUD-(?:(?:G1|G1B|G2)-)?\d+|FEAT-\d+|SCR-\d+|API-\d+|DB-\d+|CR-\d+|ESC-\d+|DEC-\d+|T-\d+)\b"
)
AUD_HEADER_RE = re.compile(
    r"^VERDICT:\s*(?P<verdict>LOLOS|PERLU REVISI)\s*\|\s*GATE:\s*(?P<gate>G1|G1B|G2)\s*\|\s*"
    r"TARGET:\s*(?P<target>\S+)\s*\|\s*SHA:\s*(?P<sha>[0-9a-fA-F]{40})\s*\|\s*"
    r"auditor_model:\s*(?P<model>.+)$"
)
LIVE_ALLOWED = {".ai/STATE.json", ".ai/LEDGER.md", ".ai/TRACE.json"}
VALID_STAGES = {"INIT", "PRD", "G1", "TECH_SPEC", "G1B", "EXEC", "G2", "READY_MERGE", "ESKALASI"}
VALID_TASK_STATUSES = {"PENDING", "READY", "IN_PROGRESS", "DONE", "BLOCKED"}
CR_BACK_TRANSITIONS = {
    ("EXEC", "PRD"), ("EXEC", "TECH_SPEC"), ("READY_MERGE", "PRD"), ("READY_MERGE", "TECH_SPEC"),
}
STAGE_TRANSITIONS: dict[str, set[str]] = {
    "INIT": {"INIT", "PRD"},
    "PRD": {"PRD", "G1"},
    "G1": {"G1", "PRD", "TECH_SPEC", "ESKALASI"},
    "TECH_SPEC": {"TECH_SPEC", "G1B"},
    "G1B": {"G1B", "TECH_SPEC", "EXEC", "ESKALASI"},
    "EXEC": {"EXEC", "G2"},
    "G2": {"G2", "EXEC", "READY_MERGE", "ESKALASI"},
    "READY_MERGE": {"READY_MERGE", "EXEC", "INIT"},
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


def is_task_status_only_update(root: pathlib.Path, base_ref: str, fpath: str, task_id: str) -> bool:
    rc_old, old_raw = run_git(root, "show", f"{base_ref}:{fpath}")
    fp = root / fpath
    if rc_old != 0 or not fp.exists():
        return False
    old_lines = old_raw.splitlines()
    new_lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(old_lines) != len(new_lines) or old_lines == new_lines:
        return False
    for old_l, new_l in zip(old_lines, new_lines):
        if old_l == new_l:
            continue
        if not (old_l.strip().startswith("|") and new_l.strip().startswith("|")):
            return False
        oc = [c.strip() for c in old_l.strip().strip("|").split("|")]
        nc = [c.strip() for c in new_l.strip().strip("|").split("|")]
        if len(oc) < 6 or len(nc) < 6 or oc[0].strip("` ") != task_id or oc[:5] != nc[:5]:
            return False
        if nc[5].strip("` ") not in VALID_TASK_STATUSES:
            return False
    return True


def matches_any(path_str: str, patterns: list[str]) -> bool:
    for pat in patterns:
        norm = pat.rstrip("/")
        if fnmatch.fnmatch(path_str, pat) or fnmatch.fnmatch(path_str, norm + "/*") or path_str == norm:
            return True
    return False


def validate_target_ids(ids_found: list[str], pr_title: str, branch: str, errors: list[str]) -> list[str]:
    buckets = {
        "T": [i for i in ids_found if i.startswith("T-")],
        "AUD": [i for i in ids_found if i.startswith("AUD-")],
        "FEAT": [i for i in ids_found if i.startswith("FEAT-")],
        "DEC": [i for i in ids_found if i.startswith("DEC-")],
        "CR": [i for i in ids_found if i.startswith("CR-")],
        "ESC": [i for i in ids_found if i.startswith("ESC-")],
        "REF": [i for i in ids_found if i.startswith(("SCR-", "API-", "DB-"))],
    }
    if pr_title or branch:
        if not ids_found:
            errors.append(f"[#4] Judul PR / branch wajib memuat tepat 1 target ID (judul='{pr_title}', branch='{branch}')")
            return buckets["T"]
        for bname in ("T", "AUD", "FEAT", "DEC", "CR", "ESC"):
            if len(buckets[bname]) > 1:
                errors.append(f"[#4] PR memuat lebih dari 1 target {bname} sekaligus: {buckets[bname]}")
        non_ref = {k for k in ("T", "AUD", "FEAT", "DEC", "CR", "ESC") if buckets[k]}
        if not non_ref and len(buckets["REF"]) > 1:
            errors.append(f"[#4] PR memuat lebih dari 1 referensi artefak tanpa target utama: {buckets['REF']}")
        allowed = [
            {"T"}, {"T", "FEAT"}, {"T", "CR"}, {"T", "FEAT", "CR"},
            {"DEC"}, {"DEC", "ESC"}, {"DEC", "FEAT"}, {"DEC", "CR"}, {"DEC", "ESC", "FEAT"}, {"DEC", "ESC", "CR"},
            {"AUD"}, {"AUD", "FEAT"}, {"AUD", "T"}, {"CR"}, {"CR", "FEAT"}, {"FEAT"}, {"ESC"},
        ]
        if non_ref and non_ref not in allowed:
            errors.append(f"[#4] Kombinasi target ID lintas peran/tugas tidak sah: {ids_found}")
    return buckets["T"]


def validate_gates_change(
    root: pathlib.Path, branch: str, changed: list[str], old_gates: dict, cur_gates: dict, errors: list[str]
) -> None:
    is_auditor = branch.lower().startswith("role-02/")
    for gname in sorted(set(old_gates.keys()) | set(cur_gates.keys())):
        if old_gates.get(gname) == cur_gates.get(gname):
            continue
        if not is_auditor:
            errors.append(f"[#30] Modifikasi STATE.json.gates.{gname} hanya sah pada branch role-02/ (branch aktif: '{branch}')")
            continue
        gval = cur_gates.get(gname)
        if not isinstance(gval, dict):
            errors.append(f"[#30] Entri STATE.json.gates.{gname} wajib berupa objek JSON")
            continue
        aud_id = str(gval.get("aud", "")).strip()
        if aud_id and aud_id != "—":
            cands = [f".ai/audits/{aud_id}.md"] if f".ai/audits/{aud_id}.md" in changed else []
        else:
            cands = [p for p in changed if p.startswith(f".ai/audits/AUD-{gname}-") and p.endswith(".md")]
        if not cands or not (root / cands[0]).exists():
            errors.append(f"[#30] Perubahan STATE.json.gates.{gname} wajib disertai berkas laporan .ai/audits/AUD-{gname}-*.md baru yang cocok")
            continue
        first = (root / cands[0]).read_text(encoding="utf-8", errors="replace").splitlines()
        m = AUD_HEADER_RE.match(first[0].strip()) if first else None
        if not m:
            errors.append(f"[#30] Header mesin pada {cands[0]} tidak sesuai format AUD")
        elif m.group("gate") != gname or m.group("verdict") != gval.get("verdict") or m.group("sha").lower() != str(gval.get("sha", "")).lower():
            errors.append(f"[#30] Isi STATE.json.gates.{gname} tidak cocok dengan header {cands[0]}")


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
    task_ids = validate_target_ids(ids_found, pr_title, branch, errors)

    rc, changed_raw = run_git(root, "diff", "--name-only", f"{base_ref}...{head_ref}")
    if rc != 0:
        errors.append(f"[#4] git diff gagal (rc={rc}) untuk rentang {base_ref}...{head_ref} (fail-closed)")
        return
    changed = [c for c in changed_raw.splitlines() if c.strip()]

    if len(task_ids) == 1 and changed and not branch.lower().startswith("role-02/"):
        scopes = parse_task_scopes(root, task_ids[0])
        if scopes is None:
            errors.append(f"[#4] Target tugas {task_ids[0]} tidak ditemukan di docs/tasks/TASKS-*.md")
        else:
            for fpath in changed:
                if fpath in LIVE_ALLOWED or fpath.startswith(".ai/audits/"):
                    continue
                if fpath.startswith("docs/tasks/TASKS-") and fpath.endswith(".md") and is_task_status_only_update(root, base_ref, fpath, task_ids[0]):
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
        old_gates, cur_gates = old_state.get("gates") or {}, cur_state.get("gates") or {}
        validate_gates_change(root, branch, changed, old_gates, cur_gates, errors)
        old_stage = old_state.get("stage", "INIT")
        has_cr = bool(re.search(r"\bCR-\d+\b", pr_title))
        has_dec = bool(re.search(r"\bDEC-\d+\b", f"{pr_title} {branch}"))
        if (old_stage, new_stage) in CR_BACK_TRANSITIONS:
            if not has_cr:
                errors.append(f"[#30] Transisi balik {old_stage} -> {new_stage} mewajibkan ID CR-xxx pada judul PR")
        elif new_stage not in STAGE_TRANSITIONS.get(old_stage, set()):
            errors.append(f"[#30] Transisi stage ilegal: {old_stage} -> {new_stage} (sah: {sorted(STAGE_TRANSITIONS.get(old_stage, set()))})")
        if old_stage == "ESKALASI" and new_stage != "ESKALASI" and not has_dec:
            errors.append(f"[#30] Keluar dari stage ESKALASI ke {new_stage} mewajibkan ID DEC-xxx pada judul PR/branch")
        req_gate = GATE_PREREQ.get((old_stage, new_stage))
        if req_gate:
            verdict = (old_gates.get(req_gate) or {}).get("verdict")
            if verdict != "LOLOS":
                errors.append(f"[#30] Transisi {old_stage} -> {new_stage} mewajibkan old_state gates.{req_gate}.verdict = LOLOS (saat ini: {verdict})")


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
