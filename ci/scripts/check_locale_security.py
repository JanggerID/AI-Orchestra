#!/usr/bin/env python3
"""Validator #21 (Rp Integer & UTC) dan #39 (Pemindaian Secret & Keamanan)."""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", ".venv", "__pycache__",
    ".ai-orchestra-ci", ".next", "coverage", "target", "vendor",
}
CODE_SQL_EXTS = {".sql", ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".prisma"}
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip",
    ".tar", ".gz", ".woff", ".woff2", ".ttf", ".eot", ".mp4", ".mov", ".so", ".pyc",
}

MONEY_FLOAT_RE = re.compile(
    r"\b(?:[a-zA-Z0-9_]*(?:_rp|rupiah|price|amount|nominal|harga|saldo)[a-zA-Z0-9_]*)\b"
    r"[^\n]{0,30}\b(?:FLOAT|DOUBLE|DECIMAL|NUMERIC|REAL|float32|float64)\b"
    r"|\b(?:FLOAT|DOUBLE|DECIMAL|NUMERIC|REAL|float32|float64)\b"
    r"[^\n]{0,30}\b(?:[a-zA-Z0-9_]*(?:_rp|rupiah|price|amount|nominal|harga|saldo)[a-zA-Z0-9_]*)\b",
    re.I,
)
NON_UTC_SQL_RE = re.compile(
    r"\bTIMESTAMP\s+WITHOUT\s+TIME\s+ZONE\b"
    r"|\bTIMESTAMP\b(?!\s*(?:\(\d+\)\s*)?(?:WITH\s+TIME\s+ZONE|TZ\b))"
    r"|\bDATETIME\b"
    r"|\bAsia/Jakarta\b"
    r"|\+07:00",
    re.I,
)

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub Token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("Generic API Key (sk-)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    (
        "Hardcoded Secret Assignment",
        re.compile(
            r"(?i)\b(?:api_key|secret_key|private_key|access_token|db_password|jwt_secret)\s*[:=]\s*['\"]([^'\"]{12,})['\"]"
        ),
    ),
]
SAFE_PLACEHOLDER_RE = re.compile(r"(?i)(example|dummy|sample|placeholder|belum ada data|your_|xxx|\*{4,}|<[^>]+>)")


def detect_mode(root: pathlib.Path, requested: str) -> str:
    if requested != "auto":
        return requested
    if (root / ".ai" / "STATE.json").exists():
        return "project"
    if (root / "ARCHITECTURE_MAP.md").exists() and (root / "core" / "GUARDRAILS-39.md").exists():
        return "brain"
    return "project"


def is_binary_file(fp: pathlib.Path) -> bool:
    if fp.suffix.lower() in BINARY_EXTS:
        return True
    try:
        chunk = fp.read_bytes()[:8192]
        return b"\x00" in chunk
    except OSError:
        return True


def strip_comment_for_locale(line: str, suffix: str) -> str:
    stripped = line.lstrip()
    if stripped.startswith(("--", "//", "#", "/*", "*")):
        return ""
    if suffix == ".sql":
        return line.split("--", 1)[0]
    if suffix in {".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".prisma"}:
        return re.sub(r"(?<!:)//.*$", "", line)
    if suffix == ".py":
        return line.split("#", 1)[0]
    return line


def collect_added_lines(
    root: pathlib.Path, base_ref: str, head_ref: str, mode: str, errors: list[str]
) -> list[tuple[str, int, str]]:
    proc = subprocess.run(
        ["git", "-C", str(root), "diff", "-U0", f"{base_ref}...{head_ref}"],
        capture_output=True,
        text=True,
        check=False,
    )
    entries: list[tuple[str, int, str]] = []
    if proc.returncode != 0:
        if mode == "project":
            errors.append(
                f"[#21/#39] git diff gagal (rc={proc.returncode}) untuk rentang {base_ref}...{head_ref} (fail-closed)"
            )
            return entries
    elif not proc.stdout.strip():
        if mode == "project":
            return entries
    else:
        cur_file = ""
        cur_line = 0
        for raw in proc.stdout.splitlines():
            if raw.startswith("+++ b/"):
                cur_file = raw[6:]
            elif raw.startswith("@@ "):
                m = re.search(r"\+(\d+)", raw)
                cur_line = int(m.group(1)) if m else 0
            elif raw.startswith("+") and not raw.startswith("+++"):
                entries.append((cur_file, cur_line, raw[1:]))
                cur_line += 1
        return entries

    for fp in sorted(root.rglob("*")):
        if not fp.is_file() or any(p in SKIP_DIRS for p in fp.relative_to(root).parts):
            continue
        if is_binary_file(fp):
            continue
        rel = fp.relative_to(root).as_posix()
        for idx, line in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            entries.append((rel, idx, line))
    return entries


def check_entries(entries: list[tuple[str, int, str]], errors: list[str]) -> None:
    for rel, lineno, line in entries:
        if rel == "ci/scripts/check_locale_security.py":
            continue
        suffix = pathlib.Path(rel).suffix.lower()
        if suffix in BINARY_EXTS:
            continue
        code_only = strip_comment_for_locale(line, suffix)
        if code_only:
            if suffix in CODE_SQL_EXTS and MONEY_FLOAT_RE.search(code_only):
                errors.append(f"[#21] Tipe desimal/float untuk nominal Rp di {rel}:{lineno}: {line.strip()[:80]}")
            if suffix == ".sql" and NON_UTC_SQL_RE.search(code_only):
                errors.append(f"[#21] Kolom waktu non-UTC pada migrasi SQL di {rel}:{lineno}: {line.strip()[:80]}")
        for label, pat in SECRET_PATTERNS:
            m = pat.search(line)
            if m and not SAFE_PLACEHOLDER_RE.search(m.group(0)):
                errors.append(f"[#39] Indikasi kebocoran {label} di {rel}:{lineno}")


def check_brain_templates(root: pathlib.Path, errors: list[str]) -> None:
    prd = root / "templates/docs/PRD.md"
    if prd.exists() and "SEC-xxx" not in prd.read_text(encoding="utf-8"):
        errors.append("[#39] templates/docs/PRD.md wajib memuat Bagian 13 SEC-xxx")
    ts = root / "templates/docs/TECH_SPEC.md"
    if ts.exists():
        txt = ts.read_text(encoding="utf-8")
        if "PERM-xx × API-xx" not in txt or "TIMESTAMPTZ" not in txt or "BIGINT" not in txt:
            errors.append("[#21/#39] templates/docs/TECH_SPEC.md wajib memuat BIGINT, TIMESTAMPTZ, dan PERM-xx × API-xx")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=["auto", "brain", "project"], default="auto")
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--head-ref", default="HEAD")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    mode = detect_mode(root, args.mode)
    errors: list[str] = []
    entries = collect_added_lines(root, args.base_ref, args.head_ref, mode, errors)
    check_entries(entries, errors)
    if mode == "brain":
        check_brain_templates(root, errors)

    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        return 1
    print(f"[PASS] check_locale_security ({mode}): validasi Rp integer/UTC (#21) dan secret scan (#39) lulus ({len(entries)} baris dipindai).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
