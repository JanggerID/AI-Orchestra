#!/usr/bin/env python3
"""Validator #6 (Halusinasi Fakta), #10 (Konsistensi Kontrak), dan #24 (Keterlacakan TRACE)."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

DOC_ID_RE = re.compile(r"\b(?:FR|BR|ERR|AC|T)-\d{3,}\b|\b(?:SEC|DB|API|SCR|ENUM)-\d{2,}\b")
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def run_git(root: pathlib.Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout


def detect_mode(root: pathlib.Path, requested: str) -> str:
    if requested != "auto":
        return requested
    if (root / ".ai" / "TRACE.json").exists() or (root / ".ai" / "STATE.json").exists():
        return "project"
    if (root / "ARCHITECTURE_MAP.md").exists() and (root / "core" / "GUARDRAILS-39.md").exists():
        return "brain"
    return "project"


def validate_trace(
    trace_path: pathlib.Path,
    errors: list[str],
    check_files_root: pathlib.Path | None = None,
) -> dict:
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    nodes = data.get("nodes")
    edges = data.get("edges")
    if not isinstance(nodes, dict) or not isinstance(edges, list):
        errors.append(f"[#24] {trace_path.name} wajib memuat objek 'nodes' dan daftar 'edges'")
        return {"nodes": {}, "edges": []}
    seen_edges: set[tuple[str, str, str]] = set()
    connected: set[str] = set()
    for idx, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errors.append(f"[#24] Edge tidak valid di {trace_path.name}[{idx}]: {edge}")
            continue
        src, dst, rel = edge.get("from"), edge.get("to"), edge.get("rel")
        if src not in nodes or dst not in nodes or not rel:
            errors.append(f"[#24] Edge yatim/tidak lengkap di {trace_path.name}[{idx}]: {edge}")
            continue
        sig = (src, dst, rel)
        if sig in seen_edges:
            errors.append(f"[#24] Edge duplikat di {trace_path.name}[{idx}]: {edge}")
            continue
        seen_edges.add(sig)
        connected.add(src)
        connected.add(dst)
    for nid, meta in nodes.items():
        if nid not in connected:
            errors.append(f"[#24] Node yatim (0 relasi) di {trace_path.name}: '{nid}'")
        if check_files_root is not None and isinstance(meta, dict):
            status = str(meta.get("status", "")).upper()
            if status != "PENDING":
                file_rel = str(meta.get("file", "")).strip()
                if not file_rel or not (check_files_root / file_rel).exists():
                    errors.append(f"[#6] File sumber '{file_rel}' untuk node '{nid}' tidak ditemukan")
    return data


def validate_enums(enums_path: pathlib.Path, errors: list[str]) -> dict[str, set[str]]:
    data = json.loads(enums_path.read_text(encoding="utf-8"))
    result: dict[str, set[str]] = {}
    if not isinstance(data, dict) or not data:
        errors.append(f"[#10] {enums_path.name} wajib berupa objek JSON berisi minimal 1 ENUM-xx")
        return result
    for key, spec in data.items():
        if not re.match(r"^ENUM-\d{2,}$", key):
            errors.append(f"[#10] Kunci ENUM tidak sesuai format ENUM-xx: {key}")
            continue
        vals = spec.get("values") if isinstance(spec, dict) else None
        if not spec.get("name") or not isinstance(vals, list) or not vals:
            errors.append(f"[#10] {key} wajib memuat 'name' dan daftar 'values'")
            continue
        codes: set[str] = set()
        for item in vals:
            code, label = item.get("code"), item.get("label_id")
            if not code or not label or code in codes:
                errors.append(f"[#10] Entri nilai tidak valid/ganda pada {key}: {item}")
            else:
                codes.add(code)
        result[key] = codes
    return result


def parse_matrix_39(path: pathlib.Path) -> dict[int, tuple[str, str, str]]:
    out: dict[int, tuple[str, str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\| \d+ \|", line):
            parts = [p.strip() for p in line.split("|")[1:-1]]
            out[int(parts[0])] = (parts[1].replace("`", ""), parts[2], parts[3])
    return out


def parse_openapi_doc(text: str, errors: list[str]) -> dict | None:
    if yaml is None:
        errors.append("[#10] PyYAML tidak tersedia untuk memvalidasi docs/openapi.yaml; pasang PyYAML==6.0.2 (fail-closed)")
        return None
    try:
        doc = yaml.safe_load(text) or {}
    except Exception as exc:  # noqa: BLE001
        errors.append(f"[#10] Parse YAML docs/openapi.yaml gagal: {exc}")
        return None
    if not isinstance(doc, dict):
        errors.append("[#10] docs/openapi.yaml wajib berupa mapping YAML valid")
        return None
    return doc


def extract_ops_from_doc(doc: dict | None) -> set[tuple[str, str]]:
    ops: set[tuple[str, str]] = set()
    if not doc:
        return ops
    for pth, methods in (doc.get("paths") or {}).items():
        if isinstance(methods, dict):
            for m in methods:
                if m.lower() in HTTP_METHODS:
                    ops.add((pth, m.lower()))
    return ops


def extract_openapi_ops(text: str, errors: list[str]) -> set[tuple[str, str]]:
    return extract_ops_from_doc(parse_openapi_doc(text, errors))


def extract_schema_props(doc: dict | None) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    schemas = ((doc or {}).get("components") or {}).get("schemas") or {}
    if not isinstance(schemas, dict):
        return out
    for sname, spec in schemas.items():
        props = spec.get("properties") if isinstance(spec, dict) else None
        out[str(sname)] = {str(k) for k in props.keys()} if isinstance(props, dict) else set()
    return out


def validate_openapi_enums(doc: dict | None, cur_enums: dict[str, set[str]], errors: list[str]) -> None:
    if not doc or not cur_enums:
        return
    enum_sets = list(cur_enums.values())

    def walk(node: object, path: str) -> None:
        if isinstance(node, dict):
            ev = node.get("enum")
            if isinstance(ev, list) and ev and all(isinstance(x, str) for x in ev):
                vals = set(ev)
                if not any(vals.issubset(es) for es in enum_sets):
                    errors.append(f"[#10] Daftar enum OpenAPI di '{path}' ({sorted(vals)}) tidak sesuai .ai/enums.json")
            for k, v in node.items():
                walk(v, f"{path}.{k}" if path else str(k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    walk(doc, "")


def check_brain(root: pathlib.Path, errors: list[str]) -> None:
    if (root / "templates/ai/TRACE.json").exists():
        validate_trace(root / "templates/ai/TRACE.json", errors)
    if (root / "templates/ai/enums.json").exists():
        validate_enums(root / "templates/ai/enums.json", errors)
    m_arch = parse_matrix_39(root / "ARCHITECTURE_MAP.md")
    m_guard = parse_matrix_39(root / "core/GUARDRAILS-39.md")
    if len(m_arch) != 39 or m_arch != m_guard:
        errors.append("[#10] Matriks 39 perlindungan pada ARCHITECTURE_MAP.md dan core/GUARDRAILS-39.md berbeda")


def check_project(root: pathlib.Path, base_ref: str, pr_title: str, errors: list[str]) -> None:
    trace_fp = root / ".ai" / "TRACE.json"
    if trace_fp.exists():
        trace = validate_trace(trace_fp, errors, check_files_root=root)
        nodes = set(trace.get("nodes", {}).keys())
        scan_docs = ["docs/PRD.md", "docs/TECH_SPEC.md", "docs/STITCH_BRIEF.md"]
        tasks_dir = root / "docs" / "tasks"
        if tasks_dir.exists():
            scan_docs.extend(p.relative_to(root).as_posix() for p in sorted(tasks_dir.glob("TASKS-*.md")))
        for doc_rel in scan_docs:
            dp = root / doc_rel
            if dp.exists():
                for found_id in sorted(set(DOC_ID_RE.findall(dp.read_text(encoding="utf-8")))):
                    if found_id not in nodes:
                        errors.append(f"[#6] ID '{found_id}' di {doc_rel} belum terdaftar di .ai/TRACE.json")

    enums_fp = root / ".ai" / "enums.json"
    has_cr = bool(re.search(r"\bCR-\d+\b", pr_title))
    cur_enums: dict[str, set[str]] = {}
    if enums_fp.exists():
        cur_enums = validate_enums(enums_fp, errors)
        rc, old_raw = run_git(root, "show", f"{base_ref}:.ai/enums.json")
        if rc == 0 and old_raw.strip():
            old_data = json.loads(old_raw)
            for ek, old_spec in old_data.items():
                old_codes = {v["code"] for v in old_spec.get("values", []) if "code" in v}
                removed = old_codes - cur_enums.get(ek, set())
                if removed and not has_cr:
                    errors.append(f"[#10] Penghapusan nilai ENUM {ek} ({sorted(removed)}) bersifat BREAKING dan mewajibkan CR-xxx di judul PR")

    oa_fp = root / "docs" / "openapi.yaml"
    if oa_fp.exists():
        oa_text = oa_fp.read_text(encoding="utf-8")
        if "openapi:" not in oa_text or "paths:" not in oa_text:
            errors.append("[#10] docs/openapi.yaml wajib memuat bagian 'openapi:' dan 'paths:'")
        cur_doc = parse_openapi_doc(oa_text, errors)
        cur_ops = extract_ops_from_doc(cur_doc)
        validate_openapi_enums(cur_doc, cur_enums, errors)
        rc, old_oa = run_git(root, "show", f"{base_ref}:docs/openapi.yaml")
        if rc == 0 and old_oa.strip():
            old_doc = parse_openapi_doc(old_oa, errors)
            removed_ops = extract_ops_from_doc(old_doc) - cur_ops
            if removed_ops and not has_cr:
                errors.append(f"[#10] Endpoint OpenAPI dihapus ({sorted(removed_ops)}); perubahan BREAKING mewajibkan CR-xxx di judul PR")
            old_schemas, cur_schemas = extract_schema_props(old_doc), extract_schema_props(cur_doc)
            if not has_cr:
                for sname, oprops in old_schemas.items():
                    if sname not in cur_schemas:
                        errors.append(f"[#10] Skema OpenAPI '{sname}' dihapus; perubahan BREAKING mewajibkan CR-xxx di judul PR")
                    else:
                        rm_props = sorted(oprops - cur_schemas[sname])
                        if rm_props:
                            errors.append(f"[#10] Properti skema OpenAPI '{sname}' dihapus ({rm_props}); perubahan BREAKING mewajibkan CR-xxx di judul PR")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=["auto", "brain", "project"], default="auto")
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--pr-title", default="")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    mode = detect_mode(root, args.mode)
    errors: list[str] = []
    if mode == "brain":
        check_brain(root, errors)
    else:
        check_project(root, args.base_ref, args.pr_title, errors)

    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        return 1
    print(f"[PASS] check_ids_contract ({mode}): validasi ID (#6), TRACE (#24), dan kontrak (#10) lulus.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
