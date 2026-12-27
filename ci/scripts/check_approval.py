#!/usr/bin/env python3
"""Validator #35 (Ketergantungan Tanpa Audit & Persetujuan SHA Founder)."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

AUD_HEADER_RE = re.compile(
    r"^VERDICT:\s*(?P<verdict>LOLOS|PERLU REVISI)\s*\|\s*GATE:\s*(?P<gate>G1|G1B|G2)\s*\|\s*"
    r"TARGET:\s*(?P<target>\S+)\s*\|\s*SHA:\s*(?P<sha>[0-9a-fA-F]{40})\s*\|\s*"
    r"auditor_model:\s*(?P<model>.+)$"
)
APPROVAL_RE = re.compile(
    r"^SETUJU PR #(?P<pr>\d+)\s*\|\s*head:\s*(?P<head>\S+)\s*\|\s*sha:\s*(?P<sha>[0-9a-fA-F]{40})$"
)


def detect_mode(root: pathlib.Path, requested: str) -> str:
    if requested != "auto":
        return requested
    if (root / ".ai" / "STATE.json").exists():
        return "project"
    if (root / "ARCHITECTURE_MAP.md").exists() and (root / "templates/ai/AUD-GATE-xxx.md").exists():
        return "brain"
    return "project"


def check_audit_for_sha(root: pathlib.Path, sha: str, errors: list[str]) -> None:
    audits_dir = root / ".ai" / "audits"
    if not audits_dir.exists():
        errors.append("[#35] Direktori .ai/audits/ belum tersedia; laporan AUD LOLOS wajib terbit")
        return
    matched = False
    for fp in sorted(audits_dir.glob("AUD-*.md")):
        lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lines:
            continue
        m = AUD_HEADER_RE.match(lines[0].strip())
        if not m or m.group("sha").lower() != sha.lower():
            continue
        if m.group("verdict") != "LOLOS":
            errors.append(f"[#35] Laporan {fp.name} untuk SHA {sha[:8]} berstatus {m.group('verdict')}")
            return
        lulus_rows = sum(1 for l in lines if re.match(r"^\|\s*[1-5]\.\s+.*\|\s*`?LULUS`?\s*\|", l))
        if lulus_rows < 5:
            errors.append(f"[#35/#38] Laporan {fp.name} baru mencatat {lulus_rows}/5 Cek Kilat berstatus LULUS")
            return
        matched = True
        break
    if not matched:
        errors.append(f"[#35] Belum ditemukan laporan .ai/audits/AUD-*.md berstatus VERDICT: LOLOS untuk SHA {sha}")


def check_approval_comment(
    pr_number: str, branch: str, sha: str, comments_raw: str, allowed_approvers: set[str], errors: list[str]
) -> None:
    try:
        comments = json.loads(comments_raw) if comments_raw.strip() else []
    except json.JSONDecodeError as exc:
        errors.append(f"[#35] Payload komentar PR tidak valid JSON: {exc}")
        return
    for item in comments:
        author = (item.get("user") or {}).get("login", "")
        if allowed_approvers and author not in allowed_approvers:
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=["auto", "brain", "project"], default="auto")
    ap.add_argument("--sha", default="")
    ap.add_argument("--pr-number", default="")
    ap.add_argument("--branch", default="")
    ap.add_argument("--require-approval", action="store_true")
    ap.add_argument("--allowed-approvers", default="")
    ap.add_argument("--comments-json", default="")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    mode = detect_mode(root, args.mode)
    errors: list[str] = []

    if mode == "brain":
        check_brain(root, errors)
    elif args.sha:
        check_audit_for_sha(root, args.sha, errors)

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
