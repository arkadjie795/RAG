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

# Cek yang link_publikasi kosong
cur.execute("""
    SELECT publication_id, title, link_publikasi
    FROM publications
    WHERE link_publikasi IS NULL OR link_publikasi = ''
""")
rows = cur.fetchall()
print(f"Publikasi tanpa link_publikasi di DB: {len(rows)}")
for r in rows:
    print(f"  {r[0]} | {r[1][:60]} | link={r[2]}")

# Cek publication_id dari RAGFeeder yang kosong
test_ids = [
    '830b191ea223912bbe649715',
    'b2d6f0217930a68afbcc25de', 
    '2026-09-30_statistik_pendidikan_kabupaten_demak_2025'
]

for pub_id in test_ids:
    cur.execute("SELECT publication_id, title, link_publikasi FROM publications WHERE publication_id = %s", (pub_id,))
    row = cur.fetchone()
    if row:
        print(f"\nFOUND: {row[0]} | {row[1][:60]} | link={row[2]}")
    else:
        print(f"\nNOT FOUND in publications: {pub_id}")
        # Cek di statistical_tables
        cur.execute("SELECT DISTINCT doc_id FROM statistical_tables WHERE doc_id = %s", (pub_id,))
        st_row = cur.fetchone()
        if st_row:
            print(f"  -> Ditemukan di statistical_tables sebagai doc_id: {st_row[0]}")
        else:
            print(f"  -> TIDAK ditemukan di statistical_tables juga")

cur.close()
conn.close()