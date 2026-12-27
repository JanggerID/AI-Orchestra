#!/usr/bin/env python3
"""Pencatat otomatis putaran gerbang (#14), diff hash (#32), ESC-xxx, dan reset DEC-xxx."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import subprocess
import sys

AUD_HEADER_RE = re.compile(
    r"^VERDICT:\s*(?P<verdict>LOLOS|PERLU REVISI)\s*\|\s*GATE:\s*(?P<gate>G1|G1B|G2)\s*\|\s*"
    r"TARGET:\s*(?P<target>\S+)\s*\|\s*SHA:\s*(?P<sha>[0-9a-fA-F]{40})\s*\|\s*"
    r"auditor_model:\s*(?P<model>.+)$"
)
DEC_RE = re.compile(r"\bDEC-\d+\b")
ESC_RE = re.compile(r"\bESC-\d+\b")


def run_git(root: pathlib.Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout


def now_wib(override: str) -> str:
    if override.strip():
        return override.strip()
    tz = datetime.timezone(datetime.timedelta(hours=7))
    return datetime.datetime.now(tz).strftime("%Y-%m-%dT%H:%M+07:00")


def append_ledger(root: pathlib.Path, ts: str, event: str, item_id: str, pr_ref: str) -> None:
    lp = root / ".ai" / "LEDGER.md"
    if not lp.exists():
        return
    txt = lp.read_text(encoding="utf-8")
    if txt and not txt.endswith("\n"):
        txt += "\n"
    txt += f"| `{ts}` | `CI` | `{event}` | `{item_id}` | `{pr_ref}` |\n"
    lp.write_text(txt, encoding="utf-8")


def write_output(path_str: str, payload: dict) -> None:
    if path_str:
        pathlib.Path(path_str).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload))


def normalize_key(gate: str, target: str) -> str:
    if target == "docs/PRD.md":
        target = "PRD"
    elif target == "docs/TECH_SPEC.md":
        target = "TECH_SPEC"
    return f"{gate}:{target}"


def next_esc_id(root: pathlib.Path) -> str:
    esc_dir = root / ".ai" / "escalations"
    nums: list[int] = []
    if esc_dir.exists():
        for fp in esc_dir.glob("ESC-*.md"):
            m = re.match(r"^ESC-(\d+)$", fp.stem)
            if m:
                nums.append(int(m.group(1)))
    return f"ESC-{(max(nums) + 1 if nums else 1):03d}"


def build_esc_md(esc_id: str, ts: str, key: str, pr_ref: str, sha: str, aud_name: str, hashes: list[str]) -> str:
    h1 = hashes[0] if len(hashes) >= 1 else "BELUM ADA DATA"
    h2 = hashes[1] if len(hashes) >= 2 else "BELUM ADA DATA"
    return (
        f"# {esc_id} — Eskalasi Otomatis Batas Putaran 2/2 (`#14`)\n\n"
        f"- **Diterbitkan Oleh:** GitHub Actions (`ci-attempts`) | **Tanggal (WIB):** `{ts}`\n"
        f"- **Gerbang & Target:** `{key}` | **PR Ref:** `{pr_ref}` | **Full Head SHA:** `{sha}`\n"
        f"- **Status:** `MENUNGGU DEC-xxx` | **Issue GitHub:** `PENDING` (label: `escalation`)\n\n"
        f"## 1. Ringkasan 2 Putaran Laporan Audit (`AUD`)\n"
        f"| Putaran | ID Laporan Audit | `ci_run @ SHA` | Jumlah `KRITIS` | Inti Kegagalan |\n"
        f"| :---: | :--- | :--- | :---: | :--- |\n"
        f"| `1/2` | `AUD-PREV` | `BELUM ADA DATA` | `BELUM ADA DATA` | Lihat riwayat PR sebelumnya |\n"
        f"| `2/2` | `{aud_name}` | `@{sha}` | `>= 1` | Putaran 2/2 berstatus `PERLU REVISI` |\n\n"
        f"## 2. Riwayat 2 Hipotesis yang Sudah Dicoba (`#32`)\n"
        f"| Hipotesis | Peran Pelaksana | Hash Diff (`sha256`) | Pendekatan Struktural | Mengapa Gagal |\n"
        f"| :---: | :---: | :--- | :--- | :--- |\n"
        f"| `H1` | `ROLE-06 / ROLE-xx` | `{h1}` | Percobaan putaran 1/2 | `PERLU REVISI` |\n"
        f"| `H2` | `ROLE-06 / ROLE-xx` | `{h2}` | Percobaan putaran 2/2 | `PERLU REVISI` |\n\n"
        f"## 3. Opsi Keputusan `ROLE-00-ASISTEN` (Maksimal 3 Opsi, Siap Pilih di Mobile)\n"
        f"| Opsi | Jalur Tindakan | Dampak Kontrak / Waktu | Risiko Utama |\n"
        f"| :--- | :--- | :--- | :--- |\n"
        f"| **A (Rekomendasi)** | Terbitkan `CR-xxx` pada dokumen hulu | Membuka ulang gerbang hulu | Perubahan kontrak |\n"
        f"| **B** | `ESKALASI STRUKTUR` ke `ROLE-03` / `ROLE-05` | Mengganti desain modul | Refactor lintas file |\n"
        f"| **C** | Pangkas lingkup fitur via `DEC-xxx` | Mengurangi cakupan rilis | Fitur ditunda |\n\n"
        f"## 4. Ketetapan Founder (Syarat Reset `.ai/attempts.json` oleh CI)\n"
        f"- **Keputusan Dipilih:** `<DEC-xxx merujuk {esc_id}>`\n"
        f"- **Catatan CI:** `ci-attempts` mereset `{key}` ke `0/2` setelah PR `DEC-xxx` yang merujuk `{esc_id}` di-merge.\n"
    )


def try_reset(root: pathlib.Path, args: argparse.Namespace, ts: str, pr_ref: str) -> dict | None:
    if not args.merged:
        return None
    texts = [args.pr_title, args.branch, args.pr_body]
    rc, changed_raw = run_git(root, "diff", "--name-only", f"{args.base_ref}...{args.head_ref}")
    if rc == 0:
        for rel in [c.strip() for c in changed_raw.splitlines() if c.strip().endswith(".md")]:
            rc_s, content = run_git(root, "show", f"{args.head_ref}:{rel}")
            if rc_s == 0:
                texts.append(content)
    blob = "\n".join(texts)
    decs = sorted(set(DEC_RE.findall(blob)))
    escs = sorted(set(ESC_RE.findall(blob)))
    if not decs or not escs:
        return None
    att_fp = root / ".ai" / "attempts.json"
    if not att_fp.exists():
        return None
    attempts = json.loads(att_fp.read_text(encoding="utf-8"))
    dec_id = decs[0]
    reset_keys: list[str] = []
    matched_esc = ""
    for key, entry in attempts.items():
        if isinstance(entry, dict) and entry.get("esc_id") in escs:
            matched_esc = entry["esc_id"]
            attempts[key] = {"count": 0, "max": 2, "diff_hashes": [], "status": "OPEN", "esc_id": None}
            reset_keys.append(key)
            append_ledger(root, ts, "RESET_ATTEMPTS", f"{key}:{dec_id}", pr_ref)
    if not reset_keys:
        return None
    att_fp.write_text(json.dumps(attempts, indent=2) + "\n", encoding="utf-8")
    esc_fp = root / ".ai" / "escalations" / f"{matched_esc}.md"
    if esc_fp.exists():
        esc_txt = esc_fp.read_text(encoding="utf-8").replace("MENUNGGU DEC-xxx", f"SELESAI VIA {dec_id}")
        esc_fp.write_text(esc_txt, encoding="utf-8")
    return {"action": "reset", "dec_id": dec_id, "esc_id": matched_esc, "reset_keys": reset_keys, "escalated": False}


def read_aud_content(root: pathlib.Path, args: argparse.Namespace) -> tuple[str, str] | tuple[None, None]:
    if args.aud_file:
        fp = root / args.aud_file
        if fp.exists():
            return args.aud_file, fp.read_text(encoding="utf-8", errors="replace")
        rc, txt = run_git(root, "show", f"{args.head_ref}:{args.aud_file}")
        return (args.aud_file, txt) if rc == 0 else (None, None)
    rc, changed_raw = run_git(root, "diff", "--name-only", f"{args.base_ref}...{args.head_ref}")
    if rc != 0:
        return None, None
    cands = [
        c.strip()
        for c in changed_raw.splitlines()
        if c.strip().startswith(".ai/audits/AUD-") and c.strip().endswith(".md")
    ]
    if not cands:
        return None, None
    rel = sorted(cands)[-1]
    rc_s, txt = run_git(root, "show", f"{args.head_ref}:{rel}")
    if rc_s == 0:
        return rel, txt
    fp = root / rel
    return (rel, fp.read_text(encoding="utf-8", errors="replace")) if fp.exists() else (None, None)


def record_audit_failure(root: pathlib.Path, args: argparse.Namespace, ts: str, pr_ref: str) -> dict:
    aud_rel, aud_txt = read_aud_content(root, args)
    if not aud_rel or not aud_txt:
        return {"action": "noop", "reason": "no AUD report found", "escalated": False}
    lines = aud_txt.splitlines()
    m = AUD_HEADER_RE.match(lines[0].strip()) if lines else None
    if not m:
        return {"action": "noop", "reason": "invalid AUD header", "escalated": False}
    if m.group("verdict") != "PERLU REVISI":
        return {"action": "noop", "reason": f"verdict is {m.group('verdict')}", "escalated": False}

    key = normalize_key(m.group("gate"), m.group("target"))
    target_sha = m.group("sha")
    att_fp = root / ".ai" / "attempts.json"
    att_fp.parent.mkdir(parents=True, exist_ok=True)
    attempts = json.loads(att_fp.read_text(encoding="utf-8")) if att_fp.exists() else {}
    entry = attempts.get(key) or {"count": 0, "max": 2, "diff_hashes": [], "status": "OPEN", "esc_id": None}
    entry["max"] = 2
    entry["count"] = int(entry.get("count", 0)) + 1
    hashes = list(entry.get("diff_hashes") or [])

    dhash = args.diff_hash.strip()
    if not dhash:
        rc_d, diff_txt = run_git(root, "diff", f"{args.base_ref}...{target_sha}", "--", ".", ":!.ai/*")
        if rc_d == 0 and diff_txt.strip():
            dhash = "sha256:" + hashlib.sha256(diff_txt.encode("utf-8")).hexdigest()
    if dhash and dhash not in hashes:
        hashes.append(dhash)
    entry["diff_hashes"] = hashes

    if entry["count"] >= entry["max"]:
        esc_id = entry.get("esc_id") or next_esc_id(root)
        entry["status"] = "ESCALATED"
        entry["esc_id"] = esc_id
        attempts[key] = entry
        att_fp.write_text(json.dumps(attempts, indent=2) + "\n", encoding="utf-8")

        esc_rel = f".ai/escalations/{esc_id}.md"
        esc_fp = root / esc_rel
        esc_fp.parent.mkdir(parents=True, exist_ok=True)
        esc_fp.write_text(
            build_esc_md(esc_id, ts, key, pr_ref, target_sha, pathlib.Path(aud_rel).stem, hashes),
            encoding="utf-8",
        )
        st_fp = root / ".ai" / "STATE.json"
        if st_fp.exists():
            st = json.loads(st_fp.read_text(encoding="utf-8"))
            st["stage"] = "ESKALASI"
            st["next"] = f"ROLE-00-ASISTEN {esc_id}"
            st_fp.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
        append_ledger(root, ts, "ESCALATE", esc_id, pr_ref)
        return {
            "action": "record",
            "key": key,
            "count": entry["count"],
            "max": entry["max"],
            "escalated": True,
            "esc_id": esc_id,
            "esc_file": esc_rel,
            "issue_title": f"[{esc_id}] Eskalasi Batas Putaran 2/2 — {key}",
            "issue_body": f"Batas keras 2/2 tercapai pada `{key}` (`{aud_rel}` @ `{target_sha}`). Detail lengkap: `{esc_rel}`.",
        }

    entry["status"] = "OPEN"
    entry["esc_id"] = None
    attempts[key] = entry
    att_fp.write_text(json.dumps(attempts, indent=2) + "\n", encoding="utf-8")
    append_ledger(root, ts, f"ATTEMPT_{entry['count']}_OF_{entry['max']}", key, pr_ref)
    return {"action": "record", "key": key, "count": entry["count"], "max": entry["max"], "escalated": False}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--event-type", choices=["auto", "audit", "reset"], default="auto")
    ap.add_argument("--pr-title", default="")
    ap.add_argument("--pr-body", default="")
    ap.add_argument("--branch", default="")
    ap.add_argument("--pr-number", default="")
    ap.add_argument("--merged", action="store_true")
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--head-ref", default="HEAD")
    ap.add_argument("--aud-file", default="")
    ap.add_argument("--diff-hash", default="")
    ap.add_argument("--timestamp", default="")
    ap.add_argument("--output-json", default="")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve()
    ts = now_wib(args.timestamp)
    pr_ref = f"PR#{args.pr_number}" if args.pr_number else "PR#0"

    if args.event_type in {"auto", "reset"}:
        res = try_reset(root, args, ts, pr_ref)
        if res is not None:
            write_output(args.output_json, res)
            return 0
        if args.event_type == "reset":
            write_output(args.output_json, {"action": "noop", "reason": "no matching DEC/ESC reset", "escalated": False})
            return 0

    res = record_audit_failure(root, args, ts, pr_ref)
    write_output(args.output_json, res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
