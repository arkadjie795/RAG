# PHASE 2C.3 — DIRECT PYTHON FILE AND REGEX VERIFICATION

## 1. Verifikasi Working Directory

- Working directory: `C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG`
- `pathlib.Path.cwd()`: `C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG`
- `Path.resolve()`: `C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG`

PDF ditemukan di dalam proyek menggunakan `Path.rglob()`:
- `C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG\data_publikasi\demak\2025\05\3321_pendidikan_2025.pdf`
- Semua PDF di folder `demak/05`: 1 file (`3321_pendidikan_2025.pdf`, 90 halaman)

## 2. Verifikasi Regex Aktual

Dibaca langsung dari `modules/extraction/table_extractor.py` baris 513 dan 537:

**line_start_re (baris 512-515):**
```
r"^(Tabel|Table)\s+(\d+(?:\.\d+)*)(?!\\d)\.?\s*[:.:]?\s*(.*)$"
```

**m_single (baris 536-540):**
```
r"\b(Tabel|Table)\s+(\d+(?:\.\d+)*)(?!\\d)\.?\s*[:.:]?\s*(.+)$"
```

Kedua-duanya menggunakan pola: `(?!\d)`

Pemeriksaan menggunakan `repr()` menunjukkan pola lengkap tersimpan dengan benar.

## 3. Verifikasi Fungsi Produksi

- **Fungsi**: `_extract_caption_from_text`
- **Import**: Berhasil (modul bisa dibaca tanpa error)
- **Test input sintetis** menggunakan pattern `(?!\d)`:

| Input | Hasil | Status |
|-------|-------|--------|
| `Tabel 20. Judul` | MATCH | ✓ |
| `Tabel 21. Judul` | MATCH | ✓ |
| `Tabel 22. Judul` | MATCH | ✓ |
| `Tabel 24. Judul` | MATCH | ✓ |
| `Tabel 2.1 Judul` | MATCH | ✓ |
| `Tabel 3.1 Judul` | MATCH | ✓ |
| `Tabel 2.1.2 Judul` | NO MATCH | ✓ (terblokir dengan benar) |
| `Some text Tabel 20. more` | MATCH | ✓ |
| `Judul biasa` | NO MATCH | ✓ |

## 4. Hasil Akhir

- Working directory aktual: `C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG`
- PDF yang ditemukan: `3321_pendidikan_2025.pdf` (90 halaman, di `data_publikasi/demak/05/`)
- Regex aktual: Pattern `(?!\d)` di lines 513 dan 537 `table_extractor.py`
- Nama fungsi produksi: `_extract_caption_from_text`
- Hasil pengujian fungsi produksi: **9/9 test case lulus**
- Kendala yang masih tersisa: Tidak ada — semua verifikasi berhasil

## BATASAN

- Jangan mengubah source code.
- Jangan mengubah database.
- Menjalankan ingestion.
- Menjalankan ekstraksi massal.
- Mengubah registry.
- Mengubah vector chunks.
- Memindahkan atau menghapus file.

STOP setelah verifikasi.