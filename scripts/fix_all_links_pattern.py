import psycopg2
import re

DB_CONFIG = {
    'host': '10.133.21.24',
    'port': 5433,
    'dbname': 'bps_rag3321',
    'user': 'bpsdemak',
    'password': 'demak3321',
    'connect_timeout': 10,
}

def slugify(title: str) -> str:
    s = title.lower()
    s = re.sub(r'[^a-z0-9\s-]', '', s)
    s = re.sub(r'\s+', '-', s.strip())
    return s[:80]

def build_official_url(pub_id: str, title: str, release_date: str) -> str:
    date_part = ""
    if release_date:
        try:
            y, m, d = release_date.split("-")
            date_part = f"{y}/{m}/{d}/"
        except:
            pass
    slug = slugify(title)
    return f"https://demakkab.bps.go.id/id/publication/{date_part}{pub_id}/{slug}.html"

def main():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # Ambil semua publikasi
    cur.execute("""
        SELECT publication_id, title, release_date, link_publikasi, pdf_url
        FROM publications
        ORDER BY publication_id
    """)
    rows = cur.fetchall()

    print(f"=== Regenerate link_publikasi untuk {len(rows)} publikasi ===\n")

    updated = 0
    skipped = 0

    for pub_id, title, release_date, current_link, pdf_url in rows:
        # Build URL resmi dari pattern
        official_url = build_official_url(pub_id, title, release_date or "")

        # Skip jika sudah sama
        if current_link == official_url:
            skipped += 1
            continue

        # Update
        cur.execute("""
            UPDATE publications
            SET link_publikasi = %s, updated_at = NOW()
            WHERE publication_id = %s
        """, (official_url, pub_id))
        updated += 1

        if updated % 50 == 0:
            conn.commit()
            print(f"  Updated {updated}...")

    conn.commit()

    # Tampilkan contoh hasil
    cur.execute("""
        SELECT publication_id, title, link_publikasi
        FROM publications
        WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''
        ORDER BY publication_id
        LIMIT 10
    """)
    print(f"\n=== Contoh link setelah regenerate ===")
    for row in cur.fetchall():
        print(f"  {row[0]} | {row[1][:50]}")
        print(f"    {row[2]}")

    # Stats
    cur.execute("SELECT COUNT(*) FROM publications WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''")
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM publications WHERE link_publikasi IS NULL OR link_publikasi = ''")
    empty = cur.fetchone()[0]

    print(f"\n=== STATISTIK ===")
    print(f"  Total diupdate: {updated}")
    print(f"  Sama (skip): {skipped}")
    print(f"  Punya link: {total}")
    print(f"  Kosong: {empty}")

    cur.close()
    conn.close()

if __name__ == "__main__":
    main()