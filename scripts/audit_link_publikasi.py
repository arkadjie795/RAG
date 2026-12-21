import psycopg2
import re
import httpx
import time

DB_CONFIG = {
    'host': '10.133.21.24',
    'port': 5433,
    'dbname': 'bps_rag3321',
    'user': 'bpsdemak',
    'password': 'demak3321',
    'connect_timeout': 10,
}

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

def check_url(url: str) -> bool:
    if not url:
        return False
    try:
        with httpx.Client(headers=HEADERS, timeout=10.0, follow_redirects=True) as client:
            resp = client.head(url)
            return resp.status_code == 200
    except Exception:
        try:
            with httpx.Client(headers=HEADERS, timeout=10.0, follow_redirects=True) as client:
                resp = client.get(url)
                return resp.status_code == 200
        except Exception:
            return False

def build_official_url(pub_id: str, title: str, release_date: str) -> str:
    date_part = ""
    if release_date:
        try:
            y, m, d = release_date.split("-")
            date_part = f"{y}/{m}/{d}/"
        except:
            pass
    slug = re.sub(r'[^a-z0-9\s-]', '', title.lower())
    slug = re.sub(r'\s+', '-', slug.strip())[:80]
    return f"https://demakkab.bps.go.id/id/publication/{date_part}{pub_id}/{slug}.html"

def main():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # Ambil semua yang punya link_publikasi
    cur.execute("""
        SELECT publication_id, title, release_date, link_publikasi, pdf_url
        FROM publications
        WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''
        ORDER BY publication_id
    """)
    rows = cur.fetchall()

    print(f"=== Audit {len(rows)} link_publikasi ===\n")

    valid = 0
    invalid = 0
    fixed = 0

    for pub_id, title, release_date, link_pub, pdf_url in rows:
        # Cek apakah link_publikasi valid
        is_valid = check_url(link_pub)

        if is_valid:
            valid += 1
            status = "VALID"
        else:
            invalid += 1
            status = "404/INVALID"
            print(f"[INVALID] {pub_id} | {title[:50]}")
            print(f"  Current: {link_pub}")

            # Coba perbaiki: prioritas 1 = pdf_url (jika valid), 2 = bangun dari pattern
            new_url = None
            if pdf_url and check_url(pdf_url):
                new_url = pdf_url
                source = "pdf_url"
            else:
                built = build_official_url(pub_id, title, release_date or "")
                if check_url(built):
                    new_url = built
                    source = "built pattern"
                else:
                    source = "GAGAL diperbaiki"

            if new_url:
                cur.execute("""
                    UPDATE publications
                    SET link_publikasi = %s, updated_at = NOW()
                    WHERE publication_id = %s
                """, (new_url, pub_id))
                conn.commit()
                fixed += 1
                print(f"  -> DIPERBAIKI ({source}): {new_url}")
            else:
                print(f"  -> TIDAK DAPAT DIPERBAIKI")

        print(f"  Status: {status}")
        print()

    conn.close()
    print(f"=== HASIL ===")
    print(f"  Valid awal: {valid}")
    print(f"  Invalid awal: {invalid}")
    print(f"  Berhasil diperbaiki: {fixed}")

if __name__ == "__main__":
    main()