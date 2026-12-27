# AI-Orchestra (v2.0)

Repositori otak (*brain repository*) untuk ekosistem pengembangan aplikasi berbasis multi-agen AI dengan spesifikasi deterministik dan **CI sebagai hakim** (*Spec-Driven + Automated Guardrails*).

> **Mulai Cepat (Founder iPhone/iPad):** Baca [PANDUAN_FOUNDER.md](PANDUAN_FOUNDER.md) untuk setup & alur harian GitHub Mobile, dan [PANDUAN_AI_WEB.md](PANDUAN_AI_WEB.md) untuk *Project Instructions* jembatan ChatGPT/Claude/AI Studio.

## Struktur Repositori

| Path | Isi |
| :--- | :--- |
| `PANDUAN_FOUNDER.md` | Buku saku operasional Founder dari iPhone/iPad (setup awal, alur harian, contekan prompt, panduan CI & merge) |
| `PANDUAN_AI_WEB.md` | Teks *Project Instructions* siap salin + panduan ChatGPT/Claude (konektor GitHub) dan AI web biasa |
| `ARCHITECTURE_MAP.md` | Peta arsitektur end-to-end, alur gerbang (`G1`, `G1B`, `G2`), dan tata kelola dua repositori |
| `core/UNIVERSAL.md` | Lapisan dasar wajib (`U1–U7`) yang dimuat pertama oleh semua peran |
| `core/GUARDRAILS-39.md` | Katalog lengkap Protokol Perlindungan 39 Kegagalan AI (22 `[PROMPT]`, 17 `[CI-CHECK]`) |
| `roles/ROLE-00..06-*.md` | Spesifikasi operasional 7 peran (`ASISTEN`, `PRD`, `AUDITOR`, `BACKEND`, `UI-BRIDGE`, `FRONTEND`, `REVISI`) |
| `templates/` | Cetak biru repo proyek baru (`AGENTS.md`, `.ai/`, `docs/`, `github/workflows/ai-orchestra-gate.yml`) |
| `ci/scripts/*.py` | 7 skrip penegak aturan CI (`check_*.py` + `record_attempt.py`) |
| `ci/tests/` | Suite unit test otomatis seluruh validator dan pencatat putaran CI |
| `.github/workflows/ci-*.yml` | 7 *reusable workflow* (`workflow_call`) yang dipanggil oleh repo proyek aktif |

## Inisialisasi Repositori Proyek Kerja Baru

1. Salin `templates/AGENTS.md` ke root repositori proyek aktif.
2. Salin isi `templates/ai/` ke `.ai/`, `templates/docs/PRD.md` & `TECH_SPEC.md` ke `docs/`, dan `templates/docs/TASKS-FEAT-xx.md` ke `docs/tasks/TASKS-FEAT-01.md`.
3. Salin `templates/github/workflows/ai-orchestra-gate.yml` ke `.github/workflows/ai-orchestra-gate.yml` di repo proyek.
4. Bila `JanggerID/AI-Orchestra` bersifat privat, tambahkan secret repositori `ORCHESTRA_TOKEN` (PAT *read-only*) di repo proyek.
5. Isi `test_command`, `audit_command`, `sast_command`, dan `visual_command` di `ai-orchestra-gate.yml` sesuai `.ai/STACK_CONTRACT.md`.

## Uji Otomatis Lokal (Repo Otak)

```bash
python3 -m pip install "PyYAML==6.0.2"
python3 -m unittest discover -s ci/tests -p "test_*.py" -v
for s in ci/scripts/check_*.py; do python3 "$s" --root .; done
```

## Tata Kelola Merge & Persetujuan Founder

- Setiap tugas dijalankan pada branch `role-xx/<TARGET_ID>` (1 target ID per PR) dan diajukan berstatus `DIAJUKAN`.
- Merge ke `main` hanya dilakukan oleh Founder setelah seluruh workflow `ci-*` hijau pada `Full Head SHA`, laporan `AUD-<GATE>-xxx.md` berstatus `LOLOS` (untuk PR spesialis), dan komentar persetujuan tepat terbit di PR:

```text
SETUJU PR #<n> | head: <branch> | sha: <40-hex>
```