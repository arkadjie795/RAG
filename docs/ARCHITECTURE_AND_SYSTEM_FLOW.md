# Arsitektur & Alur Sistem RAG3321 (Sahabat Data BPS Kabupaten Demak)

Dokumen ini menjadi acuan tunggal (*source of truth*) bagi engineer maupun AI assistant agar memahami tujuan sistem, alur data end-to-end, keputusan penyimpanan, serta arah pengembangan berikutnya.

---

## 1. Tujuan Utama Sistem

**RAG3321** adalah platform **Retrieval-Augmented Generation (RAG) & Data Command Center** milik **BPS Kabupaten Demak (Kode Wilayah 3321)** yang melayani dua kebutuhan utama:
1. **Portal Publik ("Sahabat Data BPS Demak"):** Menyediakan asisten AI interaktif untuk masyarakat guna menanyakan data statistik Kabupaten Demak secara akurat dengan sitasi resmi judul publikasi dan nomor halaman.
2. **Portal Admin & Verifikasi ("BPS Demak Command Center"):** Memberikan kendali penuh kepada pegawai BPS untuk memicu penarikan data, memverifikasi berkas PDF asli, dan **memeriksa secara manual hasil konversi (tabel & tulisan) dalam format yang ramah dibaca manusia** sebelum maupun sesudah dikonsumsi AI.

---

## 2. Alur Kerja Sistem End-to-End

```mermaid
flowchart TD
    A["1. Penarikan Data via Web API Resmi BPS\n(webapi.bps.go.id - Domain 3321)"] --> B["2. Penyimpanan Berkas Asli & Ekstraksi\nPDF Lokal (data_publikasi/) + pdfplumber / RapidOCR"]
    B --> C{"3. Pemisahan Dua Jalur Data\n(PostgreSQL bps_rag3321)"}

    C --> D["3a. Jalur AI-Ready (Machine / LLM)\nvector_chunks (pgvector HNSW + FTS tsvector)\n+ statistical_tables (JSONB)"]
    C --> E["3b. Jalur Human-Readable (Admin / Manusia)\nMenu Data & Table Explorer (/admin/data)\nTab Publikasi | Tab Tabel Terindeks | PDF Viewer"]

    D --> F["4. Portal Chatbot Publik (/)\nHybrid Search (Dense + Lexical RRF)\n-> LLM Context + Sitasi Halaman BPS"]
    E -. "Cross-Check Manual oleh Admin\n(Bandingkan PDF Asli vs Tabel & Narasi)" .-> D
```

### Rincian Setiap Tahap:

1. **Penarikan Data via Web API BPS (`modules/ingestion/bps_api_client.py`)**
   - Sistem menghubungi `https://webapi.bps.go.id/v1/api/list/model/publication/domain/3321/...` menggunakan `BPS_API_KEY`.
   - Metadata publikasi dan berkas PDF resmi (`pdf_url`) diunduh ke penyimpanan lokal (`data_publikasi/demak/<tahun>/<bulan>/`) serta dicatat di SQLite registry (`database/bps_registry.db`) dan PostgreSQL (`publications`).

2. **Ekstraksi & Penyimpanan Terstruktur (`main.py`, `modules/extraction/`)**
   - Setiap PDF diproses 100% halamannya menggunakan `BPSTableExtractor` (`pdfplumber` grid + borderless heuristic), `BPSTextExtractor`, serta fallback `BPSOCRHandler` (`RapidOCR`) untuk PDF hasil scan / *vector-flattened*.
   - `TableCleaner` menormalkan angka format Indonesia dan menjaga integritas simbol statistik BPS (tanda `-` tetap berstatus `NIL`, bukan diubah menjadi angka `0`).
   - Hasil ekstraksi disimpan ke file JSON lokal (`database/documents/`, `database/tables/`, `database/narratives/`) dan disinkronkan ke PostgreSQL `bps_rag3321`.

3. **Pemisahan Konsumsi Data: AI vs Manusia (`modules/storage/postgres_schema.sql`)**
   - **3a. Jalur AI-Ready (JSONB + `pgvector` + FTS — tanpa Parquet):**
     - `vector_chunks`: menyimpan representasi teks semantik per baris tabel (`tipe_konten = 'tabel_baris'`) dan paragraf narasi (`tipe_konten = 'teks_naratif'`), lengkap dengan embedding `vector(384)` (HNSW index) dan `tsvector` Bahasa Indonesia (GIN index).
     - `statistical_tables`: menyimpan struktur kolom (`kolom` JSONB) dan baris sel (`records` JSONB) untuk injeksi konteks tabel utuh ke LLM (`chatbot/rag_feeder.py`).
     - **Keputusan Arsitektur:** Sistem **tidak menggunakan Parquet** sebagai penyimpanan utama karena chatbot membutuhkan pencarian semantik + keyword latensi rendah (*sub-second*) langsung via index HNSW & GIN di PostgreSQL. Menyatukan jalur AI dan Admin di satu database PostgreSQL juga mencegah ketidaksinkronan data.
   - **3b. Jalur Human-Readable untuk Admin (`api/routers/data_viewer.py` & `DataExplorerView.vue`):**
     - Admin dapat memverifikasi hasil penarikan dan konversi secara manual melalui `/admin/data` yang terbagi menjadi:
       - **Tab Katalog Publikasi:** Daftar buku PDF resmi, verifikasi SHA-256, **PDF Viewer Modal** untuk membuka dokumen asli, dan **Pratinjau Hasil Konversi** (bacaan teks narasi per halaman/bab + preview tabel bersih tanpa format teknis AI).
       - **Tab Tabel Terindeks:** Daftar seluruh tabel statistik hasil ekstraksi lintas publikasi dengan mode baca manusia (angka terformat standar Indonesia `1.234,56`, penjelasan status `NIL` untuk `-`, pencarian dalam tabel, serta **Unduh CSV untuk Excel**) dan mode audit konteks AI.

4. **Layanan Tanya-Jawab Chatbot (`chatbot/rag_feeder.py`, `chatbot/bot.py`)**
   - Pertanyaan pengguna di portal publik diproses oleh `HybridRetriever` (menggabungkan `pgvector` cosine similarity dan PostgreSQL Full-Text Search melalui Reciprocal Rank Fusion / RRF).
   - Konteks teks dan tabel yang relevan dikirim ke LLM untuk menghasilkan jawaban berbasis data resmi lengkap dengan sitasi judul publikasi dan nomor halaman.

---

## 3. Jalur Terimplementasi: Penarikan Langsung API Tabel Statis & Dinamis BPS + Cross-Check PDF

> [!TIP]
> **Status Implementasi (`2026-12-01`): SUDAH TERIMPLEMENTASI**
> Selain ekstraksi publikasi PDF (`source_type = 'pdf_extraction'`), `BPSWebApiClient` dan `BPSTableApiParser` kini terhubung langsung ke Web API Resmi BPS (`webapi.bps.go.id`) untuk Domain `3321`:
> - **Tabel Statis (`model/statictable` -> `source_type = 'bps_api_statictable'`):** Mengambil detail tabel HTML resmi (resolusi `colspan`/`rowspan`) beserta hierarki lengkap **Menu (`subcat`) → Submenu (`subject`) → Subsubmenu (`subcsa`)**.
> - **Tabel Dinamis (`model/var`, `model/th`, `model/data` -> `source_type = 'bps_api_dynamic'`):** Otomatis memecah permintaan tahun (`th_id`) per batch maksimal **3 tahun per request** sesuai aturan Web API BPS, mendekode kunci komposit `datacontent`, menjaga nilai `NIL` (`-`) dan `ZERO` (`0`), serta menyimpan taksonomi Menu → Submenu → Subsubmenu di `statistical_tables` dan `vector_chunks`.
> - **View Terpisah & Cross-Check PDF (`/admin/data`):**
>   - **Tab Katalog Publikasi PDF** & **Tab Tabel PDF Terindeks** tetap terisolasi hanya untuk hasil PDF.
>   - **Tab Tabel Web API BPS** menyediakan penjelajah khusus tabel API dengan filter bertingkat *Menu → Submenu → Subsubmenu* serta modal **Cross-Check PDF** (`GET /api/data/bps-tables/{table_id}/cross-check`) untuk membandingkan angka resmi API BPS secara berdampingan dengan tabel hasil ekstraksi PDF publikasi.
