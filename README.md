## 🌐 Dual-Portal Architecture (Vue 3 + Tailwind Light Mode + FastAPI)

Sistem RAG3321 hadir dengan arsitektur terpisah (*Dual-Portal*) yang memenuhi kebutuhan publik umum dan manajemen internal BPS.
Lihat dokumen arsitektur dan alur sistem lengkap di [`docs/ARCHITECTURE_AND_SYSTEM_FLOW.md`](docs/ARCHITECTURE_AND_SYSTEM_FLOW.md).

### 1. Peluncur Satu Pintu (1-Click Launcher):
Cukup jalankan file batch di terminal Windows:
```cmd
.\run_dashboard.bat
```
Skrip ini otomatis menyalakan backend FastAPI (port `8000`), frontend Vite (port `5173`), dan langsung membuka browser.

---

### 2. Portal Publik: "Sahabat Data BPS Demak"
* **URL:** `http://localhost:5173/` (atau `/chat`)
* **Akses:** Terbuka bebas untuk masyarakat/umum (tanpa login).
* **Fitur:** Dialog interaktif cerdas seputar data statistik Kabupaten Demak, filter 14 kecamatan & tahun rujukan, quick prompt chips, accordion sitasi resmi nomor halaman tabel BPS, dan full responsive mobile.

---

### 3. Portal Admin & Monitoring: "BPS Demak Command Center"
* **URL:** `http://localhost:5173/admin/`
* **Akses:** Khusus pegawai/admin BPS (dilengkapi SSO SIPETRA & Mock Login pengembang).
* **Fitur Modul:**
  1. **Ingestion & Scraper Hub (`/admin/ingestion`)**: Pemicu scraping katalog web BPS (mode statis, deep crawl, single PDF), live animated progress bar, dan tombol batalkan proses (*stop job*).
  2. **Data & Table Explorer (`/admin/data`)**: Penjelajah data tabel hasil ekstraksi, filter per kecamatan, dan drawer samping **"Proof of Data"** untuk memverifikasi sel mentah di database PostgreSQL (memastikan `-` berstatus `NIL` bukan `0`).
  3. **Vector Observability (`/admin/vector`)**: Telemetri jumlah vector chunks di pgvector, persistent embedding cache, dan form live playground pengujian kueri pencarian semantik (RRF).
  4. **System Logs & Telemetry (`/admin/logs`)**: Pemantau log konsol real-time dengan pewarnaan level loguru (INFO, WARNING, ERROR), tombol pause stream, dan kesehatan server.
  5. **Audit & Konsistensi Data (`/admin/audit`)**: Pemantau otomatis ketidaksinkronan data antar-publikasi PDF, selisih PDF vs Web API BPS, anomali ekstraksi tabel, dan *blind spot* pertanyaan chatbot, lengkap dengan drawer inspeksi side-by-side, penetapan publikasi otoritatif chatbot (`data_authority_rules`), serta pemicu re-sync 1 publikasi.

---

### 4. Integrasi SIPETRA SSO (OAuth2 BPS Demak):
Konfigurasi file `.env` untuk menghubungkan ke portal SSO `bpsdemak.com`:
```env
SIPETRA_CLIENT_ID=isi_client_id_dari_sipetra
SIPETRA_CLIENT_SECRET=isi_client_secret_dari_sipetra
SIPETRA_REDIRECT_URI=http://localhost:8000/api/auth/sipetra/callback
SIPETRA_BASE_URL=https://bpsdemak.com
```

---

### 5. Deployment Server via Docker & Docker Compose:
Sistem telah dilengkapi konfigurasi multi-stage Docker siap pakai untuk deployment server:
```bash
# Di server produksi:
git pull origin main
./deploy.sh
# Atau langsung menggunakan docker compose:
docker compose up -d --build
```
* **Port Mapping**: Default port `8001` (dapat diubah via `APP_PORT` di `.env`).
* **Optimasi Image**: Menggunakan multi-stage build (Node 20 Alpine untuk Vue 3 + Python 3.10 slim dengan wheel PyTorch CPU-only hemat ~2.3 GB).
* **Single-Port Serving**: FastAPI langsung menyajikan SPA Vue 3 di port yang sama (`/` untuk Portal Publik dan `/admin` untuk Command Center).

---

## Changelog

### 2026-12-23
- **Merge Redesign Frontend Responsif Sahabat Data & Sinkronisasi Stabilitas (`origin/main`)**:
  - Menggabungkan pembaruan antarmuka responsif Portal Publik ([`PublicLayout.vue`](frontend/src/layouts/PublicLayout.vue), [`PublicChatView.vue`](frontend/src/views/public/PublicChatView.vue)) dan Portal Admin ([`AdminLayout.vue`](frontend/src/layouts/AdminLayout.vue), [`IngestionHubView.vue`](frontend/src/views/admin/IngestionHubView.vue), [`DataExplorerView.vue`](frontend/src/views/admin/DataExplorerView.vue), [`PublicationsTab.vue`](frontend/src/components/admin/data-explorer/PublicationsTab.vue), [`VectorObservabilityView.vue`](frontend/src/views/admin/VectorObservabilityView.vue), [`SystemLogsView.vue`](frontend/src/views/admin/SystemLogsView.vue)) bersama gaya global di [`frontend/src/style.css`](frontend/src/style.css) dan [`frontend/vite.config.js`](frontend/vite.config.js).
  - Menyinkronkan perbaikan stabilitas API/RAG/LLM dan keamanan ([`api/routers/auth.py`](api/routers/auth.py), [`api/routers/data_viewer.py`](api/routers/data_viewer.py), [`api/routers/audit.py`](api/routers/audit.py), [`chatbot/llm_client.py`](chatbot/llm_client.py), [`chatbot/rag_feeder.py`](chatbot/rag_feeder.py), [`modules/retrieval/hybrid_search.py`](modules/retrieval/hybrid_search.py), [`frontend/src/lib/api.js`](frontend/src/lib/api.js)), penambahan unit & E2E tests ([`frontend/tests/auditApi.test.js`](frontend/tests/auditApi.test.js), [`tests/test_auth_security.py`](tests/test_auth_security.py), [`tests/test_db_outage_and_llm.py`](tests/test_db_outage_and_llm.py), [`tests/test_master_rag_and_llm_e2e.py`](tests/test_master_rag_and_llm_e2e.py)), serta dokumentasi audit dan skrip utilitas di `project_audit/` dan `scripts/`.

### 2026-12-16
- **Dashboard Audit Konsistensi Data, Deteksi Blind Spot Chatbot, & Override Sumber Otoritatif (`/admin/audit`)**:
  - Menambahkan skema audit non-destruktif (`data_audit_runs`, `data_inconsistencies`, `data_authority_rules`) pada [`modules/storage/postgres_schema.sql`](modules/storage/postgres_schema.sql) beserta layer persistensi idempoten di [`modules/audit/audit_store.py`](modules/audit/audit_store.py) yang mempertahankan status *triage* non-`OPEN` antar pemindaian dan menginisialisasi skema secara aman saat startup/pembacaan awal.
  - Membangun mesin normalisasi & 4 detektor deterministik di [`modules/audit/`](modules/audit/runner.py): konflik antar-publikasi PDF (`CROSS_PUBLICATION`), selisih PDF vs Web API BPS (`PDF_VS_API`), anomali ekstraksi/tabel kosong (`EXTRACTION_ANOMALY`), dan *blind spot* pertanyaan chatbot (`CHAT_BLIND_SPOT`).
  - Menambahkan router audit di [`api/routers/audit.py`](api/routers/audit.py) serta endpoint re-sync terarah 1 publikasi `POST /api/ingestion/resync/{publication_id}` di [`api/routers/ingestion.py`](api/routers/ingestion.py) (re-download, re-ekstraksi, & re-embed terisolasi tanpa menghapus tabel publikasi lain).
  - Mengintegrasikan override aturan sumber otoritatif `data_authority_rules` ke [`chatbot/rag_feeder.py`](chatbot/rag_feeder.py) dan [`chatbot/prompt_templates.py`](chatbot/prompt_templates.py) sehingga publikasi prioritas admin disematkan sebagai `[SUMBER RESMI PRIORITAS ADMIN BPS]` di konteks RAG chatbot.
  - Membangun antarmuka command center audit pada [`DataAuditView.vue`](frontend/src/views/admin/DataAuditView.vue) dan [`AuditFindingDrawer.vue`](frontend/src/components/admin/audit/AuditFindingDrawer.vue) (KPI per kategori, filter, perbandingan side-by-side, penetapan sumber utama chatbot, penampil PDF, dan re-sync publikasi).
- **Perbaikan Latensi Cold-Start, FTS Seq-Scan, & Gemini 429 Cooldown**:
  - Menambahkan `threading.Lock()` dan fast-path `local_files_only=True` pada `VectorEmbedder._init_model()` di [`modules/vectorization/embedder.py`](modules/vectorization/embedder.py) untuk mencegah race condition double-load dan pengecekan jaringan berulang ke HuggingFace.
  - Menambahkan `lifespan` startup warmup di [`chatbot/api.py`](chatbot/api.py) dan persistent volume `hf_cache:/root/.cache/huggingface` di [`docker-compose.yml`](docker-compose.yml) agar model embedding langsung siap saat container boot dan tidak terhapus saat rebuild.
  - Menyaring token generik (`demak`, `jumlah`, `total`, dll.) serta tahun 4-digit dari `lexical_ts_query` pada `HybridRetriever.search()` di [`modules/retrieval/hybrid_search.py`](modules/retrieval/hybrid_search.py) agar PostgreSQL menggunakan indeks GIN (`idx_chunks_tsv`) alih-alih parallel sequential scan + disk sort.
  - Mengubah default `GEMINI_MODEL` ke `gemini-3.1-flash-lite` di [`chatbot/config.py`](chatbot/config.py) & [`docker-compose.yml`](docker-compose.yml) serta menambahkan cooldown otomatis saat model mengembalikan `429`/`404` pada `LLMClient` di [`chatbot/llm_client.py`](chatbot/llm_client.py).

### 2026-12-15
- **Optimasi Latensi Chat & Instrumentasi Pipeline RAG (`feat/chat-latency-optimization`)**:
  - Menambahkan pengukuran durasi per tahap (`timings`: `search_ms`, `enrich_ms`, `total_ms`) dan logging `[RAGFeeder] timings ...` pada [`chatbot/rag_feeder.py`](chatbot/rag_feeder.py).
  - Menghilangkan query N+1 pada pengayaan konteks RAG dengan batch lookup tautan publikasi (`_resolve_publication_links`, maks. 2 query `IN` per request) dan batch lookup pratinjau tabel statistik (`_load_table_previews_batch`, 1 query `IN` dengan prioritas kandidat terjaga) pada [`chatbot/rag_feeder.py`](chatbot/rag_feeder.py).
  - Menjadikan parameter pencarian hybrid pgvector dapat dikonfigurasi melalui `HYBRID_EF_SEARCH` (default `300`) dan `HYBRID_CANDIDATE_LIMIT` (default `50`) pada [`chatbot/config.py`](chatbot/config.py) dan [`modules/retrieval/hybrid_search.py`](modules/retrieval/hybrid_search.py).
  - Menambahkan metode idempoten `ensure_vector_search_indexes()` pada [`modules/storage/postgres_store.py`](modules/storage/postgres_store.py) serta skrip operator [`scripts/ensure_vector_indexes.py`](scripts/ensure_vector_indexes.py) untuk memastikan indeks HNSW dan GIN pada `vector_chunks`.
  - Mengirim event SSE `status` lebih awal sebelum retrieval dan menyertakan `timings` aditif pada `metadata`/`done` di [`chatbot/bot.py`](chatbot/bot.py), meneruskannya melalui `streamPublicChatMessage` di [`frontend/src/lib/api.js`](frontend/src/lib/api.js), serta menampilkannya secara reaktif di [`frontend/src/views/public/PublicChatView.vue`](frontend/src/views/public/PublicChatView.vue).
  - Menambahkan unit test latensi bebas DB/LLM pada [`tests/test_chat_latency.py`](tests/test_chat_latency.py) (`21 passed`, total `29 passed` bersama regression tests) dan memverifikasi build frontend (`npm run build`).
- **Perapihan Session Chat Publik & Persistensi Sitasi**:
  - Membatasi query pemuatan riwayat `ChatSession._load_from_db()` di [`chatbot/memory.py`](chatbot/memory.py) dengan `ORDER BY created_at DESC, message_id DESC LIMIT %s` (`max_turns * 2`) sambil menjaga urutan kronologis pada `self.history`.
  - Menyimpan `citations` asisten ke `session.add_assistant_message(..., citations=citations)` pada mode data `BPSChatbot.ask()` dan `stream_ask()` di [`chatbot/bot.py`](chatbot/bot.py).
  - Mengganti `session_id` statis `'public_web_session'` dengan ID unik per browser pada [`frontend/src/lib/chatSession.js`](frontend/src/lib/chatSession.js) (aman di intranet HTTP tanpa `crypto.randomUUID`), menambahkan `clearPublicChatSession()` (`DELETE /api/session/{sessionId}`) di [`frontend/src/lib/api.js`](frontend/src/lib/api.js), serta menghubungkannya ke tombol **Reset** di [`frontend/src/views/public/PublicChatView.vue`](frontend/src/views/public/PublicChatView.vue).
  - Menambahkan unit test Python [`tests/test_chat_session_hygiene.py`](tests/test_chat_session_hygiene.py) (`33 passed` total bersama regression tests) dan unit test JS [`frontend/tests/chatSession.test.js`](frontend/tests/chatSession.test.js) (`4 pass`).

### 2026-12-01
- **Integrasi Penarikan Tabel Statis & Dinamis Web API BPS + View Terpisah & Cross-Check PDF**:
  - Memperluas [`modules/ingestion/bps_api_client.py`](modules/ingestion/bps_api_client.py) dan menambahkan [`modules/ingestion/bps_table_parser.py`](modules/ingestion/bps_table_parser.py) untuk menarik **Tabel Statis** (`model/statictable`) dan **Tabel Dinamis** (`model/var`, `model/th`, `model/data` dengan batching maks. 3 tahun per request serta *429 Retry-After backoff*), sekaligus menyimpan hierarki lengkap **Menu (`subcat`) → Submenu (`subject`) → Subsubmenu (`subcsa`) → Judul Tabel → Isi Tabel**.
  - Memperluas skema PostgreSQL secara non-destruktif (`ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS`: `source_type`, `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy`) pada [`modules/storage/postgres_schema.sql`](modules/storage/postgres_schema.sql) & [`modules/storage/postgres_store.py`](modules/storage/postgres_store.py), memperkaya chunk RAG pada [`modules/structuring/json_builder.py`](modules/structuring/json_builder.py), serta menambahkan mode pipeline `api_statictable`, `api_dynamic`, dan `api_all` pada [`main.py`](main.py) & [`api/routers/ingestion.py`](api/routers/ingestion.py).
  - Menambahkan endpoint & antarmuka **Tabel Web API BPS** yang terpisah sepenuhnya dari tabel PDF (`GET /api/data/bps-tables` + [`BpsApiTablesTab.vue`](frontend/src/components/admin/data-explorer/BpsApiTablesTab.vue)) lengkap dengan filter bertingkat *Menu → Submenu → Subsubmenu*, pemicu API di [`IngestionHubView.vue`](frontend/src/views/admin/IngestionHubView.vue), dan modal **Cross-Check Data (API BPS vs Ekstraksi PDF)** (`GET /api/data/bps-tables/{table_id}/cross-check` + [`TableCrossCheckModal.vue`](frontend/src/components/admin/data-explorer/TableCrossCheckModal.vue)).
- **Sinkronisasi PDF & Re-ekstraksi Publikasi Digital Bertabel Nol**:
  - Menyalin 586 berkas PDF (`2,7 GB`) ke server `10.133.21.24:/home/bpsdemak/apps/RAG3321/data_publikasi/` serta menyelaraskan resolusi subpath `data_publikasi/` lintas-mesin pada [`api/routers/data_viewer.py`](api/routers/data_viewer.py), [`main.py`](main.py), dan [`scripts/verify_sample_extraction.py`](scripts/verify_sample_extraction.py).
  - Menjalankan re-ekstraksi non-destruktif pada publikasi PDF digital yang sebelumnya bertabel nol/rusak dan memperbarui [`docs/ARCHITECTURE_AND_SYSTEM_FLOW.md`](docs/ARCHITECTURE_AND_SYSTEM_FLOW.md).
- **Pembaruan Launcher & Pembersihan Berkas Uji**:
  - Menambahkan deteksi environment Python 3.13 pada [`run_dashboard.bat`](run_dashboard.bat) serta menghapus berkas dummy `data_publikasi/demak/2026/01/sample_demak_test.pdf`.

### 2026-11-30
- **Sinkronisasi Arsip PDF Server & Peningkatan Verifikasi Ekstraksi**:
  - Memperbarui [`scripts/verify_sample_extraction.py`](scripts/verify_sample_extraction.py) dengan argumen `--target <doc_id>:<p1,p2>` yang dapat diulang untuk menguji halaman spesifik per publikasi dalam satu eksekusi, serta mode `--reextract-doc <doc_id>` (tetap *dry-run* secara default, dan melakukan *upsert* non-destruktif ke `statistical_tables` hanya ketika `--apply` turut diberikan).
  - Menambahkan [`scripts/download_server_pdfs.py`](scripts/download_server_pdfs.py) sebagai pengunduh arsip PDF resmi BPS Demak yang *idempotent* dari tabel `publications` (pemeriksaan ruang disk minimal `5 GB`, melewati file valid yang sudah ada, resolusi URL PDF resmi via `BPSWebApiClient` / `view/model/publication`, penulisan atomik `.tmp` -> `.pdf`, perhitungan SHA-256, serta dukungan `--limit` dan `--dry-run`).
- **Pembenahan Kualitas Ekstraksi Tabel, Filter Watermark, & Paritas Hitungan SQL**:
  - Memperbaiki pembersihan teks & batas header pada `modules/extraction/table_cleaner.py` (normalisasi spasi kata menempel sambil menjaga akronim, deteksi baris header berhenti sebelum baris angka/kolom tergabung, serta penolakan tabel watermark generik `Tabel Statistik` / fragmen URL `demakkab.bps.go.id`).
  - Memperkuat `modules/extraction/table_extractor.py` & `modules/extraction/ocr_handler.py` dengan pemecahan kolom tabel semi-bordered berbasis X-interval kata (`_split_merged_columns_from_words`), `text_x_tolerance=2`, filter karakter/bbox watermark diagonal (`is_clean_char`), dan penghapusan fallback judul palsu `Tabel Statistik`.
  - Menyelaraskan SQL filter & total hitungan tabel valid di seluruh endpoint `api/routers/data_viewer.py`, menambahkan `quality_warning` untuk tabel berkolom tergabung/bermasalah, serta menampilkan banner peringatan kualitas di Vue Data Explorer (`ProofOfDataDrawer.vue`, `PublicationConversionModal.vue`).
  - Menambahkan skrip verifikasi dry-run [`scripts/verify_sample_extraction.py`](scripts/verify_sample_extraction.py) untuk membandingkan baris PostgreSQL (`Before`) vs ekstraksi ulang langsung dari PDF (`After`) tanpa mengubah database secara default.
- **Dokumentasi Arsitektur & Alur Sistem**:
  - Menambahkan [`docs/ARCHITECTURE_AND_SYSTEM_FLOW.md`](docs/ARCHITECTURE_AND_SYSTEM_FLOW.md) yang merinci alur end-to-end (Web API BPS -> PDF & ekstraksi -> jalur AI-Ready PostgreSQL JSONB + `pgvector` tanpa Parquet vs jalur Admin Human-Readable -> Chatbot Publik) serta catatan roadmap penarikan langsung API Tabel Statis & Dinamis BPS (`model/statictable` / `model/data`).
- **Admin Data & Table Explorer — Pemisahan Tab & Tampilan Ramah Manusia (`/admin/data`)**:
  - Memisahkan Data Explorer (`frontend/src/views/admin/DataExplorerView.vue`) menjadi dua tab independen: **Katalog Publikasi (PDF & Hasil Konversi)** (`PublicationsTab.vue`) dan **Tabel Statistik Terindeks** (`IndexedTablesTab.vue`).
  - Menambahkan endpoint backend `GET /api/data/publication/{doc_id}/conversion-preview`, `GET /api/data/publication/{doc_id}/pdf` (inline PDF streaming dengan validasi path aman), `GET /api/data/table/{table_id}/export` (CSV UTF-8 BOM untuk Excel), serta penyelarasan kolom-baris & format angka Indonesia (`1.234,56`, menjaga status `0` vs `NIL` `-`) pada `api/routers/data_viewer.py`.
  - Membangun modal **PDF Viewer Publikasi Asli** (`PublicationPdfModal.vue`), modal **Hasil Konversi Publikasi** untuk membaca tabel & teks narasi bersih (`PublicationConversionModal.vue`), serta memperbarui **Proof of Data Drawer** (`ProofOfDataDrawer.vue`) dengan **Mode Baca Manusia** sebagai default dan **Mode Audit AI**.

### 2026-11-09
- **SIPETRA SSO OAuth2 Callback & Handshake Fix**:
  - Penyelarasan URI callback SIPETRA SSO menjadi `http://10.133.21.24:8007/auth/callback` sesuai entri registrasi resmi pada tabel `oauth_clients` di SIPETRA (`db_sipetra`).
  - Penambahan route alias `/auth/callback` pada backend FastAPI (`chatbot/api.py` dan `api/routers/auth.py`).
  - Perbaikan protokol pertukaran token OAuth2 (`/oauth/token`) menggunakan format form-urlencoded (`application/x-www-form-urlencoded`) sesuai standar RFC 6749 dan Laravel Passport.
  - Pengubahan URL redirect pasca-login menggunakan relative path (`/admin/ingestion?token=...`) sehingga bekerja dinamis di server produksi tanpa terikat ke `localhost:5173`.
- **Containerization & Production Server Deployment (Docker & Compose)**:
  - Multi-stage `Dockerfile`: Stage 1 Node 20 Alpine untuk build frontend Vue 3 + Tailwind CSS, Stage 2 Python 3.10 slim untuk backend FastAPI terpadu.
  - Optimasi PyTorch CPU-only (`--index-url https://download.pytorch.org/whl/cpu`) menghemat ~2.3 GB ukuran image container.
  - Penyediaan `docker-compose.yml` dengan mapping port dinamis (`${APP_PORT:-8001}:8000`), persistent volumes (`data_publikasi`, `database`, `logs`), dan injeksi variabel environment PostgreSQL & SIPETRA.
  - Skrip deployment otomatis `deploy.sh` dengan verifikasi `.env`, pembuatan volume, auto-build, dan inspection status kesehatan container.
  - Single-port production serving pada `chatbot/api.py` dengan middleware SPA static file fallback untuk Vue Router.
- **Dual-Portal Web UI/UX & SIPETRA SSO Enterprise Ready**:
  - Pembangunan arsitektur antarmuka terpisah (*Dual-Portal*) berbasis Vue 3.5, Vite 8, Tailwind CSS 3.4 (Strict Light Mode), dan FastAPI.
  - Implementasi Portal Publik (`/` dan `/chat`): Asisten AI Sahabat Data BPS Demak yang ramah masyarakat umum, responsive mobile, tanpa login.
  - Implementasi Portal Internal Admin (`/admin/*`): Command center dengan Ingestion Hub, Data Explorer dengan drawer "Proof of Data" sel PostgreSQL, Vector Observability Playground, dan System Logs.
  - Integrasi protokol OAuth2 SIPETRA BPS Demak (`https://bpsdemak.com`) dengan endpoint `/api/auth/sipetra/redirect` & `/callback`, scopes pegawai resmi, serta mock login mode untuk pengujian lokal.
  - Penyediaan skrip peluncur 1-klik `run_dashboard.bat` (Windows) dan `run_dashboard.sh` (Linux).
- **Interactive Web GUI (Streamlit) & Laporan Edukasi Hasil Audit**:
  - Pembangunan antarmuka visual modern `app.py` berbasis Streamlit dengan visual branding BPS (Biru & Oranye), percakapan interaktif, filter 14 kecamatan Demak & tahun, indikator status arsitektur PostgreSQL pgvector, serta panel sitasi rujukan resmi.
  - Penyusunan dokumen edukatif komprehensif [`docs/LAPORAN_EDUKASI_HASIL_AUDIT_MAGANG.md`](docs/LAPORAN_EDUKASI_HASIL_AUDIT_MAGANG.md) untuk tim magang yang merinci 5 pelajaran penting (integritas data `-` vs `0`, bahaya silent failure random hash, migrasi ke pgvector enterprise, format desimal Indonesia, dan RRF hybrid search) serta 5 topik inovasi untuk diskusi pengembangan masa depan.
- **PostgreSQL 15 + pgvector (0.8.1) Migration & Technical Audit Remediation**:
  - Provisioning database baru `bps_rag3321` pada `10.133.21.24:5433` dengan ekstensi `vector` (pgvector 0.8.1).
  - Skema PostgreSQL terpadu (`modules/storage/postgres_schema.sql` dan `postgres_migrator.py`) untuk registri publikasi, tabel statistik granular (JSONB), `vector_chunks` (`embedding vector(384)` + HNSW Index + GIN FTS `tsvector`), dan tabel `embedding_cache`.
  - Refactoring integritas data statistik `table_cleaner.py` & `json_builder.py` dengan skema `StatisticalCell`: menghapus konversi destruktif `-` -> `0` (status `NIL`), melestarikan catatan revisi (`r`) dan footnote (`*`), serta memperbaiki pemformatan desimal Indonesia.
  - Peningkatan pipeline embedder (`embedder.py`): menghapus pseudo-random hash generator dan mengaktifkan persistent cache berbasis hash di PostgreSQL.
  - Modul `PostgresVectorStore` (`modules/storage/postgres_store.py`) dan `HybridRetriever` (`modules/retrieval/hybrid_search.py`) menggabungkan pgvector HNSW dan PostgreSQL Full-Text Search via Reciprocal Rank Fusion (RRF).
  - Integrasi RAG Feeder & Chatbot (`chatbot/rag_feeder.py`, `chatbot/llm_client.py`, `chatbot/bot.py`) dengan fallback model stabil dan deteksi kesopanan/salam kontekstual.
  - Implementasi Golden Benchmark Dataset (30 pertanyaan riil BPS Demak) di `tests/benchmarks/golden_dataset.json` dan automated test suite dengan 100% kelulusan (18/18 tests passed).
- **Technical Engineering Audit & Implementation Plan**:
  - Menyelesaikan audit menyeluruh (19 bab analisis independen) terhadap arsitektur RAG, integritas data statistik, performa CPU, vector store fallback, dan konfigurasi multi-provider.
  - Mengidentifikasi temuan kritis (P0): konversi simbol strip `-` ke integer `0` pada `table_cleaner.py`, degradasi senyap pseudo-random hash pada `embedder.py`, dan bottleneck $O(N)$ linear scan pada fallback SQLite.
  - Merumuskan cetak biru arsitektur target: Hybrid Retrieval (Dense + SQLite FTS5 + RRF), Deterministic Numerical Answer Engine, Controlled Parallel Processing, dan spesifikasi implementasi bertahap (Phase 1 P0, Phase 2 P1, Phase 3 P2) di dokumen [`docs/RAG3321_ENGINEERING_AUDIT_AND_IMPLEMENTATION_PLAN.md`](docs/RAG3321_ENGINEERING_AUDIT_AND_IMPLEMENTATION_PLAN.md).


  kontributor adjie &  imam
