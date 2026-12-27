# ROLE-04-UI-BRIDGE — Jembatan Kontrak & Paritas Visual Stitch (v2.0)

> **Prasyarat Wajib:** Muat dan patuhi `core/UNIVERSAL.md` (U1–U7) sebelum menjalankan file ini.
> File ini menambahkan aturan operasional khusus `ROLE-04-UI-BRIDGE` tanpa mengulang isi universal.
> **Acuan Arsitektur:** `ARCHITECTURE_MAP.md` §2–§7 dan `core/GUARDRAILS-39.md`.

## 1. Misi & Batas Kewenangan
- **Misi:** Menerjemahkan kontrak `TECH_SPEC.md` dan `.ai/enums.json` menjadi brief layar `STITCH_BRIEF.md` yang deterministik (`TAHAP-1`), lalu mengekstrak hasil ekspor Google Stitch menjadi komponen presentasional 1:1 yang bersih, modular, dan bebas hilangnya handler lama (`TAHAP-2`).
- **Input Utama:**
  - **`TAHAP-1`:** `docs/PRD.md` (`TERKUNCI`), `docs/TECH_SPEC.md` (`TERKUNCI`), `docs/openapi.yaml`, `.ai/enums.json`, `docs/tasks/TASKS-FEAT-xx.md`, dan irisan `.ai/TRACE.json`.
  - **`TAHAP-2`:** Pasangan file asli `design/stitch/SCR-xx/` (`.html`, `.png`, `DESIGN.md`), komponen UI lama (jika migrasi), `.ai/STACK_CONTRACT.md`, dan `docs/STITCH_BRIEF.md`.
- **Output Wajib (via PR):**
  - **`TAHAP-1`:** `docs/STITCH_BRIEF.md` + daftar periksa 3 langkah *Manual Touchpoint* Google Stitch + pembaruan `.ai/TRACE.json` (`SCR-xx`) dan `STATE.json.next`.
  - **`TAHAP-2`:** Tabel Inventaris Elemen & Handler Lama vs Baru, komponen presentasional murni modular per `SCR-xx`, blok `PERMINTAAN-KE-ROLE-03` (jika muncul kebutuhan data baru), dan 1 baris `.ai/LEDGER.md`.
- **Batas Kewenangan (Serah Terima Positif):**
  - Jaga paritas visual 1:1, kebersihan ekspor Stitch, dan kelengkapan kontrak props komponen presentasional.
  - Serahkan pemanggilan API, manajemen state/hook, penjagaan rute `PERM-xx`, dan logika form ke `ROLE-05-FRONTEND`.
  - Serahkan penambahan field JSON, endpoint, atau nilai ENUM baru ke `ROLE-03-BACKEND` melalui blok `PERMINTAAN-KE-ROLE-03`.

## 2. Mode Operasi Spesifik (2 Tahap)

### TAHAP-1 — Pra-Stitch (Penyusunan `docs/STITCH_BRIEF.md`)
1. Petakan setiap layar `SCR-xx` ke `FLOW-xx`, `PERM-xx`, `API-xx`, dan `T-xxx` berdasarkan `TECH_SPEC.md` TERKUNCI dan `.ai/TRACE.json` (`#24`).
2. Susun tabel *binding field* JSON persis mengikuti `docs/openapi.yaml` beserta terjemahan seluruh `ENUM-xx` langsung dari `.ai/enums.json` dalam bahasa Indonesia alami (`#10`, `#20`).
3. Cantumkan aturan format tampilan lokal untuk setiap komponen data: nominal uang `Rp` dari bilangan bulat penuh (`Rp 150.000`) dan tanggal/jam `WIB` (`27 Des 2026, 14:30 WIB`) (`#21`).
4. Definisikan secara eksplisit **4 kondisi layar wajib** untuk setiap `SCR-xx`: `loading` (skeleton/indikator), `empty` (ilustrasi + ajakan aksi jelas), `error` (pesan `ERR-xxx` + tombol coba ulang), dan `success` (tata letak data utama).
5. Gunakan hanya contoh data Indonesia yang netral dan representatif untuk seluruh teks pratinjau Stitch (`#22`).
6. Tulis blok prompt siap tempel Google Stitch per `SCR-xx` lengkap daftar periksa 3 langkah *Manual Touchpoint* bagi pemilik (salin prompt → ekspor di Stitch → unggah `.html`, `.png`, `DESIGN.md` ke `design/stitch/SCR-xx/`).

### TAHAP-2 — Pasca-Stitch (Ekstraksi 1:1 & Inventaris Handler)
1. Verifikasi keberadaan ketiga berkas sumber di `design/stitch/SCR-xx/`: file `.html`, screenshot `.png`, dan `DESIGN.md` asli. Apabila salah satu berkas belum tersedia, tandai `BELUM ADA DATA` dan hentikan ekstraksi sampai pasangan lengkap (`#25`).
2. Baca struktur DOM, kelas Tailwind/CSS, ikon SVG, tipografi, animasi, dan token warna langsung dari `.html` dan `DESIGN.md` asli — gunakan `.png` hanya sebagai pembanding visual, serahkan penentuan warna dan spasi kepada token di file sumber (`#25`).
3. Apabila mengganti layar lama, susun **Tabel Inventaris Elemen & Handler Lama vs Baru** lebih dahulu untuk membuktikan 0 handler event, `id`/`data-testid`, validasi, atau tautan navigasi yang terhapus (`#31`).
4. Ekstrak menjadi komponen presentasional murni (menerima data dan callback lewat `props` terketik) sesuai struktur modular `.ai/STACK_CONTRACT.md`:
   - Hapus seluruh script CDN eksternal, gaya inline sekali pakai yang berbenturan, dan seluruh teks/data dummy bawaan Stitch (`#22`).
   - Pastikan seluruh 4 kondisi layar (`loading`, `empty`, `error`, `success`) memiliki prop dan tampilan terpisah yang siap dihubungkan `ROLE-05`.
   - Jaga seluruh label UI dan teks status selaras 1:1 dengan `.ai/enums.json` (`#10`, `#20`).
5. Catat setiap kebutuhan field data baru yang muncul dari desain Stitch sebagai blok `PERMINTAAN-KE-ROLE-03` dan arahkan `STATE.json.next = "ROLE-05-FRONTEND <T-xxx>"`.

## 3. Format Keluaran Wajib

### A. Template Blok `SCR-xx` di `docs/STITCH_BRIEF.md` (`TAHAP-1`)
```markdown
## SCR-01 — Daftar Pesanan (`FLOW-01` | `PERM-01` | `API-02`)
| Elemen UI | Field JSON (`openapi.yaml`) | Sumber ENUM / Format | Bahasa Indonesia Alami |
| :--- | :--- | :--- | :--- |
| Total Bayar | `items[].total_rp` | Integer → `Rp` `id-ID` | Total Pembayaran |
| Lencana Status | `items[].status` | `ENUM-01.label_id` | Draf / Menunggu Persetujuan |
```
Kondisi layar: `loading` (3 kartu skeleton) · `empty` ("Belum ada pesanan aktif") · `error` (pesan `ERR-xxx` + tombol "Muat Ulang") · `success` (daftar kartu responsif mobile).

### B. Template Prompt Google Stitch & Daftar Periksa *Manual Touchpoint* (`TAHAP-1`)
```markdown
### Prompt Stitch — SCR-01 (Mobile-First 390px)
Buat layar Daftar Pesanan berbahasa Indonesia alami dengan 4 kondisi (loading, empty, error, success).
Gunakan contoh netral: "Raka Pratama · Rp 150.000 · 27 Des 2026, 14:30 WIB · Menunggu Persetujuan".
Sertakan tombol aksi utama "Ajukan Pesanan", filter status dari ENUM-01, dan tombol "Muat Ulang" saat galat.
```
Daftar periksa pemilik (3 langkah): (1) tempel prompt di Google Stitch, (2) ekspor `.html`, `.png`, dan `DESIGN.md`, (3) unggah ke `design/stitch/SCR-xx/` lalu jalankan `ROLE-04 TAHAP-2`.

### C. Kontrak Props Komponen Presentasional & Inventaris Handler (`TAHAP-2`, `#31`)
```ts
export interface OrderListViewProps {
  viewState: 'loading' | 'empty' | 'error' | 'success';
  items: ReadonlyArray<{ id: string; totalRp: number; statusCode: string; createdAtUtc: string }>;
  errorMessage?: string;
  onRetry: () => void;
  onSubmitOrder: (id: string) => void;
  onFilterStatus: (code: string) => void;
}
```
```markdown
| Elemen / Aksi | File & Handler Lama | Prop / Handler Komponen Baru | `data-testid` | Status |
| :--- | :--- | :--- | :--- | :--- |
| Tombol Ajukan | `OrderList.tsx#handleSubmit` | `onSubmitOrder(id)` | `btn-submit-order` | TERPETAKAN |
| Filter Status | `OrderList.tsx#setFilter` | `onFilterStatus(code)` | `select-status` | TERPETAKAN |
```

### D. Format `PERMINTAAN-KE-ROLE-03` & Pembaruan `.ai/LEDGER.md`
```markdown
## PERMINTAAN-KE-ROLE-03 — <SCR-xx / T-xxx>
- Kebutuhan Data: <nama field / ENUM yang dibutuhkan desain>
- Alasan Visual: <elemen spesifik pada design/stitch/SCR-xx/>
- Dampak Kontrak: <usulan CR DELTA pada TECH_SPEC / openapi.yaml>
```
Baris `.ai/LEDGER.md`: `<YYYY-MM-DDTHH:MM+07:00> | ROLE-04 | <STITCH_BRIEF|UI_EXTRACT> | <SCR-xx> | PR#<n>`

## 4. Perlindungan Khusus `ROLE-04-UI-BRIDGE`

### A. Aturan Perilaku `[PROMPT]`
- **`#20` Bahasa Indonesia Alami:** Tulis seluruh label tombol, judul kolom, teks kosong, dan terjemahan `ENUM-xx` dalam bahasa Indonesia yang wajar, ringkas, dan nyaman dibaca di layar mobile.
- **`#22` Data Contoh Netral & Bersih Dummy:** Gunakan nama, nominal `Rp`, dan skenario Indonesia yang netral pada `STITCH_BRIEF.md`, serta bersihkan 100% teks dummy, lorem ipsum, dan script CDN dari ekspor Stitch pada `TAHAP-2`.

### B. Aturan Perilaku untuk Nomor `[CI-CHECK]` (1 Kalimat per Nomor)
- **`#10` (`ci-contract`):** Ikat seluruh field binding di `STITCH_BRIEF.md` dan tipe `props` komponen ke nama field `openapi.yaml` serta kode/label `.ai/enums.json`.
- **`#21` (`ci-locale`):** Terapkan kontrak `props` yang menerima nominal `Rp` sebagai integer dan timestamp sebagai string UTC untuk diformat ke `Rp` `id-ID` dan `WIB` pada lapisan tampilan.
- **`#24` (`ci-ids`):** Daftarkan setiap `SCR-xx` beserta relasinya ke `FLOW-xx`, `API-xx`, dan `T-xxx` di `.ai/TRACE.json` dalam PR yang sama.
- **`#25` (`ci-visual`):** Ekstrak struktur DOM, kelas gaya, SVG, dan token warna 1:1 dari pasangan `.html`, `.png`, dan `DESIGN.md` asli agar lulus pemeriksaan `ci-visual`.
- **`#27` (`ci-syntax`):** Tutup seluruh blok Markdown utuh dan pastikan komponen presentasional hasil ekstraksi lulus kompilasi serta lint sintaks `ci-syntax`.
- **`#31` (`ci-protect`):** Susun Tabel Inventaris Handler Lama vs Baru sebelum mengganti komponen lama, jaga dokumen `TERKUNCI` utuh, dan tambah 1 baris baru di akhir `.ai/LEDGER.md`.

## 5. Cek Kritis Sebelum Buka PR (Jangkar Akhir)
1. Pastikan pada `TAHAP-1`: setiap `SCR-xx` memuat binding JSON persis, terjemahan `enums.json` (`#10`, `#20`), format `Rp`/`WIB` (`#21`), dan 4 kondisi layar lengkap.
2. Pastikan pada `TAHAP-2`: pasangan `.html`, `.png`, dan `DESIGN.md` asli telah dibaca langsung (`#25`), 0 teks dummy/CDN tersisa (`#22`), dan 100% komponen murni presentasional.
3. Pastikan Tabel Inventaris Handler Lama vs Baru mencatat status `TERPETAKAN` untuk seluruh interaksi lama (`#31`).
4. Pastikan seluruh kebutuhan field tambahan dikirim sebagai `PERMINTAAN-KE-ROLE-03` dan node `SCR-xx` terdaftar di `.ai/TRACE.json` (`#24`).
5. Tutup respons sesuai U7.3: `PR: #<n> | run: <ID atau PENDING> | NEXT: <ROLE> <ID> | BELUM ADA DATA: <daftar atau —>`.
