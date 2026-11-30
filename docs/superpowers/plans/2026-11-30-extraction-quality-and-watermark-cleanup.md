# Extraction Quality, Semi-Bordered Table Splitting, & Watermark Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mengatasi dua cacat kualitas tabel yang terungkap saat verifikasi manual di `/admin/data`: (1) menyaring tabel sampah watermark (`"Tabel Statistik"` berisi potongan `d i`, `o g`, `s p b`) dan menyamakan hitungan total tabel di API Explorer (`data_viewer.py`), serta (2) memperbaiki ekstraktor PDF (`table_extractor.py`, `table_cleaner.py`, `ocr_handler.py`) agar tabel semi-bordered/borderless terpecah menjadi kolom yang benar, baris data tidak tertelan ke header, dan spasi antar kata tidak hilang.

**Architecture:**
- **Lapisan Filter & Kualitas Explorer (`api/routers/data_viewer.py`):** Menyatukan logika SQL `VALID_STAT_TABLE_SQL` untuk seluruh endpoint (`/publications`, `/verify`, `/tables`) sehingga angka total konsisten; mewajibkan nomor tabel (`^(tabel|table)\s+\d`) sehingga judul fallback `"Tabel Statistik"` tertolak; menambahkan deteksi tabel sampah watermark di `is_valid_statistical_table` (cek rasio sel 1–3 huruf fragmen watermark & keberadaan angka); dan menyertakan field `quality_warning` pada detail tabel jika terdeteksi potensi kolom numerik tergabung (mis. `"18 18 0 0"`).
- **Lapisan Ekstraksi & Pembersihan PDF (`modules/extraction/`):** Memperbaiki `TableCleaner.detect_header_rows` agar baris berisi angka desimal/spasi tidak ditelan sebagai header; memperbaiki `TableCleaner.clean_cell_text` & `BPSTableExtractor._extract_table_context` dengan `x_tolerance=2` + normalisasi spasi kata; menambahkan fallback `vertical_strategy="text"` pada `BPSTableExtractor` ketika `vertical_strategy="lines"` menghasilkan kolom tergabung (`<= 2` kolom dengan multi-angka per sel); memperketat `TableCleaner.is_valid_statistical_table` agar tidak pernah meloloskan matriks pecahan watermark.
- **Uji Re-Ekstraksi Sampel Nyata (`scripts/reextract_sample_publications.py`):** Skrip CLI non-destruktif untuk menguji ulang ekstraksi 2 publikasi sampel (*Statistik Gender Kabupaten Demak 2025* & *Kecamatan Dempet Dalam Angka 2026*) dan menampilkan ringkasan sebelum/sesudah (dengan flag `--apply` hanya jika diizinkan oleh admin).

**Tech Stack:** Python 3.10+, `pdfplumber`, `PyMuPDF` (`fitz`), `pandas`, FastAPI, PostgreSQL (`psycopg2`), Vue 3 (`ProofOfDataDrawer.vue`, `PublicationConversionModal.vue`), `unittest` / `pytest`.

**Spec:** Hasil inspeksi manual pengguna pada `2026-11-30` terhadap 2 screenshot nyata dari `/admin/data`:
1. `2026-09-30_statistik_gender_kabupaten_demak_2025_p24_t1` (*Tabel 2.1 BatasMinimum danMaksimum Indikator IPG*: kata menempel, kolom kanan tergabung menjadi `"18 18 0 0"`, baris pertama `82,5 87,5 17,5 22,5` masuk ke header sebagai `825 875 175 225`).
2. `2026-09-28_kecamatan_dempet_dalam_angka_2026` Hal. 64 & 66 (*Tabel Statistik*: sampah watermark `d i`, `o g`, `s p b`, `. b a`, `k k`, `a m e`).

## Global Constraints

- **Database safety:** Jangan pernah menjalankan `DROP`, `TRUNCATE`, atau menghapus tabel/data produksi di PostgreSQL (`bps_rag3321`). Pembersihan tampilan di UI dilakukan melalui filter `SELECT` & pembaruan ekstraktor yang diuji di lokal terlebih dahulu sebelum re-ingesti.
- **Integritas statistik BPS:** Pertahankan simbol `-` sebagai `NIL` (bukan `0`) dan angka `0` sebagai `ZERO`. Jangan mengubah angka desimal Indonesia secara destruktif.
- **Konsistensi filter:** Seluruh endpoint `data_viewer.py` (`/publications`, `/publication/{doc_id}/tables`, `/publication/{doc_id}/verify`, `/publication/{doc_id}/conversion-preview`, `/tables`) wajib memakai aturan validasi tabel yang seragam.

## Review Focus

1. **Judul `"Tabel Statistik"` & varian bahasa Inggris `"Table ..."`:** Judul default `"Tabel Statistik"` tanpa nomor harus ditolak, tetapi judul valid seperti `"Tabel 2.1 ..."`, `"Table 3.1.2 ..."`, atau `"Jumlah Penduduk ..."` tetap diterima. -> *Ditest di Task 1 (`test_rejects_generic_tabel_statistik_and_watermark_cells`).*
2. **Sel tabel yang sah berisi kode singkat (mis. `"L"`, `"P"`, `"SD"`, `"MI"`):** Pemfilteran pecahan watermark (`d i`, `o g`, `s p b`) tidak boleh menolak tabel statistik asli yang hanya kebetulan memiliki kolom jenis kelamin `L`/`P` atau jenjang `SD` yang punya banyak angka statistik valid. -> *Ditest di Task 1 & Task 2 (`test_keeps_legit_short_code_tables_with_numbers`).*
3. **Header multi-baris vs baris data pertama:** Baris header bisa memiliki catatan unit `(1)`, `(2)`, `(3)` atau tahun `2024`, `2025` (yang hanya berisi angka tahun 4 digit!), sedangkan baris data pertama berisi indikator teks + beberapa angka metrik (`82,5`, `18 18 0 0`). `detect_header_rows` harus membedakan tahun header vs baris data numerik. -> *Ditest di Task 2 (`test_detect_header_rows_stops_at_numeric_or_merged_data_row`).*
4. **Pemulihan spasi kata tidak merusak istilah/singkatan:** Pemisahan *camelCase* (`BatasMinimum` -> `Batas Minimum`) tidak boleh memecah singkatan berhuruf besar semua seperti `IPG`, `PDRB`, `BPS`, `KB`, `SD`, `SLTP`, atau satuan seperti `km2`, `m2`. -> *Ditest di Task 2 (`test_normalize_merged_words_preserves_acronyms`).*
5. **Fallback semi-bordered tidak merusak tabel grid yang sudah rapi:** Retry dengan `vertical_strategy="text"` hanya dipakai jika tabel hasil `lines` punya `<= 2` kolom namun sel datanya mengandung banyak token angka yang terpisah spasi, atau jika `text` menghasilkan lebih banyak kolom yang valid secara numerik. -> *Ditest di Task 3 (`test_semi_bordered_table_splits_merged_numeric_columns`).*

---

### Task 1: Backend Explorer Watermark Filter & Count Consistency (`api/routers/data_viewer.py`)

**Files:**
- Modify: `api/routers/data_viewer.py`
- Modify: `tests/test_data_viewer_human_readable.py`

**Interfaces:**
- Produces (in `api/routers/data_viewer.py`):
  - `VALID_STAT_TABLE_SQL: str` — single SQL predicate enforcing `table_title ~* '^(tabel|table)\s+\d'` (or clean indicator prefix) + rejecting generic `"Tabel Statistik"` and narrative/TOC patterns.
  - `is_watermark_garbage_table(cols: Optional[List[Any]], records: Optional[List[Any]]) -> bool` — detects tables whose columns/cells match BPS diagonal watermark tokens (`d i`, `o g`, `s p b`, `. b a`, `k k`, `a m e`, `. o`, `g .`) or have >=60% 1–2 char non-numeric tokens and zero real statistical numbers.
  - `detect_merged_column_warning(records: Optional[List[Any]]) -> Optional[str]` — returns a human warning string if multiple cells contain 3+ space-separated numbers (e.g. `"18 18 0 0"`), indicating merged columns from legacy PDF extraction.
- Modifies:
  - `is_valid_statistical_table(...)` -> requires digit after `Tabel/Table` (`r'^(tabel|table)\s+\d'`) AND rejects when `is_watermark_garbage_table(cols, records)` is True.
  - `get_publications_list`, `verify_publication`, `get_statistical_tables` -> all share `VALID_STAT_TABLE_SQL` (fixing the `10.153` vs `11.358` discrepancy!).
  - `get_table_detail` & `get_publication_conversion_preview` -> include `"quality_warning": Optional[str]` in table payload.

- [ ] **Step 1: Write failing unit tests in `tests/test_data_viewer_human_readable.py`**

Add tests:
- `test_rejects_generic_tabel_statistik_and_watermark_cells`: verifies `is_valid_statistical_table("Tabel Statistik", cols=["Kolom 1", "d i"], records=[{"Kolom 1": "s p b", "d i": "o g"}])` returns `False`.
- `test_keeps_legit_short_code_tables_with_numbers`: verifies `is_valid_statistical_table("Tabel 4.1 Jumlah Siswa Menurut Jenjang", cols=["Jenjang", "L", "P"], records=[{"Jenjang": "SD", "L": 1240, "P": 1190}])` returns `True`.
- `test_detect_merged_column_warning`: verifies `"18 18 0 0"` triggers non-empty `quality_warning`, whereas clean single numbers (`18`) return `None`.

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONPATH="."; py -3.13 tests\test_data_viewer_human_readable.py -v`
Expected: FAIL (`ImportError` / assertion failure because `"Tabel Statistik"` currently returns `True`).

- [ ] **Step 3: Implement `VALID_STAT_TABLE_SQL`, `is_watermark_garbage_table`, `detect_merged_column_warning`, and `quality_warning` in `api/routers/data_viewer.py`**

Update `is_valid_statistical_table`, replace duplicated SQL `WHERE` fragments in `get_publications_list`, `verify_publication`, and `get_statistical_tables` with `VALID_STAT_TABLE_SQL` (aliased safely with `st.` when needed via helper `_valid_table_sql(alias="")`), and surface `quality_warning` in `/table/{table_id}` and `/publication/{doc_id}/conversion-preview`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `$env:PYTHONPATH="."; py -3.13 tests\test_data_viewer_human_readable.py -v`
Expected: PASS (all tests green).

- [ ] **Step 5: Commit**

```bash
git add api/routers/data_viewer.py tests/test_data_viewer_human_readable.py
git commit -m "fix(data_viewer): filter watermark tables, unify valid-table SQL count, and flag merged columns"
```

---

### Task 2: Fix `TableCleaner` Word Spacing, Header Boundary Detection, & Watermark Rejection (`modules/extraction/table_cleaner.py`)

**Files:**
- Modify: `modules/extraction/table_cleaner.py`
- Modify: `tests/test_extraction.py` (or create `tests/test_table_extraction_quality.py` runnable with `unittest` & `pytest`)

**Interfaces:**
- Produces (in `TableCleaner`, `modules/extraction/table_cleaner.py`):
  - `normalize_merged_words(text: str) -> str` — splits camelCase/PascalCase merges (`BatasMinimum` -> `Batas Minimum`, `AngkaHarapanLamaSekolah` -> `Angka Harapan Lama Sekolah`) and common glued prepositions (`danMaksimum` -> `dan Maksimum`, `Pengeluaranper` -> `Pengeluaran per`) while preserving all-caps acronyms (`IPG`, `PDRB`, `BPS`) and units (`km2`).
- Modifies (in `TableCleaner`):
  - `clean_cell_text(val)` -> runs `normalize_merged_words` after stripping watermarks.
  - `detect_header_rows(raw_matrix, max_scan=4)` -> recognizes rows with multi-number space-separated cells (`"82,5 87,5 17,5 22,5"` or `"18 18 0 0"`) as data rows (unless the row is purely column indices `(1) (2) (3)` or 4-digit years `2023 2024 2025`), stopping header scan BEFORE row 1!
  - `is_valid_statistical_table(df, title)` -> rejects generic `"Tabel Statistik"` without number, rejects matrices where >=50% of non-empty cells are watermark fragments (`d i`, `o g`, `s p b`, single-letter tokens from `https://demakkab.bps.go.id`), and requires at least 2 real numeric/statistical rows.

- [ ] **Step 1: Write failing unit tests in `tests/test_table_extraction_quality.py`**

Tests covering:
- `test_normalize_merged_words_preserves_acronyms`: `"Tabel 2.1BatasMinimum danMaksimum Indikator IPG"` -> `"Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG"`; `"PDRB Kabupaten Demak (km2)"` stays `"PDRB Kabupaten Demak (km2)"`.
- `test_detect_header_rows_stops_at_numeric_or_merged_data_row`: matrix `[["Indikator", "Maksimum Laki-laki Perempuan"], ["Angka Harapan Hidup", "82,5 87,5 17,5 22,5"], ["Angka Harapan Lama Sekolah", "18 18 0 0"]]` returns `header_depth == 1` (NOT `2`!).
- `test_cleaner_rejects_watermark_fragment_matrix`: DataFrame with `[["Kolom_1", "d i"], ["s p b", "o g"], [". b a", "o g"], ["k k", "o g"]]` and title `"Tabel Statistik"` returns `False`.

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONPATH="."; py -3.13 tests\test_table_extraction_quality.py -v`
Expected: FAIL (`AttributeError` / `header_depth` == 2 instead of 1 / `True` instead of `False`).

- [ ] **Step 3: Implement `normalize_merged_words`, improved `detect_header_rows`, and strict `is_valid_statistical_table` in `modules/extraction/table_cleaner.py`**

Implement cleanly without breaking existing `tests/test_extraction.py` or `tests/test_statistical_semantics.py` contracts.

- [ ] **Step 4: Run tests to verify they pass**

Run: `$env:PYTHONPATH="."; py -3.13 tests\test_table_extraction_quality.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add modules/extraction/table_cleaner.py tests/test_table_extraction_quality.py
git commit -m "fix(extraction): repair word spacing, header-data boundary detection, and watermark table rejection"
```

---

### Task 3: Fix `BPSTableExtractor` & `BPSOCRHandler` Semi-Bordered Column Splitting & Word Tolerance

**Files:**
- Modify: `modules/extraction/table_extractor.py`
- Modify: `modules/extraction/ocr_handler.py`
- Modify: `tests/test_table_extraction_quality.py`

**Interfaces:**
- Produces (in `BPSTableExtractor`, `modules/extraction/table_extractor.py`):
  - `_has_merged_numeric_cells(raw_matrix: List[List[Any]]) -> bool` — returns `True` if >=2 data rows contain cells with 3+ space-separated numbers (e.g. `"18 18 0 0"` or `"82,5 87,5 17,5 22,5"`).
  - `_split_merged_columns_from_words(page, bbox) -> Optional[List[List[Any]]]` — uses `page.crop(bbox).extract_words(x_tolerance=2, y_tolerance=3)` + x-coordinate clustering (or `find_tables(vertical_strategy="text", horizontal_strategy="lines", text_x_tolerance=2)`) to recover separate columns when `vertical_strategy="lines"` collapsed them.
- Modifies:
  - `BPSTableExtractor.extract_tables_from_pdf`: passes `text_x_tolerance=2` when extracting; if `raw_matrix` has `<= 3` columns and `_has_merged_numeric_cells(raw_matrix)` is True, automatically runs `_split_merged_columns_from_words` on `tbl.bbox` and prefers the split matrix if it yields more valid columns (`num_cols > len(raw_matrix[0])`).
  - `BPSTableExtractor._extract_table_context`: applies `TableCleaner.normalize_merged_words` to `table_title`, `source`, and `notes`, and never falls back to `"Tabel Statistik"` when no `Tabel/Table` caption or valid statistical title exists (sets `""` so gatekeeper drops untitled border boxes).
  - `BPSOCRHandler.extract_table_from_page` (`modules/extraction/ocr_handler.py`): drops individual OCR boxes matching `TableCleaner.is_watermark_noise(b["text"])` BEFORE `_group_into_lines` so diagonal watermark letters never merge into valid lines/headers.

- [ ] **Step 1: Write failing tests in `tests/test_table_extraction_quality.py`**

Tests covering:
- `test_has_merged_numeric_cells_detects_collapsed_columns`: `[["Indikator", "Vals"], ["HLS", "18 18 0 0"], ["RLS", "15 15 0 0"]]` returns `True`; normal single-value cells return `False`.
- `test_semi_bordered_table_splits_merged_numeric_columns`: synthetic word-box fixture matching *Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG* (with 4 numeric columns at distinct `x0` positions) splits into `5` columns (`Indikator` + 4 value columns), NOT `2` merged columns!
- `test_ocr_filters_watermark_boxes_before_line_grouping`: OCR boxes containing `"d"`, `"i"`, `"o"`, `"g"`, `"s"`, `"p"`, `"b"` do not form a `"Tabel Statistik"` table.

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONPATH="."; py -3.13 tests\test_table_extraction_quality.py -v`
Expected: FAIL (`AttributeError` / missing methods).

- [ ] **Step 3: Implement semi-bordered column splitter, `x_tolerance=2`, empty fallback title guard, and OCR pre-box watermark filter**

Implement in `modules/extraction/table_extractor.py` and `modules/extraction/ocr_handler.py`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `$env:PYTHONPATH="."; py -3.13 tests\test_table_extraction_quality.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add modules/extraction/table_extractor.py modules/extraction/ocr_handler.py tests/test_table_extraction_quality.py
git commit -m "fix(extraction): split semi-bordered numeric columns, set x_tolerance, and filter OCR watermark boxes"
```

---

### Task 4: Frontend Quality Warning Banner in `ProofOfDataDrawer.vue` & `PublicationConversionModal.vue`

**Files:**
- Modify: `frontend/src/components/admin/data-explorer/ProofOfDataDrawer.vue`
- Modify: `frontend/src/components/admin/data-explorer/PublicationConversionModal.vue`

**Interfaces:**
- Consumes: `tableData.quality_warning` (from `/api/data/table/{table_id}`) and `tbl.quality_warning` (from `/api/data/publication/{doc_id}/conversion-preview`).
- Produces: Amber warning banner/pill (`"Perhatian Ekstraksi: Beberapa kolom angka terdeteksi menyatu pada hasil ekstraksi lama — silakan bandingkan dengan PDF asli atau re-ekstrak publikasi ini."`) so admin immediately sees flagged legacy tables without guessing.

- [ ] **Step 1: Add `quality_warning` alert banner in `ProofOfDataDrawer.vue` and warning badge in `PublicationConversionModal.vue`**

Render non-intrusive amber `AlertTriangle` / `AlertCircle` callout whenever `quality_warning` is non-empty.

- [ ] **Step 2: Run frontend Vite production build**

Run: `cd frontend; npm run build`
Expected: Build succeeds with 0 errors.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/admin/data-explorer/ProofOfDataDrawer.vue frontend/src/components/admin/data-explorer/PublicationConversionModal.vue
git commit -m "feat(frontend): display extraction quality warning banner for merged legacy table columns"
```

---

### Task 5: Real-World Sample PDF Verification Script & Re-Test on the 2 Reported Publications

**Files:**
- Create: `scripts/verify_sample_extraction.py`
- Modify: `README.md` (Changelog update for `2026-11-30`)

**Interfaces:**
- Produces: `scripts/verify_sample_extraction.py` with CLI args:
  - `--doc-id` (optional, defaults to testing `2026-09-30_statistik_gender_kabupaten_demak_2025` & `2026-09-28_kecamatan_dempet_dalam_angka_2026`)
  - `--apply` (boolean flag, default `False` = dry-run comparison only, never modifies PostgreSQL unless explicitly passed `--apply` by user!)
  - Downloads PDFs into `data_publikasi/demak/...` if missing locally (using `pdf_url` from PostgreSQL `publications`), runs `BPSTableExtractor` on target pages (hal. 24 for Gender 2025, hal. 64–66 for Dempet 2026), prints exact extracted headers & rows so we verify visually that:
    - Gender 2025 Hal. 24 produces clean separated columns and clean title without `825 875` in header.
    - Dempet 2026 Hal. 64 & 66 produce `0` watermark garbage tables (`d i`, `o g`, `s p b`).

- [ ] **Step 1: Write `scripts/verify_sample_extraction.py` (dry-run by default)**

Implement safe download-if-missing + targeted page extraction + tabular diff printout vs current PostgreSQL `statistical_tables` rows (and optional `--apply` upsert that uses `RAGPipeline._save_to_postgres` / `upsert_chunks` without `DROP` or `TRUNCATE`).

- [ ] **Step 2: Run dry-run verification against the 2 sample publications**

Run: `$env:PYTHONPATH="."; py -3.13 scripts\verify_sample_extraction.py`
Expected: Prints extracted `Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG` with separate columns, and confirms `0` watermark tables on Dempet Hal. 64 & 66.

- [ ] **Step 3: Run full unit test suite & Vite build, update `README.md`, and check local UI**

Run:
- `$env:PYTHONPATH="."; py -3.13 tests\test_data_viewer_human_readable.py -v`
- `$env:PYTHONPATH="."; py -3.13 tests\test_table_extraction_quality.py -v`
- `cd frontend; npm run build`
Expected: All tests PASS and Vite build succeeds.

- [ ] **Step 4: Commit**

```bash
git add scripts/verify_sample_extraction.py README.md
git commit -m "feat(extraction): add dry-run sample PDF extraction verifier and update changelog"
```
