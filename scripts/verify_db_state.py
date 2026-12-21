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

# 1. Check publications table columns
print('=== KOLOM publications TABLE ===')
cur.execute("""
    SELECT column_name, data_type, is_nullable, column_default
    FROM information_schema.columns
    WHERE table_name = 'publications'
    ORDER BY ordinal_position
""")
for row in cur.fetchall():
    print(f'  {row[0]} | {row[1]} | nullable={row[2]} | default={row[3]}')

# 2. Count link_publikasi status
print()
print('=== STATUS link_publikasi ===')
cur.execute("""
    SELECT COUNT(*) as total,
           COUNT(link_publikasi) as with_link,
           COUNT(*) - COUNT(link_publikasi) as without_link
    FROM publications
""")
row = cur.fetchone()
print(f'  Total: {row[0]}, Dengan link: {row[1]}, Tanpa link: {row[2]}')

cur.execute("SELECT COUNT(*) as needs_review_true FROM publications WHERE needs_review = TRUE")
row = cur.fetchone()
print(f'  needs_review = TRUE: {row[0]}')

cur.execute("SELECT COUNT(*) as needs_review_false FROM publications WHERE needs_review = FALSE")
row = cur.fetchone()
print(f'  needs_review = FALSE: {row[0]}')

cur.execute("SELECT COUNT(*) as needs_review_null FROM publications WHERE needs_review IS NULL")
row = cur.fetchone()
print(f'  needs_review IS NULL: {row[0]}')

# 3. Sample publications with link
print()
print('=== SAMPLE link_publikasi (5 baris) ===')
cur.execute("""
    SELECT publication_id, title, link_publikasi, needs_review
    FROM publications
    WHERE link_publikasi IS NOT NULL
    LIMIT 5
""")
for row in cur.fetchall():
    print(f'  {row[0]} | {row[1][:50]} | {row[2]} | needs_review={row[3]}')

# 4. Count publications without link
print()
print('=== SAMPLE tanpa link (5 baris) ===')
cur.execute("""
    SELECT publication_id, title, needs_review
    FROM publications
    WHERE link_publikasi IS NULL OR link_publikasi = ''
    LIMIT 5
""")
for row in cur.fetchall():
    print(f'  {row[0]} | {row[1][:50]} | needs_review={row[2]}')

# 5. Check re-extraction columns
print()
print('=== KOLOM RE-EXTRACTION (audit) ===')
cur.execute("""
    SELECT column_name
    FROM information_schema.columns
    WHERE table_name = 'publications'
      AND column_name IN ('reextracted_at','extraction_version','needs_review')
    ORDER BY column_name
""")
rows = cur.fetchall()
print(f'  Ditemukan: {[r[0] for r in rows]}')

# 6. statistical_tables columns (taxonomy)
print()
print('=== KOLOM statistical_tables (taxonomy) ===')
cur.execute("""
    SELECT column_name
    FROM information_schema.columns
    WHERE table_name = 'statistical_tables'
      AND column_name IN ('source_type','menu_name','submenu_name','subsubmenu_name','api_hierarchy')
    ORDER BY column_name
""")
rows = cur.fetchall()
print(f'  Ditemukan: {[r[0] for r in rows]}')

# 7. Count records
print()
print('=== JUMLAH BARIS ===')
cur.execute("SELECT COUNT(*) FROM publications")
print(f'  publications: {cur.fetchone()[0]}')
cur.execute("SELECT COUNT(*) FROM statistical_tables")
print(f'  statistical_tables: {cur.fetchone()[0]}')
cur.execute("SELECT COUNT(*) FROM vector_chunks")
print(f'  vector_chunks: {cur.fetchone()[0]}')

cur.close()
conn.close()
print()
print('=== VERIFIKASI DATABASE SELESAI ===')
