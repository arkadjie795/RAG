import psycopg2
import re

conn = psycopg2.connect(
    host='10.133.21.24',
    port=5433,
    dbname='bps_rag3321',
    user='bpsdemak',
    password='demak3321',
    connect_timeout=10
)
cur = conn.cursor()

def slugify(title: str) -> str:
    s = title.lower()
    s = re.sub(r'[^a-z0-9\s-]', '', s)
    s = re.sub(r'\s+', '-', s.strip())
    return s[:80]

def build_pattern_url(pub_id: str, title: str, release_date: str) -> str:
    date_part = ""
    if release_date:
        try:
            y, m, d = release_date.split("-")
            date_part = f"{y}/{m}/{d}/"
        except:
            pass
    slug = slugify(title)
    return f"https://demakkab.bps.go.id/id/publication/{date_part}{pub_id}/{slug}.html"

# Cek yang link_publikasi kosong
cur.execute("""
    SELECT publication_id, title, release_date
    FROM publications
    WHERE link_publikasi IS NULL OR link_publikasi = ''
""")
rows = cur.fetchall()

print(f"Publikasi tanpa link: {len(rows)}")
for pub_id, title, release_date in rows:
    pattern_url = build_pattern_url(pub_id, title, release_date or "")
    print(f"  {pub_id} | {title[:60]}")
    print(f"    -> {pattern_url}")
    
    cur.execute("""
        UPDATE publications
        SET link_publikasi = %s,
            link_source = 'pattern',
            link_status = 'unknown',
            link_last_checked = NOW(),
            updated_at = NOW()
        WHERE publication_id = %s
    """, (pattern_url, pub_id))

conn.commit()
print(f"\nDiupdate: {len(rows)}")

# Verifikasi
cur.execute("""
    SELECT publication_id, title, link_publikasi
    FROM publications
    WHERE publication_id IN ('830b191ea223912bbe649715', 'b2d6f0217930a68afbcc25de', '2026-09-30_statistik_pendidikan_kabupaten_demak_2025')
""")
print("\nVerifikasi 3 yang tadi kosong:")
for row in cur.fetchall():
    print(f"  {row[0]} | {row[1][:50]}")
    print(f"    {row[2]}")

cur.close()
conn.close()