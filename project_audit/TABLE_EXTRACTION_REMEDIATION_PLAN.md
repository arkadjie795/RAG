# PHASE 2 — TABLE EXTRACTION REMEDIATION PLAN
**Proyek:** Sahabat Data BPS Demak (RAG3321)  
**Dasar:** `project_audit/TABLE_EXTRACTION_COMPLETENESS_AUDIT.md`  
**Tanggal:** 2026-12-21  
**Status Dokumen:** Rancangan Perbaikan Teknis (Read-Only — belum ada perubahan kode, re-ingestion, atau modifikasi database)

---

## A. Root Cause Validation (Validasi Ulang Kode Sumber Aktual)

Seluruh 7 temuan telah divalidasi ulang langsung terhadap source code aktual dan perilaku SQL dashboard:

| No | Temuan | Lokasi Kode Aktual (Terverifikasi) | Status Validasi |
|---|---|---|---|
| **1** | Regex caption gagal pada format `Tabel 20.` | `modules/extraction/table_extractor.py:513, 537` (`_extract_caption_from_text`) | **TERKONFIRMASI** — `(?![\d.])` tepat sebelum `\.?` menolak karakter titik setelah nomor bulat (`Tabel 20.`, `Tabel 21.`, `Tabel 22.`, `Tabel 23.`, `Tabel 24.`). Untuk judul 2 baris (`20, 21, 22, 24`), fallback `lines[-1]` (`L624`) hanya mengambil baris terakhir tanpa `Tabel XX.`. |
| **2** | `Lampiran 1–8` tidak terdeteksi | `modules/extraction/table_extractor.py:488, 513, 537, 629` (`_has_table_caption`, `_extract_caption_from_text`) | **TERKONFIRMASI** — Gatekeeper & extractor hanya mengenali `Tabel`/`Table`, bukan `Lampiran \d+`. Akibatnya `Lampiran 1–8` (*Gender 2025*, hal. 55–62) jatuh ke fallback `lines[-1]` (`'2021-2025'`, `'Jawa Tengah, 2021-2025'`). |
| **3** | `clean_table_dataframe()` & `is_valid_statistical_table()` membuang tabel valid berbasis teks | `modules/extraction/table_cleaner.py:263–295` (`detect_header_rows`), `L629–659` (`clean_table_dataframe`), `L552–627` (`is_valid_statistical_table`) | **TERKONFIRMASI** — `detect_header_rows` hanya berhenti saat `num_numeric / non_empty_count >= 0.5`. Pada tabel teks (`Tabel 2.2`, 4 baris), `header_depth` meluas hingga `len(raw_matrix) - 1 = 3`, menyisakan 1 baris data (`(1, 2)`), lalu ditolak `is_valid_statistical_table` (`len(df) < 2`, `stat_rows < 2`, `is_categorical_ref` tidak memuat `dimensi|indikator`). |
| **4** | Identitas publikasi tidak konsisten (slug vs 24-char API ID) | `modules/ingestion/bps_scraper.py:281, 316, 328`, `api/routers/data_viewer.py:336–343` | **TERKONFIRMASI** — Satu PDF yang sama tersimpan sebagai 2 baris di `publications` (mis. `2026-09-30_statistik_gender_kabupaten_demak_2025` dan `da59a46b11ecc669b129eeb4`). Selain itu `ranked_pubs` di `data_viewer.py:339` memprioritaskan slug (`^[0-9]{4}-[0-9]{2}-[0-9]{2}`) dibanding ID API, sehingga UI menampilkan versi slug yang memuat 18 false positive lama. |
| **5** | Terdapat `3.320` grup duplikat `(doc_id, table_title)` | `scripts/migrate_tables_to_postgres.py:85`, `modules/storage/postgres_store.py:179–188` | **TERKONFIRMASI** — Terjadi karena (a) tabel multi-halaman/lampiran dengan judul terpotong identik (`'2021-2025'`, `'Kabupaten/Kota di Jawa Tengah, 2021-2025'`), dan (b) re-ingestion dengan pola `table_id` berbeda dalam `doc_id` yang sama (`05e42ad7...` punya `25` vs `50`, `2024-09-27_..._2023` punya `38` vs `76`). |
| **6** | `table_id` tertinggal di `vector_chunks` setelah penghapusan di `statistical_tables` | `scripts/clean_junk_statistical_tables.py:21–49` | **TERKONFIRMASI** — `clean_junk_tables()` hanya menjalankan `DELETE FROM statistical_tables`, tanpa menghapus baris terkait di `vector_chunks` (`2026-09-30_...gender_2025` punya `29` baris di `statistical_tables` tetapi `45` `table_id` di `vector_chunks`). |
| **7** | Penghitungan jumlah tabel pada dashboard perlu diverifikasi | `api/routers/data_viewer.py:164–187` (`_valid_table_sql`), `L315–364` (`ranked_pubs`) | **TERKONFIRMASI** — `_valid_table_sql()` mensyaratkan `TRIM(table_title) ~* '^(tabel\|table)\s+\d'` (atau awalan kata kunci tertentu). Karena `Lampiran 1–8` berjudul `'2021-2025'`, `Tabel 2.2` pada slug berjudul `'Tabel2.2...'` (tanpa spasi), dan `Tabel 20, 21, 22, 24` terpotong, dashboard menghitung tepat **2** tabel untuk *Gender 2025* dan **20** tabel untuk *Pendidikan 2025*. |

---

## B. Remediation Design (Per Masalah)

### B.1 Perbaikan Regex Caption `Tabel N.` (`#1`)
- **File & Fungsi:** `modules/extraction/table_extractor.py` — `_extract_caption_from_text` (`L513, L537`)
- **Penyebab:** Lookahead `(?![\d.])` menolak titik penutup nomor tabel bilangan bulat (`Tabel 20.`).
- **Perubahan yang Diusulkan:**
  - Ubah pola nomor tabel pada `line_start_re` (`L513`) dan `1b` (`L537`) dari `(\d+(?:\.\d+)*)(?![\d.])\.?` menjadi `(\d+(?:\.\d+)*)(?!\d)\.?`.
  - Pastikan lookahead `(?!\d)` tetap mencegah pemotongan angka desimal/sub-nomor di tengah (mis. `2.1.2` tetap tertangkap penuh sebagai `2.1.2`, sementara `20.` tertangkap sebagai `num="20"` dan titiknya dikonsumsi oleh `\.?`).
- **Risiko Regresi:** Rendah. Angka tahun (mis. `Tabel 2025` atau `20.000`) perlu tetap dijaga agar tidak salah dianggap nomor tabel jika muncul di tengah kalimat (pada `1a` sudah aman karena anchor `^`, pada `1b` perlu uji pada teks naratif yang menyebut `"pada tabel 2.1."`).
- **Pengujian:** Unit test pada `_extract_caption_from_text` dengan variasi `"Tabel 20. Judul\nLanjutan"`, `"Tabel 2.1 Judul"`, `"Tabel 2.2\nJudul"`, dan `"Tabel 23. Judul 1 Baris"`.

### B.2 Dukungan Caption `Lampiran \d+` (`#2`)
- **File & Fungsi:** `modules/extraction/table_extractor.py` — `_CAPTION_STOP_RE` (`L481`), `_has_table_caption` (`L484–496`), `_extract_caption_from_text` (`L499–581`), dan `modules/extraction/table_cleaner.py` — `is_valid_statistical_table` (`L610`)
- **Penyebab:** Kata kunci `Lampiran` belum dimasukkan dalam daftar prefix caption tabel BPS.
- **Perubahan yang Diusulkan:**
  - Perluas `_has_table_caption` dan `_extract_caption_from_text` agar mengenali `(Tabel|Table|Lampiran)\s+(\d+(?:\.\d+)*)(?!\d)\.?` (dengan prioritas `tabel` -> `lampiran` -> `table`).
  - Tambahkan `Lampiran` pada `_CAPTION_STOP_RE` (`L481`) agar lanjutan judul multi-baris berhenti jika bertemu blok `Lampiran` berikutnya.
  - Pada `is_valid_statistical_table` (`table_cleaner.py:610`), perluas `has_official_table_num` agar mencakup `\b(Tabel|Table|Lampiran)\s+[\d\.]+`.
- **Risiko Regresi:** Sedang-rendah. Halaman *Daftar Lampiran* (hal. 13 *Gender 2025*) mengandung `Lampiran 1 ...` dengan titik-titik TOC (`...`), yang sudah ditolak oleh cek `re.search(r"\.{3,}", t)` di `is_valid_statistical_table` (`L573`).
- **Pengujian:** Uji ekstraksi pada halaman 13 (Daftar Lampiran — harus ditolak) dan halaman 55–62 (*Gender 2025* — harus terekstrak dengan judul lengkap `"Lampiran 1 Proporsi Perempuan usia 15 – 49 Tahun..."`).

### B.3 Perlindungan Tabel Valid Berbasis Teks (`#3`)
- **File & Fungsi:** `modules/extraction/table_cleaner.py` — `detect_header_rows` (`L263–295`), `is_valid_statistical_table` (`L552–627`)
- **Penyebab:** `detect_header_rows` mengasumsikan semua baris non-numerik di bagian atas adalah header (maksimal hingga `len(raw_matrix)-1`), lalu `is_valid_statistical_table` menolak tabel jika `stat_rows < 2`.
- **Perubahan yang Diusulkan:**
  - Di `detect_header_rows`:
    1. Jika baris ke-0 sudah terlihat sebagai header datar (sel pendek, tidak ada sel kosong yang menandakan *merged header* bertingkat, dan baris ke-1 memiliki sel deskriptif panjang atau pola poin bernomor `1. ...` / kalimat > 40 karakter), hentikan scan header pada `header_depth = 1`.
    2. Jangan biarkan `header_depth` menyisakan `< 2` baris data apabila total baris `>= 3` dan baris pertama bukan title/sub-header bertingkat.
  - Di `is_valid_statistical_table`:
    - Perluas `is_categorical_ref` (`L613`) untuk tabel bernomor resmi (`has_official_table_num == True`) agar mencakup kata kunci BPS konseptual: `dimensi|indikator|definisi|klasifikasi|konsep|variabel|komponen|metodologi` (tetap dengan syarat `avg_cell_len` wajar dan bukan kalimat paragraf tunggal, serta `len(df) >= 2`).
- **Risiko Regresi:** Sedang — jika terlalu longgar, kotak teks/layout berbingkai bisa lolos sebagai tabel. Mitigasi: syarat `has_official_table_num == True` (wajib ada nomor `Tabel X.Y` resmi) dan `len(df) >= 2` tetap dipertahankan.
- **Pengujian:** Uji langsung pada `Tabel 2.2` (*Gender 2025*, hal. 29) dan pastikan tabel teks 1-kolom/narasi tanpa nomor tabel tetap ditolak.

### B.4 Konsolidasi Identitas Publikasi (`#4`)
- **File & Fungsi:**
  - `modules/ingestion/bps_scraper.py` & `modules/storage/postgres_store.py` (penentuan `publication_id` saat ingest)
  - `api/routers/data_viewer.py:336–343` (`ranked_pubs` CTE)
- **Penyebab:** Ingest dari direktori/scraper lama menggunakan `publication_id` berbasis slug (`YYYY-MM-DD_slug`), sedangkan ingest dari BPS Web API menggunakan ID heksadesimal 24-karakter (`da59a46b11ecc669b129eeb4`).
- **Perubahan yang Diusulkan:**
  - **Standar Canonical ID:** Tetapkan **24-char BPS API ID** sebagai `publication_id` kanonik apabila tersedia, atau gunakan pemetaan deterministik melalui `checksum_sha256` / `(LOWER(TRIM(title)), release_date)` sebelum membuat baris baru di `publications`.
  - **Perbaikan `ranked_pubs` di `data_viewer.py:339`:** Sebelum rekonsiliasi data selesai, ubah prioritas `ORDER BY` agar tidak membuta memilih slug atas ID API; prioritaskan record yang memiliki `extraction_version` terbaru / `actual_st_count` valid tertinggi (dan hindari record sintetis).
- **Risiko Regresi:** Tinggi jika mengubah `publication_id` tanpa memindahkan foreign key / relasi di `statistical_tables` dan `vector_chunks` secara atomik. Harus dijalankan via skrip migrasi transaksional (lihat Bagian C).
- **Pengujian:** Verifikasi tidak ada judul publikasi + tanggal rilis yang muncul ganda pada `/api/data/publications`, dan `total_tables_overall` konsisten.

### B.5 Penanganan Duplikasi `(doc_id, table_title)` (`#5`)
- **File & Fungsi:** `scripts/migrate_tables_to_postgres.py:85`, `modules/extraction/table_extractor.py:996, 1030, 1058`, `modules/storage/postgres_store.py`
- **Penyebab:**
  1. `table_id` dari ekstraktor lama memakai slug/judul sedangkan ekstraktor baru memakai `p{page}_t{idx}` — saat re-ingest ke `doc_id` yang sama tanpa menghapus tabel lama milik `doc_id` tersebut, muncul 2x baris untuk tabel yang sama.
  2. Tabel multi-halaman (mis. `Lampiran 1–8` jika judulnya sama/terpotong) memiliki `table_title` identik pada halaman berbeda.
- **Perubahan yang Diusulkan:**
  - Gunakan format `table_id` tunggal dan deterministik: `f"{doc_id}_p{halaman}_t{idx}"`.
  - Pada re-ekstraksi satu publikasi, lakukan *scoped replacement* (`DELETE` tabel lama milik `doc_id` tersebut dalam transaksi yang sama sebelum `INSERT` hasil baru) alih-alih menumpuk `table_id` baru di atas pola `table_id` lama.
  - Bedakan **duplikat sejati** (same `doc_id`, same normalized `table_title` atau same `kolom + records` hash pada halaman yang sama/berbeda akibat pola ID ganda) dengan **tabel multi-halaman berbeda** (`halaman` berurutan, `records` berbeda).
- **Risiko Regresi:** Sedang. Penghapusan membabi buta berdasarkan `(doc_id, table_title)` berisiko menghapus lanjutan tabel multi-halaman (mis. hal. 55 vs hal. 56).
- **Pengujian:** Uji cek hash konten (`kolom` + `records`) sebelum deduplikasi; pastikan 8 halaman lampiran dengan baris data berbeda tidak pernah dianggap duplikat.

### B.6 Sinkronisasi `statistical_tables` ↔ `vector_chunks` (`#6`)
- **File & Fungsi:** `scripts/clean_junk_statistical_tables.py`, `modules/storage/postgres_store.py`
- **Penyebab:** Penghapusan di `statistical_tables` tidak melakukan cascade ke `vector_chunks` (tidak ada FK constraint fisik antara `vector_chunks.table_id` dan `statistical_tables.table_id`).
- **Perubahan yang Diusulkan:**
  - Setiap operasi cleanup/re-extraction pada `statistical_tables` wajib menghapus `vector_chunks` dengan `tipe_konten = 'tabel_baris'` dan `table_id` terkait (atau `doc_id` terkait saat re-ingest penuh satu publikasi) dalam **satu transaksi DB** (`conn.commit()`).
  - Perbaiki regex cleanup di `clean_junk_statistical_tables.py:26` dari `^bab\s+[ivxlcdm]+` menjadi `^\d*\s*bab\s+[ivxlcdm]+` agar `3BAB III`, `4BAB IV`, `5BAB V` ikut tertangkap.
- **Risiko Regresi:** Rendah jika dibatasi hanya pada `tipe_konten = 'tabel_baris'` dan `table_id NOT IN (SELECT table_id FROM statistical_tables)` (khusus `source_type = 'pdf_extraction'`). Pastikan chunk `teks_naratif` (yang `table_id`-nya kosong) tidak tersentuh.
- **Pengujian:** Query verifikasi pasca-cleanup: `SELECT COUNT(*) FROM vector_chunks WHERE tipe_konten = 'tabel_baris' AND table_id <> '' AND table_id NOT IN (SELECT table_id FROM statistical_tables)` harus bernilai `0`.

### B.7 Verifikasi & Konsistensi Penghitungan Tabel Dashboard (`#7`)
- **File & Fungsi:** `api/routers/data_viewer.py:164–187` (`_valid_table_sql`), `L190+` (`is_valid_statistical_table`), `L315–364` (`get_publications_list`), `L690–735` (`get_publication_detail`)
- **Penyebab:** `_valid_table_sql()` menggunakan heuristik string judul yang terlalu ketat untuk menutupi kotoran data lama, sehingga tabel valid dengan judul terpotong, `Tabel2.2` tanpa spasi, dan `Lampiran N` ikut tersembunyi dari hitungan dashboard.
- **Perubahan yang Diusulkan:**
  - Setelah perbaikan `#1`, `#2`, `#3`, dan `#6` membersihkan data di sumbernya, tambahkan `lampiran\s+\d` dan `(tabel|table)\s*\d` (mengizinkan spasi opsional jika ada typo PDF) pada `_valid_table_sql()` dan `is_valid_statistical_table()`, sambil tetap mempertahankan blokir narasi/TOC/bab.
  - Samakan definisi hitungan antara `get_publications_list` (`COALESCE(s.t_count, ...)`), `get_publication_detail`, dan `publications.total_tables_extracted`.
- **Risiko Regresi:** Rendah — hanya memperluas cakupan ke `Lampiran \d+` dan `Tabel\d+` yang memang tabel BPS resmi.
- **Pengujian:** Bandingkan output endpoint `/api/data/publications` dan `/api/data/publications/{id}` terhadap jumlah tabel aktual di PDF untuk *Gender 2025* (11 tabel) dan *Pendidikan 2025* (24 tabel).

---

## C. Strategi Integritas Data (Data Integrity Strategy)

### C.1 Canonical Publication ID
1. **Aturan Kanonik:** Jika suatu publikasi memiliki record dengan `publication_id` 24-karakter hex (BPS API ID) **dan** record slug (`YYYY-MM-DD_...`) dengan judul normalisasi + `release_date` (atau `checksum_sha256` file PDF) yang sama, tetapkan **24-char BPS API ID** sebagai `publication_id` kanonik (karena terhubung langsung dengan URL resmi & API BPS).
2. **Penanganan Record Sampel/Sintetis:** Identifikasi file berukuran kecil tidak wajar (mis. `3321_pendidikan_2025.pdf`, `2.498` bytes, `needs_review=True`) dan tandai/arsipkan agar tidak tercampur dengan publikasi resmi BPS.

### C.2 Deteksi Duplikasi Tanpa Menghapus Tabel Berbeda
- **Duplikat Sejati (Aman Dihapus):** Baris di `statistical_tables` dengan `doc_id` sama (atau pasangan duplikat kanonik-slug) yang memiliki `halaman` sama **dan** kesamaan konten (`kolom` + `records` hash identik), atau `table_id` pola lama yang bertumpuk dengan `p{hal}_t{idx}` pada halaman yang sama.
- **Bukan Duplikat (Wajib Dipertahankan):** Tabel pada halaman berbeda (`halaman` berbeda) yang judulnya kebetulan sama atau merupakan lanjutan tabel multi-halaman (mis. `Lampiran 1` hal. 55 vs `Lampiran 2` hal. 56) — diverifikasi melalui perbedaan isi `records`.

### C.3 Sinkronisasi `statistical_tables` dan `vector_chunks`
- Terapkan aturan **Single Source of Truth per `doc_id`**:
  1. Saat re-ekstraksi satu `doc_id`, jalankan dalam satu transaksi:
     - `DELETE FROM vector_chunks WHERE doc_id = %s AND tipe_konten = 'tabel_baris'`
     - `DELETE FROM statistical_tables WHERE doc_id = %s AND COALESCE(source_type, 'pdf_extraction') = 'pdf_extraction'`
     - `INSERT` hasil ekstraksi tabel baru ke `statistical_tables`
     - `upsert_chunks` chunk `tabel_baris` baru ke `vector_chunks`
     - `UPDATE publications SET total_tables_extracted = ..., extraction_version = ...`
  2. Untuk pembersihan orphan yang sudah ada: hapus `vector_chunks` bertipe `tabel_baris` yang `table_id`-nya tidak ditemukan di `statistical_tables` maupun `database/tables/`.

### C.4 Strategi Backup dan Rollback
1. **Pre-execution Snapshot (`pg_dump`):** Sebelum menyentuh baris mana pun di DB, buat dump terkompresi untuk tabel terdampak (`publications`, `statistical_tables`, `vector_chunks`) atau seluruh database `bps_rag3321`:
   - `pg_dump -h 10.133.21.24 -p 5433 -U <user> -Fc -t publications -t statistical_tables -t vector_chunks bps_rag3321 > backup_pre_remediation.dump`
2. **Backup Direktori Lokal:** Salin/arsipkan `database/tables/` untuk `doc_id` yang akan di-reextract sebelum menimpa JSON.
3. **Rollback Plan:** Jika validasi pasca-migrasi gagal, hentikan pipeline dan pulihkan dengan `pg_restore --clean --if-exists` dari `backup_pre_remediation.dump` serta kembalikan arsip `database/tables/`.

### C.5 Idempotent Ingestion
- Gunakan `table_id` deterministik `f"{canonical_doc_id}_p{halaman}_t{idx}"` dan `chunk_id` deterministik (`JSONStructureBuilder._generate_chunk_id`).
- Pastikan `ON CONFLICT (table_id) DO UPDATE` pada `statistical_tables` dan `ON CONFLICT (chunk_id) DO UPDATE` pada `vector_chunks` dipakai konsisten, disertai pembersihan sisa `table_id` lama milik `doc_id` terkait jika jumlah tabel berkurang/berubah.

---

## D. Rencana Regression Testing

### D.1 Dataset Uji Wajib
1. **Statistik Gender Kabupaten Demak 2025** (`da59a46b11ecc669b129eeb4_statistik_gender_kabupaten_demak_2025.pdf`, 64 hal., 11 tabel aktual: `Tabel 2.1`, `Tabel 2.2`, `Tabel 3.1`, `Lampiran 1–8`).
2. **Statistik Pendidikan Kabupaten Demak 2025** (`09855c4609108eb2f2a929de_statistik_pendidikan_kabupaten_demak_2025.pdf`, 90 hal., 24 tabel aktual: `Tabel 1`–`Tabel 24`).

### D.2 Kriteria Lulus (Acceptance Criteria)
| Kriteria | Target Verifikasi |
|---|---|
| `Tabel 2.2` Gender 2025 terekstrak | `BPSTableExtractor` menghasilkan `Tabel 2.2 Dimensi dan Indikator Pembentukan IKG` dengan `jumlah_baris >= 3` (`Kesehatan Reproduksi`, `Pemberdayaan`, `Pasar Tenaga Kerja`) dan `is_valid_statistical_table == True`. |
| `Lampiran 1–8` Gender 2025 berjudul lengkap | Seluruh 8 lampiran (hal. 55–62) memiliki prefix `Lampiran 1` s/d `Lampiran 8` beserta nama indikator lengkapnya (bukan `'2021-2025'`). |
| `Tabel 20, 21, 22, 24` Pendidikan 2025 berjudul lengkap | Keempat tabel mempertahankan nomor tabel (`Tabel 20.`, `Tabel 21.`, `Tabel 22.`, `Tabel 24.`) dan seluruh baris judulnya. |
| Tabel teks valid tidak ditolak; false positive tetap ditolak | `Tabel 2.2` lolos; halaman narasi (`1.1 Latar Belakang`, `3BAB III`, `Tim Penyusun`, `Daftar Lampiran` hal. 13) tetap menghasilkan `0` tabel. |
| Konsistensi `vector_chunks` ↔ `statistical_tables` | `0` orphan `table_id` di `vector_chunks` (`tabel_baris`) untuk kedua publikasi uji. |
| Hitungan Dashboard akurat | `/api/data/publications` & `/api/data/publications/{id}` melaporkan **11** tabel untuk *Gender 2025* dan **24** tabel untuk *Pendidikan 2025*, tanpa record duplikat slug/API yang tampil ganda. |

---

## E. Rollout Plan (Tahapan Implementasi Terurut)

1. **Tahap 1 — Perbaikan Kode:** Terapkan patch pada `table_extractor.py` (`#1`, `#2`), `table_cleaner.py` (`#2`, `#3`), dan `data_viewer.py` (`#4`, `#7`), serta perbarui skrip cleanup/migrasi (`#5`, `#6`).
2. **Tahap 2 — Unit Testing:** Tambahkan unit test di `tests/` untuk regex caption `Tabel N.`, `Lampiran N`, `detect_header_rows` pada tabel teks, dan `is_valid_statistical_table`. Jalankan seluruh offline test suite (`pytest`).
3. **Tahap 3 — Regression Testing (In-Memory):** Jalankan dry-run `BPSTableExtractor` pada PDF asli *Gender 2025* dan *Pendidikan 2025* (tanpa menulis ke DB) dan verifikasi semua kriteria Bagian D.
4. **Tahap 4 — Dry-Run Ingestion & Audit Scope:** Jalankan dry-run konsolidasi publikasi duplikat & identifikasi daftar `doc_id` yang terdampak bug judul/tabel hilang (mis. publikasi 2024–2026) tanpa melakukan commit ke DB.
5. **Tahap 5 — Validasi Hasil Terhadap PDF:** Verifikasi sampel hasil ekstraksi dry-run terhadap *Daftar Tabel* PDF masing-masing publikasi target.
6. **Tahap 6 — Backup Database & JSON Lokal:** Lakukan `pg_dump` penuh untuk `publications`, `statistical_tables`, dan `vector_chunks` serta backup direktori `database/tables/` yang akan diperbarui.
7. **Tahap 7 — Implementasi Bertahap (Selective Re-Extraction):** Jalankan re-ekstraksi dan upsert transaksional secara bertahap dimulai dari 2 publikasi studi kasus (*Gender 2025* dan *Pendidikan 2025*), lalu perluas ke batch publikasi terdampak lainnya.
8. **Tahap 8 — Sinkronisasi Data Lama:** Jalankan konsolidasi canonical `publication_id`, deduplikasi aman, dan pembersihan orphan `vector_chunks` + false-positive `3BAB III` di `statistical_tables`.
9. **Tahap 9 — Validasi Akhir:** Jalankan query integritas read-only di PostgreSQL, cek tampilan `Data & Table Explorer` di UI, dan uji tanya-jawab RAG end-to-end untuk `Tabel 2.2` (*Gender 2025*), `Lampiran 1`, serta `Tabel 20–24` (*Pendidikan 2025*).
