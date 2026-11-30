# Data & Table Explorer Tabs + Human-Readable Publication Conversion & PDF Viewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mendokumentasikan arsitektur & alur sistem (`docs/ARCHITECTURE_AND_SYSTEM_FLOW.md`), memisahkan menu admin Data & Table Explorer (`/admin/data`) menjadi dua tab terpisah (**Katalog Publikasi** vs **Tabel Terindeks**), menyajikan hasil penarikan & konversi PDF (tabel dan narasi) agar ramah dibaca manusia, serta menyediakan modal **PDF Viewer** untuk mengecek dokumen asli BPS secara langsung.

**Architecture:**
- **Dokumentasi Arsitektur:** `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md` menjelaskan alur end-to-end (Web API BPS -> PDF & Ekstraksi -> 2 jalur konsumsi: AI di PostgreSQL JSONB + `pgvector` + FTS `tsvector` tanpa Parquet, dan Admin Human-Readable -> Chatbot Publik) beserta catatan roadmap penarikan langsung API Tabel Statis/Dinamis BPS (`model/statictable` / `model/data`) untuk fase berikutnya.
- **Backend (`api/routers/data_viewer.py`):** Memperkaya `GET /api/data/tables` dengan `doc_title` & `table_number`; memperbaiki `GET /api/data/table/{table_id}` agar `records` (dict/list) selaras dengan `headers` beserta format angka Indonesia (`1.234,56`, status `NIL` vs `ZERO`); menambah `GET /api/data/table/{table_id}/export` (CSV UTF-8 BOM untuk Excel), `GET /api/data/publication/{doc_id}/conversion-preview` (narasi bersih per bab/halaman + preview tabel), dan `GET /api/data/publication/{doc_id}/pdf` (inline PDF streaming dengan validasi path aman).
- **Frontend (`frontend/src/views/admin/DataExplorerView.vue`):** Dipecah sesuai `vue-best-practices` menjadi `PublicationsTab.vue`, `IndexedTablesTab.vue`, `PublicationVerifyModal.vue`, `ProofOfDataDrawer.vue` (Mode Baca Manusia vs Mode Audit AI + Unduh CSV), `PublicationConversionModal.vue` (hasil konversi tabel & narasi publikasi), dan `PublicationPdfModal.vue` (modal viewer PDF terintegrasi + fallback tautan resmi BPS).

**Tech Stack:** Python 3.10+, FastAPI, PostgreSQL 15/16 (`psycopg2`, `pgvector`), Vue 3.5 (`<script setup>`), Tailwind CSS 3.4, Lucide Icons (`lucide-vue-next`), Vite 8, `pytest`.

**Spec:** Permintaan pengguna sesi `2026-11-30` (pemisahan tab publikasi & tabel terindeks, tampilan hasil konversi ramah manusia, penyimpanan JSONB + `pgvector` tanpa Parquet, modal PDF viewer, dan dokumentasi alur sistem + catatan roadmap API tabel BPS).

## Global Constraints

- **Database safety:** Jangan pernah melakukan `DROP`, `TRUNCATE`, atau menghapus tabel/data produksi di PostgreSQL (`bps_rag3321`). Semua query router bersifat `SELECT` (read-only).
- **Integritas data statistik BPS:** Simbol `-` / `null` (status `NIL`) TIDAK BOLEH diubah menjadi angka `0`. Nilai `0` murni tetap `0` (`ZERO`), sedangkan `null`/`-` harus tampil jelas sebagai `-` dengan keterangan status yang dipahami manusia (mis. `Tidak ada data / Nihil (-)`).
- **Keamanan file PDF:** Endpoint `/api/data/publication/{doc_id}/pdf` wajib memvalidasi path agar hanya membaca file `.pdf` di dalam direktori proyek / `DATA_DIR` yang terdaftar di database (anti path-traversal).
- **Vue 3 SFC architecture:** Ikuti `.agents/skills/vue-best-practices/SKILL.md` — gunakan `<script setup>`, pecah `DataExplorerView.vue` menjadi child components yang fokus di `frontend/src/components/admin/data-explorer/` dengan kontrak props/emits yang jelas, dan gunakan `computed` untuk state turunan.
- **Light Mode & Brand Palette:** Pertahankan desain strict light mode Tailwind CSS yang konsisten dengan `AdminLayout.vue`.
- **Filter kompatibilitas:** Pertahankan seluruh filter `is_valid_statistical_table` pada `/api/data/publications`, `/api/data/publication/{doc_id}/tables`, dan `/api/data/tables`.

## Review Focus

1. **Key-order mismatch pada `records` JSONB:** `statistical_tables.records` disimpan dari `df.to_dict(orient="records")` (list of dicts dengan key mentah dari `kolom`), namun bisa juga berupa list of lists. Jika key di dict tidak diselaraskan dengan urutan `kolom`, kolom header dan sel data akan bergeser di UI. -> *Ditest di Task 2 (`test_align_table_rows_dict_and_list`).*
2. **Kolom kosong/duplikat pada header:** Header hasil OCR/pdfplumber seperti `Penduduk__Laki_laki`, `""`, atau `None` harus menghasilkan panjang `headers` yang sama persis dengan panjang setiap baris sel. -> *Ditest di Task 2 (`test_clean_headers_preserves_length`).*
3. **Nilai statistik `0` vs `None` (`-`) vs desimal Indonesia:** Nilai `0` atau `0.0` tidak boleh tertukar dengan `None`/`"-"` sebagai `NIL`, dan angka desimal seperti `12345.67` harus diformat menjadi `12.345,67` untuk mode baca manusia. -> *Ditest di Task 2 (`test_format_indonesian_cell_preserves_zero_and_nil`).*
4. **PDF tidak ada di disk lokal atau path di luar data dir:** Publikasi yang hanya punya metadata atau path yang tidak valid/missing di disk lokal tidak boleh menyebabkan HTTP 500 atau membocorkan file sistem; harus mengembalikan 404 yang informatif (dan UI menampilkan opsi buka `pdf_url` resmi BPS). -> *Ditest di Task 3 (`test_publication_pdf_missing_and_path_traversal`).*
5. **CSV Injection & Excel encoding di Indonesia:** Export CSV dari sel tabel yang diawali `=`, `+`, `@` atau karakter UTF-8 harus aman dan terbaca otomatis di Microsoft Excel (UTF-8 BOM `\ufeff`). -> *Ditest di Task 2 (`test_export_table_csv_utf8_bom`).*

---

### Task 1: Dokumentasi Flow Sistem & Roadmap Penarikan API Tabel BPS (`docs/ARCHITECTURE_AND_SYSTEM_FLOW.md`)

**Files:**
- Create: `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md`

**Interfaces:**
- Produces: Dokumen markdown referensi arsitektur untuk developer dan AI lain yang berisi:
  1. Tujuan utama sistem RAG3321 (BPS Kabupaten Demak).
  2. Diagram alur lengkap (Step 1: Penarikan via Web API BPS -> Step 2: Penyimpanan PDF & Ekstraksi -> Step 3a: Data AI-Ready di PostgreSQL JSONB + `pgvector` + FTS `tsvector` tanpa Parquet -> Step 3b: Data Human-Readable untuk Admin & Cross-Check PDF -> Step 4: Chatbot AI & Sitasi Halaman).
  3. Keputusan arsitektur (mengapa JSONB + `pgvector`, bukan Parquet).
  4. **Catatan Roadmap Masa Depan:** Rencana penambahan penarikan langsung dari API Tabel Statis & Tabel Dinamis BPS (`webapi.bps.go.id` model `statictable` / `data`) di samping ekstraksi PDF publikasi.

- [ ] **Step 1: Write `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md`**

Tulis dokumentasi arsitektur yang jelas, lengkap dengan diagram Mermaid `flowchart TD`, penjelasan setiap komponen & tabel PostgreSQL (`publications`, `statistical_tables`, `vector_chunks`, `embedding_cache`), serta bagian khusus **Roadmap Pengembangan Berikutnya: Penarikan Langsung API Tabel Statis & Dinamis BPS**.

- [ ] **Step 2: Verify markdown structure & links**

Pastikan seluruh link file/path yang direferensikan di dokumen benar-benar ada di repo.

- [ ] **Step 3: Commit**

```bash
git add docs/ARCHITECTURE_AND_SYSTEM_FLOW.md
git commit -m "docs: add system architecture flow and future BPS table API roadmap"
```

---

### Task 2: Backend Cell Alignment, Indonesian Formatting, & Table CSV Export

**Files:**
- Modify: `api/routers/data_viewer.py` (tambah helper normalisasi tabel & endpoint `/table/{table_id}/export`, perbarui `/table/{table_id}`)
- Create: `tests/test_data_viewer_human_readable.py`

**Interfaces:**
- Produces (helpers in `api/routers/data_viewer.py`):
  - `clean_column_headers(raw_headers: List[Any]) -> List[str]`
  - `format_indonesian_number(val: Any) -> Tuple[str, str]`
  - `normalize_table_rows(raw_headers: List[Any], raw_rows: List[Any]) -> List[Dict[str, Any]]` returning list of `{"cells": List[Dict[str, Any]]}` where each cell has `{"raw": Any, "display": str, "status": str}` (`"NORMAL"`, `"ZERO"`, `"NIL"`, `"TEXT"`).
- Produces (API endpoints):
  - `GET /api/data/table/{table_id}` -> includes existing `headers`, `rows` (aligned with `headers`), PLUS `structured_rows` (aligned list of cell objects) and `summary_text_human`.
  - `GET /api/data/table/{table_id}/export` -> `Response` `text/csv; charset=utf-8` with UTF-8 BOM (`\ufeff`).

- [ ] **Step 1: Write the failing unit tests in `tests/test_data_viewer_human_readable.py`**

Tests covering `test_clean_headers_preserves_length`, `test_format_indonesian_cell_preserves_zero_and_nil`, `test_align_table_rows_dict_and_list`, and `test_export_table_csv_utf8_bom` (including formula injection guard).

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_data_viewer_human_readable.py -v`
Expected: FAIL with `ImportError` for the new helpers.

- [ ] **Step 3: Implement helpers, updated `get_table_detail`, and `export_table_csv` in `api/routers/data_viewer.py`**

Implement `clean_column_headers`, `format_indonesian_number`, `normalize_table_rows`, update `get_table_detail`, and add `GET /api/data/table/{table_id}/export`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_data_viewer_human_readable.py -v`
Expected: PASS (all Task 2 tests green).

- [ ] **Step 5: Commit**

```bash
git add api/routers/data_viewer.py tests/test_data_viewer_human_readable.py
git commit -m "feat(data_viewer): align table cells with headers, add Indonesian formatting and CSV export"
```

---

### Task 3: Backend Enriched Tables, Publication Conversion Preview, & Safe PDF Streaming Endpoint

**Files:**
- Modify: `api/routers/data_viewer.py` (perkaya `GET /api/data/tables`, tambah `GET /api/data/publication/{doc_id}/conversion-preview`, tambah `GET /api/data/publication/{doc_id}/pdf`)
- Modify: `tests/test_data_viewer_human_readable.py`

**Interfaces:**
- Modifies: `GET /api/data/tables` -> returns `doc_title` and `table_number` per item, plus optional `doc_id` query filter.
- Produces:
  - `strip_rag_narrative_prefix(raw_text: str) -> str`
  - `resolve_safe_publication_pdf_path(local_file_path: str) -> Optional[Path]`
  - `GET /api/data/publication/{doc_id}/conversion-preview` -> returns `publication`, `narratives` (ordered by `halaman`), and `tables` (valid tables with `headers` + up to 5 `preview_rows` via `normalize_table_rows`).
  - `GET /api/data/publication/{doc_id}/pdf` -> serves local PDF inline (`FileResponse` with `media_type="application/pdf"` and `Content-Disposition: inline; filename="..."`), or HTTP 404 JSON detail if file missing/unsafe.

- [ ] **Step 1: Write failing tests in `tests/test_data_viewer_human_readable.py`**

Add tests: `test_clean_narrative_text_strips_rag_prefix`, `test_conversion_preview_handles_empty_sections`, `test_tables_endpoint_includes_doc_title`, `test_publication_pdf_missing_and_path_traversal`, and `test_publication_pdf_serves_valid_local_file` (using `tmp_path` + patched `settings.DATA_DIR` / `settings.PROJECT_ROOT`).

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_data_viewer_human_readable.py -v`
Expected: FAIL on missing `strip_rag_narrative_prefix` / new endpoints.

- [ ] **Step 3: Implement `strip_rag_narrative_prefix`, `resolve_safe_publication_pdf_path`, enriched `/tables`, `/conversion-preview`, and `/pdf` in `api/routers/data_viewer.py`**

Ensure `resolve_safe_publication_pdf_path` resolves symlink/absolute paths and verifies the file is `.pdf`, exists, and resides under `settings.PROJECT_ROOT` or `settings.DATA_DIR` (if relative path stored in DB, resolve relative to `settings.PROJECT_ROOT`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_data_viewer_human_readable.py -v`
Expected: PASS (all tests in `test_data_viewer_human_readable.py` green).

- [ ] **Step 5: Commit**

```bash
git add api/routers/data_viewer.py tests/test_data_viewer_human_readable.py
git commit -m "feat(data_viewer): add conversion preview, PDF streaming endpoint, and enriched tables metadata"
```

---

### Task 4: Frontend API Client & Modular Components (`PublicationsTab`, `IndexedTablesTab`, `PublicationVerifyModal`, `ProofOfDataDrawer`, `PublicationConversionModal`, `PublicationPdfModal`)

**Files:**
- Modify: `frontend/src/lib/api.js` (tambah `getPublicationConversionPreview`, `getPublicationPdfUrl`, `getTableCsvExportUrl`)
- Create: `frontend/src/components/admin/data-explorer/PublicationsTab.vue`
- Create: `frontend/src/components/admin/data-explorer/IndexedTablesTab.vue`
- Create: `frontend/src/components/admin/data-explorer/PublicationVerifyModal.vue`
- Create: `frontend/src/components/admin/data-explorer/ProofOfDataDrawer.vue`
- Create: `frontend/src/components/admin/data-explorer/PublicationConversionModal.vue`
- Create: `frontend/src/components/admin/data-explorer/PublicationPdfModal.vue`

**Interfaces:**
- `api.js`:
  - `getPublicationConversionPreview(docId)`
  - `getPublicationPdfUrl(docId)` -> `/api/data/publication/${encodeURIComponent(docId)}/pdf`
  - `getTableCsvExportUrl(tableId)` -> `/api/data/table/${encodeURIComponent(tableId)}/export`
- `PublicationsTab.vue`: props `publications`, `totalPubs`, `isLoading`, `errorMessage`, `currentPage`, `totalPages`, `pageSize`, `expandedPubIds`, `pubTablesCache`, `isLoadingTables`; emits `toggle-publication`, `refresh-tables`, `verify-publication`, `preview-conversion`, `view-pdf`, `open-table-detail`, `prev-page`, `next-page`.
- `IndexedTablesTab.vue`: props `tables`, `totalTables`, `isLoading`, `errorMessage`, `currentPage`, `totalPages`, `pageSize`; emits `open-table-detail`, `preview-publication`, `prev-page`, `next-page`.
- `PublicationVerifyModal.vue`: props `open`, `isVerifying`, `verifyData`, `copiedChecksum`; emits `close`, `copy-checksum`, `view-pdf`.
- `ProofOfDataDrawer.vue`: props `open`, `isLoading`, `tableData`; emits `close`, `view-pdf`. Default mode `'human'` (format Indonesia, label `Tidak ada data (-)` untuk NIL, search dalam tabel, tombol Unduh CSV), toggle ke mode `'audit'` (sel mentah & teks RAG AI).
- `PublicationConversionModal.vue`: props `open`, `isLoading`, `conversionData`, `errorMessage`; emits `close`, `open-table-detail`, `view-pdf`. Sub-tab **Tabel Terkonversi** & **Teks & Narasi Terkonversi**.
- `PublicationPdfModal.vue`: props `open`, `publication` (`{ doc_id, title, pdf_url, file_path }`); emits `close`. Menampilkan `<iframe :src="pdfStreamUrl">` dengan toolbar judul, tombol **Buka di Tab Baru**, **Unduh PDF**, link cadangan ke portal BPS (`pdf_url`) jika PDF lokal belum tersedia di disk, dan loading/error state.

- [ ] **Step 1: Update `frontend/src/lib/api.js`**

Add `getPublicationConversionPreview`, `getPublicationPdfUrl`, and `getTableCsvExportUrl`.

- [ ] **Step 2: Create `PublicationsTab.vue`, `IndexedTablesTab.vue`, and `PublicationVerifyModal.vue`**

Build each component cleanly with `<script setup>` and Tailwind light mode styling.

- [ ] **Step 3: Create `ProofOfDataDrawer.vue`, `PublicationConversionModal.vue`, and `PublicationPdfModal.vue`**

Build the human-readable inspection components and PDF viewer modal.

- [ ] **Step 4: Run frontend build check**

Run: `cd frontend; npm run build`
Expected: Vite compiles without syntax/import errors.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/api.js frontend/src/components/admin/data-explorer/
git commit -m "feat(frontend): add modular tabs, human-readable conversion viewer, and PDF modal components"
```

---

### Task 5: Wire Dual-Tab Explorer in `DataExplorerView.vue`, Update `README.md`, & Final Verification

**Files:**
- Modify: `frontend/src/views/admin/DataExplorerView.vue`
- Modify: `README.md` (tambahkan referensi ke `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md` & update Changelog tanggal `2026-11-30`)

**Interfaces:**
- `DataExplorerView.vue` orchestrates:
  - `activeTab` (`'publications'` | `'tables'`) via prominent segmented tabs with live counts.
  - Adaptive filter bar (keyword, kecamatan, tahun, kategori, reset filters) triggering the active tab's API (`getPublications` or `getStatisticalTables`).
  - Modals & Drawer: `PublicationVerifyModal`, `PublicationConversionModal`, `PublicationPdfModal`, `ProofOfDataDrawer`.

- [ ] **Step 1: Refactor `DataExplorerView.vue` to wire both tabs, filters, and all modals/drawer**

Ensure switching between **Katalog Publikasi** and **Tabel Terindeks** loads smoothly, preserves independent pagination, and opens `PublicationPdfModal`, `PublicationConversionModal`, `PublicationVerifyModal`, and `ProofOfDataDrawer` cleanly from either tab.

- [ ] **Step 2: Update `README.md` with link to `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md` and Changelog entry for `2026-11-30`**

Record all verified changes under `## Changelog` (`### 2026-11-30`).

- [ ] **Step 3: Run backend pytest suite & frontend production build**

Run:
- `pytest tests/test_data_viewer_human_readable.py -v`
- `cd frontend; npm run build`
Expected: All unit tests PASS and Vite production build succeeds with 0 errors.

- [ ] **Step 4: Inspect running UI if server/DB available, or verify router/app import cleanly**

Run `python -c "from chatbot.api import app; print([r.path for r in app.routes if '/api/data' in getattr(r, 'path', '')])"` to verify all `/api/data/...` routes register cleanly.

- [ ] **Step 5: Final Commit**

```bash
git add frontend/src/views/admin/DataExplorerView.vue README.md docs/superpowers/plans/2026-11-30-data-explorer-tabs-and-human-readable-conversion.md
git commit -m "feat(admin): separate Publications and Indexed Tables tabs with human-readable viewer and PDF modal"
```
