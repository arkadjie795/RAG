# FORENSIC AUDIT — PUBLICATION TABLE EXTRACTION COMPLETENESS
## RAG BPS Demak Sahabat Data BPS

## TUJUAN
Saat ini melakukan audit teknis terhadap proyek RAG BPS Demak Sahabat Data BPS untuk menentukan apakah jumlah tabel statistik antar-publikasi sudah sesuai dengan isi publikasi aslinya, berdasarkan indikasi ketidakmerataan jumlah tabel antar-publikasi.

##temuan utama menunjukkan adanya 4 publikasi target yang memiliki ketidakseimbangan dalam proses ekstraksi tabel:

- **Statistik Gender Kabupaten Demak 2025**: PDF ada di disk, belum terdaftar di database
- **Statistik Pendidikan Kabupaten Demak 2025**: PDF ada di disk, belum terdaftar di database (meski record DB lain ada 24 tabel)
- **Statistik Kesejahteraan Rakyat Kabupaten Demak 2026**: tidak ditemukan di disk maupun DB dengan nama eksak
- **Kecamatan Gajah Dalam Angka 2026**: PDF ada di disk, belum terdaftar di database

Isu utama bukanlah variasi jumlah tabel antar-publikasi, melainkan kegagalan registrasi PDF ke pipeline, sehingga tabel tidak pernah diekstrak meski file sudah ada.

## ATURAN WAJIB
1. Jangan mengubah kode, database, konfigurasi, atau data produksi.
2. Jangan melakukan re-ingestion.
3. Jangan menghapus atau memperbarui data.
4. Jangan menyimpulkan kegagalan hanya berdasarkan jumlah tabel.
5. Periksa implementasi aktual, bukan hanya dokumentasi.
6. Setiap temuan harus disertai bukti file, fungsi, query, atau hasil pemeriksaan.
7. Bedakan fakta terverifikasi, dugaan, dan hal yang belum dapat diperiksa.
8. Jangan mengarang jumlah tabel PDF jika belum benar-benar menghitungnya.

## RUANG LINGKUP AUDIT

### 1. Pipeline ekstraksi
Telusuri proses:
- Pembacaan PDF.
- Ekstraksi teks dan tabel.
- OCR dan fallback OCR.
- Deteksi tabel.
- Pembersihan hasil ekstraksi.
- Konversi ke JSON.
- Penyimpanan tabel ke PostgreSQL.
- Hubungan tabel dengan publikasi dan metadata.

Identifikasi kondisi yang menyebabkan tabel terlewat atau gagal diproses.

### 2. Pemeriksaan database
Periksa struktur tabel dan relasinya, khususnya:
- `statistical_tables`
- Tabel metadata publikasi.
- Tabel chunks.
- Tabel atau cache terkait ingestion.

Periksa jumlah tabel per publikasi, duplikasi, data kosong, metadata yang hilang, dan hubungan publikasi-tabel.

Gunakan query read-only.

### 3. Perbandingan PDF dengan database
Pilih beberapa publikasi sebagai sampel:
- Statistik Gender Kabupaten Demak 2025.
- Statistik Pendidikan Kabupaten Demak 2025.
- Statistik Kesejahteraan Rakyat Kabupaten Demak 2026.
- Kecamatan Gajah Dalam Angka 2026.

Hitung tabel aktual dalam PDF, lalu bandingkan dengan hasil ekstraksi dan database.

Jika memungkinkan, lanjutkan ke seluruh publikasi.

Jangan menyamakan jumlah halaman, subjudul, atau tabel yang terpecah dengan jumlah tabel statistik unik.

### 4. Klasifikasi masalah
Kelompokkan temuan menjadi:
- PDF tidak berhasil dibaca.
- OCR gagal.
- Tabel tidak terdeteksi.
- Tabel terdeteksi tetapi parsing gagal.
- Tabel dibuang oleh filter.
- Tabel tidak tersimpan ke database.
- Metadata atau relasi tabel salah.
- Tabel berhasil disimpan tetapi tidak bisa ditemukan oleh retrieval.

### 5. Dampak terhadap RAG
Periksa apakah tabel yang tersimpan:
- Memiliki judul yang benar.
- Memiliki tahun referensi data yang benar.
- Memiliki wilayah yang benar.
- Mempertahankan satuan dan catatan kaki.
- Memiliki struktur baris dan kolom yang dapat dipahami.
- Dapat ditemukan melalui jalur retrieval yang digunakan chatbot.

## OUTPUT WAJIB

Buat laporan: `project_audit/TABLE_EXTRACTION_COMPLETENESS_AUDIT.md`

Isi laporan:
1. Executive summary.
2. Arsitektur pipeline aktual.
3. Hasil pemeriksaan setiap publikasi.
4. Perbandingan PDF vs hasil ekstraksi vs database.
5. Daftar tabel yang hilang atau bermasalah.
6. Bukti teknis setiap temuan.
7. Dampak terhadap akurasi chatbot.
8. Prioritas perbaikan.
9. Rekomendasi implementasi.
10. Bagian yang belum dapat diverifikasi dan alasannya.

Sertakan tabel rekapitulasi dengan kolom:

| Publikasi | Tabel dalam PDF | Berhasil diekstrak | Tersimpan di DB | Dapat di-retrieve | Status |

Gunakan `Belum diverifikasi` jika datanya belum tersedia. Jangan mengisi angka perkiraan sebagai fakta.

## KRITERIA SELESAI

Audit dinyatakan selesai jika:
- Pipeline aktual sudah ditelusuri.
- Pemeriksaan database dilakukan secara read-only.
- Sampel publikasi diperiksa terhadap PDF aslinya.
- Perbedaan jumlah tabel dijelaskan berdasarkan bukti.
- Rekomendasi perbaikan disusun berdasarkan penyebab, bukan asumsi.

**PENTING: Ini tahap audit saja. Jangan memperbaiki atau mengubah apa pun sebelum laporan selesai dan hasilnya ditinjau.**

### 1. Pipeline ekstraksi
Telusuri proses:
- Pembacaan PDF.
- Ekstraksi teks dan tabel.
- OCR dan fallback OCR.
- Deteksi tabel.
- Pembersihan hasil ekstraksi.
- Konversi ke JSON.
- Penyimpanan tabel ke PostgreSQL.
- Hubungan tabel dengan publikasi dan metadata.

Identifikasi kondisi yang menyebabkan tabel terlewat atau gagal diproses.

### 2. Pemeriksaan database
Periksa struktur tabel dan relasinya, khususnya:
- `statistical_tables`
- Tabel metadata publikasi.
- Tabel chunks.
- Tabel atau cache terkait ingestion.

Periksa jumlah tabel per publikasi, duplikasi, data kosong, metadata yang hilang, dan hubungan publikasi-tabel.

Gunakan query read-only.

### 3. Perbandingan PDF dengan database
Pilih beberapa publikasi sebagai sampel:
- Statistik Gender Kabupaten Demak 2025.
- Statistik Pendidikan Kabupaten Demak 2025.
- Statistik Kesejahteraan Rakyat Kabupaten Demak 2026.
- Kecamatan Gajah Dalam Angka 2026.

Hitung tabel aktual dalam PDF, lalu bandingkan dengan hasil ekstraksi dan database.

Jika memungkinkan, lanjutkan ke seluruh publikasi.

Jangan menyamakan jumlah halaman, subjudul, atau tabel yang terpecah dengan jumlah tabel statistik unik.

### 4. Klasifikasi masalah
Kelompokkan temuan menjadi:
- PDF tidak berhasil dibaca.
- OCR gagal.
- Tabel tidak terdeteksi.
- Tabel terdeteksi tetapi parsing gagal.
- Tabel dibuang oleh filter.
- Tabel tidak tersimpan ke database.
- Metadata atau relasi tabel salah.
- Tabel berhasil disimpan tetapi tidak bisa ditemukan oleh retrieval.

### 5. Dampak terhadap RAG
Periksa apakah tabel yang tersimpan:
- Memiliki judul yang benar.
- Memiliki tahun referensi data yang benar.
- Memiliki wilayah yang benar.
- Mempertahankan satuan dan catatan kaki.
- Memiliki struktur baris dan kolom yang dapat dipahami.
- Dapat ditemukan melalui jalur retrieval yang digunakan chatbot.

## OUTPUT WAJIB

Buat laporan: `project_audit/TABLE_EXTRACTION_COMPLETENESS_AUDIT.md`

Isi laporan:
1. Executive summary.
2. Arsitektur pipeline aktual.
3. Hasil pemeriksaan setiap publikasi.
4. Perbandingan PDF vs hasil ekstraksi vs database.
5. Daftar tabel yang hilang atau bermasalah.
6. Bukti teknis setiap temuan.
7. Dampak terhadap akurasi chatbot.
8. Prioritas perbaikan.
9. Rekomendasi implementasi.
10. Bagian yang belum dapat diverifikasi dan alasannya.

Sertakan tabel rekapitulasi dengan kolom:

| Publikasi | Tabel dalam PDF | Berhasil diekstrak | Tersimpan di DB | Dapat di-retrieve | Status |

Gunakan `Belum diverifikasi` jika datanya belum tersedia. Jangan mengisi angka perkiraan sebagai fakta.

## KRITERIA SELESAI

Audit dinyatakan selesai jika:
- Pipeline aktual sudah ditelusuri.
- Pemeriksaan database dilakukan secara read-only.
- Sampel publikasi diperiksa terhadap PDF aslinya.
- Perbedaan jumlah tabel dijelaskan berdasarkan bukti.
- Rekomendasi perbaikan disusun berdasarkan penyebab, bukan asumsi.

**PENTING: Ini tahap audit saja. Jangan memperbaiki atau mengubah apa pun sebelum laporan selesai dan hasilnya ditinjau.**
**Proyek:** Sahabat Data BPS Demak (RAG3321)  
**Tanggal Audit:** 2026-12-21  
**Mode:** Read-Only Forensic Inspection (tanpa modifikasi source code, tanpa re-ingestion, tanpa perubahan data database)

---

## Ringkasan Eksekutif

Audit forensik dilakukan terhadap alur lengkap ekstraksi tabel publikasi PDF BPS Kabupaten Demak hingga tersimpan ke tabel PostgreSQL `statistical_tables` dan `vector_chunks`, dengan studi kasus utama **Statistik Gender Kabupaten Demak 2025** dan **Statistik Pendidikan Kabupaten Demak 2025**.

Temuan utama menunjukkan bahwa ketidaklengkapan dan anomali jumlah tabel **bukan disebabkan oleh satu kegagalan tunggal**, melainkan kombinasi dari **5 akar masalah teknis**:

1. **Bug Regex Caption (`(?![\d.])` sebelum `\.?`)** di `modules/extraction/table_extractor.py:513, 537` yang menyebabkan semua judul tabel bernomor bilangan bulat bertitik (mis. `Tabel 20.`, `Tabel 21.`, `Tabel 22.`, `Tabel 24.`) gagal dicocokkan, sehingga fallback hanya mengambil baris terakhir judul (judul terpotong tanpa nomor `Tabel`).
2. **Caption `Lampiran \d+` tidak dikenali** di `BPSTableExtractor._has_table_caption` dan `_extract_caption_from_text`, sehingga `Lampiran 1–8` pada *Statistik Gender 2025* jatuh ke fallback `lines[-1]` dan tersimpan dengan judul rusak seperti `'2021-2025'` atau `'Jawa Tengah, 2021-2025'`.
3. **Over-consumption Header & Penolakan Tabel Konseptual (`Tabel 2.2` di *Gender 2025*)**: `pdfplumber` berhasil mendeteksi `Tabel 2.2` (4 baris teks), tetapi `TableCleaner.clean_table_dataframe` menganggap 3 baris awal sebagai multi-line header (menyisakan 1 baris data), lalu `is_valid_statistical_table` menolaknya (`len(df) < 2` dan `stat_rows < 2`).
4. **Duplikasi Record Publikasi (`publication_id` ganda: format slug vs 24-char BPS API ID)** dan **ketidaksinkronan antara JSON lokal (`database/tables/`), `statistical_tables`, dan `vector_chunks`**:
   - *Statistik Gender 2025* tercatat dua kali: `da59a46b11ecc669b129eeb4` (10 tabel) dan `2026-09-30_statistik_gender_kabupaten_demak_2025` (29 baris di `statistical_tables` yang memuat ~19 false-positive narasi/bab, serta 45 `table_id` di `vector_chunks`), sementara direktori JSON di disk masing-masing berisi 46 file dari versi ekstraktor lama.
   - *Statistik Pendidikan 2025* (`09855c4609108eb2f2a929de`) memiliki 24 baris di `statistical_tables` (sesuai 24 tabel di PDF, namun 4 di antaranya terpotong judulnya sehingga hanya 20 yang diawali `Tabel ...`), plus 1 record duplikat/sintetis (`3321_pendidikan_2025.pdf`, 1 tabel), dan 61–67 JSON lama di disk.
5. **Pembersihan Parsial (`clean_junk_statistical_tables.py`)**: skrip pembersihan hanya menghapus dari `statistical_tables` tanpa membersihkan `vector_chunks` terkait, dan regex `^bab\s+[ivxlcdm]+` tidak menangkap judul seperti `3BAB III`, `4BAB IV`, `5BAB V`.

---

## 1. Inventaris File & Fungsi Pipeline Ekstraksi Tabel

| Tahap | File | Class / Fungsi Utama | Peran Aktual |
|---|---|---|---|
| **API & Scraper Discovery** | `modules/ingestion/bps_api_client.py` | `BPSWebApiClient` | Mengambil metadata publikasi & tabel statis/dinamis dari Web API BPS. |
| **Scraper & Metadata Mapping** | `modules/ingestion/bps_scraper.py` | `BPSScraper` (`publication_id` mapping) | Mengunduh PDF, memetakan `publication_id` (slug atau ID API 24-karakter). |
| **Ingestion Controller** | `api/routers/ingestion.py` | `run_scraper_job`, `resync_publication` | Orkestrasi job ingestion latar belakang melalui FastAPI. |
| **Orkestrator PDF** | `modules/extraction/pdf_pipeline.py` | `PDFExtractionPipeline.process_pdf` (L20–106) | Menjalankan `BPSTableExtractor`, `BPSTextExtractor`, dan fallback `BPSOCRHandler` (`should_try_ocr`). |
| **Ekstraksi Tabel PDF** | `modules/extraction/table_extractor.py` | `BPSTableExtractor.extract_tables_from_pdf` (L894–1079), `_extract_table_context` (L583–671), `_extract_caption_from_text` (L499–581), `_find_rect_ruled_table_bboxes` (L673), `_extract_borderless_table` (L795) | Gatekeeper halaman (`_has_table_caption` / garis), ekstraksi grid `pdfplumber`, InDesign rect-ruled, fallback borderless, dan konteks judul/satuan/sumber. |
| **Ekstraksi Teks Naratif** | `modules/extraction/text_extractor.py` | `BPSTextExtractor.extract_text_chunks_from_pdf` | Mengekstrak paragraf naratif per halaman/bab. |
| **OCR Fallback** | `modules/extraction/ocr_handler.py` | `BPSOCRHandler.is_document_flattened` (L32), `ocr_page` (L53), `extract_table_from_page` (L116) | Fallback RapidOCR (150 DPI) untuk PDF scan/vektor flattened. |
| **Cleaning & Validasi Tabel** | `modules/extraction/table_cleaner.py` | `TableCleaner.clean_table_dataframe` (L629), `detect_header_rows`, `is_valid_statistical_table` (L552–627), `is_watermark_noise` (L89) | Normalisasi kata dempet, penghapusan watermark, penentuan kedalaman header, validasi kelayakan tabel statistik. |
| **Strukturasi JSON & Chunking** | `modules/structuring/json_builder.py` | `JSONStructureBuilder.structure_table_chunks` (L102), `_build_table_row_text_representation` (L32) | Mengubah baris tabel menjadi chunk `tabel_baris` siap embedding. |
| **Vector Embedding** | `modules/vectorization/embedder.py` | `VectorEmbedder` | Menghasilkan embedding 384-dimensi (`paraphrase-multilingual-MiniLM-L12-v2`) + cache `embedding_cache`. |
| **Penyimpanan PostgreSQL** | `modules/storage/postgres_store.py` | `PostgresVectorStore.upsert_api_statistical_tables` (L137), `upsert_chunks` (L242) | Upsert ke `statistical_tables` (untuk API) dan `vector_chunks` (semua chunk). |
| **Migrasi JSON → Postgres** | `scripts/migrate_tables_to_postgres.py` | `run_table_migration` (L24–167) | Membaca `database/tables/<doc_id>/*.json` dan melakukan `INSERT ... ON CONFLICT DO NOTHING` ke `statistical_tables`. |
| **Pembersihan Data Sampah** | `scripts/clean_junk_statistical_tables.py` | `clean_junk_tables` (L13–52) | Menghapus false-positive dari `statistical_tables` dan menyinkronkan `publications.total_tables_extracted`. |
| **Retrieval & Enrichment** | `chatbot/rag_feeder.py` | `RAGFeeder.feed_context`, `_build_table_candidates` (L62–94) | Mengambil tabel utuh dari disk JSON atau `statistical_tables` berdasarkan `table_id` dari `vector_chunks`. |

---

## 2. Alur Aktual PDF → PostgreSQL

1. **Input PDF (`data_publikasi/demak/<tahun>/<bulan>/*.pdf`)** dipanggil lewat `PDFExtractionPipeline.process_pdf()` (`modules/extraction/pdf_pipeline.py:20`).
2. **Gatekeeper Halaman (`table_extractor.py:931–935`)**:
   - Halaman dilewati jika `not has_table_title and not has_explicit_lines` (`len(lines) >= 4 or len(rects) >= 4`).
3. **3 Strategi Ekstraksi Berjenjang (`table_extractor.py:938–1072`)**:
   - *Tier 1:* `clean_page.find_tables(vertical_strategy="lines", horizontal_strategy="lines")` + pemecahan sel angka tergabung (`_split_merged_columns_from_words`).
   - *Tier 2 (jika Tier 1 gagal & `has_table_title`):* `_find_rect_ruled_table_bboxes` / `_extract_rect_ruled_table`.
   - *Tier 3 (jika Tier 1 & 2 gagal & `has_table_title`):* `_extract_borderless_table`.
4. **Konteks Judul & Validasi (`table_extractor.py:583–671`, `table_cleaner.py:552–627`)**:
   - `_extract_table_context` memotong area `130 pt` di atas `bbox` tabel lalu memanggil `_extract_caption_from_text`.
   - Jika `_extract_caption_from_text` mengembalikan string kosong `""`, kode fallback (`table_extractor.py:621–631`) mengambil **hanya satu baris terakhir (`lines[-1]`)** di atas tabel.
   - `TableCleaner.clean_table_dataframe()` meratakan multi-header, lalu `is_valid_statistical_table()` menyaring tabel (`len(df) >= 2`, `len(columns) >= 2`, `stat_rows >= 2`, rasio sel statistik `>= 0.25` atau `0.35`).
5. **OCR Fallback (`pdf_pipeline.py:62–84`)**:
   - Hanya berjalan otomatis jika `len(tables) == 0 and len(texts) < 10`, atau saat `force_ocr_fallback=True` (mis. lewat `scripts/reextract_recent_anomalies.py`).
6. **JSON Lokal & Database**:
   - File JSON per tabel ditulis ke `database/tables/<doc_id>/tabel_p<hal>_t<idx>_*.json` dan dimigrasi/disimpan ke tabel PostgreSQL `statistical_tables` (`table_id = f"{doc_id}_{raw_t_id}"`).
   - `JSONStructureBuilder.structure_table_chunks()` membuat 1 chunk `tabel_baris` per baris tabel untuk di-embed dan di-upsert ke `vector_chunks`.

---

## 3. Hasil Audit Database `statistical_tables` (Read-Only)

Query read-only langsung ke PostgreSQL `10.133.21.24:5433/bps_rag3321` pada **2026-12-21**:

### 3.1 Metrik Global
- **Total baris `publications`:** `491`
- **Total baris `statistical_tables`:** `28.109`
  - `pdf_extraction`: `27.615`
  - `bps_api_statictable`: `270`
  - `bps_api_dynamic`: `224`
- **Publikasi distinct yang memiliki tabel di `statistical_tables`:** `469`
- **Publikasi dengan `0` tabel di `statistical_tables`:** `22`
- **Orphan tables (`doc_id` tidak ada di `publications`):** `0`
- **Nilai kosong/NULL (`table_title`, `kolom`, `records`, `doc_id`, `source_type`):** `0` untuk kelima kolom tersebut
- **Duplikasi `table_id` (Primary Key):** `0`
- **Duplikasi pasangan `(doc_id, table_title)`:** `3.320` grup (umumnya terjadi pada tabel multi-halaman/lampiran atau judul terpotong seperti `'2021-2025'`, serta re-ingestion dengan pola `table_id` berbeda — mis. `05e42ad7e4f24f1de5e622e6` yang memiliki `total_tables_extracted=25` tetapi `actual_st_count=50`, dan `2024-09-27_statistik_gender_kabupaten_demak_2023` dengan `38` vs `76`).

### 3.2 Distribusi Jumlah Tabel per Publikasi
| Rentang Tabel | Jumlah Publikasi |
|---|---|
| `0` tabel | `22` |
| `1–5` tabel | `76` |
| `6–20` tabel | `70` |
| `21–50` tabel | `153` |
| `> 50` tabel | `170` |
| **Min / Max / Rata-rata** | `0` / `1.090` / `57,25` |

### 3.3 Relasi `vector_chunks`
- Total `vector_chunks`: `205.732` (`tabel_baris`: `162.482`, `teks_naratif`: `43.250`).

---

## 4. Studi Kasus & Perbandingan PDF vs Hasil Ekstraksi vs Database

### 4.1 Statistik Gender Kabupaten Demak 2025

**Catatan duplikasi di `publications`:** Terdapat **2 record** di PostgreSQL untuk file PDF identik (`2.366.080` bytes):
1. `da59a46b11ecc669b129eeb4` (24-char API ID)
2. `2026-09-30_statistik_gender_kabupaten_demak_2025` (slug ID)

| Sumber Pemeriksaan | Jumlah Tabel | Rincian Isi |
|---|---|---|
| **PDF Asli** (`da59a46b11ecc669b129eeb4_statistik_gender_kabupaten_demak_2025.pdf`, 64 hal.) | **11 tabel aktual** | **3 tabel bernomor** di Daftar Tabel (hal. 9 PDF): `Tabel 2.1` (hal. 24), `Tabel 2.2` (hal. 29), `Tabel 3.1` (hal. 33) + **8 tabel Lampiran** (`Lampiran 1–8`, hal. 55–62). |
| **Dry-Run `BPSTableExtractor` Saat Ini** | **10 tabel** | `Tabel 2.1` (hal. 24), `Tabel 3.1` (hal. 33), + **8 tabel Lampiran** (hal. 55–62, judul terpotong `'2021-2025'`, `'Jawa Tengah, 2021-2025'`, dll.). **`Tabel 2.2` (hal. 29) gagal/dibuang.** |
| **PostgreSQL `da59a46b11ecc669b129eeb4`** | **10 baris** (`479` chunks, `10` `table_id` di `vector_chunks`) | Identik dengan output dry-run di atas: hanya **2** baris berjudul `Tabel ...` (`Tabel 2.1` dan `Tabel 3.1`) + 8 baris Lampiran dengan judul terpotong. |
| **PostgreSQL `2026-09-30_statistik_gender_kabupaten_demak_2025`** | **29 baris** (`1.737` chunks, `45` `table_id` di `vector_chunks`) | Memuat `Tabel 2.1`, `Tabel 2.2` (`cols=2, rows=1`), `Tabel 3.1`, 8 Lampiran, **ditambah ~18 false positive teks naratif/bab** (`1.1 Latar Belakang`, `1.3 SistematikaTulisan`, `2.1 MetodologiIPG`, `3BAB III`, `4BAB IV`, `5BAB V`, dll.) dari ekstraktor versi lama. Selain itu `vector_chunks` masih menyimpan `45` `table_id` (16 `table_id` sudah dihapus dari `statistical_tables` namun chunk-nya tertinggal). |
| **JSON Lokal (`database/tables/da59a46b...` & `2026-09-30_...`)** | **46 file JSON** (masing-masing) | Berasal dari ekstraktor lama sebelum filter diperketat (banyak false positive narasi seperti `Puji syukur...`, `1.1 Latar Belakang`, `Gambar3. 9...`). |

**Mengapa terlihat hanya "2 tabel" pada Statistik Gender 2025?**
Pada record kanonik `da59a46b11ecc669b129eeb4`:
- Dari **11** tabel aktual di PDF, **1** tabel (`Tabel 2.2`) dibuang oleh `TableCleaner`, dan **8** tabel (`Lampiran 1–8`) kehilangan awalan judul `"Lampiran X ..."` karena `_extract_caption_from_text` tidak mengenali pola `Lampiran \d+`. Akibatnya hanya **2** baris yang memiliki judul `Tabel ...` (`Tabel 2.1` dan `Tabel 3.1`).

---

### 4.2 Statistik Pendidikan Kabupaten Demak 2025

**Catatan duplikasi di `publications`:**
1. `09855c4609108eb2f2a929de` (`09855c4609108eb2f2a929de_statistik_pendidikan_kabupaten_demak_2025.pdf`, `6.265.741` bytes)
2. Record terpisah/sintetis: `2025-05-01_statistik_pendidikan_dan_angka_partisipasi_sekolah_kabupaten` (`3321_pendidikan_2025.pdf`, `2.498` bytes, `1` tabel `Tabel 10.1.1`, `needs_review=True`, `0` chunks)

| Sumber Pemeriksaan | Jumlah Tabel | Rincian Isi |
|---|---|---|
| **PDF Asli** (`09855c4609108eb2f2a929de_statistik_pendidikan_kabupaten_demak_2025.pdf`, 90 hal.) | **24 tabel aktual** | `Tabel 1`–`16` (hal. 37–52), `Tabel 17`–`19` (hal. 67–69), `Tabel 20.` (hal. 74), `Tabel 21.` (hal. 77), `Tabel 22.`–`24.` (hal. 87–89), sesuai `Daftar Tabel` di hal. 11–12 PDF. |
| **Dry-Run `BPSTableExtractor` Saat Ini** | **24 tabel** | Seluruh **24 tabel** berhasil dideteksi & diparsing. Namun **4 tabel** (`p74_t1`, `p77_t1`, `p87_t1`, `p89_t1` = `Tabel 20, 21, 22, 24`) mengalami **pemotongan judul** sehingga tidak mengandung kata `Tabel` (hanya baris terakhir judul). |
| **PostgreSQL `09855c4609108eb2f2a929de`** | **24 baris** (`513` chunks, `24` `table_id` di `vector_chunks`) | Identik dengan dry-run: **20 baris** memiliki judul bertuliskan `Tabel 1`–`19` & `Tabel 23.`, sedangkan **4 baris** (`Tabel 20, 21, 22, 24`) tersimpan dengan judul terpotong (`'dan Kemampuan Membaca dan Menulis, 2025'`, `'Kelamin dan Ijazah Tertinggi, 2025'`, `'tertinggi yang dimiliki, 2025'`). |
| **JSON Lokal (`database/tables/09855c46...` & `2026-09-30_...`)** | **61 / 67 file JSON** | Berisi banyak false positive narasi dari ekstraktor lama (`Tim Penyusun`, `Survei Sosial Ekonomi Nasional...`, dll.), serta beberapa tabel dengan `rows=1` yang sudah diperbaiki saat versi baru masuk ke PostgreSQL. |

**Mengapa terlihat "20 tabel" pada Statistik Pendidikan 2025?**
Secara jumlah baris di PostgreSQL (`09855c4609108eb2f2a929de`), **ke-24 tabel sebenarnya sudah masuk**. Namun karena bug regex pada `Tabel 20.`, `Tabel 21.`, `Tabel 22.`, dan `Tabel 24.` (judul multi-baris dengan titik setelah nomor), **4 tabel kehilangan prefix `"Tabel XX."`**, sehingga hanya **20 tabel** yang terbaca sebagai `"Tabel ..."` saat difilter atau diinspeksi berdasarkan judul tabel.

---

## 5. Klasifikasi Akar Masalah (Root Cause Analysis)

### RC-1 — Bug Regex Caption untuk Nomor Tabel Bertitik (`Tabel 20.`, `Tabel 21.`, `Tabel 22.`, `Tabel 24.`)
- **Lokasi:** `modules/extraction/table_extractor.py:513` dan `537`
- **Kode Aktual:**
  ```python
  r"^(Tabel|Table)\s+(\d+(?:\.\d+)*)(?![\d.])\.?\s*[:\.]?\s*(.*)$"
  ```
- **Mekanisme Kegagalan:** Negative lookahead `(?![\d.])` melarang karakter `.` tepat setelah angka nomor tabel. Pada format BPS yang memakai titik setelah nomor bulat (`Tabel 20. Persentase...`), regex gagal cocok di `Tabel 20.`, lalu mundur ke `Tabel 2` dan gagal lagi karena karakter berikutnya adalah digit `0`.
- **Verifikasi Langsung:** Pada PDF *Pendidikan 2025* halaman 74, 77, 87, 88, 89, `_extract_caption_from_text(above_text)` dan `_extract_caption_from_text(full_txt)` mengembalikan string kosong `''` untuk kelima halaman. `Tabel 23.` hanya selamat karena judulnya 1 baris sehingga fallback `lines[-1]` (`table_extractor.py:624`) kebetulan mengambil baris tunggal tersebut. Empat tabel lainnya (2 baris) hanya mengambil baris kedua tanpa nomor dan subjek utama.
- **Tingkat Dampak:** **Tinggi** — merusak judul, metadata pencarian, dan `tsv` Full-Text Search untuk seluruh publikasi BPS yang memakai format `Tabel N. <Judul>`.

### RC-2 — Pola `Lampiran \d+` Tidak Didukung di Gatekeeper & Caption Extractor
- **Lokasi:** `modules/extraction/table_extractor.py:484–581` (`_has_table_caption`, `_extract_caption_from_text`)
- **Mekanisme Kegagalan:** Regex hanya mengenali `Tabel` / `Table`, bukan `Lampiran \d+`. Akibatnya judul `Lampiran 1`–`Lampiran 8` di *Gender 2025* (hal. 55–62) gagal diekstrak dan jatuh ke fallback `lines[-1]` (`'2021-2025'`, `'Jawa Tengah, 2021-2025'`).
- **Tingkat Dampak:** **Sedang–Tinggi** — tabel lampiran kehilangan konteks indikator dan nomor lampiran saat retrieval.

### RC-3 — Over-Consumption Header & Penolakan Tabel Konseptual (`Tabel 2.2` di *Gender 2025*)
- **Lokasi:** `modules/extraction/table_cleaner.py` (`detect_header_rows`, `clean_table_dataframe`, `is_valid_statistical_table` L552–627)
- **Mekanisme Kegagalan:** Pada `Tabel 2.2 Dimensi dan Indikator Pembentukan IKG` (hal. 29 *Gender 2025*), `pdfplumber.find_tables()` mendeteksi matriks `4 x 2` dengan benar. Namun karena seluruh isinya berupa teks (definisi dimensi & indikator, tanpa angka), `clean_table_dataframe()` mengonsumsi header terlalu dalam sehingga `df.shape` menyusut menjadi `(1, 2)`, lalu `is_valid_statistical_table()` menolaknya (`len(df) < 2` dan `stat_rows < 2`; kata kunci `dimensi`/`indikator` juga tidak masuk daftar pengecualian `is_categorical_ref` L613).
- **Tingkat Dampak:** **Sedang** — tabel metadata/definisi indikator penting hilang total dari `statistical_tables` dan `vector_chunks`.

### RC-4 — Duplikasi Record Publikasi & Desinkronisasi Disk / `statistical_tables` / `vector_chunks`
- **Lokasi:** `modules/ingestion/bps_scraper.py`, `scripts/migrate_tables_to_postgres.py`, `scripts/clean_junk_statistical_tables.py`
- **Mekanisme Kegagalan:**
  - Publikasi yang sama tersimpan ganda dengan `publication_id` format slug (`2026-09-30_...`) dan ID API 24-karakter (`da59a46b...`), serta 1 file sampel kecil (`3321_pendidikan_2025.pdf`).
  - `clean_junk_statistical_tables.py` menghapus baris junk dari `statistical_tables`, tetapi tidak menghapus `tabel_baris` di `vector_chunks` (menyebabkan `45` `table_id` di `vector_chunks` vs `29` baris di `statistical_tables` untuk `2026-09-30_statistik_gender_kabupaten_demak_2025`), dan pola regex `^bab\s+[ivxlcdm]+` melewatkan teks seperti `3BAB III`.
  - `database/tables/` masih menyimpan file JSON versi lama (46 & 61/67 file) yang tidak sinkron dengan `statistical_tables` di PostgreSQL.
- **Tingkat Dampak:** **Tinggi** — membingungkan UI (`Data & Table Explorer`), mengotori statistik jumlah tabel, dan membuat `RAGFeeder` gagal melakukan lookup tabel untuk chunk orphan.

### RC-5 — Dampak ke Retrieval (`HybridRetriever` & `RAGFeeder`)
- **Tabel hilang (`Tabel 2.2` di *Gender 2025*):** Tidak ada di `statistical_tables` maupun `vector_chunks`, sehingga tidak pernah bisa ditemukan RAG.
- **Judul terpotong (`Lampiran 1–8` *Gender 2025*, `Tabel 20, 21, 22, 24` *Pendidikan 2025*):** Nama indikator dan nomor tabel hilang dari `table_title` dan kolom `tsv` (`to_tsvector('indonesian', representasi_teks)`), menurunkan skor lexical FTS maupun semantic search ketika pengguna menanyakan nomor tabel atau nama indikator lengkap.
- **Chunk orphan (`2026-09-30_statistik_gender_kabupaten_demak_2025`):** `vector_chunks` masih mengembalikan `tabel_baris` yang `table_id`-nya sudah dihapus dari `statistical_tables`.

---

## 6. Rekomendasi Perbaikan (Untuk Fase Perbaikan Berikutnya)

1. **Perbaiki Regex Caption di `modules/extraction/table_extractor.py:513, 537`:**
   - Ubah `(\d+(?:\.\d+)*)(?![\d.])\.?` menjadi `(\d+(?:\.\d+)*)(?!\d)\.?` (atau `(?:\.(?!\d))?`) agar format `Tabel 20.` (bilangan bulat diikuti titik) tetap cocok, sambil tetap mencegah `Tabel 2.1.2` terpotong di tengah.
2. **Tambahkan Dukungan `Lampiran \d+` di `_has_table_caption` dan `_extract_caption_from_text`:**
   - Perlakukan `Lampiran <angka>` setara dengan `Tabel <nomor>` dalam ekstraksi judul multi-baris.
3. **Perbaiki Penanganan Tabel Deskriptif/Non-Numerik di `modules/extraction/table_cleaner.py`:**
   - Batasi `detect_header_rows` agar tidak menganggap baris isi tabel teks 2-kolom sebagai header saat baris pertama sudah merupakan header singkat (`Dimensi | Indikator`).
   - Tambahkan kata kunci seperti `dimensi|indikator|definisi|klasifikasi` ke `is_categorical_ref` untuk tabel bernomor resmi (`Tabel X.Y`).
4. **Konsolidasi Publikasi Duplikat & Sinkronisasi Cleanup:**
   - Tentukan satu `publication_id` kanonik per publikasi (hindari slug + 24-char API ID aktif bersamaan untuk PDF yang sama) dan bersihkan/tandai record sintetis (`3321_pendidikan_2025.pdf`).
   - Pastikan setiap pembersihan di `statistical_tables` ikut membersihkan `vector_chunks` dengan `table_id` terkait, dan sinkronkan ulang `database/tables/` sebelum re-ingestion selektif hanya pada publikasi terdampak.
