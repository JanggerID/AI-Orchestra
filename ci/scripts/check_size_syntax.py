#!/usr/bin/env python3
"""Validator #1 (Context Overflow / Size) dan #27 (Format/Sintaks Terpotong)."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "__pycache__", ".ai-orchestra-ci"}
CODE_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".sql"}


def iter_files(root: pathlib.Path) -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        out.append(p)
    return sorted(out)


def read_stack_limits(root: pathlib.Path) -> tuple[int, int]:
    max_lines, max_kb = 300, 30
    contract = root / ".ai" / "STACK_CONTRACT.md"
    if contract.exists():
        txt = contract.read_text(encoding="utf-8", errors="replace")
        m_lines = re.search(r"<=\s*(\d+)\s*baris\s*fisik", txt)
        m_kb = re.search(r"<=\s*(\d+)\s*KB", txt)
        if m_lines:
            max_lines = int(m_lines.group(1))
        if m_kb:
            max_kb = int(m_kb.group(1))
    return max_lines, max_kb


def check_markdown_fences(path: pathlib.Path, rel: str, errors: list[str]) -> None:
    open_fence: tuple[str, int] | None = None
    for idx, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        m = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if not m:
            continue
        marker, rest = m.group(1), m.group(2).strip()
        ch, length = marker[0], len(marker)
        if open_fence is None:
            open_fence = (ch, length)
        elif ch == open_fence[0] and length >= open_fence[1] and not rest:
            open_fence = None
    if open_fence is not None:
        errors.append(f"[#27] Fence Markdown tidak tertutup pada {rel}")


def fallback_yaml_check(text: str, rel: str, errors: list[str]) -> None:
    in_block = False
    block_indent = 0
    for idx, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if in_block:
            if indent > block_indent:
                continue
            in_block = False
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            errors.append(f"[#27] Tab indentasi YAML tidak valid di {rel}:{idx}")
            return
        if stripped.endswith(("|", ">", "|-", ">-")):
            in_block = True
            block_indent = indent
            continue
        if not (":" in stripped or stripped.startswith("-") or stripped in {"---", "..."}):
            errors.append(f"[#27] Baris YAML mencurigakan di {rel}:{idx}: {stripped[:60]}")
            return


def check_yaml_file(path: pathlib.Path, rel: str, errors: list[str]) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    if yaml is not None:
        try:
            yaml.safe_load(text)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"[#27] Parse YAML gagal pada {rel}: {exc}")
    else:
        fallback_yaml_check(text, rel, errors)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = pathlib.Path(args.root).resolve()
    errors: list[str] = []
    max_code_lines, max_code_kb = read_stack_limits(root)

    fixed_limits = [
        ("core/UNIVERSAL.md", 60),
        ("ARCHITECTURE_MAP.md", 180),
        ("core/GUARDRAILS-39.md", 180),
        (".ai/STATE.json", 40),
        ("templates/ai/STATE.json", 40),
    ]
    for rel, limit in fixed_limits:
        fp = root / rel
        if fp.exists():
            count = len(fp.read_text(encoding="utf-8").splitlines())
            if count > limit:
                errors.append(f"[#1] {rel} memiliki {count} baris (batas <= {limit})")

    for fp in iter_files(root):
        rel = fp.relative_to(root).as_posix()
        lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
        if rel.startswith("roles/") and rel.endswith(".md") and len(lines) > 180:
            errors.append(f"[#1] {rel} memiliki {len(lines)} baris (batas <= 180)")
        if fp.suffix == ".md":
            check_markdown_fences(fp, rel, errors)
        elif fp.suffix == ".json":
            try:
                json.loads(fp.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"[#27] Parse JSON gagal pada {rel}: {exc}")
        elif fp.suffix in {".yml", ".yaml"}:
            check_yaml_file(fp, rel, errors)
        elif fp.suffix in CODE_EXTS:
            size_kb = fp.stat().st_size / 1024.0
            if len(lines) > max_code_lines or size_kb > max_code_kb:
                errors.append(
                    f"[#1] Modul kode {rel}: {len(lines)} baris / {size_kb:.1f} KB "
                    f"(batas <= {max_code_lines} baris & <= {max_code_kb} KB)"
                )

    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        return 1
    print(f"[PASS] check_size_syntax: seluruh batas ukuran, fence Markdown, JSON, dan YAML valid ({root.name}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
