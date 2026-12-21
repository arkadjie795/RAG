# PHASE 2B — EXTRACTION AND DATA INTEGRITY IMPLEMENTATION DESIGN

## PRIORITAS PERBAIKAN

1. Regex caption untuk format Tabel 20., Tabel 21., dan variousinya.
2. Deteksi caption Lampiran 1–8.
3. Perbaikan clean_table_dataframe() dan is_valid_statistical_table() agar tabel berbasis teks yang valid tidak ditolak.
4. Canonical publication ID.
5. Penanganan duplikasi publikasi dan tabel.
6. Sinkronisasi statistical_tables dengan vector_chunks.
7. Konsistensi jumlah tabel pada dashboard.

## TUGAS

### A. Source Code Validation
Periksa kembali seluruh fungsi yang akan diubah. Pastikan implementasi yang diusulkan sesuai dengan struktur proyek aktual.

### B. Design Perbaikan
Buat rancangan perubahan per file dan fungsi. Sertakan contoh sebelum/sesudah untuk regex dan validasi tabel.

### C. Database Safety
Rancang:
- Backup dan verifikasi backup.
- Strategi migrasi ID.
- Deteksi duplikasi.
- Sinkronisasi vector chunks.
- Rollback.
- Idempotent ingestion.

Jangan melakukan DELETE atau UPDATE selama tahap ini.

### D. Testing
Siapkan unit test dan regression test dengan publikasi:
- Statistik Gender Kabupaten Demak 2025.
- Statistik Pendidikan Kabupaten Demak 2025.

Pastikan tabel yang valid tidak hilang dan judul lengkap dipertahankan.

### E. Registrasi Publikasi
Periksa implementasi mark_download_success() dan mark_extraction_completed().

Tentukan efek samping kedua fungsi tersebut. Jangan menyatakan registrasi aman sebelum perilaku aktualnya terbukti.

### F. Acceptance Criteria
Buat kriteria keberhasilan terukur untuk setiap perbaikan.

## BATASAN

- Jangan mengubah kode.
- Jangan menjalankan ingestion.
- Jangan mendaftarkan publikasi.
- Jangan mengubah database.
- Jangan menghapus data.
- Jangan melakukan migrasi.
- Jangan mengklaim perbaikan sudah berhasil.

## OUTPUT

Buat:

`project_audit/PHASE_2B_IMPLEMENTATION_DESIGN.md`

Akhiri dengan urutan implementasi yang direkomendasikan dan daftar risiko yang harus disetujui sebelum perubahan dilakukan.