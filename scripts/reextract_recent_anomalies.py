"""
Targeted Re-Extraction Script for Recent BPS Publications (Last 3 Years: 2024-2026).

Selects only recent publications with missing (0) or anomalously low statistical table counts
compared to peer publications, deduplicates by physical PDF file, enriches metadata via
the official BPS Web API (with rate-limit handling), and re-extracts using the latest
PDFExtractionPipeline (watermark filter + RapidOCR fallback).

Usage:
    python scripts/reextract_recent_anomalies.py --dry-run
    python scripts/reextract_recent_anomalies.py --execute
    python scripts/reextract_recent_anomalies.py --execute --limit 5
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pymupdf
from loguru import logger

from config.database import get_db_cursor
from config.settings import settings
from modules.ingestion.bps_api_client import BPSWebApiClient
from modules.storage.postgres_store import PostgresVectorStore

EXTRACTION_VERSION = "v2_ocr_watermark_api"
DEFAULT_YEARS = ("2024", "2025", "2026")


def _resolve_pdf_path(path_str: Optional[str]) -> Optional[Path]:
    """Resolves local_file_path across machines (relative or absolute)."""
    if not path_str:
        return None
    p = Path(path_str)
    if p.exists():
        return p
    norm = str(path_str).replace("\\", "/")
    marker = "data_publikasi/"
    if marker in norm:
        rel = norm.split(marker, 1)[1]
        cand = settings.DATA_DIR / rel
        if cand.exists():
            return cand
    return None


def _get_pdf_page_count(pdf_path: Path) -> int:
    try:
        with pymupdf.open(str(pdf_path)) as doc:
            return len(doc)
    except Exception:
        return -1


def _classify_anomaly(title: str, actual_tables: int, page_count: int) -> Optional[str]:
    """Returns anomaly reason string if publication is under-extracted, else None."""
    if page_count < 10:
        # Exclude 1-2 page synthetic sample PDFs or cover-only files
        return None

    t_low = (title or "").lower()
    if actual_tables == 0:
        return "zero_tables"
    if "kabupaten demak dalam angka" in t_low and actual_tables < 100:
        return f"kabupaten_low ({actual_tables} < 100)"
    if "kecamatan" in t_low and "dalam angka" in t_low and actual_tables < 50:
        return f"kecamatan_low ({actual_tables} < 50)"
    if page_count >= 30 and actual_tables <= 15:
        return f"thick_pdf_low ({actual_tables} <= 15 for {page_count} pages)"
    return None


def select_reextraction_targets(
    years: Tuple[str, ...] = DEFAULT_YEARS,
    skip_reextracted: bool = True,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Queries PostgreSQL for publications in `years` and selects unique physical PDFs
    whose best/canonical record has 0 or anomalously low table counts.
    """
    pg_store = PostgresVectorStore()
    pg_store.ensure_reextraction_schema()

    placeholders = ",".join(["%s"] * len(years))
    with get_db_cursor() as cur:
        cur.execute(
            f"""
            SELECT p.publication_id, p.title, p.release_date, p.category,
                   p.local_file_path, p.total_tables_extracted,
                   COUNT(DISTINCT s.table_id) AS actual_tables,
                   p.extraction_version, p.reextracted_at, p.needs_review
            FROM publications p
            LEFT JOIN statistical_tables s ON p.publication_id = s.doc_id
            WHERE SUBSTRING(COALESCE(p.release_date, '') FROM 1 FOR 4) IN ({placeholders})
            GROUP BY p.publication_id, p.title, p.release_date, p.category,
                     p.local_file_path, p.total_tables_extracted,
                     p.extraction_version, p.reextracted_at, p.needs_review
            ORDER BY p.release_date DESC, p.title ASC;
            """,
            years,
        )
        rows = cur.fetchall()

    # Group by physical PDF filename (to deduplicate 24-char API ID vs slug ID)
    by_pdf: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        pub_id, title, rel_date, cat, fpath, col_tbl, actual_tbl, ext_ver, reext_at, needs_rev = r
        resolved = _resolve_pdf_path(fpath)
        if not resolved:
            continue
        key = resolved.name.lower()
        # Normalize hash prefix differences (e.g., 3321_2026_09_9eeef4b8_slug.pdf vs 9eeef4b8..._slug.pdf)
        norm_title_yr = f"{(rel_date or '')[:4]}::{re.sub(r'[^a-z0-9]+', '_', (title or '').lower()).strip('_')}"
        by_pdf.setdefault(norm_title_yr, []).append({
            "publication_id": pub_id,
            "title": title,
            "release_date": rel_date,
            "category": cat or "Statistik Daerah",
            "pdf_path": resolved,
            "col_tables": col_tbl or 0,
            "actual_tables": actual_tbl or 0,
            "extraction_version": ext_ver,
            "reextracted_at": reext_at.isoformat() if reext_at else None,
            "needs_review": bool(needs_rev),
            "is_api_id": bool(re.match(r"^[a-f0-9]{24}$", pub_id or "")),
            "file_key": key,
        })

    targets: List[Dict[str, Any]] = []
    skipped_healthy_dups = 0
    skipped_already_reextracted = 0
    skipped_small_pdfs = 0

    for norm_key, group in by_pdf.items():
        # Pick the best representative: prefer highest actual_tables, then 24-char API ID
        group_sorted = sorted(
            group,
            key=lambda x: (x["actual_tables"], 1 if x["is_api_id"] else 0),
            reverse=True,
        )
        best = group_sorted[0]
        page_count = _get_pdf_page_count(best["pdf_path"])
        if page_count < 10:
            skipped_small_pdfs += 1
            continue

        reason = _classify_anomaly(best["title"], best["actual_tables"], page_count)
        if not reason:
            if len(group) > 1:
                skipped_healthy_dups += len(group) - 1
            continue

        if skip_reextracted and best["extraction_version"] == EXTRACTION_VERSION:
            skipped_already_reextracted += 1
            continue

        best["page_count"] = page_count
        best["reason"] = reason
        best["duplicate_ids"] = [g["publication_id"] for g in group if g["publication_id"] != best["publication_id"]]
        targets.append(best)

    # Sort newest year first, then lowest actual_tables first
    targets.sort(key=lambda x: (-(int((x["release_date"] or "0")[:4]) if (x["release_date"] or "")[:4].isdigit() else 0), x["actual_tables"], x["title"]))

    stats = {
        "total_db_rows_in_years": len(rows),
        "unique_publications_evaluated": len(by_pdf),
        "skipped_small_pdfs": skipped_small_pdfs,
        "skipped_healthy_duplicates": skipped_healthy_dups,
        "skipped_already_reextracted": skipped_already_reextracted,
        "selected_targets": len(targets),
    }
    return targets, stats


def _enrich_metadata_from_api(
    api_client: BPSWebApiClient,
    api_cache: Dict[str, Dict[str, Any]],
    target: Dict[str, Any],
) -> Dict[str, Any]:
    """Enriches target metadata from BPS Web API cache with polite rate limiting."""
    meta = {
        "publication_id": target["publication_id"],
        "title": target["title"],
        "release_date": target["release_date"] or "2026-01-01",
        "category": target["category"] or "Statistik Daerah",
        "region": "Kabupaten Demak",
    }
    api_match = api_cache.get(target["publication_id"])
    if not api_match:
        norm_t = re.sub(r"[^a-z0-9]+", " ", (target["title"] or "").lower()).strip()
        api_match = api_cache.get(norm_t)

    if api_match:
        meta["title"] = api_match.get("title") or meta["title"]
        meta["release_date"] = api_match.get("release_date") or meta["release_date"]
        meta["category"] = api_match.get("category") or meta["category"]
    return meta


def run_reextraction(
    targets: List[Dict[str, Any]],
    sync_api_meta: bool = True,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    """Executes safe, idempotent re-extraction on selected targets."""
    from main import BPSPipelineOrchestrator

    if limit is not None and limit > 0:
        targets = targets[:limit]

    orchestrator = BPSPipelineOrchestrator()
    pg_store = PostgresVectorStore()
    pg_store.ensure_reextraction_schema()

    api_cache: Dict[str, Dict[str, Any]] = {}
    if sync_api_meta:
        logger.info("[ReExtract] Fetching recent publication metadata from BPS Web API (with rate-limit backoff)...")
        try:
            api_client = BPSWebApiClient()
            if api_client.test_connection():
                for yr in DEFAULT_YEARS:
                    for page in range(1, 6):
                        res = api_client.fetch_publication_page(page=page, year=yr)
                        items = res.get("items", [])
                        if not items:
                            break
                        for it in items:
                            if it.get("publication_id"):
                                api_cache[it["publication_id"]] = it
                            norm_t = re.sub(r"[^a-z0-9]+", " ", (it.get("title") or "").lower()).strip()
                            if norm_t:
                                api_cache[norm_t] = it
                        time.sleep(0.35)
                        if page >= (res.get("pages") or 1):
                            break
                logger.info(f"[ReExtract] Cached {len(api_cache)} API metadata entries.")
            else:
                logger.warning("[ReExtract] BPS Web API unreachable; continuing with local DB metadata.")
        except Exception as api_err:
            logger.warning(f"[ReExtract] API metadata sync skipped due to error: {api_err}")

    with get_db_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM statistical_tables;")
        total_tables_before = cur.fetchone()[0]

    results: List[Dict[str, Any]] = []
    improved_count = 0
    still_zero_count = 0
    unchanged_count = 0
    error_count = 0

    for idx, t in enumerate(targets, 1):
        pub_id = t["publication_id"]
        pdf_path: Path = t["pdf_path"]
        before_tbl = t["actual_tables"]
        logger.info(
            f"[{idx}/{len(targets)}] Re-extracting [{pub_id}] '{t['title']}' "
            f"(pages={t['page_count']}, before_tables={before_tbl}, reason={t['reason']})"
        )

        start_t = time.time()
        entry: Dict[str, Any] = {
            "publication_id": pub_id,
            "title": t["title"],
            "release_date": t["release_date"],
            "page_count": t["page_count"],
            "pdf_file": pdf_path.name,
            "reason": t["reason"],
            "before_tables": before_tbl,
            "after_tables": before_tbl,
            "delta": 0,
            "status": "PENDING",
            "needs_review": False,
            "elapsed_seconds": 0.0,
            "error": None,
        }

        try:
            meta = _enrich_metadata_from_api(BPSWebApiClient(), api_cache, t) if api_cache else {
                "publication_id": pub_id,
                "title": t["title"],
                "release_date": t["release_date"] or "2026-01-01",
                "category": t["category"] or "Statistik Daerah",
                "region": "Kabupaten Demak",
            }
            res = orchestrator.process_single_pdf(
                pdf_path,
                metadata=meta,
                force_ocr_fallback=True,
                preserve_on_empty=True,
            )
            with get_db_cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM statistical_tables WHERE doc_id = %s;", (pub_id,))
                after_tbl = cur.fetchone()[0]

            needs_rev = after_tbl == 0
            pg_store.mark_publication_reextracted(
                publication_id=pub_id,
                extraction_version=EXTRACTION_VERSION,
                needs_review=needs_rev,
            )
            orchestrator.registry.mark_reextraction_metadata(
                publication_id=pub_id,
                extraction_version=EXTRACTION_VERSION,
                needs_review=needs_rev,
            )

            entry["after_tables"] = after_tbl
            entry["delta"] = after_tbl - before_tbl
            entry["needs_review"] = needs_rev
            entry["status"] = res.get("status", "SUCCESS")

            if after_tbl == 0:
                still_zero_count += 1
            elif after_tbl > before_tbl:
                improved_count += 1
            else:
                unchanged_count += 1

        except Exception as err:
            error_count += 1
            entry["status"] = "ERROR"
            entry["error"] = str(err)
            entry["needs_review"] = True
            logger.error(f"[{idx}/{len(targets)}] Error re-extracting {pub_id}: {err}")
            try:
                pg_store.mark_publication_reextracted(
                    publication_id=pub_id,
                    extraction_version=EXTRACTION_VERSION,
                    needs_review=True,
                )
            except Exception:
                pass

        entry["elapsed_seconds"] = round(time.time() - start_t, 2)
        results.append(entry)
        logger.info(
            f"  -> Done [{pub_id}]: before={entry['before_tables']} -> after={entry['after_tables']} "
            f"(delta={entry['delta']:+d}, status={entry['status']}, {entry['elapsed_seconds']}s)"
        )

    with get_db_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM statistical_tables;")
        total_tables_after = cur.fetchone()[0]

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "extraction_version": EXTRACTION_VERSION,
        "years": list(DEFAULT_YEARS),
        "processed_count": len(results),
        "improved_count": improved_count,
        "unchanged_count": unchanged_count,
        "still_zero_count": still_zero_count,
        "error_count": error_count,
        "total_tables_before_db": total_tables_before,
        "total_tables_after_db": total_tables_after,
        "net_table_gain": total_tables_after - total_tables_before,
        "items": results,
    }

    settings.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = settings.LOGS_DIR / f"reextract_recent_anomalies_{ts_tag}.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    report["report_path"] = str(report_path)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Targeted re-extraction for recent anomalous BPS PDFs (2024-2026).")
    parser.add_argument("--dry-run", action="store_true", help="List target publications without modifying data.")
    parser.add_argument("--execute", action="store_true", help="Execute re-extraction on selected targets.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of targets to process.")
    parser.add_argument("--force", action="store_true", help="Re-process even if already marked with current extraction_version.")
    parser.add_argument("--no-api-sync", action="store_true", help="Skip BPS Web API metadata refresh.")
    args = parser.parse_args()

    if not args.dry_run and not args.execute:
        args.dry_run = True

    targets, stats = select_reextraction_targets(
        years=DEFAULT_YEARS,
        skip_reextracted=not args.force,
    )

    print("\n" + "=" * 90)
    print("  TARGET SELEKSI RE-EKSTRAKSI PDF (3 TAHUN TERAKHIR: 2024-2026)")
    print("=" * 90)
    for k, v in stats.items():
        print(f"  {k:32s}: {v}")
    print("-" * 90)
    for i, t in enumerate(targets, 1):
        print(
            f"  {i:2d}. [{t['release_date']}] {t['publication_id'][:26]:26s} | "
            f"tbl={t['actual_tables']:3d} | hal={t['page_count']:3d} | "
            f"{t['reason']:34s} | {t['title'][:36]}"
        )
    print("=" * 90 + "\n")

    if args.dry_run and not args.execute:
        print("Mode --dry-run aktif. Tidak ada data yang diubah. Gunakan --execute untuk menjalankan.")
        return

    report = run_reextraction(
        targets,
        sync_api_meta=not args.no_api_sync,
        limit=args.limit,
    )

    print("\n" + "=" * 90)
    print("  LAPORAN HASIL RE-EKSTRAKSI")
    print("=" * 90)
    print(f"  Diproses              : {report['processed_count']} dokumen")
    print(f"  Bertambah tabelnya    : {report['improved_count']} dokumen")
    print(f"  Tetap / tidak berubah : {report['unchanged_count']} dokumen")
    print(f"  Masih 0 (needs_review): {report['still_zero_count']} dokumen")
    print(f"  Error                 : {report['error_count']} dokumen")
    print(f"  Total tabel DB sebelum: {report['total_tables_before_db']:,}")
    print(f"  Total tabel DB sesudah: {report['total_tables_after_db']:,} ({report['net_table_gain']:+d})")
    print(f"  Log JSON              : {report.get('report_path')}")
    print("=" * 90 + "\n")


if __name__ == "__main__":
    main()
