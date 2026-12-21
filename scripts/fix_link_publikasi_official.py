import psycopg2

conn = psycopg2.connect(
    host='10.133.21.24',
    port=5433,
    dbname='bps_rag3321',
    user='bpsdemak',
    password='demak3321',
    connect_timeout=10
)
cur = conn.cursor()

# Update link_publikasi dengan pdf_url (URL resmi BPS lengkap) jika pdf_url tidak kosong
cur.execute("""
    UPDATE publications
    SET link_publikasi = pdf_url,
        updated_at = NOW()
    WHERE pdf_url IS NOT NULL
      AND pdf_url <> ''
      AND (link_publikasi IS NULL OR link_publikasi = '' OR link_publikasi <> pdf_url)
""")
updated_count = cur.rowcount
conn.commit()

# Tampilkan contoh hasil
cur.execute("""
    SELECT publication_id, title, link_publikasi, pdf_url
    FROM publications
    WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''
    LIMIT 5
""")
print(f"=== Baris diupdate: {updated_count} ===")
print("\nContoh link_publikasi setelah update (URL resmi BPS lengkap):")
for row in cur.fetchall():
    pub_id, title, link, pdf = row
    print(f"  {pub_id} | {title[:50]}")
    print(f"    link_publikasi: {link}")
    print(f"    pdf_url:        {pdf}")
    print()

# Bersihkan link_publikasi yang masih short URL (pdf_url kosong) agar tidak tampil link rusak
cur.execute("""
    UPDATE publications
    SET link_publikasi = NULL,
        needs_review = TRUE,
        updated_at = NOW()
    WHERE (pdf_url IS NULL OR pdf_url = '')
      AND (link_publikasi IS NOT NULL AND link_publikasi <> '')
""")
cleared_count = cur.rowcount
conn.commit()

# Tampilkan statistik akhir
cur.execute("""
    SELECT 
        COUNT(*) as total,
        COUNT(link_publikasi) as with_link,
        COUNT(*) - COUNT(link_publikasi) as without_link
    FROM publications
""")
row = cur.fetchone()
print(f"\n=== Statistik Akhir ===")
print(f"  Total publikasi: {row[0]}")
print(f"  Punya link resmi: {row[1]}")
print(f"  Tanpa link: {row[2]}")

cur.close()
conn.close()
print("\nSelesai.")

