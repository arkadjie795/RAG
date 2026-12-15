import psycopg2
import re
import time
from urllib.parse import quote

import httpx

DB_CONFIG = {
    'host': '10.133.21.24',
    'port': 5433,
    'dbname': 'bps_rag3321',
    'user': 'bpsdemak',
    'password': 'demak3321',
    'connect_timeout': 10,
}

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept': 'text/html,application/xhtml+xml',
}

def slugify(title: str) -> str:
    s = title.lower()
    s = re.sub(r'[^a-z0-9\s-]', '', s)
    s = re.sub(r'\s+', '-', s.strip())
    return s[:80]

def build_official_url(pub_id: str, title: str, release_date: str = None) -> str:
    """
    Bangun URL resmi BPS lengkap:
    https://demakkab.bps.go.id/id/publication/YYYY/MM/DD/pub_id/slug.html
    """
    date_part = ""
    if release_date:
        try:
            parts = release_date.split("-")
            if len(parts) == 3:
                y, m, d = parts
                date_part = f"{y}/{m}/{d}/"
        except Exception:
            pass
    slug = slugify(title)
    return f"https://demakkab.bps.go.id/id/publication/{date_part}{pub_id}/{slug}.html"

def check_url_valid(url: str, client: httpx.Client) -> bool:
    """Cek apakah URL mengembalikan 200 (bukan 404/500)."""
    try:
        resp = client.get(url, timeout=15.0, follow_redirects=True)
        return resp.status_code == 200
    except Exception:
        return False

def main():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # Ambil publikasi yang belum punya link_publikasi (71 baris)
    cur.execute("""
        SELECT publication_id, title, release_date, pdf_url
        FROM publications
        WHERE (link_publikasi IS NULL OR link_publikasi = '')
          AND COALESCE(download_status, '') != 'API_SYNCED'
        ORDER BY publication_id
        LIMIT 100
    """)
    rows = cur.fetchall()

    print(f"=== Verifikasi {len(rows)} publikasi sampel ===\n")

    client = httpx.Client(headers=HEADERS, timeout=8.0, follow_redirects=True)

    updated = 0
    skipped = 0

    for pub_id, title, release_date, pdf_url in rows:
        # Jika sudah ada pdf_url yang valid, pakai itu
        if pdf_url and pdf_url.strip():
            official_url = pdf_url
            source = "pdf_url (sudah ada di DB)"
        else:
            # Bangun URL resmi dari pub_id + title + release_date
            official_url = build_official_url(pub_id, title, release_date)
            source = "dibangun dari pub_id + title + release_date"

        try:
            is_valid = check_url_valid(official_url, client)
        except Exception as e:
            print(f"[{pub_id}] {title[:60]}")
            print(f"  URL: {official_url}")
            print(f"  Sumber: {source}")
            print(f"  Status: ERROR ({str(e)[:50]})")
            print()
            skipped += 1
            continue

        status = "VALID" if is_valid else "404/Error"

        print(f"[{pub_id}] {title[:60]}")
        print(f"  URL: {official_url}")
        print(f"  Sumber: {source}")
        print(f"  Status: {status}")
        print()

        if is_valid:
            cur.execute("""
                UPDATE publications
                SET link_publikasi = %s,
                    needs_review = FALSE,
                    updated_at = NOW()
                WHERE publication_id = %s
            """, (official_url, pub_id))
            updated += 1
        else:
            skipped += 1

    conn.commit()
    client.close()
    cur.close()
    conn.close()

    print(f"=== Hasil ===")
    print(f"  Diupdate link resmi: {updated}")
    print(f"  Skip (link tidak valid): {skipped}")

if __name__ == "__main__":
    main()
