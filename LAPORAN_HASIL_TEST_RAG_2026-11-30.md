# Laporan Hasil Pemeriksaan Test Proyek RAG

**Tanggal pemeriksaan:** 30 November 2026  
**Proyek:** BPS RAG3321 / RAG BPS Demak  
**Tujuan:** Menginventarisasi hasil test yang tersedia tanpa mengubah kode atau menghapus file.

## Ringkasan

- Pytest menemukan **24 test** di folder `tests/`.
- **22 test dieksekusi sampai selesai:** 14 lulus dan 8 gagal.
- **2 benchmark golden tidak dieksekusi** karena membutuhkan pipeline chatbot dengan layanan/database eksternal. Eksekusi test lain juga sempat tertahan lama saat inisialisasi model embedding, sehingga benchmark tersebut tidak dimasukkan ke run terpisah.
- Build frontend berhasil.
- Perintah pytest default untuk seluruh repo berhenti saat mengumpulkan `scripts/test_pipeline_e2e.py`, karena skrip itu menghubungi PostgreSQL langsung pada level import.
- Tidak ada perubahan kode atau penghapusan file. `git status --short` kosong setelah pemeriksaan.

## Lingkungan dan metode

- Python yang dipakai untuk test: **Python 3.12.10** (`C:\Users\arkadjie\AppData\Local\Programs\Python\Python312\python.exe`).
- Pytest: **9.2.0**.
- Python default pada perintah `python` adalah Python 3.11 dan tidak memiliki pytest. Pytest tersedia di instalasi Python 3.12.
- Test Python dijalankan dengan `-p no:cacheprovider` pada run terpisah agar pytest tidak menulis cache ke `.pytest_cache` yang tidak dapat diakses.
- Tidak ada kode proyek yang diedit. Test yang menyentuh PostgreSQL dijalankan apa adanya dan gagal ketika koneksi ditolak.
- Build frontend dijalankan dengan `npm run build` di `frontend/` dan berhasil: Vite 8.3.6 mengompilasi 1.751 modul.

## Hasil per kategori

| Kategori | Lulus | Gagal | Belum dijalankan | Catatan |
|---|---:|---:|---:|---|
| Pemrosesan tabel/statistik | 3 | 2 | 0 | Dua kegagalan perilaku parser/normalisasi header |
| API backend | 5 | 1 | 0 | Kegagalan health telemetry mengharuskan DB terhubung |
| Penyimpanan PostgreSQL | 0 | 3 | 0 | Koneksi host PostgreSQL ditolak |
| Retrieval dan chatbot | 2 | 2 | 0 | Keduanya menyentuh PostgreSQL saat retrieval |
| Structuring dan document store | 1 | 0 | 0 | Lulus dengan penyimpanan sementara yang dibuat test |
| Embedder | 2 | 0 | 0 | Lulus, termasuk cache/determinisme dan ketiadaan fallback random hash |
| Golden dataset | 1 | 0 | 2 | Struktur dataset lulus; dua benchmark pipeline belum dijalankan |
| **Total** | **14** | **8** | **2** | **24 test terdaftar** |

## Detail test gagal

### 1. Penanda revisi tidak dikenali sesuai ekspektasi

- **Test:** `tests/test_statistical_semantics.py::test_statistical_symbol_semantics`
- **Assert yang gagal:** test memberikan input `"12.450 r"`, mengharapkan status `ValueStatus.REVISED`.
- **Hasil aktual:** `ValueStatus.NORMAL_VALUE`.
- **Informasi lain:** angka dan marker revisi seharusnya dipertahankan; assertion setelah status juga memeriksa nilai normalisasi `12450` dan `revision_mark == "r"`, tetapi test berhenti pada assertion status.
- **Lokasi implementasi yang relevan:** `modules/extraction/table_cleaner.py`, fungsi `parse_statistical_cell` sekitar baris 199; pemrosesan `revision_mark` sekitar baris 260–266; penentuan status sekitar baris 289 dan seterusnya.
- **Pertanyaan analisis:** Apakah parser memang dirancang menerima spasi sebelum `r`? Apakah normalisasi/regex marker revisi mencakup format BPS `12.450 r`, atau test memakai format yang tidak disepakati?

### 2. Unit `km2` hilang saat flatten header bertingkat

- **Test:** `tests/test_extraction.py::TestTableCleaner::test_flatten_multi_index_headers`
- **Input terkait:** header tingkat bawah berisi `"km2"`.
- **Ekspektasi:** `"Luas_Wilayah_km2"`.
- **Hasil aktual:** `"Luas_Wilayah_2"`.
- **Lokasi implementasi yang relevan:** `modules/extraction/table_cleaner.py`, fungsi `flatten_multi_index_headers` sekitar baris 135.
- **Pertanyaan analisis:** Apakah pembersihan header menghapus huruf `km` sebagai token atau dianggap noise, dan bagaimana mempertahankan satuan tabel seperti km2/ha/ton tanpa mengganggu pembersihan nomor kolom `(1)`, `(2)`, dan seterusnya?

### 3. PostgreSQL tidak dapat diakses dari lingkungan test

**Pesan yang berulang:** koneksi ke `10.133.21.24:5433` ditolak dengan `Permission denied (0x0000271D/10013)`. Proyek mencoba database `bps_rag3321` menggunakan konfigurasi lokalnya. Ini terjadi sebelum assertion database dapat diuji, sehingga hasil ini belum membuktikan bahwa implementasi query atau skema salah.

Test yang gagal karena kondisi tersebut:

- `tests/test_postgres_connection.py::test_postgres_connection_and_pgvector`
- `tests/test_postgres_schema.py::test_postgres_tables_exist`
- `tests/test_postgres_store.py::test_postgres_vector_store_crud_and_search`
- `tests/test_backend_api_routers.py::test_system_telemetry_endpoints` — endpoint merespons, tetapi `database_connected` bernilai `False`; test mengharapkan `True`.
- `tests/test_chatbot_integration.py::test_rag_feeder_hybrid_retrieval_routing` — retrieval mencapai jalur PostgreSQL dan gagal saat koneksi.
- `tests/test_hybrid_retrieval.py::test_hybrid_search_rrf_execution` — jalur hybrid dan fallback dense sama-sama bergantung pada store PostgreSQL yang tidak bisa diakses.

Sebelum test koneksi DB diulang, perlu dipastikan dari mesin yang menjalankan test bahwa host/port dapat dijangkau, layanan PostgreSQL hidup, dan kredensial serta database/ekstensi pgvector sesuai. Setelah itu test yang sama dapat memberi sinyal valid tentang migrasi, CRUD, health, dan retrieval.

## Test yang lulus

- `tests/test_statistical_semantics.py::test_clean_table_dataframe_preserves_semantics`
- `tests/test_extraction.py::TestTableCleaner::test_clean_table_dataframe_with_ffill`
- `tests/test_extraction.py::TestTableCleaner::test_indonesian_numeric_sanitization`
- `tests/test_hybrid_retrieval.py::test_demak_entity_extraction`
- `tests/test_pipeline_e2e.py::TestStructuringAndDocStore::test_table_json_structuring_and_text_representation`
- Lima test API: health publik, status/login, redirect SIPETRA, status ingestion, dan data viewer.
- `tests/test_chatbot_integration.py::test_chatbot_grounded_answer_pipeline`
- Dua test embedder: cache/determinisme dan verifikasi random hash fallback dihapus.
- `tests/benchmarks/test_golden_benchmark.py::test_golden_dataset_structure`

## Test belum dijalankan dan penghalang pengumpulan

Dua test golden benchmark dikumpulkan oleh pytest, tetapi tidak dijalankan:

- `tests/benchmarks/test_golden_benchmark.py::test_conversational_and_abstention_benchmark`
- `tests/benchmarks/test_golden_benchmark.py::test_statistical_retrieval_benchmark`

Keduanya menggunakan fixture `warmed_bot`; benchmark melakukan pertanyaan lewat chatbot, dan benchmark statistik bergantung pada retrieval data. Test ini perlu dieksekusi di lingkungan dengan konfigurasi layanan yang sesuai agar hasilnya bermakna.

Perintah `python -m pytest -q` memakai Python 3.11 yang tidak memiliki pytest. Setelah memakai Python 3.12, pengumpulan seluruh repo mencapai error berikut:

- **File:** `scripts/test_pipeline_e2e.py`, baris 15.
- **Penyebab yang terlihat:** skrip menjalankan `with get_db_cursor()` langsung ketika modul diimpor. Karena PostgreSQL tidak dapat diakses, pytest gagal saat collection dan menghentikan run sebelum suite normal selesai.
- **Dampak:** file tersebut bertindak sebagai skrip E2E dengan efek saat import, bukan test pytest yang aman untuk collection. Tidak ada perubahan kode yang dilakukan untuk memperbaikinya.

File root `test_run.py` dan `test_download_and_convert.py` juga berupa skrip pipeline manual; pemeriksaan ini tidak menjalankan skrip manual tersebut karena berpotensi melakukan ingestion, download, indexing, dan penulisan data. Keduanya tidak menyumbang test function pytest yang terdaftar dalam hitungan 24 di `tests/`.

## Warning yang terlihat

- Plugin AnyIO mengeluarkan `PytestRemovedIn10Warning`: alias `CallSpec2` akan dihapus pada pytest 10.
- `config/settings.py` dan `chatbot/config.py` mengeluarkan peringatan Pydantic bahwa class-based `Config` deprecated pada Pydantic v2 dan akan dihapus pada v3.
- Warning tersebut tidak menyebabkan test gagal dalam run ini.

## Catatan build frontend

`npm run build` di `frontend/` **berhasil** dengan Vite 8.3.6:

- 1.751 modul ditransformasi.
- Bundle JavaScript: 178.11 kB (gzip 58.34 kB).
- CSS: 30.26 kB (gzip 6.06 kB).
- Perintah build bukan test unit; `frontend/package.json` tidak mendefinisikan skrip `test`.

## Pertanyaan yang dapat diberikan ke Antigravity

Mohon analisis hasil test di atas tanpa mengubah kode. Untuk setiap kegagalan, jelaskan:

1. Penyebab paling mungkin berdasarkan alur implementasi dan assertion yang gagal.
2. Apakah ini bug implementasi, test yang sudah tidak sesuai kontrak, atau batasan lingkungan/configuration.
3. Perubahan minimal yang kelak diperlukan untuk memperbaiki setiap bug, tetapi **jangan menerapkan perubahan apa pun**.
4. Format data statistik BPS yang sebaiknya didukung untuk marker revisi, footnote, unit `km2`, dan nomor kolom header.
5. Langkah prasyarat untuk menjalankan ulang test PostgreSQL dan dua benchmark golden dengan hasil yang dapat dipercaya.
6. Apakah `scripts/test_pipeline_e2e.py` sebaiknya dipisahkan dari proses pytest collection agar pengumpulan test tidak memulai koneksi DB; jelaskan opsi desain tanpa mengubah file.

Jangan mengedit atau menghapus file. Berikan analisis dan rekomendasi saja.
