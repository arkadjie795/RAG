# 📖 RESTORE AND AUDIT GUIDE: RAG BPS KABUPATEN DEMAK
**Panduan Rekonstruksi & Audit Independen Eksternal**

Dokumen ini menjelaskan langkah demi langkah cara merekonstruksi struktur proyek asli dari paket-paket arsip ZIP, memverifikasi integritas hash, memahami skema database, dan menjalankan penelusuran kode secara logis.

---

## 1. Urutan Ekstraksi Paket (Extraction Order)

Untuk merekonstruksi proyek ke folder tujuan (misal: `C:/audit_workspace/RAG/`):

1. **Buat Direktori Induk:**
   ```bash
   mkdir RAG
   cd RAG
   ```

2. **Ekstrak Paket Berurutan:**
   - **Langkah 1 (Source Backend):** Ekstrak `01_SOURCE_BACKEND.zip` ke folder `RAG/`.
   - **Langkah 2 (Frontend SPA):** Ekstrak `02_SOURCE_FRONTEND.zip` ke folder `RAG/`.
   - **Langkah 3 (RAG Engine & Modules):** Ekstrak `03_RAG_ENGINE.zip` ke folder `RAG/`.
   - **Langkah 4 (Database Schema & Evidence):** Ekstrak `04_DATABASE_SCHEMA_AND_EVIDENCE.zip` ke folder `RAG/`.
   - **Langkah 5 (Dataset & Publications):** Ekstrak `05_DATASET_AND_DOCUMENTS.zip` ke folder `RAG/`.
   - **Langkah 6 (Tests & Documentation):** Ekstrak `06_TESTS_AND_DOCUMENTATION.zip` ke folder `RAG/`.
   - **Langkah 7 (Configuration & Scripts):** Ekstrak `07_CONFIG_AND_DEPENDENCIES.zip` ke folder `RAG/`.
   - **Langkah 8 (Logs & Telemetry Evidence):** Ekstrak `08_ADDITIONAL_EVIDENCE.zip` ke folder `RAG/`.

Setiap file di dalam ZIP mempertahankan *relative path* aslinya, sehingga setelah diekstrak, seluruh struktur proyek akan otomatis menyatu kembali persis seperti repositori aslinya.

---

## 2. Cara Memverifikasi Keaslian Berkas (SHA-256 Verification)

Setiap arsip ZIP dan berkas penting memiliki checksum SHA-256 yang tercatat di `MASTER_MANIFEST.json` dan `PDF_PUBLICATIONS_CATALOG.json`.

Untuk memverifikasi integritas file arsip di terminal:
```powershell
# Di Windows PowerShell:
Get-FileHash -Algorithm SHA256 RAG_BPS_DEMAK_AUDIT_EXPORT/*.zip

# Di Linux / macOS:
sha256sum RAG_BPS_DEMAK_AUDIT_EXPORT/*.zip
```
Cocokkan nilai hash dengan tabel pada `MASTER_MANIFEST.md`.

---

## 3. Cara Memahami Skema PostgreSQL & pgvector

Arsip `04_DATABASE_SCHEMA_AND_EVIDENCE.zip` memuat:
1. `00_SCHEMA_FULL.sql`: Skema DDL lengkap yang dapat dijalankan pada PostgreSQL 15/16 manapun dengan `CREATE EXTENSION vector`.
2. `01_EXTENSION_AND_VERSION_INFO.json`: Bukti versi PostgreSQL (15.14) dan versi pgvector (0.8.1).
3. `02_TABLE_INVENTORY_AND_COUNTS.json`: Inventaris 4 tabel utama: `publications`, `statistical_tables`, `vector_chunks`, `embedding_cache`.
4. `05_SAMPLE_PUBLICATIONS.json`, `06_SAMPLE_STATISTICAL_TABLES.json`, `07_SAMPLE_VECTOR_CHUNKS.json`: Sampel data nyata berformat JSON untuk memeriksa relasi antartabel.

---

## 4. Cara Menjalankan Audit Pengujian (Test Execution)

1. **Instalasi Dependensi:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # atau .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Menjalankan Pengujian Mandiri (Offline Tests):**
   ```bash
   python -m pytest tests/test_extraction.py tests/test_statistical_semantics.py tests/test_hybrid_retrieval.py -v
   ```
   Pengujian ekstraksi, pembersihan simbol BPS, dan sintesis Row-to-Speech dapat dijalankan secara instan tanpa perlu terhubung ke server database maupun internet.

---

## 5. File yang Sengaja Dikecualikan & Batasan Audit

1. **Kredensial (`.env`):** Dikecualikan per aturan keamanan institusi. Gunakan `.env.example` untuk konfigurasi pengujian lokal.
2. **`node_modules/`:** Dikecualikan untuk efisiensi ukuran. Jalankan `cd frontend && npm install` jika ingin mengompilasi ulang frontend. Build produksi siap saji telah tersedia di `frontend/dist/`.
3. **`database/chroma_store/` (4.17 GB):** Direktori penyimpanan ChromaDB versi lama yang telah digantikan secara penuh oleh PostgreSQL pgvector HNSW.
4. **Publikasi PDF Historis (2007-2023):** Seluruh 586 file PDF diinventarisasi secara lengkap dengan hash SHA-256 pada `PDF_PUBLICATIONS_CATALOG.json`. Publikasi aktif (2024-2026) disertakan dalam paket `05_DATASET_AND_DOCUMENTS.zip`.
