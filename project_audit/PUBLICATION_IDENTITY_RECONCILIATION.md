## 5. EVALUASI KEAMANAN RE-INGESTION

### 5.1 Implementasi Registrasi & Ingestion

**Idempotent Status: TIDAK SEPENUHNYA**

**Alasan Utama:**

1. **Upsert Menggunakan Identitas yang Tidak Konsisten**
   ```sql
   INSERT INTO publications ... ON CONFLICT(publication_id) DO UPDATE SET ...
   ```
   Tapi `publication_id` bisa format 24-char (`da59a46b...`) atau slug (`2026-09-30_...`)
   → Satu PDF bisa memiliki 2 record di `publications`

2. **Duplikasi Dapat Ocur**
   - Terverifikasi: `da59a46b11ecc669b129eeb4` tercatat dua kali
   - Sama untuk Pendidikan: `09855c46...` dan record sintetis `3321_pendidikan_2025.pdf`

3. **Tabel Lama Bisa Tertinggal**
   ```python
   cur.execute("DELETE FROM statistical_tables WHERE doc_id = %s OR table_id LIKE %s;", (pub_id, f"{pub_id}_%"))
   ```
   Jika `doc_id` salah (menggunakan salah satu dari 2 identitas), tabel dari identitas lain bisa terhapus
   - Terverifikasi: 16 `table_id` di `vector_chunks` sudah dihapus dari `statistical_tables` tapi chunk-nya masih ada

4. **Vector Chunks Tidak Disinkronkan**
   - `clean_junk_statistical_tables.py` hanya menghapus dari `statistical_tables`
   - TidakMembersihkan `vector_chunks` berdasarkan `table_id` terkait
   - Menyebabkan: 45 `table_id` di `vector_chunks` vs 29 baris di `statistical_tables` untuk Gender 2025

5. **Rollback Tersedia**
   ```python
   alt_id = pdf_path.stem.split("_")[0] if len(pdf_path.stem.split("_")[0]) == 24 else None
   ```
   Hanya bekerja jika identifikasi benar. Jika salah, rollback bisa menghapus data yang benar.

### 5.2 Rekomendasi Keamanan

**Jangan menjalankan re-ingestion hingga:**
1. Perbaiki bug regex caption di `table_extractor.py:513, 537`
2. Tambahkan dukungan `Lampiran \d+` di caption extractor
3. Konsolidasikan record publikasi duplikat (tetapkan 1 `publication_id` kanonik)
4. Sinkronisasi `vector_chunks` saat pembersihan `statistical_tables`
5. Verifikasi ulang 4 publikasi target sebelum ingestion ulang

**Aman untuk Registrasi Saja (tanpa ingestion ulang):**
- Mendaftarkan PDF belum terdaftar ke registry dengan `mark_download_success()` dan `mark_extraction_completed()`
- Tidak menghapus data yang sudah ada
- Hanya menambah entry baru jika ID benar

**Tidak Aman untuk:**
- Mode `run_mode_statis` atau `run_mode_all` tanpa perbaikan identitas
- Eksekusi `clean_junk_statistical_tables.py` tanpa inspeksi manual terlebih dahulu
- Migrasi database tanpa cadangan (backup) data lama