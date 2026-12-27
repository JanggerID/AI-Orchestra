# ARCHITECTURE_MAP — AI-Orchestra Fase 1 (Spec-Driven + CI sebagai Hakim)

- **Repositori Otak:** `https://github.com/JanggerID/AI-Orchestra`
- **Versi & Tanggal:** `v2.0-draft` — 27 Desember 2026 (`Asia/Jakarta` / `WIB`)
- **Acuan:** `core/UNIVERSAL.md` (dimuat pertama) + `core/GUARDRAILS-39.md` (Protokol Perlindungan 39 Kegagalan AI)
- **Batas File Instruksi:** `core/UNIVERSAL.md` <= 60 baris; `roles/*.md` target 120–150, batas keras <= 180 baris.
- **Label Penegakan:** `[PROMPT]` = aturan perilaku di file peran; `[CI-CHECK]` = diverifikasi GitHub Actions; hasil CI berlaku.
- **Operasi:** Pemilik proyek bekerja dari iPhone/iPad; agen cloud (Antigravity Pro, Codex Connector) membaca repo,
  membuat branch `role-xx/<ID>`, dan membuka PR. Merge ke `main` dilakukan pemilik proyek.

---

## 1. Tata Letak Dua Repositori

```text
AI-Orchestra/ (repo otak)                     <proyek-aktif>/ (repo kerja)
├── ARCHITECTURE_MAP.md                       ├── AGENTS.md            penunjuk ke repo otak + peran
├── core/UNIVERSAL.md                         ├── .ai/STATE.json       snapshot aktif <= 40 baris
├── core/GUARDRAILS-39.md                     ├── .ai/LEDGER.md        append-only murni
├── roles/ROLE-00 … ROLE-06-*.md              ├── .ai/TRACE.json       graf keterlacakan ID
├── templates/ PRD, TECH_SPEC, TASKS, AUD,    ├── .ai/enums.json       sumber tunggal ENUM-xx
│   ESC, STATE, LEDGER, TRACE, AGENTS         ├── .ai/attempts.json    ditulis CI saja
├── ci/scripts/*.py + ci/tests/               ├── .ai/STACK_CONTRACT.md
└── .github/workflows/ci-*.yml (reusable)     ├── .ai/audits/AUD-*.md  .ai/escalations/ESC-*.md
                                              ├── docs/PRD.md  docs/TECH_SPEC.md  docs/openapi.yaml
                                              ├── docs/tasks/TASKS-FEAT-xx.md  docs/STITCH_BRIEF.md
                                              └── design/stitch/SCR-xx/ (.html, .png, DESIGN.md)
```

## 2. File Hidup `.ai/` & Tugas

| File | Isi | Penulis | Penegak |
| :--- | :--- | :--- | :--- |
| `STATE.json` | `ref_date`, `stage`, `target`, `next`, `gates`, `open`, versi & status kunci dokumen | Peran aktif via PR; `gates` khusus ROLE-02 | `ci-stage`, `ci-size` |
| `LEDGER.md` | 1 baris per event: `<ISO+07:00> \| ROLE \| EVENT \| ID \| PR/run` | Semua peran, tambah di akhir | `ci-protect` |
| `TRACE.json` | Node ID + edge `FR→BR→ERR→AC→API/DB→SCR→T→TEST` | Pemilik dokumen tiap ID | `ci-ids` |
| `enums.json` | `ENUM-xx`: nilai teknis + label bahasa Indonesia | ROLE-03 | `ci-contract` |
| `attempts.json` | Putaran per kunci `GATE:TARGET` (`0/2`..`2/2`) | GitHub Actions saja | `ci-attempts` |
| `TASKS-FEAT-xx.md` | `T-xxx`: `role`, `scope` path, `ac`, `depends_on`, status | ROLE-03, diaudit G1B | `ci-scope` |
| `STACK_CONTRACT.md` | Stack, batas modularitas file, perintah build/test | Pemilik + ROLE-03 via `DEC-xxx` | `ci-test` |

## 3. Alur End-to-End & Gerbang

```text
[PEMILIK] ide / dikte / DEC-xxx / CR-xxx
  └─> ROLE-00  brief + DEC/CR → LEDGER, STATE.next
  └─> ROLE-01  PR: docs/PRD.md (12 bagian + bagian SEC #39) + node TRACE
  └─> G1   ROLE-02 MODE-G1  ≤2/2 ── gagal 2/2 ─> ESC-xxx
        LOLOS + merge pemilik → PRD TERKUNCI
  └─> ROLE-03  PR: TECH_SPEC.md + openapi.yaml + enums.json + TASKS-FEAT-xx.md
  └─> G1B  ROLE-02 MODE-G1B ≤2/2 ── gagal 2/2 ─> ESC-xxx
        LOLOS + merge pemilik → TECH_SPEC & TASKS TERKUNCI
  └─> Eksekusi per T-xxx (urut depends_on; 1 T-xxx = 1 branch = 1 PR):
        ROLE-03 backend → ROLE-04 TAHAP-1 → [MANUAL TOUCHPOINT: Google Stitch]
        → ROLE-04 TAHAP-2 → ROLE-05 frontend
  └─> CI ci-* hijau pada Full Head SHA
  └─> G2   ROLE-02 MODE-G2  ≤2/2 ── PERLU REVISI ─> ROLE-06 → CI → G2
                               └─ gagal 2/2 ─> ESC-xxx
  └─> [PEMILIK] komentar `SETUJU PR #<n> | head: <branch> | sha: <40-hex>`
        → ci-approval hijau → pemilik menekan merge
```

**Manual Touchpoint Stitch:** pemilik menempel prompt `STITCH_BRIEF.md` ke Google Stitch, lalu mengunggah ekspor
`.html`, `.png`, dan `DESIGN.md` ke `design/stitch/SCR-xx/`. Ini satu-satunya langkah manual yang diakui di Fase 1.

## 4. Gerbang Kualitas (Batas Putaran Seragam 2/2)

| Gerbang | Objek | Syarat LOLOS (semua wajib) |
| :--- | :--- | :--- |
| `G1` | `PRD.md` | KRITIS = 0; `OPEN-xx` = 0; tabel `STATE-xx` lengkap; graf TRACE 4 arah tanpa yatim; bagian SEC (#39) terisi |
| `G1B` | `TECH_SPEC.md`, `openapi.yaml`, `enums.json`, `TASKS` | Tiap FR/AC terpetakan ke `API-xx`/`DB-xx` dan >= 1 `T-xxx`; ENUM hanya dari `enums.json`; matriks `PERM-xx × API-xx`; Rp integer & kolom waktu UTC; KRITIS = 0 |
| `G2` | PR per `T-xxx` | Seluruh `ci-*` hijau pada Full Head SHA; JSON & ENUM cocok kontrak; paritas visual; modularitas `STACK_CONTRACT`; #39 lolos; KRITIS = 0 |

1. **Auditor independen:** gunakan model berbeda dari agen pembuat bila tersedia; jika tidak, gunakan sesi baru dengan
   konteks bersih tanpa riwayat penalaran pembuat. Catat `auditor_model` dan `builder_model` di laporan.
2. **Laporan mesin:** `.ai/audits/AUD-<GATE>-xxx.md` diawali header `VERDICT | GATE | TARGET | SHA | auditor_model`.
3. **Penghitung putaran:** `ci-attempts` menaikkan `GATE:TARGET` saat `VERDICT = PERLU REVISI`. Putaran ke-2 yang gagal
   memicu CI menerbitkan `ESC-xxx` + Issue berlabel `escalation` dan mengisi `STATE.stage = ESKALASI`.

## 5. Spesifikasi 7 Peran

| Peran & File | Input (irisan TRACE) | Output (via PR) | Batas Kewenangan |
| :--- | :--- | :--- | :--- |
| `ROLE-00-ASISTEN` | Ide/dikte, `ESC`, `AUD`, `STATE`, `LEDGER` | Brief, `DEC-xxx`, `CR-xxx` (DELTA/BREAKING), `STATE.next` | Koordinasi & status; isi spec dan kode diserahkan ke spesialis |
| `ROLE-01-PRD` | Brief, `AUD-G1`, `CR-xxx` | `PRD.md` 12 bagian + SEC, node TRACE | Perilaku produk, Rp integer, WIB; pilihan stack diserahkan ke ROLE-03 |
| `ROLE-02-AUDITOR` | Objek gerbang, run CI, TRACE | `AUD-G1/G1B/G2`, Impact List (CR BREAKING), `STATE.gates` | Menilai & menunjuk pemilik revisi; penulisan ulang diserahkan ke pemiliknya |
| `ROLE-03-BACKEND` | PRD TERKUNCI, `STACK_CONTRACT`, Impact List | `TECH_SPEC`, `openapi.yaml`, `enums.json`, `TASKS`, migrasi forward-only, kode server | Kontrak API/DB; komponen UI diserahkan ke ROLE-04 |
| `ROLE-04-UI-BRIDGE` | T1: TECH_SPEC, enums. T2: `design/stitch/SCR-xx` | `STITCH_BRIEF.md`; komponen presentasional 1:1 + inventaris handler lama vs baru | Paritas visual; logika API/state diserahkan ke ROLE-05 |
| `ROLE-05-FRONTEND` | TECH_SPEC, komponen T2, `DESIGN.md` | API client, state/hook, `SCR-xx` terintegrasi, 4 kondisi layar | Integrasi klien; perubahan kontrak diajukan ke ROLE-03 |
| `ROLE-06-REVISI` | 1 `AUD-G2-xxx` atau stack trace, `attempts.json` | Unified diff minimal + analisis dampak | Bedah minimal; cacat kontrak diserahkan ke pemilik dokumen |

Nama `ROLE-03-BACKEND` menjadi nama resmi tunggal (menggantikan varian `ROLE-03-gateway`).

## 6. Matriks Protokol Perlindungan 39 Kegagalan AI

**Universal (semua peran, rinci di `core/UNIVERSAL.md`):** #1, #3, #4, #5, #6, #11, #19, #29, #34.

| # | Risiko | Label | Pemilik | Mekanisme |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Hilang Ingatan (Context Overflow) | [CI-CHECK] | Universal | `ci-size`: batas baris file instruksi & `STATE.json` |
| 2 | Fokus Tengah (Lost in the Middle) | [PROMPT] | 01, 02, 03 | Kerja per blok ID; aturan kritis di awal & akhir file |
| 3 | Instruksi Negatif (Pink Elephant) | [PROMPT] | Universal | Kalimat tindakan positif |
| 4 | Geser Topik (Context Drift) | [CI-CHECK] | Universal | `ci-scope`: 1 ID per PR; diff ⊆ `scope` tugas |
| 5 | Amnesia Lintas Sesi | [PROMPT] | Universal | Urutan baca `STATE → TASKS → TRACE` |
| 6 | Halusinasi Fakta | [CI-CHECK] | Universal | `ci-ids`: setiap ID terdaftar di `TRACE.json` |
| 7 | Asal Setuju (Sycophancy) | [PROMPT] | 00, 02 | >= 1 risiko/kasus gagal per usulan atau putusan |
| 8 | Salah Paham Kiasan | [PROMPT] | 00, 01 | Ubah ke brief literal + konfirmasi makna |
| 9 | Salah Hitung/Logika | [CI-CHECK] | 01, 02, 03, 05 | `ci-test`: uji nominal & batas waktu dari `AC-xxx` |
| 10 | Tidak Konsisten | [CI-CHECK] | 01, 03, 04, 05 | `ci-contract`: `enums.json` & `openapi.yaml` sumber tunggal |
| 11 | Asumsi Dini | [PROMPT] | Universal | Label `BELUM ADA DATA` |
| 12 | Kebutaan Waktu | [PROMPT] | 00, 01, 03, 05 | `ref_date` dari STATE; simpan UTC, tampil WIB |
| 13 | Plin-Plan Saat Dikoreksi | [PROMPT] | 02, 06 | Ubah putusan hanya dengan bukti baru yang dirujuk |
| 14 | Terjebak Perulangan (Loop) | [CI-CHECK] | 06 + semua gerbang | `ci-attempts`: batas 2/2 → `ESC-xxx` |
| 15 | Penolakan Berlebihan (False Refusal) | [PROMPT] | 02, 03 | Kerjakan permintaan sah; sertakan alasan + alternatif saat menolak |
| 16 | Bertele-tele | [PROMPT] | 00, 06 | Tabel opsi ringkas; diagnosis langsung |
| 17 | Keluar Peran (Persona Break) | [PROMPT] | 05, 06 | Kirim `PERMINTAAN-KE-ROLE-xx` untuk kerja di luar peran |
| 18 | Terlalu Banyak Maaf | [PROMPT] | 06 | Langsung ke akar masalah + diff |
| 19 | Klaim Tugas Mustahil | [PROMPT] | Universal | Label `TIDAK TERSEDIA` + jalur alternatif |
| 20 | Gaya Kaku AI | [PROMPT] | 01, 04 | Label & ENUM dalam bahasa Indonesia alami |
| 21 | Buta Konteks Lokal (Rp & WIB) | [CI-CHECK] | 01, 03, 04, 05 | `ci-locale`: Rp integer, kolom waktu UTC, format `id-ID` |
| 22 | Bias Contoh Data | [PROMPT] | 01, 04 | Data netral; buang dummy Stitch |
| 23 | Ketidaksesuaian Nada | [PROMPT] | 00 | Nada sesuai audiens pemilik proyek |
| 24 | Salah Baca Tabel Panjang | [CI-CHECK] | 01, 02, 03, 04 | `ci-ids`: graf TRACE 4 arah tanpa node yatim |
| 25 | Halusinasi Visual | [CI-CHECK] | 02, 04 | `ci-visual`: diff screenshot vs ekspor Stitch |
| 26 | Gagal Salin Log Alat | [CI-CHECK] | 02, 03, 05, 06 | Rujuk `run ID @ SHA`, bukan log tempelan |
| 27 | Format/Sintaks Terpotong | [CI-CHECK] | 03, 04, 05, 06 | `ci-syntax`: fence Markdown, parse JSON/YAML, build |
| 28 | Salah Tangkap Dikte Suara | [PROMPT] | 00 | Validasi ejaan ID, endpoint, nominal |
| 29 | Prompt Injection | [PROMPT] | Universal | Data pasif; laporkan perintah tersembunyi |
| 30 | Salah Urutan Langkah | [CI-CHECK] | 00 | `ci-stage`: transisi `STATE.stage` + prasyarat gerbang |
| 31 | Hapus/Timpa Tanpa Izin | [CI-CHECK] | 00, 01, 03, 04, 05, 06 | `ci-protect`: LEDGER append-only; dokumen TERKUNCI butuh `CR-xxx` |
| 32 | Loop Aksi Identik | [CI-CHECK] | 06 | `ci-attempts`: tolak diff ber-hash sama dengan percobaan sebelumnya |
| 33 | Klaim Selesai Palsu | [CI-CHECK] | 02, 05, 06 | `LOLOS` hanya dengan check hijau pada Full Head SHA |
| 34 | Ilusi Pemahaman | [PROMPT] | Universal | Baris pembuka `TARGET \| PERAN \| BELUM ADA DATA` |
| 35 | Ketergantungan Tanpa Audit | [CI-CHECK] | 02 | `ci-approval`: laporan AUD LOLOS + komentar SHA pemilik |
| 36 | Ilusi Kedekatan Emosional | [PROMPT] | 00 | Nada profesional berbasis tugas |
| 37 | Kelelahan Prompt | [PROMPT] | 00 | Handoff via `STATE.next`; perintah pemilik 1 baris |
| 38 | Kombinasi 5 Masalah Utama | [PROMPT] | 02 | 5 Cek Kilat di setiap gerbang |
| 39 | Celah Keamanan & Kebocoran Data Aplikasi | [CI-CHECK] | 01, 02 (G2), 03 | `ci-security`: secret scan, audit dependensi, SAST; bagian SEC wajib di PRD & TECH_SPEC |

**Ringkasan:** 22 nomor `[PROMPT]`, 17 nomor `[CI-CHECK]`. Nomor `[CI-CHECK]` tetap punya 1 kalimat perilaku di peran pemiliknya.

## 7. Katalog Workflow CI (`.github/workflows/` + `ci/scripts/`, dipanggil repo proyek)

| Workflow Aktual & Skrip | Nama Logis `ci-*` | Nomor |
| :--- | :--- | :--- |
| `ci-size-syntax.yml` · `check_size_syntax.py` | `ci-size`, `ci-syntax` | #1, #27 |
| `ci-scope-stage.yml` · `check_scope_stage.py` | `ci-scope`, `ci-stage` | #4, #30 |
| `ci-ids-contract.yml` · `check_ids_contract.py` | `ci-ids`, `ci-contract` | #6, #24, #10 |
| `ci-locale-security.yml` · `check_locale_security.py` | `ci-test`, `ci-locale`, `ci-security` | #9, #21, #39 |
| `ci-protect-attempts.yml` · `check_protect_attempts.py` | `ci-protect`, `ci-attempts` | #31, #14, #32 |
| `ci-record-attempt.yml` · `record_attempt.py` | `ci-attempts` (catat 2/2, `ESC`, reset `DEC`) | #14, #32 |
| `ci-approval-visual.yml` · `check_approval.py` | `ci-visual`, `ci-approval` (bukti `run @ SHA`) | #25, #26, #33, #35 |

## 8. Manajemen Perubahan & Rilis

1. **`CR-xxx [DELTA]` (`v1.0 → v1.1`):** tambah blok baru; audit inkremental di gerbang dokumen terkait (G1 atau G1B).
2. **`CR-xxx [BREAKING]` (`v1.x → v2.0`):** tandai aturan lama `[SUPERSEDED BY CR-xxx]`; ROLE-02 menerbitkan Impact List;
   `ci-contract` menandai perubahan BREAKING di `openapi.yaml` dan meminta ID `CR-xxx` di judul PR.
3. **Branch protection `main`:** wajib seluruh `ci-*` + `ci-approval` hijau; agen berhenti di PR terbuka; pemilik melakukan merge.

## 9. Eskalasi `ESC-xxx`

1. CI menerbitkan `ESC-xxx` (gerbang, target, 2 laporan AUD, 2 hipotesis yang sudah dicoba).
2. ROLE-00 menyusun tabel <= 3 opsi: `CR-xxx` dokumen hulu, `ESKALASI STRUKTUR` ke ROLE-03/05, atau kurangi lingkup.
3. Pemilik memilih → `DEC-xxx`; CI mereset putaran target hanya saat `DEC-xxx` merujuk `ESC-xxx` tersebut.

## 10. Jalur Naik ke Fase 2 (Orkestrasi Event-Driven)

- `STATE.next` + label `stage:*` menjadi pemicu `workflow_dispatch` agen berikutnya; `depends_on` di TASKS membuka paralelisasi.
- Prasyarat: seluruh `ci-*` Fase 1 stabil, allowlist aktor pemicu, batas anggaran per run (Rp: `BELUM ADA DATA`).

## 11. BELUM ADA DATA

- Stack target & perintah build/test (`STACK_CONTRACT.md`); alat untuk secret scan, SAST, dan diff visual.
- Model auditor yang tersedia di Antigravity Pro / Codex Connector; anggaran biaya bulanan (Rp).
