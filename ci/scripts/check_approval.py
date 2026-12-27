#!/usr/bin/env python3
"""Validator #35 (Ketergantungan Tanpa Audit & Persetujuan SHA Founder)."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

AUD_HEADER_RE = re.compile(
    r"^VERDICT:\s*(?P<verdict>LOLOS|PERLU REVISI)\s*\|\s*GATE:\s*(?P<gate>G1|G1B|G2)\s*\|\s*"
    r"TARGET:\s*(?P<target>\S+)\s*\|\s*SHA:\s*(?P<sha>[0-9a-fA-F]{40})\s*\|\s*"
    r"auditor_model:\s*(?P<model>.+)$"
)
CI_RUN_RE = re.compile(r"ci_run:\s*(?:run:\s*)?(?P<run_id>\d+)\s*@\s*(?P<run_sha>[0-9a-fA-F]{40})")
APPROVAL_RE = re.compile(
    r"^SETUJU PR #(?P<pr>\d+)\s*\|\s*head:\s*(?P<head>\S+)\s*\|\s*sha:\s*(?P<sha>[0-9a-fA-F]{40})$"
)
EXEMPT_AUD_PREFIXES = ("role-00/", "role-02/")


def run_git(root: pathlib.Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout


def detect_mode(root: pathlib.Path, requested: str) -> str:
    if requested != "auto":
        return requested
    if (root / ".ai" / "STATE.json").exists():
        return "project"
    if (root / "ARCHITECTURE_MAP.md").exists() and (root / "templates/ai/AUD-GATE-xxx.md").exists():
        return "brain"
    return "project"


def count_valid_cek_kilat(lines: list[str]) -> int:
    passed: set[int] = set()
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cols = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cols) < 3:
            continue
        m = re.match(r"^([1-5])\.\s+", cols[0])
        if not m:
            continue
        status = cols[1].strip("`*_ ").upper()
        evidence = cols[2].strip("` ").strip()
        if status == "LULUS" and evidence and not (evidence.startswith("<") and evidence.endswith(">")):
            passed.add(int(m.group(1)))
    return len(passed)


def collect_audit_docs(root: pathlib.Path, audit_ref: str) -> dict[str, str]:
    docs: dict[str, str] = {}
    audits_dir = root / ".ai" / "audits"
    if audits_dir.exists():
        for fp in sorted(audits_dir.glob("AUD-*.md")):
            docs[fp.name] = fp.read_text(encoding="utf-8", errors="replace")
    if audit_ref:
        rc, listing = run_git(root, "ls-tree", "--name-only", audit_ref, ".ai/audits")
        if rc == 0:
            for rel in sorted(line.strip() for line in listing.splitlines() if line.strip()):
                name = pathlib.Path(rel).name
                if name.startswith("AUD-") and name.endswith(".md"):
                    rc_s, txt = run_git(root, "show", f"{audit_ref}:{rel}")
                    if rc_s == 0:
                        docs[name] = txt
    return dict(sorted(docs.items()))


def check_audit_for_sha(root: pathlib.Path, sha: str, errors: list[str], audit_ref: str = "") -> None:
    docs = collect_audit_docs(root, audit_ref)
    if not docs:
        errors.append("[#35] Direktori .ai/audits/ belum tersedia; laporan AUD LOLOS wajib terbit")
        return
    matches: list[tuple[str, list[str], re.Match[str]]] = []
    for name, content in docs.items():
        lines = content.splitlines()
        if not lines:
            continue
        m = AUD_HEADER_RE.match(lines[0].strip())
        if m and m.group("sha").lower() == sha.lower():
            matches.append((name, lines, m))
    if not matches:
        errors.append(f"[#35] Belum ditemukan laporan .ai/audits/AUD-*.md berstatus VERDICT: LOLOS untuk SHA {sha}")
        return
    name, lines, m = matches[-1]
    if m.group("verdict") != "LOLOS":
        errors.append(f"[#35] Laporan {name} untuk SHA {sha[:8]} berstatus {m.group('verdict')}")
        return
    lulus_count = count_valid_cek_kilat(lines)
    if lulus_count < 5:
        errors.append(f"[#35/#38] Laporan {name} baru mencatat {lulus_count}/5 Cek Kilat valid berstatus LULUS")
        return
    m_run = CI_RUN_RE.search("\n".join(lines[:5]))
    if not m_run or m_run.group("run_sha").lower() != sha.lower():
        errors.append(
            f"[#26/#35] Laporan {name} wajib mencantumkan ci_run: <run_id> @ {sha} yang cocok dengan SHA PR"
        )


def check_ci_runs(check_runs_raw: str, errors: list[str]) -> None:
    try:
        payload = json.loads(check_runs_raw) if check_runs_raw.strip() else []
    except json.JSONDecodeError as exc:
        errors.append(f"[#33] Payload check-runs tidak valid JSON: {exc}")
        return
    runs = payload.get("check_runs", []) if isinstance(payload, dict) else payload
    if not isinstance(runs, list):
        errors.append("[#33] Format check-runs tidak valid (wajib list)")
        return
    latest: dict[str, dict] = {}
    for run in runs:
        if not isinstance(run, dict):
            continue
        rname = str(run.get("name", ""))
        if "approval" in rname.lower():
            continue
        prev = latest.get(rname)
        if prev is None or int(run.get("id", 0)) >= int(prev.get("id", 0)):
            latest[rname] = run
    if not latest:
        errors.append("[#33] Belum ada check-run ci-* non-approval yang tercatat pada SHA PR")
        return
    for rname, run in sorted(latest.items()):
        status = run.get("status")
        conclusion = run.get("conclusion")
        if status != "completed" or conclusion not in {"success", "neutral"}:
            errors.append(f"[#33] Check-run '{rname}' belum hijau (status={status}, conclusion={conclusion})")


def check_approval_comment(
    pr_number: str, branch: str, sha: str, comments_raw: str, allowed_approvers: set[str], errors: list[str]
) -> None:
    if not allowed_approvers:
        errors.append("[#35] Daftar --allowed-approvers wajib diisi (fail-closed) saat --require-approval aktif")
        return
    try:
        comments = json.loads(comments_raw) if comments_raw.strip() else []
    except json.JSONDecodeError as exc:
        errors.append(f"[#35] Payload komentar PR tidak valid JSON: {exc}")
        return
    for item in comments:
        author = (item.get("user") or {}).get("login", "")
        if author not in allowed_approvers:
            continue
        body = item.get("body") or ""
        for line in body.splitlines():
            m = APPROVAL_RE.match(line.strip())
            if (
                m
                and m.group("pr") == str(pr_number)
                and m.group("head") == branch
                and m.group("sha").lower() == sha.lower()
            ):
                return
    errors.append(
        f"[#35] Belum ada komentar persetujuan sah berformat: "
        f"SETUJU PR #{pr_number} | head: {branch} | sha: {sha}"
    )


def check_brain(root: pathlib.Path, errors: list[str]) -> None:
    tpl = root / "templates/ai/AUD-GATE-xxx.md"
    if not tpl.exists():
        errors.append("[#35] templates/ai/AUD-GATE-xxx.md tidak ditemukan")
        return
    lines = tpl.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("VERDICT:") or "auditor_model:" not in lines[0]:
        errors.append("[#35] Header mesin templates/ai/AUD-GATE-xxx.md belum sesuai format")
    cek_rows = sum(1 for l in lines if re.match(r"^\|\s*[1-5]\.\s+", l))
    if cek_rows != 5:
        errors.append(f"[#38] templates/ai/AUD-GATE-xxx.md wajib memuat tepat 5 baris Cek Kilat (ditemukan {cek_rows})")


def check_visual_triad(root: pathlib.Path, errors: list[str]) -> None:
    stitch_dir = root / "design" / "stitch"
    if not stitch_dir.exists():
        return
    for entry in sorted(stitch_dir.iterdir()):
        if not entry.is_dir() or not entry.name.startswith("SCR-"):
            continue
        missing: list[str] = []
        if not any(entry.glob("*.html")):
            missing.append(".html")
        if not any(entry.glob("*.png")):
            missing.append(".png")
        if not (entry / "DESIGN.md").exists():
            missing.append("DESIGN.md")
        if missing:
            errors.append(
                f"[#25] Direktori design/stitch/{entry.name} belum lengkap triad (.html, .png, DESIGN.md); kurang: {', '.join(missing)}"
            )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=["auto", "brain", "project"], default="auto")
    ap.add_argument("--sha", default="")
    ap.add_argument("--pr-number", default="")
    ap.add_argument("--branch", default="")
    ap.add_argument("--audit-ref", default="")
    ap.add_argument("--check-runs-json", default="")
    ap.add_argument("--check-visual-triad", action="store_true")
    ap.add_argument("--require-approval", action="store_true")
    ap.add_argument("--allowed-approvers", default="")
    ap.add_argument("--comments-json", default="")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    mode = detect_mode(root, args.mode)
    errors: list[str] = []

    if args.check_visual_triad:
        check_visual_triad(root, errors)
        if errors:
            for err in errors:
                print(f"[FAIL] {err}")
            return 1
        print("[PASS] check_approval (visual-triad): kelengkapan triad Stitch (#25) lulus.")
        return 0

    if mode == "brain":
        check_brain(root, errors)
    elif args.sha:
        if args.branch.lower().startswith(EXEMPT_AUD_PREFIXES):
            print(f"[INFO] PR {args.branch} dikecualikan dari AUD rekursif; wajib persetujuan Founder & CI hijau.")
        else:
            check_audit_for_sha(root, args.sha, errors, audit_ref=args.audit_ref)

    if mode == "project" and args.check_runs_json:
        cr_path = pathlib.Path(args.check_runs_json)
        if cr_path.exists():
            check_ci_runs(cr_path.read_text(encoding="utf-8"), errors)
        else:
            errors.append(f"[#33] Berkas --check-runs-json tidak ditemukan: {args.check_runs_json}")

    if args.require_approval:
        comments_raw = (
            pathlib.Path(args.comments_json).read_text(encoding="utf-8")
            if args.comments_json and pathlib.Path(args.comments_json).exists()
            else os.environ.get("PR_COMMENTS_JSON", "[]")
        )
        allowed = {a.strip() for a in args.allowed_approvers.split(",") if a.strip()}
        check_approval_comment(args.pr_number, args.branch, args.sha, comments_raw, allowed, errors)

    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        return 1
    print(f"[PASS] check_approval ({mode}): validasi laporan AUD dan gerbang persetujuan (#35) lulus.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
