# Adobe InDesign Table Extraction, Year Formatting, & Server PDF Sync Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mengatasi cacat ekstraksi PDF buatan Adobe InDesign (judul `Tabel` dan nomor terpisah, baris judul masuk ke header seperti pada SKD 2025 Hal. 52, tabel bergaris `rects` tanpa `lines` seperti pada Profil Ketenagakerjaan 2025 Hal. 33 & 38, serta sisa prefix watermark di depan teks), memperbaiki format kolom `Tahun` (`2021` bukan `2.021`) di Explorer, memperbarui sampel publikasi di PostgreSQL agar langsung terlihat bersih di browser, serta men-deploy dan mengunduh arsip PDF resmi BPS ke server `10.133.21.24`.

**Architecture:**
- **Frontend/Viewer API (`api/routers/data_viewer.py`):** Menambahkan deteksi konteks kolom `Tahun` pada `format_indonesian_number` / `normalize_table_rows` agar tahun 4 digit (`1900`–`2100`) tidak diberi pemisah ribuan `.` (`2.021` -> `2021`).
- **Ekstraktor InDesign (`modules/extraction/table_cleaner.py`, `modules/extraction/table_extractor.py`):**
  1. `TableCleaner.clean_cell_text`: memisahkan teks multi-baris (`\n`) terlebih dahulu untuk membuang baris-baris pecahan watermark (`'/'`, `':'`, `'s'`, `'p'`, `'d'`, `'i'`, `'o'`, `'g'`, `'d i .'`, dll.) sebelum menggabungkan baris bersih, serta membersihkan prefix noise huruf acak di awal teks non-angka.
  2. `BPSTableExtractor._extract_caption_from_text`: mendukung format caption Adobe InDesign di mana `Tabel 2.9` berdiri sendiri di satu baris di atas judul (`Tabel 2.9\nPersentase Penduduk...`), maupun `Tabel <Judul>\n4.2.2`.
  3. `BPSTableExtractor._strip_embedded_title_row`: membuang `raw[0]` jika gabungan teksnya merupakan baris judul (`^(tabel|table)\s+\d`) yang ikut tertangkap di dalam border box (mengatasi header raksasa pada SKD 2025 Hal. 52).
  4. `BPSTableExtractor._extract_rect_ruled_table`: ketika `find_tables(vertical_strategy="lines")` mengembalikan 0 tabel namun halaman memiliki `rects` garis horizontal InDesign (`width > 15` dan `height < 5`) di bawah judul tabel, menghitung bounding box tabel secara presisi dari batas `rects` tersebut (berhenti sebelum paragraf narasi di bawah tabel) lalu mengekstraknya melalui `_split_merged_columns_from_words` alih-alih pemotongan kata yang merusak di `_extract_borderless_table`.
- **Verifikasi & Re-Ekstraksi Sampel (`scripts/verify_sample_extraction.py`):** Memperbaiki argumen `--pages` per `--doc-id` (mendukung `doc_id:pages`), menguji keempat publikasi sampel yang dilaporkan pengguna (*Gender 2025* Hal. 24 & 33, *Profil Ketenagakerjaan 2025* Hal. 33 & 38, *SKD 2025* Hal. 52, *Dempet 2026* Hal. 64 & 66), dan memperbarui baris tabel sampel tersebut di PostgreSQL secara aman (`--apply` setelah verifikasi user).
- **Server Deployment & Unduh PDF (`10.133.21.24:/home/bpsdemak/apps/RAG3321`):** Menjalankan deploy standar (`git pull`, `docker compose up -d --build`) dan mengunduh koleksi PDF resmi BPS via `BPSWebApiClient` ke `data_publikasi/demak/` di server (disk tersedia `32 GB` dari `146 GB`, `chmod +x` pada `deploy.sh` sudah dicek aman).

**Tech Stack:** Python 3.10+/3.13, `pdfplumber`, `pandas`, FastAPI, PostgreSQL (`psycopg2`, `pgvector`), Docker Compose (`10.133.21.24`), `unittest` / `pytest`.

**Spec:** Masukan dan 3 screenshot pengguna pada `2026-11-30 15:39` (*Gender 2025* Hal. 33 `2.021`, *Profil Ketenagakerjaan 2025* Hal. 33 & 38 kolom terpotong, *SKD 2025* Hal. 52 prefix watermark & judul masuk header, dan permintaan unduh PDF + deploy di server `10.133.21.24`).

## Global Constraints

- **Database safety:** Jangan pernah melakukan `DROP`, `TRUNCATE`, atau menghapus tabel/database produksi di PostgreSQL (`bps_rag3321`). Pembaruan baris sampel hanya melalui `UPDATE` / `ON CONFLICT DO UPDATE` setelah hasil *dry-run* terverifikasi bersih.
- **Server safety (`10.133.21.24`):** Jangan mengedit file konfigurasi server (`.env`, `docker-compose.yml`) tanpa konfirmasi pengguna; gunakan hanya alur deploy standar (`git pull`, `docker compose up -d --build`) dan skrip ingestion/download yang tidak menghapus data.
- **Integritas statistik BPS:** Nilai `0` tetap `ZERO`, tanda `-` tetap `NIL`, dan angka tahun 4-digit pada kolom tahun tidak diberi titik ribuan.

## Review Focus

1. **Angka ribuan sah `2.021` pada kolom jumlah vs tahun `2021` pada kolom `Tahun`:** Jika kolom bertema jumlah penduduk memiliki nilai `2021` (jiwa), nilai tersebut tetap diformat `2.021`; hanya kolom bertema `Tahun` (atau judul kolom mengandung `tahun`/`year`/`periode`) yang menjaga angka 4-digit `1900..2100` tanpa titik (`2021`). -> *Ditest di Task 1 (`test_year_column_does_not_add_thousand_separator`).*
2. **Pembersihan watermark multi-line di dalam sel tanpa merusak kata biasa:** Menghapus baris `d`, `i`, `o`, `g`, `s`, `p`, `b`, `/`, `:` sebelum menggabungkan `\n` di `clean_cell_text` tidak boleh menghapus angka `'0'` atau huruf tunggal kapital header seperti `'P'` atau `'L'`, dan tidak boleh memotong huruf pertama kata seperti `'Informasi'` atau `'Kesesuaian'`. -> *Ditest di Task 2 (`test_clean_cell_text_strips_multiline_watermark_keeps_text`).*
3. **Baris judul di dalam `raw[0]` (`SKD 2025` Hal. 52) vs header tabel sah:** Hanya baris `raw[0]` yang gabungan non-kosongnya cocok dengan `^(tabel|table)\s+\d` yang dibuang sebagai baris judul (bukan baris header asli seperti `['No.', 'Atribut Pelayanan', ...]`). -> *Ditest di Task 2 (`test_strip_embedded_title_row_extracts_clean_headers`).*
4. **Deteksi tabel `rects` InDesign berhenti sebelum paragraf narasi (`Ketenagakerjaan 2025` Hal. 33):** Pada halaman yang memiliki tabel `Tabel 2.9` di atas dan narasi `2.4.5. Status Pekerjaan` di bawah tanpa tag `Sumber:`, batas `rects` harus membatasi bbox hanya sampai garis bawah tabel (`Pertanian`..`Jumlah`) tanpa menelan paragraf narasi. -> *Ditest di Task 3 (`test_rect_ruled_indesign_table_excludes_narrative_below`).*
5. **Batas ruang disk server saat unduh PDF (`10.133.21.24`):** Server saat ini memiliki sisa disk `32 GB`; skrip pengunduhan PDF harus memeriksa sisa ruang disk minimal (mis. berhenti aman jika sisa disk `< 5 GB`) dan melewati file yang sudah terunduh (`idempotent`). -> *Ditest / dicek di Task 4.*

---

### Task 1: Fix Format Tahun (`2021` bukan `2.021`) di `api/routers/data_viewer.py`

**Files:**
- Modify: `api/routers/data_viewer.py`
- Modify: `tests/test_data_viewer_human_readable.py`

**Interfaces:**
- Modifies:
  - `format_indonesian_number(val: Any, is_year_col: bool = False) -> Tuple[str, str]` — backward-compatible default `is_year_col=False`; when `is_year_col=True` and `val` is an int/whole-float in `1900 <= val <= 2100`, returns `(str(int(val)), "NORMAL")`.
  - `normalize_table_rows(raw_headers: List[Any], raw_rows: List[Any]) -> List[Dict[str, Any]]` — detects `year_col_flags = [bool(re.search(r'\b(tahun|thn|year|periode)\b', h, re.I)) for h in clean_headers]` and passes `is_year_col=year_col_flags[idx]` to `format_indonesian_number`.

- [ ] **Step 1: Write failing unit test `test_year_column_does_not_add_thousand_separator` in `tests/test_data_viewer_human_readable.py`**

Verify:
- `normalize_table_rows(["Tahun", "Jumlah_Penduduk"], [[2021, 2021], [2025, 105432]])` -> row 0 displays `["2021", "2.021"]`, row 1 displays `["2025", "105.432"]`.

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_data_viewer_human_readable.py -v`
Expected: FAIL (`"2.021" != "2021"`).

- [ ] **Step 3: Implement `is_year_col` handling in `format_indonesian_number` and `normalize_table_rows` in `api/routers/data_viewer.py`**

- [ ] **Step 4: Run tests to verify they pass**

Run: `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_data_viewer_human_readable.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add api/routers/data_viewer.py tests/test_data_viewer_human_readable.py
git commit -m "fix(data_viewer): avoid thousand separators on 4-digit years in Tahun columns"
```

---

### Task 2: Fix Pembersihan Sel Multiline Watermark & Baris Judul di Dalam `raw_matrix` (`table_cleaner.py` & `table_extractor.py`)

**Files:**
- Modify: `modules/extraction/table_cleaner.py`
- Modify: `modules/extraction/table_extractor.py`
- Modify: `tests/test_table_extraction_quality.py`

**Interfaces:**
- Modifies in `TableCleaner` (`modules/extraction/table_cleaner.py`):
  - `clean_cell_text(val: Any) -> str` — splits `val` on `\n` BEFORE collapsing whitespace, drops individual lines matching `cls.is_watermark_noise(line)` (except single uppercase headers `len == 1 and isupper()` and statistical symbols), strips leading/trailing watermark-token prefixes on remaining text lines (e.g. `r"^(?:(?:/\s*)+:\s*|(?:[a-z]\s+){2,}[.:]?\s*)"` when followed by a capitalized Indonesian word like `Informasi...`, keeping `1.` or normal words intact), then joins lines and runs `normalize_merged_words`.
  - `_strip_embedded_title_row(raw_matrix: List[List[Any]]) -> Tuple[List[List[Any]], Optional[str]]` — if `raw_matrix` has `>= 3` rows and the joined cleaned text of `raw_matrix[0]` matches `r"^(tabel|table)\s+\d+(?:\.\d+)*\b"` (meaning the InDesign title frame sits inside `raw[0]`), pops `raw_matrix[0]` and returns `(raw_matrix[1:], extracted_title)`.
  - `clean_table_dataframe` calls `_strip_embedded_title_row` before `detect_header_rows`.
- Modifies in `BPSTableExtractor` (`modules/extraction/table_extractor.py`):
  - `_extract_caption_from_text` — also matches `"Tabel 2.9\nPersentase Penduduk..."` where `Tabel <num>` is alone on line `i` followed by title lines on `i+1..i+2` (stopping at `(1)`, `Sumber`, `Catatan`, or English `Table`).

- [ ] **Step 1: Write failing tests in `tests/test_table_extraction_quality.py`**

Tests:
- `test_clean_cell_text_strips_multiline_watermark_keeps_text`: `clean_cell_text("/\n/\n:\nInformasi pelayanan tersedia") == "Informasi pelayanan tersedia"`, `clean_cell_text("s\np\nKemudahan persyaratan") == "Kemudahan persyaratan"`, `clean_cell_text("d i . Informasi pelayanan tersedia") == "Informasi pelayanan tersedia"`.
- `test_strip_embedded_title_row_extracts_clean_headers`: `raw_matrix` mimicking `SKD 2025` Hal. 52 (`raw[0]` = `['Tabel', '3.2 Tingkat Kepentingan...', ...]`, `raw[1]` = `['No.', 'Atribut Pelayanan', 'Kepentingan', 'Kepuasan', 'Gap']`, `raw[2]` = `['1.', 'Informasi pelayanan tersedia', '9,25', '9,30', '0,05']`) yields clean columns `['No', 'Atribut_Pelayanan', 'Kepentingan', 'Kepuasan', 'Gap']` (NOT `32_Tingkat_Kepentingan...`).
- `test_extract_caption_supports_standalone_tabel_num_line`: `"Tabel 2.9\nPersentase Penduduk Bekerja menurut Lapangan Pekerjaan\nKabupaten Demak, 2025\n(1) (2)"` returns `"Tabel 2.9 Persentase Penduduk Bekerja menurut Lapangan Pekerjaan Kabupaten Demak, 2025"`.

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_table_extraction_quality.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement changes in `modules/extraction/table_cleaner.py` and `modules/extraction/table_extractor.py`**

- [ ] **Step 4: Run tests to verify they pass**

Run: `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_table_extraction_quality.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add modules/extraction/table_cleaner.py modules/extraction/table_extractor.py tests/test_table_extraction_quality.py
git commit -m "fix(extraction): strip multiline watermark cell prefixes, embedded title rows, and standalone InDesign captions"
```

---

### Task 3: Ekstraksi Tabel InDesign Berbasis `rects` Horizontal (`BPSTableExtractor._extract_rect_ruled_table`)

**Files:**
- Modify: `modules/extraction/table_extractor.py`
- Modify: `tests/test_table_extraction_quality.py`

**Interfaces:**
- Produces (in `BPSTableExtractor`, `modules/extraction/table_extractor.py`):
  - `_find_rect_ruled_table_bbox(clean_page: Any) -> Optional[Tuple[float, float, float, float]]` — when `clean_page.lines` has `< 4` lines but `clean_page.rects` contains horizontal-rule rects (`width >= 15.0` and `height <= 5.0`), groups rects sitting below the table caption (`top >= title_y`) into the main table rule cluster (discarding footnote/footer rules separated by large narrative gaps or located below narrative headings like `^\d+\.\d+\.\d+\.`) and returns `(x0, top, x1, bottom)`.
  - `_extract_rect_ruled_table(clean_page: Any) -> Optional[List[List[Any]]]` — extracts words inside the rect-ruled bbox and splits columns cleanly using `_split_merged_columns_from_words(clean_page, bbox, raw_col_count=1)` (without slicing words mid-character!).
- Modifies:
  - `BPSTableExtractor.extract_tables_from_pdf`: In the fallback branch (`if not page_table_added and has_table_title`), tries `_extract_rect_ruled_table(clean_page)` FIRST before falling back to legacy `_extract_borderless_table`.

- [ ] **Step 1: Write failing test `test_rect_ruled_indesign_table_excludes_narrative_below` in `tests/test_table_extraction_quality.py`**

Mock `clean_page` modeled directly on `Profil Ketenagakerjaan 2025` Hal. 33 (`Tabel 2.9`, `rects` spanning `y=108.9..208.0` for `Sektor pekerjaan / Laki-laki / Perempuan / Jumlah` + `(1) (2) (3) (4)` + 4 data rows, followed at `y=240+` by narrative `"2.4.5. Status Pekerjaan"`). Verify `_extract_rect_ruled_table` returns `4` columns and `4` data rows (`Pertanian`, `Manufaktur`, `Jasa`, `Jumlah`) with ZERO narrative words from `2.4.5. Status Pekerjaan`!

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_table_extraction_quality.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `_find_rect_ruled_table_bbox`, `_extract_rect_ruled_table`, and wire into `extract_tables_from_pdf` in `modules/extraction/table_extractor.py`**

- [ ] **Step 4: Run all tests to verify they pass**

Run:
- `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_table_extraction_quality.py -v`
- `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_data_viewer_human_readable.py -v`
- `$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe tests\test_extraction.py -v`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add modules/extraction/table_extractor.py tests/test_table_extraction_quality.py
git commit -m "fix(extraction): extract InDesign rect-ruled tables cleanly without narrative bleed or word slicing"
```

---

### Task 4: Perbaikan `verify_sample_extraction.py`, Uji Real-PDF Ke-4 Publikasi, & Update Sampel Terarah

**Files:**
- Modify: `scripts/verify_sample_extraction.py`
- Modify: `README.md`

**Interfaces:**
- Modifies `scripts/verify_sample_extraction.py`:
  - Support `--target <doc_id>:<p1,p2>` (repeatable) alongside `--doc-id`/`--pages` so multiple documents can each have their own target page list cleanly, AND support full-document re-upsert (`_apply_full_publication_tables`) when `--reextract-doc <doc_id>` is used!
  - Fix any residual chart-label / multi-row-above-header cleanup if seen on `SKD 2025` Hal. 52 (`9,25 Kepentingan`).

- [ ] **Step 1: Update `scripts/verify_sample_extraction.py` with `--target doc_id:p1,p2` and full-document safe upsert mode (`--reextract-doc`)**

- [ ] **Step 2: Run dry-run on all 4 reported publications**

Run:
`$env:PYTHONPATH="."; C:\Users\bpsde\AppData\Local\Programs\Python\Python313\python.exe scripts\verify_sample_extraction.py --target 2026-09-30_statistik_gender_kabupaten_demak_2025:24,33 --target 2026-08-31_profil_ketenagakerjaan_kabupaten_demak_2025:33,38 --target 2026-01-30_analisis_hasil_survei_kebutuhan_data_bps_kabupaten_demak_2025:52 --target 2026-09-28_kecamatan_dempet_dalam_angka_2026:64,66`
Expected: Clean multi-column tables on ALL pages, zero watermark fragments, zero chopped words, zero narrative bleed!

- [ ] **Step 3: (Hanya setelah hasil Step 2 bersih) Update sampel publikasi di PostgreSQL secara non-destruktif (`--reextract-doc ... --apply`) & verifikasi ulang di browser lokal**

Update tabel untuk 4 publikasi sampel di atas menggunakan upsert aman (tanpa `DROP`/`TRUNCATE`), lalu cek ulang `/admin/data` di browser lokal (`http://127.0.0.1:5173/admin/data`) untuk memastikan Gender 2025, Profil Ketenagakerjaan 2025, SKD 2025, dan Dempet 2026 tampil rapi.

- [ ] **Step 4: Update `README.md` Changelog & commit**

```bash
git add scripts/verify_sample_extraction.py README.md
git commit -m "feat(extraction): support InDesign rect-ruled dry-run/apply verification across reported publications"
```

---

### Task 5: Deploy ke Server `10.133.21.24` & Unduh Arsip PDF Resmi BPS

**Files / Server Target:**
- Remote Server: `bpsdemak@10.133.21.24:/home/bpsdemak/apps/RAG3321`
- Optional helper script: `scripts/download_server_pdfs.py` (idempotent, cek sisa disk minimal 5 GB, skip file yang sudah ada, catat `local_file_path` dan `file_size_bytes` / `checksum_sha256` di PostgreSQL agar modal **PDF Viewer** di server langsung bisa membuka PDF lokal!).

- [ ] **Step 1: Create `scripts/download_server_pdfs.py` (idempotent + disk-space guard >= 5 GB free)**

Reads `publications` from PostgreSQL (`SELECT publication_id, title, release_date, pdf_url, local_file_path FROM publications ORDER BY release_date DESC`), resolves direct PDF URL via `BPSWebApiClient` / `view/model/publication`, downloads missing PDFs into `data_publikasi/demak/<year>/<month>/<pub_id>.pdf`, computes SHA-256, and updates `local_file_path`, `file_size_bytes`, `checksum_sha256` in `publications` (`UPDATE`, no delete/drop/truncate). Supports `--limit` and `--dry-run`.

- [ ] **Step 2: Commit & push all changes to `origin/main`**

```bash
git add scripts/download_server_pdfs.py
git commit -m "feat(ingestion): add idempotent BPS PDF archive downloader with disk-space guard"
git push origin main
```

- [ ] **Step 3: Deploy rutin ke server `10.133.21.24:/home/bpsdemak/apps/RAG3321` (konfirmasi user terlebih dahulu sebelum menjalankan unduhan massal PDF di server)**

Run routine deploy (`git pull origin main` and `docker compose up -d --build` / `./deploy.sh`), verify container `rag3321-web` healthy on port `8007`, and run `scripts/download_server_pdfs.py` (first `--limit 20` or full batch per persetujuan user).
