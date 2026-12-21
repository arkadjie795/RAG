# LAPORAN TEKNIS PROYEK: PERANCANGAN DAN IMPLEMENTASI SISTEM RETRIEVAL-AUGMENTED GENERATION (RAG) "SAHABAT DATA BPS" KABUPATEN DEMAK (RAG3321)

---

## HALAMAN JUDUL

**Judul Proyek:** Pengembangan, Stabilisasi, dan Validasi Sistem Chatbot Informasi Statistik Berbasis *Retrieval-Augmented Generation* (RAG) "Sahabat Data BPS" Kabupaten Demak (`RAG3321`)  
**Jenis Dokumen:** Laporan Teknis Proyek (Bahan Penyusunan Laporan Magang Mahasiswa)  
**Instansi Mitra:** Badan Pusat Statistik (BPS) Kabupaten Demak (Kode Wilayah: `3321`)  
**Tanggal Penyusunan:** 19 Desember 2026  

**Identitas Mahasiswa & Pembimbing *(Diisi oleh Mahasiswa)*:**

| Keterangan | Informasi |
|---|---|
| **Nama Mahasiswa** | `[Nama Lengkap Mahasiswa]` |
| **Nomor Induk Mahasiswa (NIM)** | `[NIM Mahasiswa]` |
| **Program Studi / Jurusan** | `[Program Studi / Jurusan]` |
| **Fakultas / Perguruan Tinggi** | `[Nama Fakultas / Perguruan Tinggi]` |
| **Dosen Pembimbing Akademik** | `[Nama Dosen Pembimbing Akademik]` |
| **Pembimbing Lapangan (BPS)** | `[Nama Pembimbing Lapangan BPS Kabupaten Demak]` |
| **Lokasi Magang** | Badan Pusat Statistik (BPS) Kabupaten Demak, Jawa Tengah |
| **Periode Pelaksanaan** | `[Tanggal Mulai] s.d. [Tanggal Selesai]` |

---

## IDENTITAS PROYEK

| Atribut | Nilai Terverifikasi |
|---|---|
| **Nama Sistem** | Sahabat Data BPS Demak & Data Command Center (`RAG3321`) |
| **Instansi Pemilik** | Badan Pusat Statistik (BPS) Kabupaten Demak (Kode `3321`) |
| **Bahasa & Framework Utama** | Python `3.11`/`3.12` (FastAPI), Vue `3.5.42` + Vite `8.3.0` + Tailwind CSS `3.4.17` |
| **Basis Data & Pencarian** | PostgreSQL `16` + `pgvector 0.8.1` (HNSW `VECTOR(384)` + GIN `TSVECTOR` + RRF `k=60`) |
| **Model Embedding** | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensi) |
| **Penyedia LLM** | Google Gemini (`gemini-3.1-flash-lite`, default), Groq, OpenAI, Ollama, Mock |
| **Cakupan Wilayah** | Kabupaten Demak dan 14 Kecamatan resmi |
| **Repositori Kerja** | `c:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG` (branch `main`) |

---

## KATA PENGANTAR

Puji syukur ke hadirat Tuhan Yang Maha Esa atas terselesaikannya penyusunan Laporan Teknis Proyek Sistem *Retrieval-Augmented Generation* (RAG) **Sahabat Data BPS Kabupaten Demak (`RAG3321`)**. Dokumen ini disusun sebagai bahan utama penyusunan laporan kerja praktik/magang mahasiswa, referensi teknis arsitektur sistem, serta dokumentasi pertanggungjawaban akademik bagi dosen pembimbing dan pembimbing lapangan di Badan Pusat Statistik (BPS) Kabupaten Demak.

Laporan ini mendokumentasikan secara utuh latar belakang permasalahan akses data statistik, landasan teori kecerdasan buatan dan *hybrid retrieval*, analisis dan perancangan sistem, implementasi perangkat lunak (*backend*, *frontend*, basis data, *ingestion*, ekstraksi PDF/OCR, keamanan, dan *RAG pipeline*), serta hasil pengujian dan evaluasi keamanan secara objektif dan berbasis bukti (*evidence-based*). Seluruh uraian teknis dalam dokumen ini telah direkonsiliasi langsung terhadap *source code* aktual pada repositori proyek serta hasil eksekusi pengujian terbaru per 19 Desember 2026, dengan memisahkan secara tegas antara kemampuan yang terverifikasi secara *offline/mocked* dan pengujian yang masih bergantung pada akses jaringan internal (*intranet/VPN*) BPS Kabupaten Demak.

Penulis mengucapkan terima kasih kepada pimpinan beserta seluruh jajaran pegawai Badan Pusat Statistik Kabupaten Demak, `[Nama Pembimbing Lapangan BPS Kabupaten Demak]`, serta `[Nama Dosen Pembimbing Akademik]` atas arahan, masukan, dan kesempatan yang diberikan selama pelaksanaan kegiatan magang. Penulis menyadari bahwa sistem masih memiliki ruang pengembangan lebih lanjut, sehingga kritik dan saran yang membangun sangat diharapkan.

Demak, 19 Desember 2026  
`[Nama Lengkap Mahasiswa]`

---

## DAFTAR ISI

1. **BAGIAN AWAL:** Halaman Judul, Identitas Proyek, Kata Pengantar, Daftar Isi, Daftar Gambar, Daftar Tabel
2. **BAB I — PENDAHULUAN** (`1.1`–`1.7`)
3. **BAB II — LANDASAN TEORI DAN TEKNOLOGI** (`2.1`–`2.15`)
4. **BAB III — ANALISIS DAN PERANCANGAN SISTEM** (`3.1`–`3.13`)
5. **BAB IV — IMPLEMENTASI SISTEM** (`4.1`–`4.29`)
6. **BAB V — PENGUJIAN DAN EVALUASI** (`5.1`–`5.15`)
7. **BAB VI — KEAMANAN DAN KEANDALAN SISTEM** (`6.1`–`6.14`)
8. **BAB VII — DEPLOYMENT DAN PENGOPERASIAN** (`7.1`–`7.12`)
9. **BAB VIII — KESIMPULAN DAN PENGEMBANGAN** (`8.1`–`8.5`)
10. **DAFTAR PUSTAKA**
11. **LAMPIRAN** (`Lampiran A`–`Lampiran J`)

*(Catatan untuk Microsoft Word: Buka file `.docx`, tekan `Ctrl+A` lalu `F9` untuk memperbarui nomor halaman otomatis pada Daftar Isi, Daftar Gambar, dan Daftar Tabel.)*

---

## DAFTAR GAMBAR

- **Gambar 3.1** — Arsitektur Sistem Keseluruhan Sahabat Data BPS Demak (`assets/gambar_01_arsitektur_sistem.png`)
- **Gambar 3.2** — Diagram Relasi Entitas (*Entity-Relationship Diagram*) Database PostgreSQL `bps_rag3321` (`assets/gambar_04_erd_database.png`)
- **Gambar 3.3** — Diagram Alur Pengolahan dan *Ingestion* Dokumen (`assets/gambar_02_alur_ingestion.png`)
- **Gambar 3.4** — Diagram Alur Pemrosesan Pertanyaan Pengguna dan *Hybrid RAG Pipeline* (`assets/gambar_03_alur_rag.png`)

---

## DAFTAR TABEL

- **Tabel 1.1** — Identitas Proyek dan Ringkasan Teknologi
- **Tabel 3.1** — Kebutuhan Fungsional Sistem (Portal Publik & Portal Admin)
- **Tabel 3.2** — Kebutuhan Non-Fungsional Sistem
- **Tabel 4.1** — Struktur Direktori Utama Proyek
- **Tabel 4.2** — Daftar 14 Kecamatan Resmi Kabupaten Demak pada `DemakEntityExtractor`
- **Tabel 4.3** — Ringkasan 9 Tabel Basis Data PostgreSQL `bps_rag3321`
- **Tabel 4.4** — Mode Operasional Pipeline *Ingestion* pada `main.py`
- **Tabel 4.5** — Perbandingan Penyedia LLM pada `chatbot/config.py` dan `LLMClient`
- **Tabel 5.1** — Perbedaan Jenis Pengujian dalam Evaluasi Sistem
- **Tabel 5.2** — Matriks Hasil Eksekusi Pengujian Terbaru (19 Desember 2026)
- **Tabel 5.3** — Daftar Berkas Pengujian yang Dikecualikan Karena Ketergantungan Intranet BPS
- **Tabel 6.1** — Matriks Perlindungan Endpoint API Berdasarkan Sensitivitas
- **Tabel 6.2** — Ringkasan Temuan Keamanan dan Status Remediasi
- **Tabel 7.1** — Variabel Konfigurasi Lingkungan (`.env.example`)
- **Tabel A.1** — Inventaris Lengkap 38 Endpoint API FastAPI
- **Tabel A.2** — Inventaris Dependensi Utama Python (`requirements.txt`) dan Frontend (`package.json`)
- **Tabel A.3** — Indeks *Source Code* Utama dan Perannya
- **Tabel A.4** — Glosarium Istilah Teknis

---

# BAB I — PENDAHULUAN

### 1.1 Latar Belakang
Badan Pusat Statistik (BPS) Kabupaten Demak secara rutin menerbitkan ratusan publikasi statistik resmi dalam format dokumen PDF (seperti *Kabupaten Demak Dalam Angka*, *Kecamatan Dalam Angka*, *Indikator Kesejahteraan Rakyat*, dan *Produk Domestik Regional Bruto*) serta menyediakan tabel data dinamis dan statis melalui layanan Web API BPS (`webapi.bps.go.id`). Publikasi tersebut memuat indikator strategis mulai dari kependudukan, ketenagakerjaan, pertanian, pendidikan, kesehatan, hingga perekonomian yang mencakup Kabupaten Demak dan ke-14 wilayah kecamatannya.

Meskipun publikasi tersebut tersedia secara terbuka, proses pencarian informasi statistik secara konvensional masih menghadapi hambatan signifikan. Pengguna—baik masyarakat umum, peneliti, mahasiswa, maupun pegawai internal—harus mengunduh dokumen PDF berhalaman puluhan hingga ratusan, membaca daftar isi secara manual, dan menelusuri tabel multi-halaman. Pencarian kata kunci (*CTRL+F*) pada peramban atau pembaca PDF sering gagal karena kendala teknis dokumen statistik: tabel yang terpecah lintas halaman, *header* bertingkat (*multi-level headers*), teks *watermark* situs BPS yang menyisip di antara sel, angka desimal dan pemisah ribuan berformat Indonesia, simbol statistik bermakna khusus (seperti `-` untuk data nihil, `0` untuk nilai nol absolut, dan `...` untuk data belum tersedia), serta dokumen lama yang tersimpan sebagai gambar pindaian (*scanned/flattened PDF*).

Di sisi lain, penggunaan *Large Language Model* (LLM) generatif umum secara langsung tanpa landasan arsip resmi berisiko tinggi menimbulkan *halusinasi*—yakni model menghasilkan angka statistik, tahun rujukan, atau nama pejabat yang tampak meyakinkan tetapi keliru atau fiktif. Untuk menjawab kebutuhan layanan informasi statistik yang cepat, percakapan alami berbahasa Indonesia, akurat, serta dapat ditelusuri sumbernya (*verifiable*), dikembangkan sistem chatbot berbasis *Retrieval-Augmented Generation* (RAG) bernama **Sahabat Data BPS Kabupaten Demak (`RAG3321`)**. Pendekatan RAG memastikan bahwa setiap jawaban statistik disusun berdasarkan potongan teks dan tabel resmi yang diambil langsung dari basis data vektor dan *full-text* PostgreSQL, disertai sitasi judul publikasi, halaman, dan tautan dokumen asli.

### 1.2 Rumusan Masalah
Berdasarkan latar belakang tersebut, permasalahan teknis yang diselesaikan dalam proyek ini dirumuskan sebagai berikut:
1. Bagaimana mengekstrak teks naratif dan tabel statistik kompleks dari ratusan dokumen PDF BPS Kabupaten Demak (termasuk dokumen pindaian melalui OCR dan tabel dari Web API BPS) secara terstruktur tanpa merusak makna simbol statistik baku BPS?
2. Bagaimana merancang mekanisme penyimpanan dan temu kembali informasi (*hybrid retrieval*) yang mampu menggabungkan pemahaman makna semantik dan ketepatan kata kunci spesifik (seperti nama kecamatan dan tahun rujukan) pada korpus ratusan ribu *chunk*?
3. Bagaimana mengintegrasikan hasil temu kembali dengan *Large Language Model* (LLM) melalui rekayasa *prompt* agar sistem mampu menjawab pertanyaan statistik dengan sitasi akurat, menolak menjawab (*abstention*) saat bukti tidak tersedia, serta tetap tangguh apabila basis data atau penyedia LLM mengalami gangguan?
4. Bagaimana menyediakan antarmuka web terpadu (*dual-portal*) bagi publik dan administrator BPS yang dilengkapi mekanisme autentikasi, otorisasi berbasis peran, serta audit konsistensi antar-publikasi?

### 1.3 Tujuan Pengembangan Sistem
Tujuan pengembangan, stabilisasi, dan validasi proyek Sahabat Data BPS Demak adalah:
1. Membangun jalur pengolahan dokumen (*ingestion & extraction pipeline*) otomatis yang menggabungkan *scraping* publikasi PDF, integrasi Web API BPS (`domain=3321`), ekstraksi tabel digital (`pdfplumber`), *fallback* OCR (`RapidOCR` + `PyMuPDF`), pembersihan sel statistik, dan penyusunan *chunk* berbasis baris tabel.
2. Mengimplementasikan penyimpanan terpadu pada PostgreSQL 16 + ekstensi `pgvector` (`0.8.1`) dengan indeks HNSW dan *Full-Text Search* (GIN `tsvector`) menggunakan metode fusi *Reciprocal Rank Fusion* (RRF).
3. Mengembangkan API backend FastAPI dan antarmuka *Single-Page Application* (SPA) Vue 3 yang mencakup Portal Publik (`/`) dengan dukungan *Server-Sent Events* (SSE) serta Portal Admin (`/admin/*`) untuk manajemen *ingestion*, eksplorasi tabel, audit konsistensi, dan pemantauan sistem.
4. Memastikan keamanan aplikasi melalui penandatanganan token JWT HMAC-SHA256, validasi *state* OAuth2 SIPETRA, perlindungan *endpoint* sensitif, penghapusan kredensial *hardcoded*, serta penanganan terukur saat terjadi kegagalan koneksi basis data (*HTTP 503*) maupun kegagalan penyedia LLM.

### 1.4 Manfaat Sistem
Manfaat yang diharapkan dari implementasi sistem ini—selaras dengan cakupan komponen yang telah dibangun dan diuji—meliputi:
1. **Bagi Masyarakat dan Peneliti:** Mempermudah penelusuran indikator statistik Kabupaten Demak dan 14 kecamatannya melalui tanya jawab interaktif berbahasa Indonesia dengan sitasi sumber publikasi yang dapat diverifikasi.
2. **Bagi Pegawai dan Pengelola Data BPS:** Menyediakan sarana terpusat (*Command Center*) untuk memantau status publikasi, meninjau hasil konversi PDF terhadap tabel Web API BPS, serta mendeteksi potensi inkonsistensi angka antar-publikasi melalui modul audit otomatis.
3. **Bagi Pengembangan Akademik dan Rekayasa Sistem:** Menjadi referensi implementasi arsitektur *Hybrid RAG* berbahasa Indonesia pada domain data tabular pemerintahan lengkap dengan dokumentasi rekonstruksi dan pengujian otomatis.

*(Catatan: Pengukuran kepuasan pengguna akhir atau penghematan waktu layanan secara kuantitatif pada lingkungan produksi belum dilakukan karena sistem belum dievaluasi dalam uji coba produksi langsung di intranet BPS.)*

### 1.5 Ruang Lingkup
Ruang lingkup proyek ini berfokus pada perangkat lunak **Sahabat Data BPS Demak (`RAG3321`)** yang meliputi:
1. *Backend* FastAPI (`chatbot/api.py` dan 5 *router* pada `api/routers/`), termasuk orkestrasi chatbot, manajemen sesi, otentikasi, dan layanan data/audit.
2. *Pipeline* akuisisi, ekstraksi PDF/OCR, pembersihan tabel, *chunking*, dan vektorisasi (`main.py` dan `modules/`).
3. Skema basis data PostgreSQL + `pgvector` (`modules/storage/postgres_schema.sql`) serta modul *storage* dan *audit*.
4. *Frontend* Vue 3 (`frontend/src/`) untuk Portal Publik dan Portal Admin.
5. Pengujian otomatis (`tests/` dan `frontend/tests/`) serta konfigurasi *deployment* Docker (`Dockerfile`, `docker-compose.yml`, `deploy.sh`).

### 1.6 Batasan Pengembangan
Batasan pada proyek dan evaluasi dalam laporan ini adalah:
1. Korpus data berfokus pada wilayah **Kabupaten Demak (`3321`)** beserta 14 kecamatannya (`Bonang`, `Demak`, `Dempet`, `Gajah`, `Guntur`, `Karanganyar`, `Karangawen`, `Karangtengah`, `Kebonagung`, `Mijen`, `Mranggen`, `Sayung`, `Wedung`, dan `Wonosalam`).
2. Basis data produksi (`10.133.21.24:5433/bps_rag3321`) hanya dapat diakses dari jaringan intranet/VPN BPS Kabupaten Demak. Pada lingkungan pengujian saat ini (`192.168.1.17`), koneksi ke basis data tersebut mengalami *timeout* (`5010,2 ms`), sehingga pengujian *live database*, *live RAG benchmark*, dan *live SIPETRA SSO* tidak dapat dijalankan dan didokumentasikan sebagai belum terverifikasi (*NOT VERIFIED*).
3. Tidak dilakukan *re-ingestion* ulang terhadap seluruh arsip publikasi BPS maupun perubahan data produksi selama fase audit, stabilisasi, dan dokumentasi.

### 1.7 Metodologi Pengembangan dan Pelaksanaan
Pelaksanaan proyek dan audit lanjutan dilakukan melalui tahapan terstruktur yang berbasis bukti:
1. **Studi Sistem & Audit Forensik Kode:** Pemetaan seluruh berkas sumber, konfigurasi, skema database, dan *endpoint* API untuk memastikan kesesuaian antara dokumentasi dan implementasi aktual.
2. **Stabilisasi & Resolusi Konflik:** Penyelesaian konflik *merge* Git pada `chatbot/rag_feeder.py`, perbaikan konfigurasi ganda pada `chatbot/config.py`, serta pelengkapan dependensi `requirements.txt` (`pymupdf`, `rapidocr-onnxruntime`).
3. **Penguatan Keamanan & Ketahanan Sistem (*Hardening*):** Implementasi JWT HS256, validasi `state` OAuth2, proteksi *endpoint* administratif, penghapusan kredensial *hardcoded*, penanganan terstruktur *database outage* (`503` / SSE `error`), dan perbaikan urutan kandidat model LLM.
4. **Pengujian & Validasi Terotomasi:** Eksekusi *compile check*, koleksi `pytest` (193 tes), pengujian *offline/mocked* Python (183/183 lulus), pengujian unit *frontend* (13/13 lulus), dan verifikasi *production build* Vite (`vite build`).
5. **Penyusunan Dokumentasi Teknis & Serah Terima:** Konsolidasi seluruh hasil audit, arsitektur, implementasi, dan panduan *rebuild* menjadi satu laporan teknis utuh beserta salinan Word (`.docx`) dan Markdown (`.md`).

---

# BAB II — LANDASAN TEORI DAN TEKNOLOGI

### 2.1 Artificial Intelligence
*Artificial Intelligence* (AI) adalah cabang ilmu komputer yang berfokus pada pengembangan sistem yang mampu melakukan tugas-tugas yang umumnya memerlukan kecerdasan manusia, seperti pemahaman bahasa alami, penalaran berbasis konteks, dan pengenalan pola visual. Dalam proyek Sahabat Data BPS Demak, AI diterapkan dalam dua lapisan utama: pemrosesan bahasa alami (*Natural Language Processing*) untuk memahami pertanyaan pengguna berbahasa Indonesia melalui model *embedding* semantik dan LLM, serta visi komputer (*Optical Character Recognition*) untuk membaca dokumen publikasi statistik hasil pemindaian.

### 2.2 Large Language Model
*Large Language Model* (LLM) adalah model bahasa berbasis arsitektur *Transformer* berukuran besar yang dilatih pada korpus teks masif sehingga mampu memahami instruksi, merangkum informasi, melakukan penalaran sederhana, dan menyusun jawaban naratif yang koheren. Kelemahan mendasar LLM konvensional adalah keterbatasan pengetahuan terhadap data terbaru atau dokumen internal instansi serta kecenderungan berhalusinasi ketika tidak mengetahui jawaban. Oleh karena itu, dalam sistem ini (`chatbot/llm_client.py`), LLM tidak digunakan sebagai sumber fakta mandiri, melainkan sebagai mesin perangkum dan penyusun bahasa (*natural language generator*) yang dikendalikan ketat menggunakan konteks terverifikasi dari publikasi BPS Demak. Proyek mendukung lima opsi penyedia melalui antarmuka terpadu `LLMClient`: Google Gemini (default), Groq, OpenAI, Ollama (lokal), dan mode simulasi *Mock*.

### 2.3 Retrieval-Augmented Generation
*Retrieval-Augmented Generation* (RAG) adalah pola arsitektur AI yang menggabungkan sistem temu kembali informasi (*information retrieval*) dengan model bahasa generatif (*generator*). Alih-alih mengandalkan parameter internal LLM semata, sistem terlebih dahulu menelusuri basis pengetahuan eksternal untuk mengambil dokumen paling relevan, lalu menyuntikkan dokumen tersebut ke dalam *prompt* LLM. Pada Sahabat Data BPS Demak, alur RAG diimplementasikan oleh `BPSChatbot` (`chatbot/bot.py`) dan `RAGFeeder` (`chatbot/rag_feeder.py`), sehingga jawaban statistik selalu berlandaskan angka dari tabel dan narasi publikasi resmi BPS serta dilengkapi sitasi halaman dan judul tabel.

### 2.4 Embedding
*Embedding* adalah representasi numerik teks (kata, kalimat, atau baris tabel) ke dalam ruang vektor berdimensi tetap sedemikian rupa sehingga teks dengan makna semantik serupa memiliki jarak vektor yang berdekatan. Proyek ini menggunakan model `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` melalui kelas `VectorEmbedder` (`modules/vectorization/embedder.py`) yang memetakan teks berbahasa Indonesia maupun Inggris ke vektor berdimensi **384**. Untuk menghindari komputasi berulang yang mahal, setiap teks dihitung *hash* MD5-nya (`text_hash`) dan disimpan ke tabel `embedding_cache` pada PostgreSQL.

### 2.5 Vector Database
*Vector Database* adalah sistem basis data atau mesin penyimpanan yang dirancang khusus untuk menyimpan vektor *embedding* berdimensi tinggi dan mengeksekusi pencarian kemiripan (*Approximate Nearest Neighbor* / ANN) secara cepat menggunakan metrik jarak seperti *cosine distance*, *dot product*, atau *Euclidean distance*. Pada proyek ini, penyimpanan vektor dioperasikan di atas PostgreSQL menggunakan ekstensi `pgvector` melalui kelas `PostgresVectorStore` (`modules/storage/postgres_store.py`) dan `HybridRetriever` (`modules/retrieval/hybrid_search.py`). Sebelumnya, repositori juga memiliki dukungan fallback warisan ChromaDB pada `modules/storage/vector_store.py`, namun arsitektur produksi aktif terpusat pada PostgreSQL + `pgvector`.

### 2.6 PostgreSQL
PostgreSQL adalah sistem manajemen basis data relasional-objek (*ORDBMS*) sumber terbuka yang mendukung integritas transaksional ACID, tipe data semi-terstruktur `JSONB`, indeks teks penuh (`GIN`/`TSVECTOR`), serta ekstensibilitas tinggi. Dalam proyek Sahabat Data BPS Demak (`config/database.py` dan `modules/storage/postgres_schema.sql`), PostgreSQL 16 berperan sebagai tulang punggung tunggal (*unified persistence*) yang menyatukan katalog publikasi (`publications`), data tabel granular dalam `JSONB` (`statistical_tables`), potongan teks dan vektor RAG (`vector_chunks`), *cache* vektor (`embedding_cache`), riwayat percakapan (`chat_sessions`, `chat_messages`), dan data audit konsistensi (`data_audit_runs`, `data_inconsistencies`, `data_authority_rules`).

### 2.7 pgvector
`pgvector` adalah ekstensi sumber terbuka untuk PostgreSQL yang menambahkan tipe data `vector(N)` beserta operator jarak (seperti `<=>` untuk *cosine distance*) dan indeks ANN seperti IVFFlat dan **HNSW** (*Hierarchical Navigable Small World*). Penggunaan `pgvector` (versi `0.8.1` pada server BPS Demak per audit database 2026-12-16) memungkinkan penyaringan metadata relasional (filter `daerah` dan `tahun`) dilakukan dalam satu kueri SQL atomik bersama pencarian kemiripan vektor HNSW (`idx_chunks_embedding_hnsw`), lengkap dengan pengaturan kedalaman penelusuran runtime `SET LOCAL hnsw.ef_search = 300;`.

### 2.8 Semantic Search
*Semantic Search* (pencarian semantik) adalah pencarian berbasis kedekatan makna antara kueri pengguna dan dokumen, bukan sekadar kecocokan ejaan kata kunci. Misalnya, kueri mengenai *"jumlah warga"* tetap dapat menemukan dokumen yang menggunakan istilah *"banyaknya penduduk"* atau *"jumlah jiwa"*. Pada `modules/retrieval/hybrid_search.py`, pencarian semantik dijalankan menggunakan CTE `dense_candidates` yang mengurutkan baris `vector_chunks` berdasarkan jarak kosinus `embedding <=> %s::vector ASC`.

### 2.9 Full-Text Search
*Full-Text Search* (FTS) adalah pencarian leksikal yang mengindeks kata dasar (*token/lexeme*) dokumen untuk mencocokkan istilah eksak secara cepat. Pencarian semantik saja terkadang kurang sensitif terhadap kata kunci spesifik seperti nama desa, nomor tabel, atau istilah teknis khusus. Oleh karena itu, PostgreSQL menyimpan kolom `tsv` bertipe `TSVECTOR` dengan indeks `GIN` (`idx_chunks_tsv`), yang kemudian dievaluasi pada CTE `lexical_candidates` menggunakan fungsi `to_tsquery('indonesian', ...)` dan pemeringkatan `ts_rank_cd`.

### 2.10 Hybrid Retrieval
*Hybrid Retrieval* menggabungkan hasil dari *Semantic Search* (pencarian vektor padat) dan *Full-Text Search* (pencarian leksikal jarang) untuk memaksimalkan *recall* sekaligus *precision*. Dalam implementasi `HybridRetriever.search()`, kandidat teratas dari masing-masing cabang (`LIMIT 50`) digabungkan dengan operasi SQL `FULL OUTER JOIN` dan diberi skor gabungan menggunakan algoritma **Reciprocal Rank Fusion (RRF)** dengan konstanta `rrf_k = 60.0`:
$$\text{Skor RRF}(d) = \frac{1}{60 + \text{rank}_{\text{dense}}(d)} + \frac{1}{60 + \text{rank}_{\text{lexical}}(d)}$$
Rumus ini tidak membutuhkan kalibrasi skala skor antar-metode karena hanya bergantung pada peringkat (*rank*), serta ditambah penguatan skor (`+0.05`) apabila nama desa atau entitas target ditemukan langsung pada teks.

### 2.11 OCR dan Ekstraksi PDF
Dokumen statistik BPS terbagi menjadi PDF digital (memiliki lapisan teks dan garis vektor tabel) serta PDF pindaian atau *vector-flattened* (teks dirender sebagai kurva/gambar). Sistem menerapkan strategi hibrida pada `modules/extraction/`:
1. **Ekstraksi Digital:** `BPSTableExtractor` (`pdfplumber`) mendeteksi garis kisi tabel dan teks posisi horizontal/vertikal untuk memisahkan kolom yang rapat; `BPSTextExtractor` (`PyMuPDF`/`pypdf`) mengekstrak paragraf naratif beserta konteks bab.
2. **Optical Character Recognition (OCR):** Apabila ekstraksi digital menghasilkan 0 tabel atau halaman terdeteksi *flattened* (`BPSOCRHandler.is_document_flattened`), `BPSOCRHandler` (`modules/extraction/ocr_handler.py`) merender halaman PDF ke gambar menggunakan `PyMuPDF` (`fitz`) lalu mengekstrak teks dan struktur baris/kolom menggunakan mesin ONNX `RapidOCR` (`rapidocr_onnxruntime`).

### 2.12 FastAPI
FastAPI adalah *web framework* Python modern berkinerja tinggi berbasis `Starlette` dan `Pydantic` yang menyediakan validasi skema otomatis, *dependency injection*, dukungan *streaming*, serta dokumentasi OpenAPI interaktif (`/docs`). Pada Sahabat Data BPS Demak (`chatbot/api.py`), FastAPI bertindak sebagai titik temu seluruh *endpoint* publik (`/api/chat`, `/api/chat/stream`), lima *router* modular (`/api/auth`, `/api/ingestion`, `/api/data`, `/api/system`, `/api/audit`), sekaligus melayani berkas statis produksi Vue 3 pada *root* `/` dan `/admin/*`.

### 2.13 Teknologi Frontend yang Benar-Benar Digunakan
Antarmuka pengguna dibangun menggunakan **Vue 3** (`vue ^3.5.42`) dengan gaya penulisan *Composition API* (`<script setup>`), **Vue Router** (`vue-router ^4.6.4`) untuk navigasi klien berbasis riwayat HTML5, **Tailwind CSS** (`tailwindcss ^3.4.17`) dengan komponen ikon **Lucide** (`lucide-vue-next`, `@lucide/vue`), serta **Vite** (`vite ^8.3.0`) sebagai *bundler* produksi. Pengujian unit *frontend* dijalankan langsung menggunakan *test runner* bawaan Node.js (`node:test`) tanpa ketergantungan *framework* uji eksternal.

### 2.14 Prompt Engineering
*Prompt Engineering* adalah teknik perancangan instruksi terstruktur kepada LLM untuk mengarahkan gaya bahasa, format keluaran, batasan faktual, dan ketahanan terhadap manipulasi (*prompt injection*). Pada `chatbot/prompt_templates.py`, proyek memisahkan `BPS_SYSTEM_PROMPT` (persona resmi dan aturan dua mode), `CONVERSATIONAL_PROMPT_TEMPLATE` (dialog umum), dan `DATA_QUERY_PROMPT_TEMPLATE` (mode RAG faktual yang melarang pembuatan angka/nama fiktif, mewajibkan pencantuman satuan, meminta agregasi baris demi baris, mewajibkan sitasi, serta menyertakan instruksi `KEAMANAN PROMPT`).

### 2.15 JWT dan Role-Based Access Control
*JSON Web Token* (JWT) adalah format token ringkas terstandarisasi (RFC 7519) yang terdiri atas *header*, *payload* (klaim seperti `username`, `role`, `iat`, `exp`, `jti`), dan tanda tangan kriptografis. *Role-Based Access Control* (RBAC) membatasi akses suatu sumber daya berdasarkan peran pengguna. Pada `api/routers/auth.py` dan `api/routers/ingestion.py`, sistem menghasilkan dan memvalidasi JWT bertanda tangan **HMAC-SHA256 (`HS256`)** menggunakan `ADMIN_JWT_SECRET`, menegakkan waktu kedaluwarsa (`exp`), mendukung pencabutan token saat *logout* melalui daftar `jti` (`_REVOKED_JTIS`), serta memeriksa klaim `role` melalui dependensi `check_ingestion_auth` sebelum mengizinkan akses ke *endpoint* administratif.

---

# BAB III — ANALISIS DAN PERANCANGAN SISTEM

### 3.1 Gambaran Umum Proyek
**Sahabat Data BPS Demak (`RAG3321`)** dirancang sebagai sistem terpadu dengan arsitektur *Dual-Portal*:
1. **Portal Publik (`/`):** Layanan tanya jawab statistik terbuka tanpa *login* untuk masyarakat umum, dilengkapi filter kecamatan (14 kecamatan), filter tahun, contoh pertanyaan cepat, tampilan *streaming* jawaban secara bertahap, serta akordeon sitasi publikasi resmi beserta tautan dokumen PDF.
2. **Portal Admin & Command Center (`/admin/*`):** Dasbor internal khusus pegawai BPS Demak (dilindungi SSO SIPETRA OAuth2 atau *mock-login* pengembang pada mode non-produksi) yang terdiri atas modul *Ingestion & Scraper Hub*, *Data & Table Explorer*, *Audit & Konsistensi*, *Vector Observability & Playground*, serta *System Logs & Health*.

### 3.2 Analisis Permasalahan
Analisis terhadap *source code* dan hasil audit terdahulu mengidentifikasi lima tantangan utama yang harus ditangani rancangan sistem:
1. **Heterogenitas Sumber & Format Dokumen:** Publikasi PDF dan Web API BPS memiliki struktur berbeda; sistem harus menyatukan keduanya ke dalam skema `statistical_tables` dengan penanda `source_type` (`pdf_extraction`, `bps_api_statictable`, `bps_api_dynamic`) agar dapat dibandingkan lintas sumber.
2. **Preservasi Semantik Angka Statistik:** Pembersihan teks naif berisiko mengubah `-` (nihil) menjadi `0`, atau memutus angka ribuan berformat titik (`105.432`). Diperlukan normalizer khusus (`TableCleaner`) yang mempertahankan status nilai secara eksplisit.
3. **Keseimbangan Kecepatan dan Akurasi Pencarian:** Pencarian vektor pada ~230 ribu *chunk* memerlukan indeks HNSW dan strategi *batch loading* pada `RAGFeeder` agar terhindar dari pola *N+1 query*.
4. **Ketahanan Terhadap Kegagalan Infrastruktur:** Ketika basis data intranet atau penyedia LLM gagal merespons, sistem dilarang keras mengembalikan HTTP 500 mentah ataupun memalsukan jawaban statistik.
5. **Kesenjangan Keamanan Awal:** Audit awal menemukan token admin tak bertanda tangan (`bps_{user}_{ts}`), *endpoint* baca admin terbuka tanpa autentikasi, *bypass* wildcard `bps_admin_`, serta kredensial *default* pada konfigurasi. Seluruh celah ini dirancang ulang dan diperbaiki pada Fase 2 dan Fase 4.

### 3.3 Kebutuhan Fungsional
Kebutuhan fungsional sistem dirangkum pada **Tabel 3.1**.

| Kode | Aktor | Deskripsi Kebutuhan Fungsional | Modul Terkait |
|---|---|---|---|
| **KF-01** | Pengguna Publik | Mengajukan pertanyaan statistik berbahasa Indonesia maupun sapaan percakapan melalui antarmuka web dan menerima jawaban *streaming* (SSE) atau JSON. | `PublicChatView.vue`, `chatbot/api.py`, `chatbot/bot.py` |
| **KF-02** | Pengguna Publik | Menyaring pertanyaan berdasarkan 14 Kecamatan Demak dan tahun rujukan, serta melanjutkan pertanyaan kontekstual (*follow-up*). | `DemakEntityExtractor`, `_resolve_followup_query()` |
| **KF-03** | Pengguna Publik | Melihat daftar sitasi dokumen sumber (judul publikasi, halaman, judul tabel) serta mengunduh/membuka PDF publikasi atau ekspor CSV tabel. | `RAGFeeder`, `api/routers/data_viewer.py` |
| **KF-04** | Pengguna Publik | Memulai sesi baru atau menghapus riwayat percakapan sesi aktif (`DELETE /api/session/{session_id}`). | `chatSession.js`, `chatbot/memory.py` |
| **KF-05** | Admin BPS | Melakukan autentikasi menggunakan SIPETRA OAuth2 SSO (atau *mock-login* pada lingkungan *development*) dengan token JWT HS256. | `AdminLoginView.vue`, `api/routers/auth.py` |
| **KF-06** | Admin BPS | Memicu, memantau log/progres, menghentikan, dan menjalankan *resync* terarah per `publication_id` pada pipeline *ingestion*. | `IngestionHubView.vue`, `api/routers/ingestion.py`, `main.py` |
| **KF-07** | Admin BPS | Menelusuri daftar publikasi, memverifikasi kelengkapan berkas PDF dan jumlah tabel, serta membandingkan tabel Web API BPS dengan tabel hasil ekstraksi PDF (*cross-check*). | `DataExplorerView.vue`, `api/routers/data_viewer.py` |
| **KF-08** | Admin BPS | Menjalankan pemindaian audit 4 detektor (*cross-publication*, *PDF vs API*, *extraction anomalies*, *chat blind-spot*), menindaklanjuti temuan, dan menetapkan *authority rule*. | `DataAuditView.vue`, `api/routers/audit.py`, `modules/audit/` |
| **KF-09** | Admin BPS | Memantau kesehatan database/pgvector, statistik indeks vektor, log aplikasi, serta menguji kueri pencarian hibrida melalui *playground*. | `VectorObservabilityView.vue`, `SystemLogsView.vue`, `system_telemetry.py` |

### 3.4 Kebutuhan Non-Fungsional
Kebutuhan non-fungsional sistem dirangkum pada **Tabel 3.2**.

| Kategori | Spesifikasi / Target Desain | Implementasi Aktual |
|---|---|---|
| **Keamanan** | Autentikasi token bertanda tangan, perlindungan CSRF OAuth2, pemisahan *endpoint* publik vs admin, dan zero kredensial *hardcoded* produksi. | HS256 JWT (`exp` + `jti`), `_OAUTH_STATES`, `Depends(check_ingestion_auth)`, `APP_ENV=production` guard. |
| **Keandalan (*Reliability*)** | Degradasi anggun (*graceful degradation*) tanpa HTTP 500 tak terkendali maupun jawaban fiktif saat basis data atau LLM gagal. | `DatabaseUnavailableError` (`503` / SSE `error`), `LLMClient` error messages & model *cooldown*. |
| **Integritas Data** | Preservasi simbol statistik BPS (`0` vs `NIL` `-` vs `...`), skema migrasi non-destruktif, serta idempotensi *resync*. | `ValueStatus`, `CREATE TABLE IF NOT EXISTS`, `doc_id`-scoped atomic replacement. |
| **Kinerja** | Pencarian hibrida dalam satu kueri SQL dengan *batch enrichment* dan *caching* *embedding* MD5. | `HybridRetriever` CTE tunggal (`ef_search=300`), `embedding_cache`, `database/tables/*.json`. |
| **Portabilitas & Deployment** | Mudah dijalankan baik secara lokal maupun dalam kontainer Docker dengan *build* *frontend* terpadu. | Multi-stage `Dockerfile`, `docker-compose.yml`, `deploy.sh`, `run_dashboard.bat`. |

### 3.5 Arsitektur Sistem Keseluruhan
Sistem mengadopsi arsitektur berlapis (*layered monolithic-modular architecture*) di mana satu layanan FastAPI menjadi gerbang utama untuk antarmuka SPA Vue 3, orkestrasi RAG, layanan autentikasi, dan manajemen *ingestion*. Seluruh arsitektur menyeluruh sistem diilustrasikan pada **Gambar 3.1**.

![Arsitektur Sistem Keseluruhan Sahabat Data BPS Demak](assets/gambar_01_arsitektur_sistem.png)
*Gambar 3.1 — Arsitektur Sistem Keseluruhan Sahabat Data BPS Demak (RAG3321)*

### 3.6 Arsitektur Backend
*Backend* diorganisasikan berdasarkan pemisahan tanggung jawab (*separation of concerns*) ke dalam empat paket Python utama:
1. `config/`: Manajemen pengaturan lingkungan berbasis `pydantic-settings` (`settings.py`) dan manajer koneksi/deteksi kegagalan PostgreSQL (`database.py`).
2. `chatbot/`: Lapisan layanan percakapan dan RAG (`api.py`, `bot.py`, `rag_feeder.py`, `llm_client.py`, `memory.py`, `prompt_templates.py`, `config.py`, `cli.py`).
3. `api/routers/`: Lima *router* REST modular yang dipisahkan berdasarkan domain fungsional (`auth.py`, `ingestion.py`, `data_viewer.py`, `system_telemetry.py`, `audit.py`).
4. `modules/`: Pustaka logika inti ETL, ekstraksi PDF/OCR, strukturisasi JSON, vektorisasi, temu kembali hibrida, penyimpanan, dan deteksi audit konsistensi.

### 3.7 Arsitektur Frontend
*Frontend* menggunakan arsitektur SPA Vue 3 dengan `vue-router` mode *history*. Saat pengembangan lokal, server Vite (`port 5173`) mem-*proxy* permintaan `/api/*` ke backend FastAPI (`port 8000`). Pada mode produksi atau terpadu, Vite mengompilasi aset ke `frontend/dist/` dan FastAPI menyajikannya secara langsung melalui rute tangkap-semua `GET /{full_path:path}`. Seluruh komunikasi jaringan dikonsolidasikan dalam `frontend/src/lib/api.js` untuk menjamin injeksi token `Bearer` dan penanganan galat HTTP/SSE yang seragam.

### 3.8 Arsitektur Database
Basis data PostgreSQL `bps_rag3321` mengonsolidasikan data relasional, dokumen JSONB, vektor `VECTOR(384)`, dan indeks teks penuh `TSVECTOR` dalam satu skema `public` yang terdiri atas **9 tabel**. Selain PostgreSQL, sistem memanfaatkan SQLite lokal (`database/bps_registry.db`) sebagai registri cadangan cepat proses *ingestion* serta direktori `database/tables/` untuk membaca pratinjau tabel JSON dari disk sebelum melakukan kueri ke database. Hubungan antar-entitas tabel pada PostgreSQL ditunjukkan pada **Gambar 3.2**.

![Diagram Relasi Entitas Database PostgreSQL bps_rag3321](assets/gambar_04_erd_database.png)
*Gambar 3.2 — Diagram Relasi Entitas (ERD) Basis Data PostgreSQL `bps_rag3321` (9 Tabel)*

### 3.9 Alur Pengolahan Dokumen
Alur pengolahan dokumen (*document ingestion*) berjalan secara luring (*offline ETL*) melalui `main.py` maupun dipicu secara latar belakang (*background task*) melalui API `/api/ingestion/run` atau `/api/ingestion/resync/{publication_id}`. Tahapan pengolahan mulai dari akuisisi PDF dan Web API hingga penyimpanan ke PostgreSQL diilustrasikan pada **Gambar 3.3**.

![Alur Pengolahan dan Ingestion Dokumen](assets/gambar_02_alur_ingestion.png)
*Gambar 3.3 — Alur Pengolahan dan Ingestion Dokumen (`main.py` dan `modules/`)*

### 3.10 Alur Pemrosesan Pertanyaan Pengguna
Setiap pertanyaan yang dikirimkan pengguna melalui `PublicChatView.vue` diproses melalui tahapan klasifikasi niat (*intent classification*), penyelesaian pertanyaan lanjutan (*follow-up resolution*), pencarian hibrida, pengayaan konteks beserta aturan otoritas admin, dan pembangkitan jawaban LLM. Apabila basis data tidak dapat dijangkau pada tahap temu kembali, jalur pembangkitan dihentikan secara terkendali sebelum memanggil LLM. Alur pemrosesan lengkap ditunjukkan pada **Gambar 3.4**.

![Alur Pemrosesan Pertanyaan Pengguna dan Hybrid RAG Pipeline](assets/gambar_03_alur_rag.png)
*Gambar 3.4 — Alur Pemrosesan Pertanyaan Pengguna dan Hybrid RAG Pipeline*

### 3.11 Perancangan Retrieval
Perancangan *retrieval* menggunakan strategi *Hybrid Search* dalam satu kueri PostgreSQL:
- **Pra-pemrosesan Entitas:** `DemakEntityExtractor` mengekstrak nama kecamatan dari 14 kecamatan resmi (`KECAMATAN_MAP`) dan tahun (`2010–2029`). Jika nama kecamatan terdeteksi, pencarian difokuskan pada kecamatan tersebut dan baris `Kabupaten Demak` (yang sering memuat tabel rekapitulasi antar-kecamatan).
- **Kandidat Padat (HNSW):** Mengambil 50 kandidat terdekat berdasarkan *cosine distance* (`embedding <=> %s::vector`) dengan `SET LOCAL hnsw.ef_search = 300;`.
- **Kandidat Leksikal (FTS):** Mengambil 50 kandidat teratas berdasarkan `ts_rank_cd(tsv, to_tsquery('indonesian', ...))`.
- **Fusi RRF:** Menggabungkan kedua daftar kandidat dengan bobot `1 / (60 + rank)` dan *boost* `+0.05` bila kecocokan desa/sub-wilayah ditemukan langsung di teks.

### 3.12 Perancangan Integrasi LLM
Integrasi LLM dirancang dengan pola *Strategy / Provider Dispatch* pada `LLMClient` (`chatbot/llm_client.py`). `ChatbotConfig` menetapkan `gemini` sebagai penyedia *default*, namun dapat diganti secara dinamis melalui variabel lingkungan `LLM_PROVIDER` ke `groq`, `openai`, `ollama`, atau `mock`. Untuk menjaga transparansi kegagalan:
- Kredensial yang hilang pada penyedia non-`mock` menghasilkan pesan galat konfigurasi eksplisit (`[Error Konfigurasi ...]`), tidak lagi diam-diam dialihkan ke mode simulasi *mock*.
- Respons HTTP `401`/`403` menghentikan iterasi model cadangan secara cepat dengan pesan kredensial tidak valid, sedangkan HTTP `404`/`429` memicu rotasi kandidat model berikutnya (dengan pelacakan *cooldown* 60s/300s untuk Gemini).

### 3.13 Perancangan Autentikasi dan Keamanan
Sistem autentikasi memisahkan akses publik dan akses admin secara tegas:
1. Seluruh token sesi admin ditandatangani dengan algoritma **HMAC-SHA256** (`header.payload.signature`) menggunakan kunci rahasia dari `ADMIN_JWT_SECRET` (wajib terkonfigurasi dan bukan *placeholder* pada `APP_ENV=production`).
2. Alur SIPETRA OAuth2 dilindungi oleh parameter `state` acak (`secrets.token_urlsafe(24)`) berbatas waktu 10 menit di `_OAUTH_STATES` untuk mencegah serangan CSRF.
3. Endpoint administratif pada `/api/ingestion/*`, `/api/system/{vector-stats,test-search,logs}`, `/api/audit/*`, dan 8 endpoint JSON `/api/data/*` dijaga oleh `Depends(check_ingestion_auth)` yang memvalidasi tanda tangan JWT, masa berlaku (`exp`), daftar pencabutan `jti` (`_REVOKED_JTIS`), serta peran admin (`role`).

---

# BAB IV — IMPLEMENTASI SISTEM

### 4.1 Struktur Direktori Proyek
Repositori proyek diorganisasikan secara modular sebagaimana dirangkum pada **Tabel 4.1**.

| Direktori / Berkas | Peran Teknis |
|---|---|
| `chatbot/` | Mesin percakapan inti: `api.py`, `bot.py`, `rag_feeder.py`, `llm_client.py`, `memory.py`, `prompt_templates.py`, `config.py`, `cli.py`. |
| `api/routers/` | 5 *router* FastAPI: `auth.py`, `ingestion.py`, `data_viewer.py`, `system_telemetry.py`, `audit.py`. |
| `config/` | Konfigurasi Pydantic (`settings.py`) dan manajer koneksi PostgreSQL (`database.py`). |
| `modules/ingestion/` | *Scraper* portal BPS (`bps_scraper.py`), klien Web API BPS (`bps_api_client.py`), parser tabel API (`bps_table_parser.py`), registri SQLite (`registry.py`). |
| `modules/extraction/` | Orkestrator PDF (`pdf_pipeline.py`), ekstraktor tabel (`table_extractor.py`), pembersih statistik (`table_cleaner.py`), ekstraktor teks (`text_extractor.py`), mesin OCR (`ocr_handler.py`). |
| `modules/structuring/` | Pembentuk struktur JSON tabel dan sintesis kalimat naratif baris (`json_builder.py`). |
| `modules/vectorization/` | Penghasil vektor 384 dimensi dan *cache* MD5 (`embedder.py`). |
| `modules/retrieval/` | Kamus 14 kecamatan Demak (`entity_dictionary.py`) dan mesin pencarian hibrida RRF (`hybrid_search.py`). |
| `modules/storage/` | Skema SQL (`postgres_schema.sql`), migrator (`postgres_migrator.py`), CRUD PostgreSQL (`postgres_store.py`), penyimpanan dokumen JSON (`doc_store.py`), abstraksi vektor (`vector_store.py`). |
| `modules/audit/` | Penyimpanan audit (`audit_store.py`), normalizer indikator (`normalizer.py`), 4 detektor inkonsistensi (`detectors.py`), dan *job runner* (`runner.py`). |
| `frontend/` | Aplikasi Vue 3 + Tailwind + Vite (`src/`, `tests/`, `package.json`, `vite.config.js`). |
| `tests/` | 24 berkas pengujian `pytest` (`193` kasus uji termasuk `tests/benchmarks/`). |
| `main.py`, `Dockerfile`, `docker-compose.yml`, `deploy.sh` | Orkestrator ETL CLI 6-mode serta konfigurasi *build* dan kontainerisasi produksi. |

### 4.2 Implementasi Backend
- **Tujuan & Cara Kerja:** Menyediakan aplikasi web tunggal FastAPI (`chatbot/api.py`) yang mengelola siklus hidup (*lifespan*) objek `BPSChatbot` dan inisialisasi skema audit di awal startup agar permintaan pertama pengguna tidak terhambat pemuatan model *embedding*.
- **File, Class & Function:** `chatbot/api.py` (`lifespan`, `get_chatbot`, `handle_chat_request`, `app`), `config/settings.py` (`Settings`), `config/database.py` (`get_db_connection`, `get_db_cursor`, `DatabaseUnavailableError`, `is_db_connection_error`).
- **Keputusan Teknis & Penanganan Gagal:** Pemuatan *embedder* dilakukan di *background thread* (`BPSChatbot(..., warmup_background=True)`) agar server cepat siap melayani `/api/health`. Apabila database intranet tidak dapat dijangkau saat `lifespan`, eksekusi `AuditStore().ensure_audit_schema()` dilewati dengan pesan peringatan (`logger.warning`) tanpa menggagalkan startup aplikasi.

```python
# chatbot/api.py:83-92 (aktual)
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Warm up chatbot and background embedder at startup instead of on first user chat.
    get_chatbot()
    if getattr(settings, "DB_CONNECTION", "").lower() in ("pgsql", "postgres", "postgresql"):
        try:
            AuditStore().ensure_audit_schema()
        except Exception as exc:
            logger.warning(f"[API Lifespan] Audit schema initialization skipped: {exc}")
    yield
```

### 4.3 Implementasi Frontend
- **Tujuan & Cara Kerja:** Menyediakan antarmuka web modern bagi pengguna publik dan admin BPS menggunakan Vue 3 Composition API (`<script setup>`), Tailwind CSS, dan Vue Router.
- **File & Komponen:** `frontend/src/main.js`, `App.vue`, `router.js`, `layouts/PublicLayout.vue`, `layouts/AdminLayout.vue`, `views/public/PublicChatView.vue`, `views/admin/{AdminLoginView,IngestionHubView,DataExplorerView,DataAuditView,VectorObservabilityView,SystemLogsView}.vue`, serta `lib/{api,auditDisplay,chatSession}.js`.
- **Keputusan Teknis & Penanganan Gagal:** Pada `frontend/src/lib/chatSession.js`, ID sesi publik berawalan `pub_` disimpan di `localStorage` dengan *fallback* pembangkit ID acak apabila `crypto.randomUUID` tidak tersedia di peramban HTTP intranet non-HTTPS. Pada `router.js:108-114`, token hasil *redirect* SSO (`?token=...`) segera dipindahkan ke `localStorage` dan dihapus dari URL.

### 4.4 Implementasi API
- **Tujuan & Cara Kerja:** Menyediakan **38 endpoint HTTP REST & SSE** yang dikelompokkan dalam 6 modul (`chatbot/api.py` = 6 rute, `api/routers/auth.py` = 6 rute, `ingestion.py` = 4 rute, `data_viewer.py` = 10 rute, `system_telemetry.py` = 4 rute, `audit.py` = 8 rute).
- **Input, Output & Validasi:** Seluruh masukan POST/PATCH divalidasi menggunakan Pydantic (`ChatRequest`, `MockLoginRequest`, `ScraperRunRequest`, `SearchTestRequest`, `AuditPatchRequest`). Parameter kueri teks dibersihkan oleh `_clean_param()` di `data_viewer.py` agar nilai `"undefined"` atau `"null"` dari *frontend* tidak mengganggu filter SQL.

### 4.5 Implementasi Database PostgreSQL
- **Tujuan & Cara Kerja:** Menyimpan seluruh data publikasi, tabel statistik, vektor, sesi chat, dan temuan audit dalam skema relasional-hibrida PostgreSQL 16 (`modules/storage/postgres_schema.sql`).
- **Ringkasan Tabel:** Rincian ke-9 tabel beserta jumlah baris terverifikasi dari audit live terakhir (16 Desember 2026) disajikan pada **Tabel 4.3**.

| No | Nama Tabel | Fungsi Utama | Indeks Kunci | Baris (Audit 16 Des 2026) |
|---:|---|---|---|---:|
| 1 | `publications` | Katalog publikasi PDF & Web API BPS | PK, `idx_pub_status`, `idx_pub_category` | 478 |
| 2 | `statistical_tables` | Data tabel granular (`kolom` & `records` JSONB) + taksonomi API | PK, FK `doc_id`, `idx_st_source_type`, `idx_st_menu_name` | 30.363 |
| 3 | `vector_chunks` | Potongan teks RAG, metadata JSONB, `VECTOR(384)`, `TSVECTOR` | PK, HNSW (`embedding`), GIN (`tsv`), B-tree (`daerah`, `tahun`, `kategori`) | 229.993 |
| 4 | `embedding_cache` | *Cache* vektor berbasis MD5 `text_hash` & `model_name` | PK, `idx_emb_cache_model` | 230.248 |
| 5 | `chat_sessions` | Metadata sesi percakapan pengguna | PK (`session_id`) | 50 |
| 6 | `chat_messages` | Riwayat pesan user/assistant beserta `citations` JSONB | PK (`message_id`), FK `session_id` | 370 |
| 7 | `data_audit_runs` | Log eksekusi pemindaian konsistensi audit | PK (`run_id`) | 0 |
| 8 | `data_inconsistencies` | Daftar temuan konflik lintas publikasi / PDF vs API / *blind-spot* | PK, FK `run_id`, `idx_inconsistencies_fingerprint` | 0 |
| 9 | `data_authority_rules` | Aturan sumber otoritatif pilihan admin untuk *override* RAG | PK, `idx_authority_active_indicator` | 0 |

### 4.6 Implementasi pgvector
- **Tujuan & Cara Kerja:** Menyediakan kolom `embedding vector(384)` pada `vector_chunks` dan `embedding_cache` dengan operator *cosine distance* (`<=>`) dan indeks HNSW (`idx_chunks_embedding_hnsw` menggunakan `vector_cosine_ops`).
- **Konfigurasi:** `config/database.py:52-63` (`verify_pgvector_installed`) memverifikasi keberadaan ekstensi melalui `SELECT 1 FROM pg_extension WHERE extname = 'vector';`. Pada waktu kueri, `HybridRetriever` menyuntikkan parameter `SET LOCAL hnsw.ef_search = 300;` pada transaksi kursor aktif.

### 4.7 Implementasi Document Ingestion
- **Tujuan & Cara Kerja:** Mengakuisisi dokumen dari portal web BPS Kabupaten Demak (`BPSPublicationScraper`) dan layanan Web API resmi BPS (`BPSWebApiClient`), lalu mengorkestrasi ekstraksi hingga penyimpanan melalui `BPSPipelineOrchestrator` (`main.py`).
- **File & Mode CLI:** `main.py`, `modules/ingestion/{bps_scraper,bps_api_client,bps_table_parser,registry}.py`. Mode operasional CLI pada `main.py` ditunjukkan pada **Tabel 4.4**.

| Mode CLI / Flag (`main.py`) | Fungsi |
|---|---|
| `--mode statis` (default `max_pages=5`) | Memindai dan memproses publikasi statis PDF BPS Demak. |
| `--mode all` (default `max_pages=50`) | Menjalankan pemindaian arsip publikasi PDF secara luas. |
| `--mode api_statictable` / `api_dynamic` / `api_all` | Mengambil tabel statistik statis & dinamis dari `webapi.bps.go.id` (`domain=3321`). |
| `--pdf <path>` | Memproses satu berkas PDF lokal secara langsung tanpa *scraping*. |
| `--query <teks>` (`--filter-tahun`, `--filter-kategori`) | Menguji pencarian semantik langsung melalui baris perintah. |

- **Penanganan Gagal:** `BPSWebApiClient` melakukan pemecahan rentang tahun dinamis per 3 tahun, melakukan *retry* otomatis saat terkena HTTP `429` (*rate limit*), serta menyensor parameter `key=` dari seluruh catatan log. Registri SQLite (`PublicationRegistry`) mencegah pengunduhan ganda dan memvalidasi keberadaan berkas fisik.

### 4.8 Implementasi PDF Extraction
- **Tujuan & Cara Kerja:** Mengorkestrasi ekstraksi tabel dan teks narasi dari 100% halaman publikasi PDF (`MAX_EXTRACT_PAGES = None`).
- **File & Class:** `modules/extraction/pdf_pipeline.py` (`PDFExtractionPipeline.process_pdf`) dan `modules/extraction/text_extractor.py` (`BPSTextExtractor`).
- **Input & Output:** Menerima `Path` PDF dan dictionary metadata opsional; menghasilkan dictionary terstruktur berisi `dokumen_id`, `dokumen_sumber`, `total_tabel`, `total_teks`, `tabel_list`, dan `teks_list`. Jika berkas tidak ditemukan, `FileNotFoundError` dilemparkan secara eksplisit.

### 4.9 Implementasi OCR
- **Tujuan & Cara Kerja:** Menangani publikasi PDF hasil pemindaian atau PDF *vector-flattened* yang tidak memiliki teks digital yang dapat diekstrak langsung oleh `pdfplumber`.
- **File & Class:** `modules/extraction/ocr_handler.py` (`BPSOCRHandler`).
- **Mekanisme:** `PDFExtractionPipeline` memicu `BPSOCRHandler` ketika `tables == []` dan teks sangat sedikit (`len(texts) < 10`), atau ketika `force_ocr_fallback=True` mendeteksi halaman *flattened* via `PyMuPDF` (`fitz`). `RapidOCR` (`rapidocr-onnxruntime`) mengekstrak kotak teks berkoordinat `(x, y)` lalu mengelompokkannya menjadi baris dan sel tabel sambil menyaring fragmen *watermark* situs BPS dan mempertahankan kolom huruf tunggal `L` (Laki-laki) dan `P` (Perempuan).

### 4.10 Implementasi Table Extraction
- **Tujuan & Cara Kerja:** Mengekstrak struktur matriks tabel statistik dari PDF digital secara presisi (`modules/extraction/table_extractor.py` — `BPSTableExtractor`).
- **Keputusan Teknis:** Mendukung tabel bergaris penuh (*InDesign ruled tables*) maupun semi-bergaris (*semi-bordered*), memisahkan kolom numerik yang menempel (*split merged columns*), mengenali judul tabel multi-baris berawalan `Tabel X.Y`, serta mengecualikan paragraf narasi di bawah garis penutup tabel agar tidak masuk ke dalam matriks data.

### 4.11 Implementasi Cleaning dan Normalisasi Data
- **Tujuan & Cara Kerja:** Membersihkan *header* bertingkat, memisahkan kata yang menempel akibat PDF (*camelCase/glued prepositions*), menghapus *watermark*, dan menormalisasi angka tanpa menghilangkan makna statistik BPS (`modules/extraction/table_cleaner.py` — `TableCleaner`).
- **Keputusan Teknis:** Setiap sel dapat diklasifikasikan melalui `ValueStatus`: `NORMAL_VALUE`, `ZERO` (`0`), `NIL` (`-`, `–`, `—`), `NEGLIGIBLE` (`0,0`), `NOT_AVAILABLE` (`...`), `NOT_APPLICABLE` (`NA`), `PROVISIONAL` (`*`), `REVISED` (`r`), `SUPPRESSED`, dan `TEXT`. Tabel yang seluruh isinya hanya fragmen *watermark* atau judul generik tanpa baris numerik yang memadai otomatis ditolak agar indeks vektor tidak tercemar data sampah.

### 4.12 Implementasi Chunking
- **Tujuan & Cara Kerja:** Mengubah tabel terstruktur dan blok teks narasi menjadi unit teks semantik yang siap diindeks ke `vector_chunks` (`modules/structuring/json_builder.py` — `JSONStructureBuilder`).
- **Cara Kerja:** Untuk data tabular, *chunking* dilakukan secara **berbasis baris (*row-to-text synthesis*)** menggunakan `_build_table_row_text_representation()`, sehingga setiap baris kecamatan/kategori menghasilkan kalimat utuh dalam bahasa Indonesia yang tetap membawa nama tabel, judul publikasi, tahun, dan satuan. Untuk teks narasi, digunakan pemotongan berbasis ukuran `CHUNK_SIZE = 500` dan `CHUNK_OVERLAP = 50` (`config/settings.py:64-65`).

```python
# modules/structuring/json_builder.py:21-24 (aktual)
def _generate_chunk_id(self, prefix: str, doc_id: str, unique_str: str) -> str:
    """Generates a deterministic unique chunk ID."""
    hash_val = hashlib.md5(unique_str.encode()).hexdigest()[:10]
    return f"{prefix}_{doc_id}_{hash_val}"
```

### 4.13 Implementasi Metadata
- **Tujuan & Cara Kerja:** Menyematkan atribut konteks lengkap pada setiap *chunk* (`vector_chunks` dan JSON `database/tables/`) agar penyaringan (*prefilter*) dan atribusi sitasi dapat berjalan akurat.
- **Atribut Metadata:** Meliputi `dokumen_id`, `dokumen_sumber`, `daerah`, `kategori`, `tahun`, `halaman`, `judul_tabel`, `satuan`, `sumber`, `tipe_konten` (`tabel_data`, `tabel_baris`, `teks_naratif`, `profil_pimpinan`), dan `file_json_tabel`. Untuk tabel dari Web API BPS, disematkan pula jejak taksonomi `menu_name → submenu_name → subsubmenu_name`.

### 4.14 Implementasi Embedding Generation
- **Tujuan & Cara Kerja:** Menghasilkan vektor berdimensi 384 secara deterministik menggunakan `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (`modules/vectorization/embedder.py` — `VectorEmbedder` / `BPSEmbedder`).
- **Optimasi & Penanganan Gagal:** Inisialisasi model diamankan dengan *thread lock* agar aman pada startup paralel FastAPI. Sebelum melakukan *encoding* CPU PyTorch, `VectorEmbedder` memeriksa *cache* lokal dalam memori serta tabel PostgreSQL `embedding_cache` berdasarkan *hash* MD5 teks. Jika koneksi PostgreSQL gagal saat membaca atau menyimpan *cache*, sistem mencatat log debug dan tetap beroperasi menggunakan *cache* in-memory tanpa menghentikan alur.

### 4.15 Implementasi Vector Storage
- **Tujuan & Cara Kerja:** Menyimpan dan mengelola baris `vector_chunks`, `statistical_tables`, dan `publications` pada PostgreSQL (`modules/storage/postgres_store.py` — `PostgresVectorStore`), serta menyimpan salinan JSON tabel per publikasi pada disk (`modules/storage/doc_store.py` — `DocumentStore`).
- **Fitur Utama:** Mendukung operasi `upsert` idempoten, penghapusan terarah berbasis `doc_id` saat *targeted resync*, serta pencarian vektor terfilter (`search_with_prefilter`) sebagai jalur *fallback*.

### 4.16 Implementasi Semantic Retrieval
- **Tujuan & Cara Kerja:** Menemukan potongan dokumen paling dekat secara makna terhadap pertanyaan pengguna menggunakan vektor kueri 384 dimensi dan indeks HNSW (`dense_candidates` pada `modules/retrieval/hybrid_search.py`).
- **Ekstraksi Entitas Wilayah:** Sebelum kueri dijalankan, `DemakEntityExtractor` (`modules/retrieval/entity_dictionary.py`) mengenali ke-14 kecamatan Kabupaten Demak (termasuk variasi penulisan seperti `"karang tengah"` → `"Karangtengah"`) yang dirangkum pada **Tabel 4.2**.

| No | Kecamatan | No | Kecamatan |
|---:|---|---:|---|
| 1 | Bonang | 8 | Kebonagung |
| 2 | Demak | 9 | Mijen |
| 3 | Dempet | 10 | Mranggen |
| 4 | Gajah | 11 | Sayung |
| 5 | Guntur | 12 | Wedung |
| 6 | Karanganyar | 13 | Wonosalam |
| 7 | Karangawen | 14 | Karangtengah |

### 4.17 Implementasi Full-Text Retrieval
- **Tujuan & Cara Kerja:** Menjamin kecocokan kata kunci eksak berbahasa Indonesia menggunakan kolom `tsv` (`TSVECTOR`) dan indeks `GIN` pada PostgreSQL (`lexical_candidates` pada `modules/retrieval/hybrid_search.py:117-128`).
- **Cara Kerja:** Kata kunci kueri dikonversi menjadi ekspresi `to_tsquery('indonesian', %s)` dan diperingkat dengan `ts_rank_cd`, dengan dukungan filter kondisional `daerah` dan `tahun`.

### 4.18 Implementasi Hybrid Search
- **Tujuan & Cara Kerja:** Menggabungkan *Semantic Retrieval* (HNSW) dan *Full-Text Retrieval* (GIN) dalam satu kali eksekusi SQL (`HybridRetriever.search()` pada `modules/retrieval/hybrid_search.py`).
- **Konfigurasi & Penanganan Gagal:** Menggunakan `HYBRID_EF_SEARCH = 300` dan `HYBRID_CANDIDATE_LIMIT = 50` (`chatbot/config.py:49-50`). Apabila kueri hibrida gagal karena gangguan koneksi/timeout PostgreSQL (`is_db_connection_error`), `HybridRetriever.search()` segera membangkitkan `DatabaseUnavailableError` agar tidak memicu *timeout* kedua yang sia-sia. Untuk galat SQL non-koneksi (misalnya sintaks `tsquery`), sistem tetap melakukan *fallback* ke `PostgresVectorStore.search_with_prefilter()`.

```python
# modules/retrieval/hybrid_search.py:133-139 & 159 (aktual)
(
    COALESCE(1.0 / ({rrf_k} + d.dense_rank), 0.0) + 
    COALESCE(1.0 / ({rrf_k} + l.lex_rank), 0.0) +
    CASE WHEN %s::text IS NOT NULL AND COALESCE(d.representasi_teks, l.representasi_teks) ILIKE %s THEN 0.05 ELSE 0.0 END
) AS score
FROM dense_candidates d
FULL OUTER JOIN lexical_candidates l ON d.chunk_id = l.chunk_id
ORDER BY score DESC
LIMIT %s;
```

### 4.19 Implementasi Ranking dan Fusion
- **Tujuan & Cara Kerja:** Menyatukan dua daftar peringkat berbeda (*dense* dan *lexical*) tanpa distorsi skala skor menggunakan **Reciprocal Rank Fusion (RRF)** dengan parameter `rrf_k = 60.0` (`modules/retrieval/hybrid_search.py:53`).
- **Keputusan Teknis:** Dokumen yang muncul pada kedua cabang memperoleh akumulasi skor dari kedua suku `1/(60+rank)`, ditambah bonus relevansi `+0.05` jika nama entitas desa/lokasi terdeteksi langsung pada `representasi_teks`.

### 4.20 Implementasi Context Construction
- **Tujuan & Cara Kerja:** Mengubah daftar *chunk* teratas menjadi blok konteks kaya data beserta tabel lengkap dan aturan otoritas admin (`RAGFeeder.feed_context()` pada `chatbot/rag_feeder.py`).
- **Optimasi:** `_resolve_publication_links()` dan `_load_table_previews_batch()` mengambil tautan publikasi serta baris tabel (`MAX_TABLE_ROWS_IN_CONTEXT = 35`) secara *batch* (membaca berkas JSON lokal `database/tables/` terlebih dahulu sebelum fallback SQL) sehingga menghilangkan kueri *N+1*. Selanjutnya `_lookup_authority_rules()` menyuntikkan blok `[SUMBER RESMI PRIORITAS ADMIN BPS]` apabila administrator telah menetapkan dokumen rujukan resmi pada tabel `data_authority_rules`, dan fungsi mengembalikan dict berisi `context_text`, `chunks`, `citations`, `total_retrieved`, serta `timings` (`search_ms`, `enrich_ms`, `total_ms`).

### 4.21 Implementasi Prompt Engineering
- **Tujuan & Cara Kerja:** Menggabungkan konteks terverifikasi, riwayat percakapan, dan pertanyaan pengguna menggunakan tiga komponen pada `chatbot/prompt_templates.py`: `BPS_SYSTEM_PROMPT`, `DATA_QUERY_PROMPT_TEMPLATE`, dan `CONVERSATIONAL_PROMPT_TEMPLATE`.
- **Aturan Kunci:** Mewajibkan LLM hanya merujuk pada `[KONTEKS DATA BPS TERVERIFIKASI]`, melarang pemalsuan nama pejabat/angka, mewajibkan penulisan satuan dan rincian agregasi 14 kecamatan, mewajibkan sitasi akhir, serta menegakkan instruksi #7 (`KEAMANAN PROMPT`) untuk mengabaikan perintah manipulasi dari masukan pengguna.

### 4.22 Implementasi LLM Provider
- **Tujuan & Cara Kerja:** Menyediakan antarmuka klien HTTPX ringan tanpa ketergantungan SDK berat untuk mengakses lima penyedia LLM (`chatbot/llm_client.py` dan `chatbot/config.py`). Ringkasan konfigurasi penyedia disajikan pada **Tabel 4.5**.

| Penyedia (`LLM_PROVIDER`) | Model Default (`chatbot/config.py`) | Mekanisme Endpoint & Failover | Streaming SSE |
|---|---|---|---|
| `gemini` *(Default)* | `gemini-3.1-flash-lite` | REST `generativelanguage.googleapis.com` + 3 model cadangan + *cooldown* (`429`→60s, `404`→300s) | Ya (`_stream_gemini`) |
| `groq` | `llama-3.1-8b-instant` | OpenAI-compatible `api.groq.com/openai/v1` (mencoba `GROQ_MODEL` lebih dulu lalu `GROQ_FALLBACK_MODELS`) | Non-SSE fallback |
| `openai` | `gpt-4o-mini` | `OPENAI_BASE_URL` (default `api.openai.com/v1`) | Non-SSE fallback |
| `ollama` | `llama3` | `OLLAMA_BASE_URL/v1` (default `http://localhost:11434`, tanpa API key eksternal) | Non-SSE fallback |
| `mock` | Mode Simulasi | Respons deterministik lokal untuk pengujian / *dry-run* | Simulasi 1 chunk |

### 4.23 Implementasi Answer Generation
- **Tujuan & Cara Kerja:** Mengatur perutean pertanyaan pada `BPSChatbot.ask()` dan `BPSChatbot.stream_ask()` (`chatbot/bot.py`).
- **Cara Kerja:** Pesan kosong dijawab langsung dengan sapaan pembuka. Pertanyaan yang lolos `is_conversational_or_greeting()` ditangani oleh mode percakapan cepat tanpa kueri database. Pertanyaan data statistik melewati `_resolve_followup_query()` (kini mencakup ke-14 kecamatan termasuk `'demak'`), memanggil `RAGFeeder.feed_context()`, merakit `DATA_QUERY_PROMPT_TEMPLATE`, memanggil `LLMClient`, lalu menyimpan pasangan tanya-jawab ke `ChatSession`.

### 4.24 Implementasi Citation dan Source Grounding
- **Tujuan & Cara Kerja:** Memastikan setiap jawaban statistik menyertakan metadata rujukan yang dapat dilacak oleh pengguna (`citations` list pada respons `/api/chat` dan *event* `metadata` pada `/api/chat/stream`).
- **Cara Kerja:** `RAGFeeder` melakukan deduplikasi sitasi melalui `_build_citation_key(eff_doc_title, eff_halaman, eff_judul_tabel)` dan mengisi kolom `dokumen`, `tahun`, `halaman`, `judul_tabel`, `tipe`, `doc_id`, dan `link_publikasi`.

### 4.25 Implementasi Abstention dan Pencegahan Hallucination
- **Tujuan & Cara Kerja:** Mencegah LLM mengarang data ketika arsip tidak memuat topik yang ditanyakan atau ketika retrieval gagal.
- **Mekanisme Ganda:** (1) Jika `chunks` kosong, `format_rag_context([])` menyuntikkan teks eksplisit `"[Tidak ada data publikasi BPS yang spesifik ditemukan untuk kata kunci ini.]"` dan instruksi #2 meminta LLM menyatakan data tidak ditemukan secara jujur. (2) Jika basis data tidak dapat dijangkau (`DatabaseUnavailableError`), `BPSChatbot` **tidak memanggil LLM sama sekali** dan mengembalikan HTTP `503` atau *event* SSE `DB_UNAVAILABLE`.

### 4.26 Implementasi Session Management
- **Tujuan & Cara Kerja:** Mengelola riwayat percakapan multi-giliran (*multi-turn*) per `session_id` dengan batas jendela `MAX_HISTORY_TURNS = 6` (`chatbot/memory.py` — `SessionManager`, `ChatSession`).
- **Cara Kerja:** Saat inisialisasi, `ChatSession` memuat maksimal 12 pesan terakhir dari PostgreSQL `chat_messages` (dengan *timeout* koneksi singkat 3 detik agar tidak menahan alur saat DB *offline*). Setiap giliran disimpan ke `chat_sessions` dan `chat_messages` beserta `citations` JSONB. Di *frontend*, `frontend/src/lib/chatSession.js` mengelola ID `pub_...` di `localStorage` dan memanggil `DELETE /api/session/{session_id}` saat pengguna menekan tombol bersihkan obrolan.

### 4.27 Implementasi Streaming Response
- **Tujuan & Cara Kerja:** Mengurangi persepsi latensi pengguna dengan mengirimkan progres dan potongan teks secara *real-time* melalui *Server-Sent Events* (`POST /api/chat/stream` pada `chatbot/api.py:165-190`).
- **Format Event SSE:** Setiap baris dikirim sebagai `data: <JSON>\n\n` dengan tipe `status` (*"Mencari data statistik..."*), `metadata` (`mode`, `citations`, `timings`), `token`, `done`, atau `error` (`error_code: "DB_UNAVAILABLE"`). Pada *frontend*, `streamPublicChatMessage()` (`frontend/src/lib/api.js`) membaca *stream* melalui `ReadableStream` + `TextDecoder`, memproses sisa *buffer* di akhir aliran, dan melempar galat apabila menerima *event* `error` sehingga `PublicChatView.vue` dapat beralih ke fallback atau menampilkan pesan galat.

### 4.28 Implementasi Authentication dan Authorization
- **Tujuan & Cara Kerja:** Melindungi Portal Admin (`/admin/*`) dan seluruh operasi sensitif API dari akses tidak sah (`api/routers/auth.py` dan `api/routers/ingestion.py`).
- **Mekanisme:** `create_token()` membentuk JWT HS256 dengan `iat`, `exp`, dan `jti`; `verify_token()` memverifikasi tanda tangan dengan `hmac.compare_digest`, masa berlaku, dan daftar pencabutan `_REVOKED_JTIS`; `check_ingestion_auth()` memeriksa *header* `Authorization: Bearer <token>` serta hak akses `role` pada rute *ingestion*, *audit*, *telemetry*, dan *data viewer*.

### 4.29 Implementasi Error Handling
- **Tujuan & Cara Kerja:** Menjaga konsistensi respons kesalahan di seluruh lapisan backend dan *frontend*.
- **Penanganan Kondisi Gagal:**
  - *Database Outage:* `api_chat()` (`chatbot/api.py`) menangkap `DatabaseUnavailableError` dan mengembalikan HTTP `503` JSON tanpa membocorkan jejak `psycopg2`.
  - *LLM Failure:* `LLMClient` menangkap HTTP `401`/`403`, `404`/`429`/`500`, `httpx.TimeoutException`, JSON korup, maupun `choices` kosong, lalu mengembalikan pesan galat terstruktur berbahasa Indonesia.
  - *Frontend HTTP/SSE Errors:* `request()` dan `streamPublicChatMessage()` (`frontend/src/lib/api.js`) mengekstrak `detail` dari JSON galat, menyematkan `err.status`, dan menampilkannya pada UI tanpa *hang*.

---

# BAB V — PENGUJIAN DAN EVALUASI

### 5.1 Strategi Pengujian
Pengujian sistem Sahabat Data BPS Demak dirancang secara berjenjang untuk menguji kebenaran logika internal secara deterministik tanpa merusak data produksi, sekaligus memetakan secara jujur pengujian mana yang memerlukan konektivitas langsung ke jaringan intranet BPS Kabupaten Demak. Perbedaan lima kategori pengujian yang digunakan dalam evaluasi ini dijelaskan pada **Tabel 5.1**.

| Jenis Pengujian | Pengertian & Cakupan | Ketergantungan Infrastruktur | Contoh pada Proyek |
|---|---|---|---|
| **Unit Test** | Menguji satu fungsi, kelas, atau modul secara terisolasi. | Tidak ada (pure Python/JS) | `test_audit_detectors.py`, `test_extraction.py`, `chatSession.test.js` |
| **Integration Test** | Menguji kolaborasi antar-modul (mis. *router* FastAPI + skema validasi + penyimpanan). | Bisa lokal (SQLite/disk) atau *mock* DB | `test_pipeline_e2e.py`, `test_targeted_resync.py` |
| **Mocked Test** | Mengganti dependensi eksternal (PostgreSQL, HTTP API BPS, HTTP LLM) dengan objek tiruan deterministik (`MagicMock`, `monkeypatch`). | Tidak ada (berjalan *offline*) | `test_audit_router.py`, `test_db_outage_and_llm.py`, `test_bps_api_tables.py` |
| **End-to-End (E2E) Test (Mocked)** | Menguji alur penuh dari pertanyaan pengguna hingga jawaban dan sitasi melalui `BPSChatbot` dengan *retriever* dan *LLM* terkontrol. | Tidak ada (terkontrol sintetis) | `test_master_rag_and_llm_e2e.py` |
| **Live Environment Test** | Menguji koneksi asli ke PostgreSQL `10.133.21.24:5433`, data arsip BPS nyata, serta API LLM atau SIPETRA SSO langsung. | **Wajib intranet/VPN BPS** & kredensial aktif | `test_postgres_*.py`, `test_hybrid_retrieval.py`, `test_chatbot_integration.py`, `test_golden_benchmark.py` (2 kasus live) |

### 5.2 Pengujian Backend
Seluruh berkas sumber Python dikompilasi menggunakan `py -3.12 -m compileall -q chatbot api config modules tests` (kode keluar `0`) dan diuji impor intinya (`chatbot.api`, `chatbot.bot`, `chatbot.rag_feeder`, `chatbot.llm_client`, `modules.retrieval.hybrid_search`, `modules.extraction.pdf_pipeline`) dengan hasil bebas galat sintaks maupun galat impor sirkular. Pengumpulan kasus uji melalui `py -3.12 -m pytest --collect-only -q -p no:cacheprovider` mengumpulkan **193 kasus uji** pada **24 berkas Python** dalam `2,48 detik` dengan **0 galat koleksi**.

### 5.3 Pengujian API
Pengujian *router* API dilakukan melalui FastAPI `TestClient` pada `test_audit_router.py` (11 kasus), `test_data_viewer_human_readable.py` (19 kasus), `test_targeted_resync.py` (12 kasus), `test_backend_api_routers.py` (7 kasus), dan `test_auth_security.py` (10 kasus). Pada `test_backend_api_routers.py`, pengujian telemetri dipisahkan secara eksplisit menjadi `test_system_telemetry_endpoints_connected` (memverifikasi `database_connected is True`, `pgvector.version == "0.8.1"`, dan `total_chunks == 229993` dengan *mock* kursor) serta `test_system_telemetry_endpoints_disconnected` (memverifikasi status `"degraded"` dan `database_connected is False` saat `OperationalError`).

### 5.4 Pengujian Database
Skema dan akses database diuji pada dua level:
- **Mocked DB & SQLite:** `test_audit_store.py` (10 kasus) memverifikasi DDL non-destruktif, *roll-back* transaksi tunggal saat memperbarui temuan dengan *authority rule*, dan preservasi status `RESOLVED` berdasarkan `finding_fingerprint`. `test_data_viewer_human_readable.py` memverifikasi konsistensi predikat SQL `_valid_table_sql()` di `/publications`, `/verify`, dan `/tables`.
- **Live PostgreSQL (`10.133.21.24:5433`):** Uji `test_postgres_connection.py`, `test_postgres_schema.py`, dan `test_postgres_store.py` **tidak dijalankan** karena pemeriksaan soket TCP pada 19 Desember 2026 gagal (*TimeoutError* dalam `5010,2 ms` dari jaringan `192.168.1.17` di luar intranet BPS), dan `test_postgres_store.py` melakukan operasi tulis CRUD langsung.

### 5.5 Pengujian Document Ingestion
`test_bps_api_tables.py` (9 kasus) memverifikasi pemecahan kueri dinamis Web API per 3 tahun, penyensoran kunci API pada log, *retry* HTTP 429, penguraian tabel HTML ber-*colspan/rowspan*, resolusi taksonomi `menu → submenu → subsubmenu`, serta penjaminan *foreign key* induk publikasi. `test_targeted_resync.py` (12 kasus) memverifikasi penimpaan berkas PDF secara atomik dan penggantian baris PostgreSQL yang hanya menyasar `doc_id` target. `test_master_rag_and_llm_e2e.py` memverifikasi idempotensi `PublicationRegistry` menggunakan berkas SQLite sementara.

### 5.6 Pengujian OCR dan Ekstraksi
`test_extraction.py` (3 kasus), `test_statistical_semantics.py` (2 kasus), `test_table_extraction_quality.py` (20 kasus), dan `test_master_rag_and_llm_e2e.py` menguji pembersihan sel *multiline watermark*, pendeteksian *header* bertingkat, pemisahan kolom numerik yang menempel, preservasi simbol statistik BPS (`-`, `0`, `...`, `NA`), penanganan PDF kosong/korup sintetis, dan penyaringan kotak *watermark* pada jalur OCR dengan mempertahankan kolom `L` dan `P`.

### 5.7 Pengujian Retrieval
Pengujian *retrieval* terbagi menjadi dua sisi:
- **Offline / Mocked:** `test_embedder_cache.py` (2 kasus) memverifikasi determinisme vektor 384 dimensi dan *cache* lokal. `test_rag_authority_override.py` (10 kasus) dan `test_chat_latency.py` (26 kasus) memverifikasi injeksi blok otoritas prioritas admin, pencocokan sitasi, dan perekaman metrik waktu (`search_ms`, `enrich_ms`, `total_ms`). `test_master_rag_and_llm_e2e.py` memverifikasi pengenalan 14 kecamatan dan latensi ekstraksi entitas (< 500 ms untuk 100 iterasi).
- **Live Hybrid Retrieval:** `test_hybrid_retrieval.py` (2 kasus) **dikecualikan** karena membutuhkan PostgreSQL + pgvector intranet aktif.

### 5.8 Pengujian LLM
`test_db_outage_and_llm.py` dan `test_master_rag_and_llm_e2e.py` menguji `LLMClient` dengan simulasi respons HTTP across seluruh lima penyedia: keberhasilan Gemini/OpenAI/Groq/Ollama/Mock, pesan galat eksplisit saat API key kosong, kegagalan cepat (*fail-fast*) pada HTTP `401`/`403`, rotasi kandidat model Groq dengan prioritas `GROQ_MODEL` pada HTTP `404`/`429`/`500`, penanganan `httpx.TimeoutException`, JSON tidak valid, serta *payload* `choices`/`candidates` kosong.

### 5.9 Pengujian RAG End-to-End
Pada lingkungan *offline*, `test_master_rag_and_llm_e2e.py` memvalidasi **13/13 skenario** RAG terkontrol menggunakan `BPSChatbot` dengan *retriever* dan `LLMClient` *mocked*:
1. Pertanyaan relevan menghasilkan jawaban tergrounding beserta sitasi `doc_id` dan `link_publikasi`.
2. Pertanyaan tidak relevan/luar wilayah dan *retrieval* kosong menghasilkan konteks kosong terstandar dan penolakan menjawab (*abstention*).
3. Bukti bertentangan memprioritaskan blok `[SUMBER RESMI PRIORITAS ADMIN BPS]`.
4. Kegagalan *retrieval* (`DatabaseUnavailableError`) membatalkan alur sebelum memanggil LLM.
5. Upaya *prompt injection* terbungkus aturan `KEAMANAN PROMPT` dan isolasi sesi (`sess_A` vs `sess_B`) terjaga.
6. Pengujian struktur `tests/benchmarks/golden_dataset.json` (`test_golden_dataset_structure`) lulus **1/1** (`>= 30` kasus terverifikasi).

Sebaliknya, **live RAG E2E terhadap database dan publikasi nyata BPS belum terverifikasi (*NOT VERIFIED*)** karena 2 kasus live pada `test_golden_benchmark.py` dan `test_chatbot_integration.py` memerlukan konektivitas ke server intranet BPS dan kuota API LLM aktif.

### 5.10 Pengujian Authentication dan Security
`tests/test_auth_security.py` (**10/10 lulus**) memverifikasi: penandatanganan JWT HS256 dan penolakan tanda tangan yang dimodifikasi, penolakan token kedaluwarsa, pencabutan token setelah `POST /api/auth/logout`, penolakan token *bypass* `bps_admin_*` maupun `JWT_SECRET` mentah (`403`), penolakan peran non-admin (`role: "guest"` → `403`), pemblokiran `mock-login` dan `dev_token_bps_3321` serta *fail-fast* secret pada `APP_ENV=production`, penolakan `state` OAuth2 palsu/hilang, penegakan `401`/`403`/`200` pada seluruh 11 rute admin terproteksi, redaksi info host/error `/api/system/health` di produksi, serta ketiadaan kredensial *hardcoded* pada `Settings(_env_file=None)`.

### 5.11 Pengujian Database Outage
`tests/test_db_outage_and_llm.py` memverifikasi bahwa saat `psycopg2.OperationalError` (*timeout expired*) terjadi: `HybridRetriever.search()` langsung melempar `DatabaseUnavailableError`, `POST /api/chat` mengembalikan **HTTP 503** JSON tanpa jejak *traceback* `psycopg2` ataupun pemanggilan `llm.generate()`, dan `POST /api/chat/stream` memancarkan *event* SSE `{"type": "error", "error_code": "DB_UNAVAILABLE"}` tanpa memanggil `llm.stream_generate()`. Pengujian *smoke test* langsung dengan `TestClient` terhadap timeout koneksi ke `10.133.21.24:5433` juga mengonfirmasi respons nyata `503 {'detail': 'Layanan basis data statistik sedang tidak tersedia. Silakan coba beberapa saat lagi.'}`.

### 5.12 Pengujian Frontend
Pengujian unit *frontend* menggunakan `node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js` lulus **13/13** (`93,67 ms`), mencakup pembuatan dan rotasi ID sesi `pub_`, fallback tanpa `crypto.randomUUID`, penghapusan sesi remote, injeksi `Bearer` pada endpoint audit/resync, penanganan *event* SSE `error`, pemrosesan sisa *buffer* SSE tanpa baris baru di akhir aliran, serta penguraian pesan galat JSON pada respons HTTP `503`.

### 5.13 Pengujian Build
Kompilasi *production bundle* melalui `cd frontend && npm.cmd run build` (`vite v8.3.6`) berhasil dalam **1,27 detik** (`exit code 0`), mentransformasi `1.763` modul menjadi `dist/index.html` (`1,04 kB`), CSS (`37,76 kB`), dan JS (`301,51 kB`).

### 5.14 Evaluasi Hasil Pengujian
Rekapitulasi seluruh hasil pengujian terbaru pada **19 Desember 2026** disajikan pada **Tabel 5.2**.

| Kategori Pengujian | Perintah Eksekusi | Kode Keluar | Total | Lulus | Gagal | Dikecualikan | Durasi |
|---|---|---:|---:|---:|---:|---:|---|
| Kompilasi & Impor Python | `py -3.12 -m compileall -q chatbot api config modules tests` | 0 | Seluruh modul | Semua | 0 | 0 | ~2 dtk |
| Koleksi `pytest` Lengkap | `py -3.12 -m pytest --collect-only -q -p no:cacheprovider` | 0 | 193 | 193 | 0 | 0 galat | 2,48 dtk |
| **Suite Python Offline/Mocked (19 file)** | `py -3.12 -m pytest tests/ --ignore=... -p no:cacheprovider -q` | 0 | 183 | **183** | **0** | 10 (6 file) | 74,20 dtk |
| Struktur *Golden Dataset* | `py -3.12 -m pytest tests/benchmarks/test_golden_benchmark.py -k test_golden_dataset_structure -p no:cacheprovider -q` | 0 | 3 | **1** | **0** | 2 (live) | 0,61 dtk |
| **Unit Test Frontend** | `node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js` | 0 | 13 | **13** | **0** | 0 | 93,67 ms |
| **Production Build Frontend** | `cd frontend && npm.cmd run build` | 0 | Build | Lulus | 0 | 0 | 1,27 dtk |

### 5.15 Keterbatasan Pengujian
Keterbatasan yang masih ada dan harus diperhatikan sebelum penyimpulan kesiapan produksi dirangkum pada **Tabel 5.3**:
1. Sebanyak **9 kasus uji live** pada **6 berkas** (`test_postgres_connection.py` [1], `test_postgres_schema.py` [1], `test_postgres_store.py` [1], `test_hybrid_retrieval.py` [2], `test_chatbot_integration.py` [2], dan 2 kasus live `test_golden_benchmark.py`) tidak dapat dijalankan karena komputer pengujian tidak memiliki akses jaringan ke intranet/VPN BPS Demak (`10.133.21.24:5433`).
2. Pengujian langsung OAuth2 dengan server SIPETRA (`bpsdemak.com`) belum dijalankan secara *live*.
3. Alat `docker` CLI tidak terpasang pada mesin Windows pengujian sehingga *build* kontainer `Dockerfile` baru divalidasi secara inspeksi statis, bukan eksekusi `docker compose build`.
4. Oleh karena itu, **kesiapan produksi (*production readiness*) dinyatakan belum terverifikasi (*NOT VERIFIED*)**.

---

# BAB VI — KEAMANAN DAN KEANDALAN SISTEM

### 6.1 Identifikasi Risiko
Berdasarkan audit kode sumber dan temuan historis, risiko keamanan utama mencakup: akses tidak sah ke *endpoint* baca administratif (`/api/data/*`, `/api/system/*`, `/api/audit/*`), token sesi tak bertanda tangan dan mudah ditebak, kredensial bawaan yang tertulis keras (*hardcoded*) pada konfigurasi, ketiadaan validasi `state` pada alur OAuth2, serangan *prompt injection* melalui masukan pengguna, *path traversal* pada pengunduhan PDF, injeksi formula CSV, serta kebocoran jejak galat basis data saat terjadi gangguan jaringan.

### 6.2 Authentication
Autentikasi portal admin mendukung SIPETRA SSO (`GET /api/auth/sipetra/redirect` dan `/callback`) dan jalur pengembang lokal (`POST /api/auth/mock-login`). Pada lingkungan produksi (`APP_ENV=production`), fungsi `is_dev_auth_enabled()` mengembalikan `False` kecuali `ENABLE_MOCK_LOGIN=true` ditetapkan secara sadar, sehingga `/api/auth/mock-login` dan token pengembang `dev_token_bps_3321` otomatis ditolak dengan status HTTP `403`.

### 6.3 JWT Security
`create_token()` dan `verify_token()` (`api/routers/auth.py`) menerapkan format JWT tiga segmen `header.payload.signature` yang ditandatangani dengan HMAC-SHA256 dan diverifikasi melalui perbandingan waktu konstan `hmac.compare_digest()` guna mencegah serangan *timing*.

### 6.4 Token Expiry dan Revocation
Setiap token memuat klaim `iat` (*issued at*), `exp` (default `86.400` detik / 24 jam via `ADMIN_TOKEN_TTL_SECONDS`), dan pengenal unik `jti` (`secrets.token_hex(16)`). Ketika pengguna memanggil `POST /api/auth/logout`, nilai `jti` dimasukkan ke set `_REVOKED_JTIS` dan token dihapus dari `_ACTIVE_SESSIONS`, sehingga token yang sudah *logout* langsung ditolak meski masa berlakunya belum habis.

### 6.5 OAuth2 CSRF Protection
`sipetra_redirect()` membangkitkan token acak kriptografis `secrets.token_urlsafe(24)` dan menyimpannya ke `_OAUTH_STATES` dengan masa berlaku 600 detik. Saat SIPETRA memanggil `sipetra_callback()`, `state` diambil sekaligus dihapus (*one-time pop*); permintaan tanpa `state`, `state` palsu, atau `state` yang dipakai ulang langsung dialihkan ke `/admin/login?error=invalid_oauth_state`.

### 6.6 Role-Based Authorization
Ketergantungan `check_ingestion_auth()` (`api/routers/ingestion.py`) memvalidasi klaim `role` pada payload JWT. Hanya peran administratif yang diizinkan (`admin`, `staff`, `editor`, `pegawai`), sementara peran publik/tamu seperti `guest` atau `viewer` ditolak dengan HTTP `403 Forbidden`. Pengguna yang masuk melalui SIPETRA SSO otomatis dipetakan ke `"role": "admin"`.

### 6.7 Endpoint Protection
Klasifikasi perlindungan seluruh *endpoint* API disajikan pada **Tabel 6.1**.

| Kelompok Endpoint | Status Proteksi | Justifikasi Teknis |
|---|---|---|
| `POST /api/chat`, `/api/chat/stream`, `DELETE /api/session/{id}`, `GET /api/health` | Publik | Fungsi utama chatbot publik & *healthcheck* kontainer. |
| `GET /api/system/health` | Publik (Tersensor di Produksi) | Pemantauan status layanan; `database_host` dan pesan galat disensor saat `APP_ENV=production`. |
| `GET /api/auth/*`, `POST /api/auth/logout` | Publik / Token Opsional | Diperlukan untuk proses *login*, SSO *callback*, dan cek status sesi; `mock-login` diblokir (`403`) di produksi. |
| `HEAD/GET /api/data/publication/{id}/pdf`, `GET /api/data/table/{id}/export` | Publik (Tervalidasi) | Akses berkas publik BPS untuk tautan sitasi (`<iframe src>` / `<a href>`); dilindungi `resolve_safe_publication_pdf_path()` dan `_sanitize_csv_cell()`. |
| `GET/POST /api/ingestion/*` (`/status`, `/run`, `/stop`, `/resync/{id}`) | **Wajib Admin JWT** | Mengontrol proses *crawler/ingestion* dan mengekspos log pekerjaan. |
| `GET/POST /api/system/*` (`/vector-stats`, `/test-search`, `/logs`) | **Wajib Admin JWT** | Mengekspos statistik internal, pengujian kueri vektor, dan berkas log server. |
| `GET/POST/PATCH/DELETE /api/audit/*` | **Wajib Admin JWT** | Mengekspos diagnostik inkonsistensi, kueri pengguna pada *chat blind-spot*, dan aturan otoritas. |
| 8 Endpoint JSON `/api/data/*` (`/publications`, `/tables`, `/verify`, `/cross-check`, dll.) | **Wajib Admin JWT** | Endpoint manajemen & verifikasi *Data Explorer* pada Portal Admin. |

### 6.8 Secret Management
Seluruh nilai rahasia bawaan terdahulu (kredensial *default* `DB_USERNAME`, `DB_PASSWORD`, kunci `BPS_API_KEY`, dan *placeholder* `ADMIN_JWT_SECRET`) telah dihapus dari `config/settings.py`, `modules/ingestion/bps_api_client.py`, `api/routers/auth.py`, dan `docker-compose.yml`. Pada `APP_ENV=production`, `_get_jwt_secret()` membangkitkan `RuntimeError` apabila `ADMIN_JWT_SECRET` kosong atau masih bernilai *placeholder*, sementara pada mode *development* dibangkitkan kunci acak per proses (`secrets.token_hex(32)`).

### 6.9 Prompt Injection Protection
`DATA_QUERY_PROMPT_TEMPLATE` membungkus masukan pengguna pada bagian `[PERTANYAAN PENGGUNA]` yang terpisah dari instruksi sistem dan menyertakan instruksi #7 (`KEAMANAN PROMPT`) agar model menolak perintah manipulasi angka atau pembocoran instruksi/kredensial.

### 6.10 Database Security
Seluruh interaksi SQL dengan PostgreSQL dan SQLite menggunakan *parameterized queries* (`%s` pada `psycopg2` dan `?` pada `sqlite3`) untuk mencegah *SQL Injection*. Pada pembacaan PDF lokal (`data_viewer.py:580-626`), `resolve_safe_publication_pdf_path()` memverifikasi resolusi jalur absolut terhadap direktori yang diizinkan guna mencegah *path traversal*, dan `_sanitize_csv_cell()` menambahkan awalan petik tunggal pada sel ekspor CSV yang diawali `=`, `+`, `-`, atau `@`.

### 6.11 Error Handling
Ketika database gagal dijangkau, `POST /api/chat` mengembalikan HTTP `503` dan `POST /api/chat/stream` mengirim *event* SSE `error` tanpa mengekspos *stack trace* internal. Kebijakan CORS pada `chatbot/api.py:105-114` menggunakan daftar asal tepercaya (`ALLOWED_ORIGINS`) tanpa wildcard `*`.

### 6.12 Logging dan Privacy
`BPSWebApiClient` menyensor `key=` pada seluruh URL sebelum dicatat oleh `loguru`, dan `/api/system/health` menyembunyikan nama host maupun rincian eksepsi basis data saat `APP_ENV=production`.

### 6.13 Hasil Security Audit
Ringkasan temuan keamanan dan status perbaikannya disajikan pada **Tabel 6.2**.

| ID Temuan | Temuan Awal | Status Terkini | Bukti Pengujian |
|---|---|---|---|
| **RISK-01** | Endpoint baca `/api/data/*`, `/api/system/*`, `/api/audit/*`, `/ingestion/status` terbuka | **VERIFIED (Diperbaiki)** | `test_auth_security.py` (401/403/200) |
| **RISK-02** | Token tak bertanda tangan & OAuth2 `state` tidak divalidasi | **PARTIALLY VERIFIED** *(Token & CSRF fixed; penyimpanan sesi masih in-memory)* | `test_auth_security.py` (10/10) |
| **RISK-03** | Kredensial DB, API BPS & JWT *hardcoded* di kode | **VERIFIED (Dihapus)** | `test_no_hardcoded_production_credentials_in_settings` |
| **RISK-10** | HTTP `500` mentah pada `/api/chat` saat DB *timeout* | **VERIFIED (Diperbaiki ke `503`/SSE `error`)** | `test_db_outage_and_llm.py` (6/6) |

### 6.14 Risiko yang Masih Tersisa
Empat hal operasional tetap menjadi catatan sebelum eksposur ke internet publik:
1. `_ACTIVE_SESSIONS`, `_REVOKED_JTIS`, dan `_OAUTH_STATES` disimpan di memori proses tunggal (gunakan 1 *worker* Uvicorn atau migrasikan ke Redis/PostgreSQL jika menerapkan multi-*worker*).
2. *Callback* SIPETRA OAuth2 masih mengirim token melalui parameter kueri `?token=...` sebelum dihapus oleh `router.js` (disarankan migrasi ke *HttpOnly cookie* atau pertukaran kode satu kali untuk deployment publik).
3. Aplikasi belum menyertakan *rate limiter* per-IP bawaan (perlu dikonfigurasi pada Nginx/reverse proxy).
4. Integrasi *live* ke server SIPETRA (`https://bpsdemak.com`) belum diuji langsung.

---

# BAB VII — DEPLOYMENT DAN PENGOPERASIAN

### 7.1 Prasyarat Sistem
- **Sistem Operasi:** Linux (`python:3.11-slim` pada Docker) atau Windows 10/11.
- **Runtime:** Python `3.11` atau `3.12`, Node.js `20+` dan `npm`.
- **Basis Data:** PostgreSQL `16` dengan ekstensi `pgvector 0.8.1`.
- **Komponen Sistem Linux (Dockerfile):** `build-essential`, `libpq-dev`, `curl`, `tzdata` (`TZ=Asia/Jakarta`).
- **Memori:** Minimal 2 GB RAM tersedia untuk memuat model PyTorch CPU dan `paraphrase-multilingual-MiniLM-L12-v2`.

### 7.2 Persiapan Environment
Salin templat konfigurasi menjadi berkas `.env` lokal yang tidak dilacak oleh Git:
```bash
cp .env.example .env
```

### 7.3 Konfigurasi Environment Variables
Daftar variabel konfigurasi utama sesuai `.env.example`, `config/settings.py`, dan `chatbot/config.py` (tanpa mencantumkan nilai rahasia) disajikan pada **Tabel 7.1**.

| Nama Variabel | Keterangan | Nilai Contoh / Default |
|---|---|---|
| `DB_CONNECTION`, `DB_HOST`, `DB_PORT`, `DB_DATABASE` | Target koneksi PostgreSQL | `pgsql`, `your_postgres_host`, `5432` / `5433`, `bps_rag3321` |
| `DB_USERNAME`, `DB_PASSWORD`, `DB_TIMEOUT` | Kredensial & *timeout* koneksi DB | Diisi operator pada `.env`, `10` |
| `LLM_PROVIDER` | Penyedia LLM aktif | `gemini` (`openai`, `groq`, `ollama`, `mock`) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Kunci & model Google Gemini | Diisi operator, `gemini-3.1-flash-lite` |
| `GROQ_API_KEY`, `GROQ_MODEL` | Kunci & model Groq | Diisi operator, `llama-3.1-8b-instant` |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | Kunci & model OpenAI / kompatibel | Diisi operator, `gpt-4o-mini` |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Endpoint LLM lokal offline | `http://localhost:11434`, `llama3` |
| `BPS_API_KEY` | Kunci resmi Web API BPS (`domain=3321`) | Diisi operator |
| `SIPETRA_CLIENT_ID`, `SIPETRA_CLIENT_SECRET`, `SIPETRA_REDIRECT_URI`, `SIPETRA_BASE_URL` | Konfigurasi OAuth2 SSO BPS Demak | Diisi operator, `https://bpsdemak.com` |
| `ADMIN_JWT_SECRET`, `ADMIN_TOKEN_TTL_SECONDS` | Kunci penandatanganan HS256 & masa berlaku | Kunci acak kuat (wajib di produksi), `86400` |
| `APP_ENV`, `ENABLE_MOCK_LOGIN`, `APP_PORT` | Mode lingkungan & port host Docker | `development`/`production`, `true`/`false`, `8001` |
| `TOP_K_CHUNKS`, `SCORE_THRESHOLD`, `HYBRID_EF_SEARCH` | Parameter penyetelan RAG | `4` (`.env.example`) / `10` (`ChatbotConfig`), `0.30`, `300` |

### 7.4 Persiapan Database
Pada server PostgreSQL 16 target:
1. Buat pengguna dan database `bps_rag3321`, lalu aktifkan ekstensi `CREATE EXTENSION IF NOT EXISTS vector;`.
2. Jalankan migrasi skema idempoten:
   ```bash
   python -m modules.storage.postgres_migrator
   ```

### 7.5 Menjalankan Backend
Untuk menjalankan server backend FastAPI (yang sekaligus menyajikan `frontend/dist/` apabila sudah dibangun):
```bash
py -3.12 -m uvicorn chatbot.api:app --host 127.0.0.1 --port 8000
```

### 7.6 Menjalankan Frontend
- **Build Produksi (disajikan oleh FastAPI di port `8000`):**
  ```bash
  cd frontend
  npm ci
  npm run build
  ```
  *(Pada Windows PowerShell dengan kebijakan eksekusi skrip ketat, gunakan `npm.cmd run build`.)*
- **Mode Pengembangan (Dual-Server):** Jalankan `run_dashboard.bat` (Windows) atau `bash run_dashboard.sh` (Linux/macOS) untuk menyalakan FastAPI (`8000`) dan Vite dev server (`5173`) sekaligus.

### 7.7 Konfigurasi LLM Provider
Untuk demonstrasi atau produksi berbasis *cloud*, atur `LLM_PROVIDER=gemini` dan isi `GEMINI_API_KEY` pada `.env`. Apabila menggunakan Groq, pastikan `GROQ_MODEL` pada `.env` (mis. `llama-3.1-8b-instant`) sesuai dengan model yang diizinkan oleh kunci API yang dimiliki. Untuk simulasi antarmuka tanpa kuota eksternal, atur `LLM_PROVIDER=mock`.

### 7.8 Menjalankan Document Ingestion
Eksekusi *ingestion* melalui CLI `main.py` dilakukan hanya pada lingkungan terhubung ke target database yang tepat:
```bash
python main.py --mode statis --max-pages 5
python main.py --mode api_all
python main.py --pdf path/to/sample.pdf
```

### 7.9 Health Check
- *Liveness* dasar: `GET http://127.0.0.1:8000/api/health` → `{"status": "healthy", ...}`
- Status database & penyedia LLM: `GET http://127.0.0.1:8000/api/system/health` → `"status": "healthy"` (jika intranet DB terhubung) atau `"status": "degraded"` (jika DB tidak terjangkau).

### 7.10 Troubleshooting
1. **Koneksi PostgreSQL Timeout (`10.133.21.24:5433`):** Pastikan perangkat terhubung ke intranet atau VPN BPS Kabupaten Demak serta variabel `DB_*` di `.env` sudah terisi.
2. **Error Konfigurasi atau Kredensial LLM (`401`/`403`/`404`):** Periksa keberadaan `GEMINI_API_KEY` / `GROQ_API_KEY` di `.env`; sistem tidak lagi menyamarkan kunci kosong sebagai mode *mock*.
3. **PowerShell memblokir `npm.ps1`:** Gunakan perintah `npm.cmd` (mis. `npm.cmd run build`).
4. **Kueri RAG Offline mengembalikan HTTP 503:** Perilaku ini adalah pengaman *zero-fabrication* yang disengaja ketika basis data tidak terjangkau.

### 7.11 Backup dan Recovery
Lakukan pencadangan berkala menggunakan `pg_dump -Fc -h <DB_HOST> -p <DB_PORT> -U <DB_USERNAME> bps_rag3321 > bps_rag3321.dump`, serta arsipkan direktori persisten `data_publikasi/`, `database/`, dan berkas `.env` pada lokasi aman di luar repositori Git.

### 7.12 Persyaratan Deployment Produksi
Kontainer Docker dapat dijalankan melalui `bash deploy.sh` (`docker compose up -d --build`) dengan `docker-compose.yml` yang telah disetel ke `APP_ENV=production` dan `ENABLE_MOCK_LOGIN=false`. Sebelum *cutover* produksi, operator wajib: (1) mengisi seluruh kredensial `.env` produksi, (2) menjalankan pengujian *live database* dan *Golden Benchmark* dari dalam intranet BPS, (3) menguji *callback* SIPETRA SSO, serta (4) memasang *reverse proxy* HTTPS dengan *rate limiting*.

---

# BAB VIII — KESIMPULAN DAN PENGEMBANGAN

### 8.1 Kesimpulan
Proyek **Sahabat Data BPS Demak (`RAG3321`)** telah dianalisis, distabilkan, diperkuat keamanannya, dan divalidasi secara menyeluruh pada lapisan kode sumber, arsitektur, frontend, mekanisme keamanan, penanganan galat, dan pengujian terotomasi. Sistem berhasil mengintegrasikan jalur pengolahan publikasi statistik (PDF digital, OCR `RapidOCR`, dan Web API BPS), penyimpanan terpadu PostgreSQL + `pgvector`, mesin pencarian hibrida (HNSW + GIN FTS + RRF `k=60`), orkestrasi LLM multi-penyedia, serta antarmuka web *Dual-Portal* Vue 3.

Pada lingkungan pengujian *offline/terkontrol*, seluruh berkas Python terkompilasi bersih, **193 kasus uji** terkumpul tanpa galat, **183/183 pengujian Python *offline/mocked*** lulus, **13/13 skenario RAG *mocked* E2E** lulus, **13/13 pengujian unit *frontend*** lulus, dan *production build* Vite selesai dalam **1,27 detik**. Meskipun demikian, konektivitas langsung ke basis data PostgreSQL intranet BPS (`10.133.21.24:5433`) mengalami *timeout* dari jaringan luar (`192.168.1.17`), sehingga pengujian *live database*, *live RAG benchmark*, dan *live SIPETRA SSO* tetap dinyatakan **belum terverifikasi (*NOT VERIFIED*)** dan kesiapan produksi belum dapat diklaim sebelum validasi di dalam jaringan intranet BPS dilakukan.

### 8.2 Pencapaian Implementasi
1. Penyelesaian konflik *merge* Git dan status indeks `UU` pada `chatbot/rag_feeder.py`, penghapusan konfigurasi ganda `LLM_PROVIDER` pada `chatbot/config.py`, dan penambahan dependensi `pymupdf` serta `rapidocr-onnxruntime` pada `requirements.txt`.
2. Penguatan keamanan menyeluruh: token JWT HS256 dengan `exp` dan pencabutan `jti`, validasi `state` OAuth2 CSRF, validasi `role`, penghapusan kredensial *hardcoded* dan *wildcard bypass*, pemblokiran `mock-login` di produksi, serta perlindungan *endpoint* administratif.
3. Penanganan terkendali kegagalan basis data (`HTTP 503` / SSE `DB_UNAVAILABLE` tanpa fabrikasi jawaban) dan kegagalan penyedia LLM (prioritas `GROQ_MODEL`, pesan galat eksplisit saat API key kosong, serta *fail-fast* pada HTTP `401`/`403`).
4. Pelengkapan cakupan ke-14 Kecamatan Demak (menambahkan `'demak'` pada `_resolve_followup_query`), penambahan aturan anti-*prompt-injection* (`KEAMANAN PROMPT`), dan perbaikan *buffer* akhir SSE pada `frontend/src/lib/api.js`.

### 8.3 Keterbatasan Sistem
1. Ketergantungan akses jaringan intranet/VPN BPS Kabupaten Demak untuk akses PostgreSQL `10.133.21.24:5433` dan server SIPETRA `bpsdemak.com`.
2. Penyimpanan sesi admin (`_ACTIVE_SESSIONS`, `_REVOKED_JTIS`, `_OAUTH_STATES`) masih bersifat *in-memory* pada proses tunggal.
3. Belum tersedia mekanisme *rate limiting* terintegrasi di aplikasi maupun alur CI/CD otomatis.
4. Uji coba *Docker build* belum dijalankan secara lokal karena `docker` CLI tidak tersedia pada mesin pengujian Windows.

### 8.4 Saran Pengembangan
1. Mengganti penyimpanan sesi dan daftar pencabutan JWT *in-memory* dengan Redis atau tabel PostgreSQL agar sistem siap di-*scale* ke beberapa *worker* Uvicorn.
2. Mengalihkan serah-terima token *callback* SIPETRA SSO dari parameter kueri URL ke *HttpOnly secure cookie* atau pertukaran kode otorisasi satu kali.
3. Menambahkan *rate limiting* (misalnya melalui Nginx atau `slowapi`) pada *endpoint* publik `/api/chat` dan `/api/auth`.
4. Menambahkan pipeline CI (misalnya GitHub Actions) untuk menjalankan `pytest` *offline* (183 tes), `node --test` (13 tes), dan `vite build` pada setiap perubahan kode.

### 8.5 Kebutuhan Verifikasi Selanjutnya
Sebelum digunakan secara resmi pada jaringan produksi BPS Kabupaten Demak, operator wajib menjalankan langkah verifikasi berikut dari dalam intranet/VPN BPS setelah mengisi `.env`:
1. Uji baca-saja basis data: `PYTHONPATH=. py -3.12 scratch/verify_db_readonly.py`
2. Uji integrasi PostgreSQL & RAG *live*: `py -3.12 -m pytest tests/test_postgres_connection.py tests/test_postgres_schema.py tests/test_hybrid_retrieval.py tests/test_chatbot_integration.py -p no:cacheprovider -q`
3. Evaluasi *Golden Benchmark* lengkap: `py -3.12 -m pytest tests/benchmarks/test_golden_benchmark.py -p no:cacheprovider -q`
4. Uji *live* alur SIPETRA SSO dan bangun kontainer Docker (`docker compose up -d --build`) pada server target.

---

# DAFTAR PUSTAKA

1. Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., ... & Kiela, D. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. Advances in Neural Information Processing Systems (NeurIPS), 33, 9459–9474.
2. Cormack, G. V., Clarke, C. L. A., & Buettcher, S. (2009). *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods*. Proceedings of the 32nd International ACM SIGIR Conference on Research and Development in Information Retrieval, 758–759.
3. Malkov, Y. A., & Yashunin, D. A. (2020). *Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs*. IEEE Transactions on Pattern Analysis and Machine Intelligence (TPAMI), 42(4), 824–836.
4. Reimers, N., & Gurevych, I. (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*. Proceedings of EMNLP-IJCNLP 2019. (Dokumentasi model `paraphrase-multilingual-MiniLM-L12-v2`: https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
5. PostgreSQL Global Development Group. (2024). *PostgreSQL 16 Documentation: Full Text Search & JSONB*. https://www.postgresql.org/docs/16/
6. pgvector Contributors. (2024). *pgvector: Open-Source Vector Similarity Search for Postgres*. https://github.com/pgvector/pgvector
7. Ramírez, S. *FastAPI Framework Documentation*. https://fastapi.tiangolo.com/
8. Vue.js Core Team. *Vue 3 Documentation & Composition API*. https://vuejs.org/
9. Jones, M., Bradley, J., & Sakimura, N. (2015). *JSON Web Token (JWT) — RFC 7519*. Internet Engineering Task Force (IETF).
10. Hardt, D. (2012). *The OAuth 2.0 Authorization Framework — RFC 6749*. Internet Engineering Task Force (IETF).
11. Badan Pusat Statistik (BPS). *Portal Publikasi Statistik BPS Kabupaten Demak & Layanan Web API BPS*. https://demakkab.bps.go.id/ dan https://webapi.bps.go.id/

---

# LAMPIRAN

### Lampiran A — Diagram Arsitektur Sistem
*(Merujuk pada Gambar 3.1: `project_audit/final_deliverables/assets/gambar_01_arsitektur_sistem.png`)*

### Lampiran B — Diagram Alur RAG
*(Merujuk pada Gambar 3.4: `project_audit/final_deliverables/assets/gambar_03_alur_rag.png`)*

### Lampiran C — Diagram Alur Document Ingestion
*(Merujuk pada Gambar 3.3: `project_audit/final_deliverables/assets/gambar_02_alur_ingestion.png`)*

### Lampiran D — Inventaris Lengkap 38 Endpoint API

| No | Method | Path | Router / Berkas | Auth |
|---:|---|---|---|---|
| 1 | `POST` | `/api/chat` | `chatbot/api.py` | Publik |
| 2 | `POST` | `/api/chat/stream` | `chatbot/api.py` | Publik |
| 3 | `DELETE` | `/api/session/{session_id}` | `chatbot/api.py` | Publik |
| 4 | `GET` | `/api/health` | `chatbot/api.py` | Publik |
| 5 | `GET` | `/auth/callback` | `chatbot/api.py` | Publik (OAuth2) |
| 6 | `GET` | `/{full_path:path}` | `chatbot/api.py` | Publik (SPA) |
| 7 | `GET` | `/api/auth/me` | `api/routers/auth.py` | Bearer Opsional |
| 8 | `POST` | `/api/auth/mock-login` | `api/routers/auth.py` | Dev Only (`403` Prod) |
| 9 | `GET` | `/api/auth/sipetra/redirect` | `api/routers/auth.py` | Publik |
| 10 | `GET` | `/api/auth/sipetra/callback` | `api/routers/auth.py` | Publik (CSRF `state`) |
| 11 | `GET` | `/api/auth/callback` | `api/routers/auth.py` | Publik (CSRF `state`) |
| 12 | `POST` | `/api/auth/logout` | `api/routers/auth.py` | Bearer Opsional |
| 13–16 | `GET/POST` | `/api/ingestion/{status,run,stop,resync/{publication_id}}` | `api/routers/ingestion.py` | **Admin JWT** |
| 17 | `GET` | `/api/system/health` | `api/routers/system_telemetry.py` | Publik (Redacted Prod) |
| 18–20 | `GET/POST` | `/api/system/{vector-stats,test-search,logs}` | `api/routers/system_telemetry.py` | **Admin JWT** |
| 21–28 | `GET/POST/PATCH/DELETE` | `/api/audit/{summary,findings,findings/{id},run,run-status,authority-rules,authority-rules/{id}}` | `api/routers/audit.py` | **Admin JWT** |
| 29–36 | `GET` | `/api/data/{publications,publication/{id}/tables,publication/{id}/verify,publication/{id}/conversion-preview,tables,table/{id},bps-tables,bps-tables/{id}/cross-check}` | `api/routers/data_viewer.py` | **Admin JWT** |
| 37–38 | `HEAD/GET` | `/api/data/publication/{doc_id}/pdf`, `GET /api/data/table/{table_id}/export` | `api/routers/data_viewer.py` | Publik (Tervalidasi) |

### Lampiran E — Ringkasan Skema Database (`modules/storage/postgres_schema.sql`)
9 tabel pada skema `public`: `publications`, `statistical_tables`, `vector_chunks` (`VECTOR(384)` HNSW + `TSVECTOR` GIN), `embedding_cache`, `chat_sessions`, `chat_messages`, `data_audit_runs`, `data_inconsistencies`, `data_authority_rules`.

### Lampiran F — Daftar Konfigurasi Penting
Seluruh variabel terdokumentasi di `.env.example`, `config/settings.py`, dan `chatbot/config.py` (dirangkum pada **Tabel 7.1**).

### Lampiran G — Matriks Hasil Pengujian
Seluruh hasil eksekusi 19 Desember 2026 dirangkum pada **Tabel 5.2** (193 terkumpul, 183/183 Python *offline* lulus, 1/1 struktur *golden dataset* lulus, 13/13 *frontend* lulus, `vite build` 1,27 dtk, 9 tes *live* intranet tidak dijalankan).

### Lampiran H — Ringkasan Temuan Keamanan
Seluruh temuan keamanan (`RISK-01`, `RISK-02`, `RISK-03`, `RISK-07`, `RISK-10`, `RISK-11`) beserta status verifikasinya dirangkum pada **Tabel 6.2**.

### Lampiran I — Referensi Source Code Utama
Seluruh berkas sumber terverifikasi pada **Tabel 4.1** dan indeks rinci pada `project_audit/technical_reconstruction/16_SOURCE_REFERENCE_INDEX.md`.

### Lampiran J — Istilah Teknis dan Glosarium
- **RAG (*Retrieval-Augmented Generation*):** Arsitektur penggabungan pencarian dokumen resmi dan LLM generatif untuk menghasilkan jawaban berlandaskan bukti.
- **pgvector:** Ekstensi PostgreSQL untuk tipe data vektor dan pencarian kemiripan ANN.
- **HNSW (*Hierarchical Navigable Small World*):** Algoritma indeks graf berlapis untuk pencarian vektor cepat (`ef_search = 300`).
- **RRF (*Reciprocal Rank Fusion*):** Metode penggabungan peringkat lintas mesin pencari (`k = 60.0`).
- **SSE (*Server-Sent Events*):** Protokol aliran teks searah dari server ke peramban untuk tampilan jawaban bertahap.
- **SIPETRA:** Sistem autentikasi pegawai berbasis OAuth2 milik BPS Kabupaten Demak (`bpsdemak.com`).
- **NIL (`ValueStatus.NIL`):** Penanda statistik BPS untuk ketiadaan data (`-`, `...`, `NA`), berbeda secara semantik dari angka nol (`0`).
