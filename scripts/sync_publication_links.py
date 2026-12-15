"""
Sinkronisasi link detail publikasi dari BPS Web API ke tabel `publications`.

Mengambil daftar publikasi dari webapi.bps.go.id dengan jeda yang cukup panjang
untuk menghindari rate limit (HTTP 429), kemudian mencocokkan judul publikasi
yang ada di database PostgreSQL dan menyimpannya ke kolom `link_publikasi`.

Jika ditemukan -> simpan link ke `link_publikasi`, set `needs_review = False`.
Jika tidak ditemukan -> set `needs_review = True` sebagai flag untuk dicek manual.

Contoh link yang dihasilkan:
https://demakkab.bps.go.id/id/publication/{pub_id}
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import re
import time
import psycopg2
import httpx
from typing import List, Dict, Any, Optional

from config.settings import settings

API_BASE = getattr(settings, "BPS_API_BASE_URL", "https://webapi.bps.go.id/v1/api/").rstrip("/")
API_KEY = getattr(settings, "BPS_API_KEY", "b73ea5437eb23fb8309858b840029da2")
DOMAIN_ID = getattr(settings, "BPS_DOMAIN_ID", "3321")

HEADERS = {
    "User-Agent": "BPS-Demak-Command-Center/2.0 (Official API Client)",
    "Accept": "application/json",
}


def normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title).strip().lower()


def get_publications_without_link(conn) -> List[Dict[str, Any]]:
    cur = conn.cursor()
    cur.execute("""
        SELECT publication_id, title
        FROM publications
        WHERE (link_publikasi IS NULL OR link_publikasi = '')
          AND (needs_review IS NULL OR needs_review = FALSE)
        ORDER BY publication_id
    """)
    rows = cur.fetchall()
    cur.close()
    return [{"publication_id": r[0], "title": r[1]} for r in rows]


def update_link(conn, publication_id: str, link: Optional[str], needs_review: bool = False):
    cur = conn.cursor()
    cur.execute("""
        UPDATE publications
        SET link_publikasi = %s,
            needs_review = %s,
            updated_at = NOW()
        WHERE publication_id = %s
    """, (link, needs_review, publication_id))
    conn.commit()
    cur.close()


def fetch_api_page(client: httpx.Client, page: int) -> Dict[str, Any]:
    url = f"{API_BASE}/list/model/publication/domain/{DOMAIN_ID}/page/{page}/key/{API_KEY}/"
    max_retries = 5
    for attempt in range(max_retries):
        try:
            resp = client.get(url, timeout=30.0)
            if resp.status_code == 429:
                wait = min(30.0, 5.0 * (2 ** attempt))
                print(f"  [WARN] HTTP 429 halaman {page}, tunggu {wait:.0f}s (coba {attempt+1}/{max_retries})")
                time.sleep(wait)
                continue
            if resp.status_code != 200:
                return {"items": [], "total": 0, "page": page, "pages": 0}
            data = resp.json()
            if data.get("status") != "OK" or not data.get("data"):
                return {"items": [], "total": 0, "page": page, "pages": 0}
            meta = data["data"][0] if len(data["data"]) > 0 else {}
            raw_pubs = data["data"][1] if len(data["data"]) > 1 else []
            cleaned_items = []
            for pub in raw_pubs:
                pub_id = pub.get("pub_id")
                title = pub.get("title", "Publikasi BPS Demak")
                cleaned_items.append({
                    "publication_id": pub_id,
                    "title": title,
                    "detail_url": f"https://demakkab.bps.go.id/id/publication/{pub_id}",
                })
            return {
                "items": cleaned_items,
                "total": meta.get("total", len(cleaned_items)),
                "page": meta.get("page", page),
                "pages": meta.get("pages", 1),
            }
        except Exception as e:
            print(f"  [ERROR] Exception halaman {page}: {e}")
            time.sleep(2)
            continue
    return {"items": [], "total": 0, "page": page, "pages": 0}


def build_api_lookup(max_pages: int = 20) -> Dict[str, str]:
    """
    Ambil publikasi dari BPS Web API dan buat lookup:
    normalized_title -> detail_url
    """
    lookup: Dict[str, str] = {}
    client = httpx.Client(headers=HEADERS, timeout=30.0)

    try:
        for page in range(1, max_pages + 1):
            print(f"[INFO] Mengambil halaman API {page}/{max_pages}...")
            res = fetch_api_page(client, page)
            items = res.get("items", [])
            if not items:
                print(f"  [INFO] Tidak ada data halaman {page}, berhenti.")
                break
            for pub in items:
                title = pub.get("title", "")
                detail_url = pub.get("detail_url", "")
                if title and detail_url:
                    lookup[normalize_title(title)] = detail_url
            print(f"  [OK] Halaman {page}: {len(items)} publikasi (total lookup: {len(lookup)})")

            if page < res.get("pages", 1):
                time.sleep(0.5)

            if page >= res.get("pages", 1):
                break
    finally:
        client.close()

    return lookup


def main(max_pages: int = 20, dry_run: bool = False, limit: Optional[int] = None):
    conn = psycopg2.connect(
        host='10.133.21.24',
        port=5433,
        dbname='bps_rag3321',
        user='bpsdemak',
        password='demak3321',
        connect_timeout=10
    )

    local_pubs = get_publications_without_link(conn)
    if limit:
        local_pubs = local_pubs[:limit]

    total = len(local_pubs)
    print(f"[INFO] Ditemukan {total} publikasi lokal yang belum punya link_publikasi")
    if dry_run:
        print("[MODE] DRY RUN - tidak akan mengupdate database")

    print("[INFO] Mengambil data publikasi dari BPS Web API...")
    api_lookup = build_api_lookup(max_pages=max_pages)

    if not api_lookup:
        print("[ERROR] Gagal mengambil data dari BPS Web API, tidak dapat melanjutkan.")
        conn.close()
        return

    print(f"[INFO] API lookup siap dengan {len(api_lookup)} judul publikasi\n")

    success = 0
    failed = 0
    matched = 0

    for idx, pub in enumerate(local_pubs, 1):
        pub_id = pub["publication_id"]
        title = pub["title"]
        norm = normalize_title(title)

        print(f"\n[{idx}/{total}] {pub_id} | {title[:60]}...")

        link = api_lookup.get(norm)

        if link:
            matched += 1
            print(f"  [OK] Ditemukan di API: {link}")
            if not dry_run:
                try:
                    update_link(conn, pub_id, link, needs_review=False)
                    success += 1
                except Exception as e:
                    print(f"  [ERROR] Gagal update DB: {e}")
                    failed += 1
            else:
                success += 1
        else:
            print(f"  [FAIL] Tidak ditemukan di BPS Web API -> flag needs_review=TRUE")
            if not dry_run:
                try:
                    update_link(conn, pub_id, None, needs_review=True)
                    failed += 1
                except Exception as e:
                    print(f"  [ERROR] Gagal flag DB: {e}")
                    failed += 1
            else:
                failed += 1

        time.sleep(0.2)

    conn.close()

    print("\n" + "=" * 60)
    print(f"SELESAI. Dikecocokan: {matched}, Berhasil simpan: {success}, Gagal/flag: {failed}, Total: {total}")
    if dry_run:
        print("[MODE] Ini DRY RUN, database belum diupdate. Jalankan tanpa --dry-run untuk simpan.")


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    lim = None
    pages = 20
    for arg in sys.argv[1:]:
        if arg.startswith("--limit="):
            lim = int(arg.split("=", 1)[1])
        elif arg.startswith("--pages="):
            pages = int(arg.split("=", 1)[1])
    main(max_pages=pages, dry_run=dry, limit=lim)
