# BPS Web API Static & Dynamic Statistical Tables Ingestion Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Menambahkan jalur penarikan data tabel statistik langsung dari Web API Resmi BPS (`webapi.bps.go.id` model `statictable` dan `model/data` untuk Domain `3321` Kabupaten Demak), memisahkan/menandainya dengan jelas terhadap tabel hasil ekstraksi PDF, menyimpannya ke PostgreSQL (`statistical_tables` JSONB + `vector_chunks` pgvector), serta menampilkannya secara ramah manusia di Admin Explorer dan siap dijawab oleh Chatbot Publik.

**Architecture:**
- **Klien Web API Tabel BPS (`modules/ingestion/bps_api_client.py`):** Menambahkan method untuk mendaftar dan mengambil **Tabel Statis** (`/list/model/statictable`, `/view/model/statictable`) serta **Tabel Dinamis** (`/list/model/subject`, `/list/model/var`, `/list/model/data`).
- **Parser & Normalizer Tabel API (`modules/ingestion/bps_table_parser.py`):**
  - Untuk **Tabel Statis**: mengurai HTML `table` resmi dari respons `view/model/statictable` (atau mengunduh lampiran Excel `.xls`/`.xlsx` bila HTML tidak tersedia) menjadi `kolom` + `records` berstandar `TableCleaner` (mempertahankan `-` sebagai `NIL` dan `0` sebagai `ZERO`).
  - Untuk **Tabel Dinamis**: memetakan array `vervar`, `var`, `turvar`, `tahun`, `turtahun`, dan kamus `datacontent` menjadi matriks 2D terstruktur (`kolom` + `records`) dengan metadata `satuan`, `tahun`, dan `kategori`.
- **Registri & Penyimpanan PostgreSQL (`modules/storage/postgres_schema.sql`, `main.py`):**
  - Menambahkan entri induk virtual di `publications` (atau kolom sumber non-destruktif `source_type` via `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` di `statistical_tables`: `'pdf_extraction'`, `'bps_api_statictable'`, `'bps_api_dynamic'`) agar foreign key `doc_id REFERENCES publications(publication_id)` tetap terjaga tanpa mengubah/menghapus data lama.
  - Memproses tabel menjadi `vector_chunks` melalui `JSONStructureBuilder.structure_table_chunks` + `VectorEmbedder` + `PostgresVectorStore.upsert_chunks` agar langsung terindeks untuk `HybridRetriever` chatbot.
- **Admin Explorer, Ingestion Hub, & Chatbot (`api/routers/data_viewer.py`, `api/routers/ingestion.py`, Vue components):**
  - Menambahkan filter `sumber_data` (`Semua` / `Ekstraksi PDF` / `API Tabel Statis` / `API Tabel Dinamis`) dan badge sumber di `IndexedTablesTab.vue`.
  - Menambahkan mode pemicu baru di `IngestionHubView.vue` / `/api/ingestion/run` (`api_statictable`, `api_dynamic`).

**Tech Stack:** Python 3.10+/3.13, `httpx`, `beautifulsoup4` / `lxml`, `openpyxl`, `pandas`, FastAPI, PostgreSQL (`psycopg2`, `pgvector`), Vue 3.5, `unittest` / `pytest`.

**Spec:** Roadmap Section 3 pada `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md` dan permintaan pengguna pada `2026-11-30 18:44` (*plan untuk penarikan data table statistics langsung via API BPS*).

## Global Constraints

- **Database safety:** Jangan pernah melakukan `DROP`, `TRUNCATE`, atau menghapus tabel/baris produksi di PostgreSQL (`bps_rag3321`). Perubahan skema hanya menggunakan `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` dan `CREATE INDEX IF NOT EXISTS`.
- **Integritas statistik BPS:** Pertahankan nilai `-` sebagai `NIL` dan `0` sebagai `ZERO`. Angka 4-digit pada kolom `Tahun` tidak diberi pemisah ribuan di tampilan Explorer.
- **Rate limit & API key hygiene:** Hormati rate limit `webapi.bps.go.id` (jeda antar request + retry backoff) dan jangan pernah mengekspos `BPS_API_KEY` dalam log error atau respons API.
- **Backward compatibility:** Seluruh alur ekstraksi PDF yang sudah berjalan di `main.py` dan `/admin/data` harus tetap berfungsi 100% tanpa regresi.

## Review Focus

1. **Decoding kunci komposit `datacontent` pada BPS Dynamic Data (`model/data`):** Kunci `datacontent` di API BPS menggabungkan ID `vervar + var + turvar + tahun + turtahun` dengan padding/urutan tertentu. Jika salah satu dimensi berpanjang digit bervariasi atau `turvar` bernilai `0` ("Tidak Ada"), parser harus memetakan kunci secara eksak ke sel yang benar tanpa tertukar antar baris/kolom. -> *Ditest di Task 2 (`test_parse_dynamic_data_composite_keys_with_zero_turvar`).*
2. **HTML Entities & multi-level `colspan`/`rowspan` pada `statictable`:** Respons `view/model/statictable` berisi HTML ter-escape (`&lt;table&gt;...`) dengan header bertingkat `colspan`/`rowspan`. Parser harus meng-unescape HTML dan melebarkan header bertingkat agar panjang `kolom` selalu sama dengan panjang sel tiap baris. -> *Ditest di Task 2 (`test_parse_statictable_html_colspan_rowspan`).*
3. **Foreign key `statistical_tables.doc_id` terhadap `publications`:** `postgres_schema.sql` mewajibkan `doc_id REFERENCES publications(publication_id)`. Upsert tabel dari API Statis/Dinamis harus terlebih dahulu memastikan baris induk virtual/katalog di `publications` terdaftar (mis. `bps_api_statictable_3321` / `bps_api_dynamic_3321`) agar tidak gagal constraint FK. -> *Ditest di Task 3 (`test_save_api_tables_ensures_parent_publication_fk`).*
4. **Deteksi kolom `Tahun` & nilai desimal pada tabel API:** Data API BPS sering mengirim angka desimal dengan titik (JSON float) atau string `"-"`, `"NA"`, atau `"0"`. Normalisasi harus tetap menyalurkan melalui `TableCleaner.parse_statistical_cell` sehingga status `NIL`/`ZERO` akurat. -> *Ditest di Task 2.*
5. **Kegagalan parsial / timeout saat penarikan massal API BPS:** Jika 1 tabel atau 1 variabel timeout (`httpx.TimeoutException`) atau mengembalikan `data-availability: "list-not-available"`, pipeline tidak boleh menghentikan seluruh batch melainkan mencatat status skip dan melanjutkan variabel berikutnya. -> *Ditest di Task 1 (`test_fetch_dynamic_data_handles_unavailable_gracefully`).*

---

### Task 1: Perluas `BPSWebApiClient` untuk Endpoint Tabel Statis & Dinamis (`modules/ingestion/bps_api_client.py`)

**Files:**
- Modify: `modules/ingestion/bps_api_client.py`
- Create: `tests/test_bps_api_tables.py`

**Interfaces:**
- Produces (in `BPSWebApiClient`):
  - `fetch_statictable_list(page: int = 1, keyword: Optional[str] = None) -> Dict[str, Any]` (`GET /list/model/statictable/lang/ind/domain/{domain}/page/{page}/key/{key}/`)
  - `fetch_statictable_detail(table_id: str) -> Dict[str, Any]` (`GET /view/model/statictable/lang/ind/domain/{domain}/id/{table_id}/key/{key}/`)
  - `fetch_dynamic_subjects(page: int = 1) -> Dict[str, Any]` (`GET /list/model/subject/lang/ind/domain/{domain}/page/{page}/key/{key}/`)
  - `fetch_dynamic_variables(page: int = 1, subject_id: Optional[str] = None) -> Dict[str, Any]` (`GET /list/model/var/lang/ind/domain/{domain}/page/{page}/key/{key}/`)
  - `fetch_dynamic_data(var_id: str, th_id: Optional[str] = None) -> Dict[str, Any]` (`GET /list/model/data/lang/ind/domain/{domain}/var/{var_id}/key/{key}/`)
  - All methods redact `self.api_key` in log/error outputs and handle `"data-availability": "list-not-available"` cleanly.

- [ ] **Step 1: Write failing unit tests in `tests/test_bps_api_tables.py` using mocked `httpx.Client` responses**
- [ ] **Step 2: Run tests to verify RED**
- [ ] **Step 3: Implement the 5 API fetch methods and key redaction helper in `modules/ingestion/bps_api_client.py`**
- [ ] **Step 4: Run tests to verify GREEN and commit**

---

### Task 2: Parser & Normalizer Tabel Statis HTML & Data Dinamis BPS (`modules/ingestion/bps_table_parser.py`)

**Files:**
- Create: `modules/ingestion/bps_table_parser.py`
- Modify: `tests/test_bps_api_tables.py`

**Interfaces:**
- Produces (`BPSTableApiParser`):
  - `parse_statictable_payload(meta: Dict[str, Any], view_payload: Dict[str, Any]) -> Optional[Dict[str, Any]]` -> unescapes HTML `table` (`html.unescape`), resolves `colspan`/`rowspan` grid via BeautifulSoup/lxml, cleans cells via `TableCleaner`, returns standard `table_obj` (`tabel_id`, `judul_tabel`, `tahun`, `satuan`, `sumber`, `catatan`, `kolom`, `jumlah_baris`, `records`).
  - `parse_dynamic_data_payload(var_meta: Dict[str, Any], data_payload: Dict[str, Any]) -> Optional[Dict[str, Any]]` -> builds exact composite keys across `vervar`, `var`, `turvar`, `tahun`, `turtahun`, extracts values from `datacontent`, formats into 2D `kolom` + `records` preserving `NIL` (`-`) and `0` (`ZERO`), and returns standard `table_obj`.

- [ ] **Step 1: Write failing unit tests (`test_parse_statictable_html_colspan_rowspan`, `test_parse_dynamic_data_composite_keys_with_zero_turvar`)**
- [ ] **Step 2: Run tests to verify RED**
- [ ] **Step 3: Implement `BPSTableApiParser` in `modules/ingestion/bps_table_parser.py`**
- [ ] **Step 4: Run tests to verify GREEN and commit**

---

### Task 3: Skema Non-Destruktif & Pipeline Ingestion Tabel API (`postgres_schema.sql`, `main.py`, `api/routers/ingestion.py`)

**Files:**
- Modify: `modules/storage/postgres_schema.sql` (tambah `source_type TEXT DEFAULT 'pdf_extraction'` via `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`)
- Modify: `main.py` (tambah `run_mode_api_statictables` dan `run_mode_api_dynamic_tables` dengan parent publication registration + `JSONStructureBuilder` + `VectorEmbedder` + `PostgresVectorStore.upsert_chunks`)
- Modify: `api/routers/ingestion.py` (dukungan mode `'api_statictable'` dan `'api_dynamic'` di endpoint `/api/ingestion/run`)
- Modify: `tests/test_bps_api_tables.py`

**Interfaces:**
- Modifies:
  - `statistical_tables.source_type` (`'pdf_extraction' | 'bps_api_statictable' | 'bps_api_dynamic'`)
  - `RAGPipeline.run_mode_api_statictables(max_pages: int = 5, progress_callback=None)`
  - `RAGPipeline.run_mode_api_dynamic_tables(max_pages: int = 5, progress_callback=None)`

- [ ] **Step 1: Write failing tests for parent FK upsert and chunk generation from parsed API tables**
- [ ] **Step 2: Run tests to verify RED**
- [ ] **Step 3: Add `source_type` safe schema migration, pipeline ingestion methods in `main.py`, and router support in `api/routers/ingestion.py`**
- [ ] **Step 4: Run tests to verify GREEN and commit**

---

### Task 4: Tampilan Explorer & Pemicu Ingestion Hub (`data_viewer.py`, `IndexedTablesTab.vue`, `IngestionHubView.vue`)

**Files:**
- Modify: `api/routers/data_viewer.py` (tambahkan `source_type` pada `/api/data/tables` dan `/api/data/table/{table_id}` + filter opsional `source_type`)
- Modify: `frontend/src/lib/api.js`
- Modify: `frontend/src/components/admin/data-explorer/IndexedTablesTab.vue` (badge sumber: `PDF Ekstraksi` vs `API Tabel Statis` vs `API Tabel Dinamis`)
- Modify: `frontend/src/views/admin/DataExplorerView.vue` (filter `Sumber Data`)
- Modify: `frontend/src/views/admin/IngestionHubView.vue` (tombol pemicu `Tarik API Tabel Statis BPS` & `Tarik API Tabel Dinamis BPS`)
- Modify: `tests/test_data_viewer_human_readable.py`

- [ ] **Step 1: Write failing backend test for `source_type` filter & badge field in `tests/test_data_viewer_human_readable.py`**
- [ ] **Step 2: Run test to verify RED**
- [ ] **Step 3: Implement backend `source_type` filter & frontend badges/controls**
- [ ] **Step 4: Run backend unit tests (`tests/test_data_viewer_human_readable.py`, `tests/test_bps_api_tables.py`) and `cd frontend; npm run build`**
- [ ] **Step 5: Update `README.md` Changelog & commit**

---

### Task 5: Uji End-to-End Live API BPS (`domain=3321`) & Verifikasi Chatbot RAG

**Files:**
- Modify: `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md` (perbarui status roadmap menjadi selesai terimplementasi setelah Task 1–4 lulus)

- [ ] **Step 1: Jalankan uji coba penarikan terbatas (`max_pages=1`) terhadap `webapi.bps.go.id` Domain `3321` untuk `api_statictable` dan `api_dynamic`**
- [ ] **Step 2: Periksa hasil tabel API di `/admin/data` (Tab *Tabel Statistik Terindeks* dengan filter `API Tabel Statis` / `API Tabel Dinamis`)**
- [ ] **Step 3: Uji pertanyaan terkait di Portal Publik Chatbot (`/`) dan verifikasi jawaban + sitasi menggunakan angka resmi dari tabel API tersebut**
- [ ] **Step 4: Commit dokumentasi & push ke `origin/main`**
