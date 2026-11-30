# BPS Web API Static & Dynamic Statistical Tables Ingestion Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Menambahkan jalur penarikan data tabel statistik langsung dari Web API Resmi BPS (`webapi.bps.go.id` model `statictable` dan `model/data` untuk Domain `3321` Kabupaten Demak) lengkap dengan hierarki **Menu -> Submenu -> Subsubmenu -> Judul Tabel -> Isi Tabel**, menyimpannya secara non-destruktif ke PostgreSQL (`statistical_tables` JSONB + `vector_chunks` pgvector), serta menampilkannya dengan breadcrumb & filter hierarki menu di Admin Explorer dan Chatbot Publik.

**Verified Domain `3321` API Findings (Probed Live 2026-11-30):**
- **Menu Utama (`subcat`):** `/list/model/subcat/lang/ind/domain/3321/` mengembalikan 4 kategori (`0: Lainnya`, `1: Sosial dan Kependudukan`, `2: Ekonomi dan Perdagangan`, `3: Pertanian dan Pertambangan`).
- **Submenu (`subject`):** `/list/model/subject/lang/ind/domain/3321/` mengembalikan 33 subjek statistik beserta induk `subcat_id` dan `subcat` (contoh: `sub_id: 6` `"Tenaga Kerja"` -> `subcat`: `"Sosial dan Kependudukan"`).
- **Subsubmenu (`subcsa` / `turvar`):**
  - Pada Tabel Statis (`270` tabel di `list/model/statictable`): item list menyediakan `subj_id` & `subj` (yang sejajar dengan `subcsa_id`/`subcsa`), sedangkan `view/model/statictable` mengembalikan keduanya: `sub_id` (untuk join ke `subject` -> `subcat` = **Menu** & **Submenu**) dan `subcsa_id`/`subcsa` (**Subsubmenu**).
  - Pada Tabel Dinamis (`226` variabel di `list/model/var`): setiap variabel sudah membawa `sub_id`/`sub_name` (**Submenu**, di-join ke `subject` untuk mendapat `subcat` **Menu**) dan `subcsa_id`/`subcsa_name` (**Subsubmenu**), serta opsional dimensi karakteristik `turvar` di `model/data`.
- **Aturan Wajib Parameter Tahun (`th`) & Batch Maksimal 3 Tahun pada `list/model/data`:**
  - Endpoint `list/model/data/domain/3321/var/{var_id}` tanpa `th` mengembalikan error (`'th' parameter is required`).
  - Endpoint `list/model/data/.../th/{th_ids}` membatasi maksimal **3 tahun per request** (`"The maximum allowed number of years for the 'th' parameter is 3"`). Oleh karena itu client wajib mengambil `/list/model/th/domain/3321/var/{var_id}/` lalu memecah `th_id` ke batch berisi maks. 3 ID (`chunk_size=3`, dipisah `;`) dan menggabungkan `tahun` serta `datacontent`.
  - Kunci komposit `datacontent` yang terverifikasi: `f"{vervar['val']}{var['val']}{turvar['val']}{tahun['val']}{turtahun['val']}"` (contoh: `129601230` = vervar `1` + var `296` + turvar `0` + tahun `123` + turtahun `0`).

**Architecture:**
- **Klien Web API Tabel BPS (`modules/ingestion/bps_api_client.py`):** Menambahkan method untuk mengambil taksonomi (`subcat`, `subject`), daftar/detail **Tabel Statis** (`list/model/statictable`, `view/model/statictable`), serta **Tabel Dinamis** (`list/model/var`, `list/model/th`, `list/model/turvar`, `list/model/vervar`, `list/model/data` otomatis per-batch maks. 3 tahun).
- **Parser & Normalizer Tabel API (`modules/ingestion/bps_table_parser.py`):**
  - Menyelesaikan hierarki lengkap per tabel (`menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy` JSONB berisi semua ID & label asli API serta info `turvar`/`vervar`).
  - Untuk **Tabel Statis**: mengurai HTML `<table>` resmi dari respons `view/model/statictable` (atau mengunduh lampiran Excel `.xls`/`.xlsx` bila HTML kosong) menjadi `kolom` + `records` berstandar `TableCleaner` (`NIL` / `ZERO`).
  - Untuk **Tabel Dinamis**: memetakan `vervar`, `var`, `turvar`, `tahun`, `turtahun`, dan kamus `datacontent` lintas batch tahun menjadi matriks 2D terstruktur (`kolom` + `records`) dengan metadata `satuan`, `tahun`, `sumber`, `catatan`, dan taksonomi menu lengkap.
- **Registri & Penyimpanan PostgreSQL (`modules/storage/postgres_schema.sql`, `main.py`):**
  - Menambahkan kolom non-destruktif pada `statistical_tables` via `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`:
    - `source_type TEXT DEFAULT 'pdf_extraction'` (`'pdf_extraction'`, `'bps_api_statictable'`, `'bps_api_dynamic'`)
    - `menu_name TEXT` (Kategori Utama / `subcat`)
    - `submenu_name TEXT` (Subjek / `subject`)
    - `subsubmenu_name TEXT` (Sub-subjek CSA / `subcsa` atau karakteristik)
    - `api_hierarchy JSONB DEFAULT '{}'::jsonb` (ID lengkap `subcat_id`, `sub_id`, `subcsa_id`, `var_id` / `api_table_id`, `turvar`, `labelvervar`, `updt_date`, `excel_url`)
  - Mendaftarkan entri induk katalog di `publications` (`bps_api_statictable_3321`, `bps_api_dynamic_3321`) agar foreign key `doc_id REFERENCES publications(publication_id)` tetap terjaga.
  - Menyisipkan breadcrumb hierarki menu + metadata tabel ke `vector_chunks.metadata` melalui `JSONStructureBuilder.structure_table_chunks` + `VectorEmbedder` + `PostgresVectorStore.upsert_chunks` agar Chatbot RAG dapat mencari berdasarkan menu/subjek statistik juga.
- **Admin Explorer, Ingestion Hub, & Chatbot (`api/routers/data_viewer.py`, `api/routers/ingestion.py`, Vue components):**
  - Menambahkan filter bertingkat (`Sumber Data`, `Menu`, `Submenu`) dan breadcrumb `Menu > Submenu > Subsubmenu` serta badge sumber di `IndexedTablesTab.vue` dan detail inspeksi di `ProofOfDataDrawer.vue`.
  - Menambahkan mode pemicu baru di `IngestionHubView.vue` / `/api/ingestion/run` (`api_statictable`, `api_dynamic`).

**Constraints:**
- **Database safety:** Jangan pernah melakukan `DROP`, `TRUNCATE`, atau menghapus tabel/baris produksi di PostgreSQL (`bps_rag3321`). Perubahan skema hanya menggunakan `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` dan `CREATE INDEX IF NOT EXISTS`.
- **Integritas statistik BPS:** Pertahankan nilai `-` sebagai `NIL` dan `0` sebagai `ZERO`. Angka 4-digit pada kolom `Tahun` tidak diberi pemisah ribuan di tampilan Explorer.
- **Rate limit & API key hygiene:** Hormati rate limit `webapi.bps.go.id` (jeda antar request + retry backoff) dan jangan pernah mengekspos `BPS_API_KEY` dalam log error, URL tersimpan, atau respons API.
- **Backward compatibility:** Seluruh alur ekstraksi PDF yang sudah berjalan di `main.py` dan `/admin/data` harus tetap berfungsi 100% tanpa regresi; tabel PDF lama otomatis berstatus `source_type = 'pdf_extraction'`.

## Review Focus

1. **Decoding kunci komposit `datacontent` & batching `th` maks 3 tahun pada BPS Dynamic Data (`model/data`):** `list/model/data` membatasi maks 3 `th_id` per request dan menggabungkan `vervar + var + turvar + tahun + turtahun` sebagai string key `datacontent`. Client harus memecah batch tahun per 3 ID dan menggabungkan seluruh cell tanpa menimpa tahun sebelumnya, sementara parser memetakan kunci secara eksak termasuk saat `turvar` bernilai `"0"`. -> *Ditest di Task 1 (`test_fetch_dynamic_data_chunks_years_by_3`) dan Task 2 (`test_parse_dynamic_data_composite_keys_with_zero_turvar`).*
2. **Resolusi lengkap hierarki Menu (`subcat`) -> Submenu (`subject`) -> Subsubmenu (`subcsa`) -> Judul Tabel:** Mengingat `list/model/statictable` menaruh `subcsa` di field `subj`, resolver harus menggunakan peta `subcat` + `subject` (berdasarkan `sub_id` dari `view/model/statictable` atau `list/model/var`) sehingga `menu_name`, `submenu_name`, dan `subsubmenu_name` selalu akurat dan tidak tertukar. -> *Ditest di Task 2 (`test_resolve_menu_submenu_subsubmenu_hierarchy`).*
3. **HTML Entities & multi-level `colspan`/`rowspan` pada `statictable`:** Respons `view/model/statictable` berisi HTML ter-escape (`&lt;table&gt;...`) dengan header bertingkat `colspan`/`rowspan`. Parser harus meng-unescape HTML dan melebarkan header bertingkat agar panjang `kolom` selalu sama dengan panjang sel tiap baris. -> *Ditest di Task 2 (`test_parse_statictable_html_colspan_rowspan`).*
4. **Foreign key `statistical_tables.doc_id` terhadap `publications`:** `postgres_schema.sql` mewajibkan `doc_id REFERENCES publications(publication_id)`. Upsert tabel dari API Statis/Dinamis harus terlebih dahulu memastikan baris induk katalog di `publications` terdaftar (`bps_api_statictable_3321` / `bps_api_dynamic_3321`) agar tidak gagal constraint FK. -> *Ditest di Task 3 (`test_save_api_tables_ensures_parent_publication_fk`).*
5. **Kegagalan parsial / timeout / `list-not-available` saat penarikan massal API BPS:** Jika 1 tabel atau 1 variabel timeout atau mengembalikan `data-availability: "list-not-available"`, pipeline mencatat status skip dan melanjutkan variabel berikutnya. -> *Ditest di Task 1 (`test_fetch_dynamic_data_handles_unavailable_gracefully`).*

---

### Task 1: Perluas `BPSWebApiClient` untuk Taksonomi Menu, Tabel Statis & Dinamis (`modules/ingestion/bps_api_client.py`)

**Files:**
- Modify: `modules/ingestion/bps_api_client.py`
- Create: `tests/test_bps_api_tables.py`

**Interfaces:**
- Produces (in `BPSWebApiClient`):
  - `fetch_subcategories() -> List[Dict[str, Any]]` (`GET /list/model/subcat/lang/ind/domain/{domain}/key/{key}/`) -> **Menu**
  - `fetch_all_subjects() -> List[Dict[str, Any]]` (paginasi otomatis `/list/model/subject/lang/ind/domain/{domain}/page/{page}/key/{key}/`) -> **Submenu + relasi `subcat`**
  - `fetch_statictable_list(page: int = 1, keyword: Optional[str] = None) -> Dict[str, Any]` (`GET /list/model/statictable/lang/ind/domain/{domain}/page/{page}/key/{key}/`)
  - `fetch_statictable_detail(table_id: str) -> Dict[str, Any]` (`GET /view/model/statictable/lang/ind/domain/{domain}/id/{table_id}/key/{key}/`)
  - `fetch_dynamic_variables(page: int = 1, subject_id: Optional[str] = None) -> Dict[str, Any]` (`GET /list/model/var/lang/ind/domain/{domain}/page/{page}/key/{key}/`)
  - `fetch_dynamic_years(var_id: str) -> List[Dict[str, Any]]` (`GET /list/model/th/domain/{domain}/var/{var_id}/key/{key}/`)
  - `fetch_dynamic_data_all_years(var_id: str, max_years_per_request: int = 3) -> Dict[str, Any]` (mengambil `th`, memecah batch maks. 3 `th_id` dipisah `;`, memanggil `/list/model/data/domain/{domain}/var/{var_id}/th/{batch}/key/{key}/`, menggabungkan `tahun` dan `datacontent`)
  - Helper `_redact_key(text)` memastikan `self.api_key` tidak pernah muncul di exception/log.

- [ ] **Step 1: Write failing unit tests in `tests/test_bps_api_tables.py` using mocked `httpx.Client` responses (termasuk tes batching `th` per 3 tahun, `list-not-available`, dan redaksi API key)**
- [ ] **Step 2: Run tests to verify RED**
- [ ] **Step 3: Implement the API taxonomy & table fetch methods and key redaction helper in `modules/ingestion/bps_api_client.py`**
- [ ] **Step 4: Run tests to verify GREEN and commit**

---

### Task 2: Resolver Hierarki Menu & Parser Tabel Statis/Dinamis BPS (`modules/ingestion/bps_table_parser.py`)

**Files:**
- Create: `modules/ingestion/bps_table_parser.py`
- Modify: `tests/test_bps_api_tables.py`

**Interfaces:**
- Produces (`BPSTableApiParser`):
  - `build_taxonomy_lookup(subcategories: List[Dict], subjects: List[Dict]) -> Dict[str, Any]` (memetakan `sub_id -> {menu_name, submenu_name, subcat_id}` dan fallback `subcsa`)
  - `resolve_hierarchy(sub_id: Any, subcsa_id: Any = None, subcsa_name: Optional[str] = None, fallback_sub_name: Optional[str] = None, turvar_labels: Optional[List[str]] = None) -> Dict[str, Any]` -> mengembalikan `menu_name`, `submenu_name`, `subsubmenu_name`, serta `api_hierarchy` dict lengkap.
  - `parse_statictable_payload(meta: Dict[str, Any], view_payload: Dict[str, Any], taxonomy_lookup: Dict[str, Any]) -> Optional[Dict[str, Any]]` -> unescape HTML `<table>`, resolve `colspan`/`rowspan`, bersihkan cell via `TableCleaner`, sertakan `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy`, `source_type="bps_api_statictable"`.
  - `parse_dynamic_data_payload(var_meta: Dict[str, Any], data_payload: Dict[str, Any], taxonomy_lookup: Dict[str, Any]) -> Optional[Dict[str, Any]]` -> bangun kunci komposit `vervar + var + turvar + tahun + turtahun`, bentuk `kolom` + `records` berstandar `TableCleaner` (`NIL`/`ZERO`), sertakan `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy`, `source_type="bps_api_dynamic"`.

- [ ] **Step 1: Write failing unit tests (`test_resolve_menu_submenu_subsubmenu_hierarchy`, `test_parse_statictable_html_colspan_rowspan`, `test_parse_dynamic_data_composite_keys_with_zero_turvar`)**
- [ ] **Step 2: Run tests to verify RED**
- [ ] **Step 3: Implement `BPSTableApiParser` in `modules/ingestion/bps_table_parser.py`**
- [ ] **Step 4: Run tests to verify GREEN and commit**

---

### Task 3: Skema Non-Destruktif (`menu_name`, `submenu_name`, `subsubmenu_name`, `source_type`) & Pipeline Ingestion (`postgres_schema.sql`, `main.py`, `api/routers/ingestion.py`)

**Files:**
- Modify: `modules/storage/postgres_schema.sql` (non-destructive `ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS`: `source_type`, `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy` + index non-destruktif)
- Modify: `modules/storage/postgres_store.py` (pastikan method penyimpanan tabel & `ensure_schema` mem-persist `source_type`, `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy` + parent catalog publication FK)
- Modify: `modules/transformation/json_builder.py` (sertakan breadcrumb `Menu > Submenu > Subsubmenu` di `text` & `metadata` chunk RAG agar pencarian chatbot lebih kontekstual)
- Modify: `main.py` (tambah `run_mode_api_statictables` dan `run_mode_api_dynamic_tables`)
- Modify: `api/routers/ingestion.py` (dukungan mode `'api_statictable'` dan `'api_dynamic'` di `/api/ingestion/run`)
- Modify: `tests/test_bps_api_tables.py`

**Interfaces:**
- Modifies:
  - `statistical_tables`: `source_type`, `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy`
  - `RAGPipeline.run_mode_api_statictables(max_pages: Optional[int] = None, progress_callback=None)` (`None` = tarik semua 27 halaman / 270 tabel statis; angka integer untuk uji bertahap)
  - `RAGPipeline.run_mode_api_dynamic_tables(max_pages: Optional[int] = None, progress_callback=None)` (`None` = tarik semua 23 halaman / 226 variabel dinamis)

- [ ] **Step 1: Write failing tests for parent FK upsert, menu/submenu/subsubmenu persistence, and chunk metadata enrichment**
- [ ] **Step 2: Run tests to verify RED**
- [ ] **Step 3: Add safe schema migration, store/chunk enrichment, pipeline methods in `main.py`, and router support in `api/routers/ingestion.py`**
- [ ] **Step 4: Run tests to verify GREEN and commit**

---

### Task 4: Tampilan Explorer Bertingkat (Menu -> Submenu -> Subsubmenu) & Pemicu Ingestion Hub (`data_viewer.py`, Vue components)

**Files:**
- Modify: `api/routers/data_viewer.py` (ekspos `source_type`, `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy` pada `/api/data/tables`, `/api/data/table/{table_id}`, `/api/data/filters` + parameter filter `source_type`, `menu_name`, `submenu_name`)
- Modify: `frontend/src/lib/api.js`
- Modify: `frontend/src/components/admin/data-explorer/IndexedTablesTab.vue` (badge sumber + breadcrumb `Menu > Submenu > Subsubmenu` di setiap baris tabel)
- Modify: `frontend/src/components/admin/data-explorer/ProofOfDataDrawer.vue` (tampilkan rincian hierarki Menu / Submenu / Subsubmenu & metadata `api_hierarchy` saat melihat detail tabel API)
- Modify: `frontend/src/views/admin/DataExplorerView.vue` (dropdown filter `Sumber Data`, `Menu`, dan `Submenu`)
- Modify: `frontend/src/views/admin/IngestionHubView.vue` (tombol pemicu `Tarik API Tabel Statis BPS` & `Tarik API Tabel Dinamis BPS`)
- Modify: `tests/test_data_viewer_human_readable.py`

- [ ] **Step 1: Write failing backend test for `source_type`, `menu_name`, `submenu_name` filter & fields in `tests/test_data_viewer_human_readable.py`**
- [ ] **Step 2: Run test to verify RED**
- [ ] **Step 3: Implement backend filter/fields & frontend hierarchy UI**
- [ ] **Step 4: Run backend unit tests (`tests/test_data_viewer_human_readable.py`, `tests/test_bps_api_tables.py`, `tests/test_table_extraction_quality.py`, `tests/test_extraction.py`) and `cd frontend; npm run build`**
- [ ] **Step 5: Update `README.md` Changelog & commit**

---

### Task 5: Uji End-to-End Live API BPS (`domain=3321`) & Verifikasi Chatbot RAG

**Files:**
- Modify: `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md` (perbarui status roadmap menjadi selesai terimplementasi setelah Task 1–4 lulus)

- [ ] **Step 1: Jalankan uji coba penarikan terbatas (`max_pages=1`) terhadap `webapi.bps.go.id` Domain `3321` untuk `api_statictable` dan `api_dynamic`, verifikasi `menu_name`, `submenu_name`, `subsubmenu_name`, `kolom`, dan `records` di DB**
- [ ] **Step 2: Periksa hasil tabel API & filter Menu/Submenu/Sumber di `/admin/data` (Tab *Tabel Statistik Terindeks*)**
- [ ] **Step 3: Uji pertanyaan terkait di Portal Publik Chatbot (`/`) dan verifikasi jawaban + sitasi menggunakan angka resmi dari tabel API tersebut**
- [ ] **Step 4: Commit dokumentasi & push ke `origin/main`**
