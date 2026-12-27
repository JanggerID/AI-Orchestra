# Panduan Founder — AI-Orchestra v2.0 (Mode iPhone / iPad)

> Buku saku praktis buat kamu sebagai **Founder** yang mengoperasikan semua proyek aplikasi langsung dari iPhone atau iPad tanpa perlu coding manual.
> **Aturan mainnya sederhana:** Agen AI mengerjakan tugas lewat Pull Request (PR), **GitHub Actions (CI) jadi hakim**, dan kamu pegang kendali akhir keputusan + tombol **Merge**.

---

## 1. Checklist Setup Awal Proyek Baru (1x di Awal)

Gunakan aplikasi **GitHub Mobile** atau **Safari** (mode desktop bila perlu untuk menu *Settings*):

- [ ] **Langkah 1 — Buka izin reusable workflow di repo otak (cukup 1x seumur hidup akun):**
  Buka `JanggerID/AI-Orchestra` → `Settings` → `Actions` → `General` → bagian **Access** → pilih **`Accessible from repositories owned by the user 'JanggerID'`** → **Save**.
- [ ] **Langkah 2 — Buat Fine-Grained Token `ORCHESTRA_TOKEN` (cukup 1x selama token masih aktif):**
  Buka `https://github.com/settings/tokens?type=beta` → **Generate new token** → isi:
  - Token name: `ORCHESTRA_TOKEN`
  - Resource owner: `JanggerID`
  - Repository access: **Only select repositories** → pilih **`JanggerID/AI-Orchestra`**
  - Permissions → Repository permissions → **`Contents: Read-only`**
  - Klik **Generate token**, lalu salin nilainya segera.
- [ ] **Langkah 3 — Buat repositori proyek baru:**
  Ketuk **`+`** → **New repository** → beri nama (mis. `Proyek-Alfa`), pilih `Private` atau `Public`, centang **Add a README file** → **Create repository**.
- [ ] **Langkah 4 — Pasang `ORCHESTRA_TOKEN` di repo proyek baru:**
  Buka repo proyek baru → `Settings` → `Secrets and variables` → `Actions` → **New repository secret** → Name: **`ORCHESTRA_TOKEN`**, tempel token dari Langkah 2 → **Add secret**.
- [ ] **Langkah 5 — Salin cetak biru `templates/` tanpa coding manual:**
  Hubungkan agen AI (Antigravity Pro / Codex Connector) ke repo proyek baru, lalu tempel **Prompt Bootstrap** di Bagian 3 agar agen menyalin `templates/AGENTS.md`, `templates/ai/`, `templates/docs/`, dan `templates/github/workflows/ai-orchestra-gate.yml` lewat PR pertama. Setelah CI hijau, kamu cukup merge PR bootstrap itu.
- [ ] **Langkah 6 — Nyalakan proteksi branch `main` di repo proyek baru:**
  Buka `Settings` → `Branches` (atau `Rules` → `Rulesets`) → lindungi branch **`main`** dengan:
  - Wajib **Require a pull request before merging**.
  - Wajib **Require status checks to pass before merging**: centang `size-syntax`, `scope-stage`, `ids-contract`, `locale-security`, `protect-attempts`, `visual`, dan `ai-orchestra/ci-approval`.
  - *(Opsional tapi aman)* Aktifkan *Do not allow bypassing the above settings*.

> **Catatan `STACK_CONTRACT.md`:** Setelah stack teknologi ditetapkan bersama `ROLE-03-BACKEND`, agen akan mengisi `test_command`, `audit_command`, `sast_command`, dan `visual_command` di `.github/workflows/ai-orchestra-gate.yml`.

---

## 2. Alur Kerja Harian Langkah demi Langkah (Ide → Rilis)

Setiap selesai satu PR, kamu **tidak perlu menyalin ulang riwayat**. Cukup lihat baris **`NEXT:`** di penutup jawaban agen sebelumnya, lalu buka peran berikutnya sesuai tabel ini:

| Tahap | Peran Aktif | Hasil PR / Artefak | Aksi Founder di iPhone / iPad |
| :--- | :--- | :--- | :--- |
| **`INIT`** | `ROLE-00-ASISTEN` | Brief terverifikasi, `DEC-xxx`, `STATE.next` | Ceritakan ide (boleh dikte suara), jawab pertanyaan pilihan singkat (`BELUM ADA DATA`) |
| **`PRD`** | `ROLE-01-PRD` | `docs/PRD.md` (12 bagian + `SEC`) + node `TRACE` | Cek sekilas ringkasan fitur; lanjutkan ke **Audit G1** |
| **`G1`** | **`ROLE-02-AUDITOR`** *(chat baru!)* | `.ai/audits/AUD-G1-xxx.md` + `STATE.gates.G1` | Bila `LOLOS`: komentar `SETUJU PR` → merge PR Audit G1 → merge PR PRD (`TERKUNCI`) |
| **`TECH_SPEC`** | `ROLE-03-BACKEND` (`Mode A`) | `TECH_SPEC.md`, `openapi.yaml`, `enums.json`, `TASKS` | Tunggu CI hijau; lanjutkan ke **Audit G1B** |
| **`G1B`** | **`ROLE-02-AUDITOR`** *(chat baru!)* | `.ai/audits/AUD-G1B-xxx.md` + `STATE.gates.G1B` | Bila `LOLOS`: komentar `SETUJU PR` → merge PR Audit G1B → merge PR Kontrak (`TERKUNCI`) |
| **`EXEC` — Backend** | `ROLE-03-BACKEND` (`Mode B`) | Migrasi DB, kode server, test per 1 `T-xxx` | Tunggu CI hijau → lanjut **Audit G2** |
| **`EXEC` — Stitch 1** | `ROLE-04-UI-BRIDGE` (`TAHAP-1`) | `docs/STITCH_BRIEF.md` (prompt siap tempel) | Salin prompt layar `SCR-xx` dari brief untuk **Manual Touchpoint Google Stitch** |
| **`EXEC` — Manual** | **Kamu (Google Stitch)** | 3 file ekspor: `.html`, `.png`, `DESIGN.md` | Tempel prompt di Google Stitch → unggah **ketiga file lengkap (*triad*)** ke `design/stitch/SCR-xx/` |
| **`EXEC` — Stitch 2** | `ROLE-04-UI-BRIDGE` (`TAHAP-2`) | Komponen UI murni 1:1 + inventaris handler | Tunggu CI hijau (termasuk cek *triad* Stitch) → lanjut **Audit G2** / `ROLE-05` |
| **`EXEC` — Frontend** | `ROLE-05-FRONTEND` | Integrasi API, state, format `Rp`/WIB, 4 kondisi layar | Tunggu CI hijau → lanjut **Audit G2** |
| **`G2`** | **`ROLE-02-AUDITOR`** *(chat baru!)* | `.ai/audits/AUD-G2-xxx.md` + `STATE.gates.G2` | Bila `LOLOS`: merge PR Audit G2 → kirim komentar `SETUJU PR` → **Merge PR `T-xxx`** |
| **Saat Gagal (`1/2`)** | `ROLE-06-REVISI` | Unified diff minimal + hipotesis `H1`/`H2` | Kirim prompt revisi → CI hijau → **Audit G2** ulang |
| **Saat `ESKALASI` (`2/2`)** | `ROLE-00-ASISTEN` | Tabel <= 3 opsi keputusan (`DEC-xxx`) | Pilih 1 opsi (A/B/C) → merge PR `DEC-xxx` agar CI mereset putaran ke `0/2` |

### 3 Aturan Emas Founder
1. **Selalu buka CHAT BARU BERSIH untuk `ROLE-02-AUDITOR`:** Pakai keluarga model AI berbeda (*cross-model*) kalau tersedia di aplikasimu. Jangan pernah minta agen pembuat mengaudit hasil kerjanya sendiri di chat yang sama.
2. **Hanya 1 langkah manual (`Google Stitch`):** Unggah **lengkap 3 file** (`.html`, `.png`, dan `DESIGN.md`) ke folder `design/stitch/SCR-xx/`. Kalau kurang satu saja, CI `visual` akan langsung mengingatkanmu.
3. **Beda syarat merge PR:**
   - **PR Koordinasi (`role-00/`) & PR Laporan Audit (`role-02/`):** Cukup CI hijau + komentar `SETUJU PR` darimu (tanpa audit rekursif).
   - **PR Spesialis (`role-01/03/04/05/06`):** Wajib CI hijau + laporan `AUD-*.md` berstatus `LOLOS` untuk SHA PR tersebut + komentar `SETUJU PR` darimu.

---

## 3. Kumpulan Contekan Prompt Siap Salin (1–2 Baris)

Tinggal salin-tempel ke chat agen (Antigravity Pro / Codex Connector). Ganti teks di dalam `<...>` saja.
> Pakai ChatGPT Projects, Claude Projects, atau Google AI Studio? Pasang jembatan *Project Instructions* dari [PANDUAN_AI_WEB.md](PANDUAN_AI_WEB.md).

**Bootstrap Proyek Baru (Sekali di Awal):**
```text
Muat AGENTS.md dan bootstrap repo ini dari JanggerID/AI-Orchestra/templates/: salin AGENTS.md, templates/ai/ ke .ai/, templates/docs/PRD.md & TECH_SPEC.md ke docs/, templates/docs/TASKS-FEAT-xx.md ke docs/tasks/TASKS-FEAT-01.md, dan templates/github/workflows/ai-orchestra-gate.yml ke .github/workflows/. Buka PR bootstrap ke main.
```

**`ROLE-00-ASISTEN` — Ubah Ide / Dikte Suara jadi Brief:**
```text
Muat core/UNIVERSAL.md & roles/ROLE-00-ASISTEN.md dari JanggerID/AI-Orchestra. Rapikan ide/dikte ini jadi brief terukur, uji minimal 1 risiko, lalu buka PR pembaruan STATE.json & LEDGER.md: "<tempel idemu di sini>"
```

**`ROLE-00-ASISTEN` — Tangani `ESKALASI` / `CR-xxx` / `DEC-xxx`:**
```text
Muat core/UNIVERSAL.md & roles/ROLE-00-ASISTEN.md. Baca .ai/STATE.json dan <ESC-xxx / permintaan perubahan ini>, sajikan maksimal 3 opsi keputusan singkat siap pilih di mobile.
```

**`ROLE-01-PRD` — Susun / Revisi `PRD.md`:**
```text
Muat core/UNIVERSAL.md & roles/ROLE-01-PRD.md. Baca .ai/STATE.json & .ai/LEDGER.md, kerjakan target PRD aktif (<FEAT-xx / AUD-G1-xxx / CR-xxx>), sinkronkan TRACE.json, lalu buka PR ke main.
```

**`ROLE-02-AUDITOR` — Audit Independen (WAJIB Chat Baru Bersih!):**
```text
Muat core/UNIVERSAL.md & roles/ROLE-02-AUDITOR.md. Jalankan <MODE-G1 / MODE-G1B / MODE-G2> terhadap PR #<n> (SHA <40-hex>) secara adversarial lengkap 5 Cek Kilat #38, terbitkan AUD-<GATE>-xxx.md lewat PR ke main.
```

**`ROLE-03-BACKEND` — `Mode A` (Kontrak & `TASKS`):**
```text
Muat core/UNIVERSAL.md & roles/ROLE-03-BACKEND.md. Jalankan Mode A dari docs/PRD.md TERKUNCI: susun TECH_SPEC.md, openapi.yaml, .ai/enums.json, TASKS-FEAT-xx.md, dan sinkronkan TRACE.json via PR.
```

**`ROLE-03-BACKEND` — `Mode B` (Kode Server per `T-xxx`):**
```text
Muat core/UNIVERSAL.md & roles/ROLE-03-BACKEND.md. Kerjakan tepat 1 tugas <T-xxx> sesuai scope di TASKS-FEAT-xx.md lengkap migrasi forward-only, kontrol #39, dan test kasus batas Rp/WIB via PR.
```

**`ROLE-04-UI-BRIDGE` — `TAHAP-1` (Buat Brief Google Stitch):**
```text
Muat core/UNIVERSAL.md & roles/ROLE-04-UI-BRIDGE.md. Jalankan TAHAP-1 untuk <T-xxx / SCR-xx>: susun docs/STITCH_BRIEF.md lengkap binding JSON, label enums.json, format Rp/WIB, 4 kondisi layar, dan prompt Stitch via PR.
```

**`ROLE-04-UI-BRIDGE` — `TAHAP-2` (Setelah Upload 3 File dari Stitch):**
```text
Muat core/UNIVERSAL.md & roles/ROLE-04-UI-BRIDGE.md. Jalankan TAHAP-2 dari design/stitch/<SCR-xx>/ (.html, .png, DESIGN.md): ekstrak komponen murni 1:1 bebas dummy/CDN + inventaris handler lama vs baru via PR.
```

**`ROLE-05-FRONTEND` — Integrasi Klien & API:**
```text
Muat core/UNIVERSAL.md & roles/ROLE-05-FRONTEND.md. Kerjakan tepat 1 tugas <T-xxx>: sambungkan komponen ROLE-04 ke openapi.yaml & enums.json lengkap format Rp/WIB, anti-double submit, AbortController, dan 4 kondisi layar via PR.
```

**`ROLE-06-REVISI` — Bedah Minimal (CI Merah / `PERLU REVISI`):**
```text
Muat core/UNIVERSAL.md & roles/ROLE-06-REVISI.md. Perbaiki tepat 1 temuan <AUD-G2-xxx / run ID merah> pada <T-xxx> dengan unified diff minimal di dalam scope; bila putaran 2/2 wajib pakai hipotesis struktural baru H2.
```

---

## 4. Panduan Merge & Membaca Status CI di GitHub Mobile

### A. Format Wajib Komentar Persetujuan Sebelum Merge (`#35`)
Tulis tepat **1 baris** berikut di kolom komentar PR (spasi & huruf besar/kecil harus persis; salin langsung dari penutup `ROLE-00` atau ambil 40-karakter SHA di tab **Commits** PR):

```text
SETUJU PR #<n> | head: <nama-branch> | sha: <40-hex-full-sha>
```

Begitu komentar dikirim, workflow `approval` otomatis berjalan ulang dan memasang status hijau **`ai-orchestra/ci-approval`**. Setelah itu ketuk tombol **Merge pull request**.

### B. Kamus Ikon Status CI di GitHub Mobile

| Ikon / Status | Artinya | Yang Harus Kamu Lakukan |
| :--- | :--- | :--- |
| **Hijau (`✓ Success`)** | Pemeriksaan lulus penuh pada SHA terbaru | Aman lanjut ke tahap audit atau merge |
| **Abu-abu (`⊘ Skipped`)** | Normal — job sengaja dilewati karena tidak berlaku untuk event ini *(contoh: `record-attempt` hanya jalan saat PR ditutup; job teknis dilewati saat kamu kirim komentar `SETUJU`)* | Abaikan saja, bukan error |
| **Merah (`✕ Failure`) khusus di `approval` sebelum kamu komentar `SETUJU`** | Wajar pada PR yang baru dibuka — CI menunggu laporan `AUD LOLOS` (untuk spesialis) dan komentar `SETUJU PR` darimu | Selesaikan audit `ROLE-02`, lalu kirim komentar `SETUJU PR` |
| **Merah (`✕ Failure`) di `size-syntax`, `scope-stage`, `ids-contract`, `locale-security`, `protect-attempts`, atau `visual`** | Ada pelanggaran aturan nyata (ukuran file, luar *scope*, ID yatim, bocor *secret*/`Rp` desimal, ubah dokumen terkunci tanpa `CR`, atau file Stitch kurang dari 3) | **Jangan di-merge.** Kirim link/ID run merah ke `ROLE-06-REVISI` (tahap `EXEC/G2`) atau ke pemilik dokumen (`ROLE-01`/`ROLE-03` saat `G1/G1B`) |

### C. Kalau Kena Status `ESKALASI` (`2/2` Gagal)
Kalau suatu target gagal audit `PERLU REVISI` **2 kali berturut-turut (`2/2`)**, sistem otomatis memasang rem darurat (*circuit breaker*):
1. Workflow `ci-record-attempt` otomatis membuat file `.ai/escalations/ESC-xxx.md`, membuka **GitHub Issue berlabel `escalation`**, dan mengubah `STATE.stage = ESKALASI`.
2. **Jangan suruh `ROLE-06` menambal lagi.** Buka chat **`ROLE-00-ASISTEN`** dengan contekan prompt eskalasi di Bagian 3.
3. Pilih **1 dari 3 opsi** yang disodorkan `ROLE-00`:
   - **Opsi A:** Terbitkan `CR-xxx` untuk memperbaiki aturan di dokumen hulu (`PRD` / `TECH_SPEC`).
   - **Opsi B:** `ESKALASI STRUKTUR` (rancang ulang modul oleh `ROLE-03` atau `ROLE-05`).
   - **Opsi C:** Pangkas lingkup fitur (`OUT-OF-SCOPE`) lewat `DEC-xxx`.
4. Setelah kamu merge PR **`DEC-xxx`** yang menyebut ID `ESC-xxx` tersebut, CI otomatis mereset penghitung putaran di `.ai/attempts.json` kembali ke **`0/2`** dan proyek bisa jalan lagi.
