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

# Cari judul yang mirip di publications
search_titles = [
    'Statistik Daerah Kabupaten Demak 2025',
    'Statistik Daerah Kabupaten Demak 2024',
    'Statistik Pendidikan Kabupaten Demak 2025'
]

for title in search_titles:
    cur.execute("""
        SELECT publication_id, title, release_date, link_publikasi
        FROM publications
        WHERE title ILIKE %s
    """, (f'%{title}%',))
    rows = cur.fetchall()
    print(f"\nSearch: {title}")
    for r in rows:
        print(f"  {r[0]} | {r[1]} | {r[2]} | link={r[3][:80] if r[3] else 'KOSONG'}")

# Cek vector_chunks metadata untuk doc_id yang cocok
cur.execute("""
    SELECT DISTINCT metadata->>'dokumen_id' as doc_id, metadata->>'dokumen_sumber' as dokumen
    FROM vector_chunks
    WHERE metadata->>'dokumen_sumber' ILIKE '%Statistik Daerah%'
       OR metadata->>'dokumen_sumber' ILIKE '%Statistik Pendidikan%'
    LIMIT 20
""")
print("\n--- vector_chunks metadata ---")
for r in cur.fetchall():
    print(f"  doc_id: {r[0]} | dokumen: {r[1]}")

cur.close()
conn.close()