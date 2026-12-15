#!/usr/bin/env python3
import psycopg2
import re
import httpx
import time
import argparse
import sys
from datetime import datetime

DB_CONFIG = {
    "host": "10.133.21.24",
    "port": 5433,
    "dbname": "bps_rag3321",
    "user": "bpsdemak",
    "password": "demak3321",
    "connect_timeout": 10,
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/html,application/xhtml+xml",
}

def slugify(title: str) -> str:
    s = title.lower()
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"\s+", "-", s.strip())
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

def check_url_http(url: str) -> tuple:
    if not url:
        return False, 0, ""
    try:
        with httpx.Client(headers=HEADERS, timeout=10.0, follow_redirects=True) as client:
            resp = client.head(url)
            return resp.status_code == 200, resp.status_code, str(resp.url)
    except Exception:
        try:
            with httpx.Client(headers=HEADERS, timeout=10.0, follow_redirects=True) as client:
                resp = client.get(url)
                return resp.status_code == 200, resp.status_code, str(resp.url)
        except Exception:
            return False, 0, ""


def sync_from_bps_api(cur) -> int:
    print("\n=== LAYER 1: Sync dari BPS Web API ===")
    print("  Placeholder - memerlukan API key valid")
    print("  Lewati ke pattern generation...")
    return 0

def generate_pattern_links(cur) -> int:
    print("\n=== LAYER 2: Generate Pattern URL ===")
    cur.execute("""
        SELECT publication_id, title, release_date, link_publikasi, link_source
        FROM publications
        ORDER BY publication_id
    """)
    rows = cur.fetchall()

    updated = 0
    skipped = 0

    for pub_id, title, release_date, current_link, current_source in rows:
        pattern_url = build_pattern_url(pub_id, title, release_date or "")

        if current_link == pattern_url and current_source in ('pattern', 'api'):
            skipped += 1
            continue

        cur.execute("""
            UPDATE publications
            SET link_publikasi = %s,
                link_source = CASE 
                    WHEN link_source = 'api' THEN 'api'
                    ELSE 'pattern'
                END,
                link_status = 'unknown',
                link_last_checked = NOW(),
                updated_at = NOW()
            WHERE publication_id = %s
        """, (pattern_url, pub_id))
        updated += 1

        if updated % 100 == 0:
            print(f"  Generated {updated}...")

    print(f"  Total diupdate: {updated}, Skip (sama): {skipped}")
    return updated

def validate_links(cur, sample_size: int = 50, full: bool = False) -> dict:
    print("\n=== LAYER 3: Validasi HTTP ===")
    
    if full:
        cur.execute("""
            SELECT publication_id, link_publikasi
            FROM publications
            WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''
            ORDER BY link_last_checked ASC NULLS FIRST
        """)
    else:
        cur.execute("""
            SELECT publication_id, link_publikasi
            FROM publications
            WHERE link_publikasi IS NOT NULL AND link_publikasi <> ''
            ORDER BY link_last_checked ASC NULLS FIRST
            LIMIT %s
        """, (sample_size,))
    
    rows = cur.fetchall()
    print(f"  Memvalidasi {len(rows)} link...")

    results = {'valid': 0, 'invalid': 0, 'errors': 0, 'fixed': 0}

    for pub_id, link in rows:
        is_valid, status_code, final_url = check_url_http(link)
        now = datetime.now()
        
        if is_valid:
            cur.execute("""
                UPDATE publications
                SET link_status = 'valid',
                    link_last_checked = %s,
                    link_verified_at = %s,
                    updated_at = %s
                WHERE publication_id = %s
            """, (now, now, now, pub_id))
            results['valid'] += 1
        else:
            cur.execute("SELECT title, release_date FROM publications WHERE publication_id = %s", (pub_id,))
            row = cur.fetchone()
            if row:
                title, release_date = row
                pattern_url = build_pattern_url(pub_id, title, release_date or "")
                is_valid2, _, _ = check_url_http(pattern_url)
                
                if is_valid2:
                    cur.execute("""
                        UPDATE publications
                        SET link_publikasi = %s,
                            link_source = 'pattern',
                            link_status = 'valid',
                            link_last_checked = %s,
                            link_verified_at = %s,
                            updated_at = %s
                        WHERE publication_id = %s
                    """, (pattern_url, now, now, now, pub_id))
                    results['fixed'] += 1
                else:
                    cur.execute("""
                        UPDATE publications
                        SET link_status = 'invalid',
                            link_last_checked = %s,
                            updated_at = %s
                        WHERE publication_id = %s
                    """, (now, now, pub_id))
                    results['invalid'] += 1
            else:
                results['errors'] += 1
        
        time.sleep(0.1)

    print(f"  Valid: {results['valid']}, Invalid: {results['invalid']}, Fixed: {results['fixed']}, Errors: {results['errors']}")
    return results

def print_summary(cur):
    cur.execute("""
        SELECT 
            COUNT(*) as total,
            COUNT(link_publikasi) as with_link,
            COUNT(CASE WHEN link_source = 'api' THEN 1 END) as from_api,
            COUNT(CASE WHEN link_source = 'pattern' THEN 1 END) as from_pattern,
            COUNT(CASE WHEN link_status = 'valid' THEN 1 END) as valid,
            COUNT(CASE WHEN link_status = 'invalid' THEN 1 END) as invalid,
            COUNT(CASE WHEN link_status = 'unknown' THEN 1 END) as unknown
        FROM publications
    """)
    row = cur.fetchone()
    print(f"\n=== RINGKASAN ===")
    print(f"  Total publikasi: {row[0]}")
    print(f"  Punya link: {row[1]}")
    print(f"  Sumber API: {row[2]}")
    print(f"  Sumber Pattern: {row[3]}")
    print(f"  Status Valid: {row[4]}")
    print(f"  Status Invalid: {row[5]}")
    print(f"  Status Unknown: {row[6]}")

def main():
    parser = argparse.ArgumentParser(description='Maintain official BPS publication links')
    parser.add_argument('--full', action='store_true', help='Validasi semua link (bukan sample)')
    parser.add_argument('--validate-only', action='store_true', help='Hanya validasi, tidak generate')
    parser.add_argument('--sample-size', type=int, default=50, help='Jumlah sample untuk validasi (default: 50)')
    parser.add_argument('--skip-api', action='store_true', help='Skip BPS API sync')
    parser.add_argument('--no-validate', action='store_true', help='Skip HTTP validation entirely')
    args = parser.parse_args()

    print("=" * 60)
    print("BPS DEMAK - OFFICIAL LINK MAINTENANCE")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    try:
        if not args.validate_only:
            if not args.skip_api:
                sync_from_bps_api(cur)
            generate_pattern_links(cur)
            conn.commit()

        if not args.no_validate:
            validate_links(cur, sample_size=args.sample_size, full=args.full)
            conn.commit()

        print_summary(cur)

    except Exception as e:
        conn.rollback()
        print(f"ERROR: {e}")
        raise
    finally:
        cur.close()
        conn.close()

    print(f"\nFinished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()