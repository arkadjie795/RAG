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

cur.execute("SELECT COUNT(*) FROM publications WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''")
print('Punya link:', cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM publications WHERE link_publikasi IS NULL OR link_publikasi = ''")
print('Tanpa link:', cur.fetchone()[0])

cur.execute("""
    SELECT publication_id, title, link_publikasi, pdf_url
    FROM publications
    WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''
    LIMIT 5
""")
print("\nContoh link_publikasi di DB:")
for row in cur.fetchall():
    print(f"  {row[0]} | {row[1][:50]}")
    print(f"    link: {row[2]}")

cur.execute("""
    SELECT publication_id, title
    FROM publications
    WHERE link_publikasi IS NULL OR link_publikasi = ''
    ORDER BY publication_id
""")
rows = cur.fetchall()
print(f"\nPublikasi tanpa link: {len(rows)}")
for row in rows:
    print(f"  {row[0]} | {row[1]}")

cur.close()
conn.close()
print("\nDatabase reachable.")
