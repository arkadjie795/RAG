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

## 3. Catatan Roadmap Masa Depan: Penarikan Langsung API Tabel BPS

> [!IMPORTANT]
> **Rencana Pengembangan Lanjutan (Next Phase Ingestion):**
> Saat ini `BPSWebApiClient` baru memanfaatkan API **katalog publikasi** (`model/publication`) sehingga seluruh tabel statistik masih diperoleh dari hasil ekstraksi PDF.
>
> Ke depannya, sistem direncanakan untuk **menambahkan penarikan data tabel langsung dari Web API Resmi BPS (`webapi.bps.go.id`)**:
> - **Tabel Statis (`model/statictable`):** Menarik tabel statistik terstandar BPS langsung dalam format terstruktur tanpa bergantung penuh pada parsing PDF.
> - **Tabel Dinamis (`model/data` / `model/var` / `model/turvar`):** Menarik series data variabel statistik Kabupaten Demak per kecamatan/tahun secara granular dan langsung menyimpannya ke `statistical_tables` (JSONB) serta memproduksi chunk `vector_chunks` (`pgvector`) untuk AI maupun tampilan human-readable di Admin Explorer.
>
> Dengan kombinasi **Ekstraksi Publikasi PDF + API Tabel Statis/Dinamis**, cakupan data statistik akan jauh lebih presisi dan lengkap.
