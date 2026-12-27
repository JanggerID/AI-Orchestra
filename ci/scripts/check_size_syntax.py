#!/usr/bin/env python3
"""Validator #1 (Context Overflow / Size) dan #27 (Format/Sintaks Terpotong)."""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
import sys

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", ".venv", "__pycache__",
    ".ai-orchestra-ci", ".next", "coverage", "target", "vendor",
}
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
        m_lines = re.search(r"`?<=\s*(\d+)`?\s*baris\s*fisik", txt)
        m_kb = re.search(r"`?<=\s*(\d+)`?\s*KB`?", txt)
        if m_lines:
            max_lines = int(m_lines.group(1))
        if m_kb:
            max_kb = int(m_kb.group(1))
    return max_lines, max_kb


def is_jsonc_file(rel: str, name: str) -> bool:
    return (
        (name.startswith("tsconfig") and name.endswith(".json"))
        or name == "jsconfig.json"
        or rel.startswith(".vscode/")
    )


def strip_jsonc(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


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


def check_yaml_file(path: pathlib.Path, rel: str, errors: list[str]) -> None:
    if yaml is None:
        errors.append(
            f"[#27] PyYAML tidak tersedia untuk memvalidasi {rel}; pasang PyYAML==6.0.2 (fail-closed)"
        )
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        yaml.safe_load(text)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"[#27] Parse YAML gagal pada {rel}: {exc}")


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
        text = fp.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        if rel.startswith("roles/") and rel.endswith(".md") and len(lines) > 180:
            errors.append(f"[#1] {rel} memiliki {len(lines)} baris (batas <= 180)")
        if fp.suffix == ".md":
            check_markdown_fences(fp, rel, errors)
        elif fp.suffix == ".json":
            try:
                payload = strip_jsonc(text) if is_jsonc_file(rel, fp.name) else text
                json.loads(payload)
            except json.JSONDecodeError as exc:
                errors.append(f"[#27] Parse JSON gagal pada {rel}: {exc}")
        elif fp.suffix in {".yml", ".yaml"}:
            check_yaml_file(fp, rel, errors)
        elif fp.suffix in CODE_EXTS:
            if fp.suffix == ".py":
                try:
                    ast.parse(text, filename=rel)
                except SyntaxError as exc:
                    errors.append(f"[#27] Sintaks Python tidak valid pada {rel}:{exc.lineno}: {exc.msg}")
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
