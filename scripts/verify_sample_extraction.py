"""
Dry-run verification script for real-world BPS Demak PDF table extraction quality.

Compares existing PostgreSQL `statistical_tables` rows ("Before") against fresh
in-memory extraction via `BPSTableExtractor` ("After") on target publication pages.
Runs strictly in dry-run mode by default (never mutates PostgreSQL unless `--apply`
is explicitly passed).
"""
import argparse
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx
from loguru import logger

from config.database import get_db_cursor
from config.settings import settings
from modules.extraction.table_extractor import BPSTableExtractor

DEFAULT_DOC_PAGES: Dict[str, List[int]] = {
    "2026-09-30_statistik_gender_kabupaten_demak_2025": [24],
    "2026-09-28_kecamatan_dempet_dalam_angka_2026": [64, 66],
}

SAMPLE_CACHE_DIR = settings.DEMAK_DATA_DIR / "verify_samples"
WATERMARK_FRAGMENTS = ("demakkab", "bps.go.id", "kabupaten.bps")


def parse_pages_arg(pages_raw: Optional[str]) -> Optional[List[int]]:
    """Parses a comma-separated list of 1-based page numbers."""
    if not pages_raw:
        return None
    pages: List[int] = []
    for part in pages_raw.split(","):
        part = part.strip()
        if not part:
            continue
        val = int(part)
        if val < 1:
            raise ValueError(f"Page numbers must be >= 1, got {val}")
        pages.append(val)
    return pages or None


def _is_valid_pdf_file(path: Path) -> bool:
    """Checks that a file exists, is non-empty, and starts with a %PDF header."""
    if not path.is_file() or path.stat().st_size < 1024:
        return False
    try:
        with open(path, "rb") as f:
            return b"%PDF" in f.read(16)
    except OSError:
        return False


def _download_pdf_to_path(url: str, dest: Path) -> bool:
    """Downloads URL via httpx and validates the %PDF header before keeping the file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(".pdf.tmp")
    headers = {
        "User-Agent": getattr(settings, "USER_AGENT", "BPS-Demak-Verifier/1.0"),
        "Accept": "application/pdf,*/*",
    }
    try:
        with httpx.Client(headers=headers, timeout=90.0, follow_redirects=True) as client:
            with client.stream("GET", url) as resp:
                if resp.status_code != 200:
                    logger.warning(f"HTTP {resp.status_code} downloading {url}")
                    return False
                with open(tmp_path, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=32768):
                        f.write(chunk)
        if _is_valid_pdf_file(tmp_path):
            tmp_path.replace(dest)
            return True
        logger.warning(f"Downloaded content from {url} is not a valid %PDF file.")
        tmp_path.unlink(missing_ok=True)
        return False
    except Exception as exc:
        logger.warning(f"Download failed from {url}: {exc}")
        tmp_path.unlink(missing_ok=True)
        return False


def _redact_api_key(msg: Any, api_key: str) -> str:
    """Scrubs secret BPS API key from logged error messages."""
    text = str(msg)
    if api_key:
        text = text.replace(api_key, "***")
    return text


def _sanitize_json_value(obj: Any) -> Any:
    """Recursively converts NaN/Inf floats (and numpy scalar equivalents) to None for strict JSON."""
    if obj is None or isinstance(obj, (bool, str, int)):
        return obj
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _sanitize_json_value(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json_value(v) for v in obj]
    if hasattr(obj, "item"):
        return _sanitize_json_value(obj.item())
    return obj


def _lookup_bps_api_pdf_url(title: str, pdf_url: Optional[str]) -> Optional[str]:
    """Resolves a direct PDF download URL via the official BPS Web API."""
    base = getattr(settings, "BPS_API_BASE_URL", "https://webapi.bps.go.id/v1/api/").rstrip("/")
    domain = getattr(settings, "BPS_DOMAIN_ID", "3321")
    api_key = getattr(settings, "BPS_API_KEY", "")
    if not api_key:
        return None

    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        # 1. Try extracting 24-hex publication hash from HTML URL if available
        if pdf_url:
            match = re.search(r"/([0-9a-f]{24})/", pdf_url, re.IGNORECASE)
            if match:
                bps_pub_id = match.group(1)
                view_url = f"{base}/view/model/publication/domain/{domain}/id/{bps_pub_id}/key/{api_key}/"
                try:
                    resp = client.get(view_url)
                    if resp.status_code == 200:
                        payload = resp.json()
                        resolved = (payload.get("data") or {}).get("pdf")
                        if resolved:
                            return resolved
                except Exception as exc:
                    logger.debug(f"BPS Web API view lookup failed for {bps_pub_id}: {_redact_api_key(exc, api_key)}")

        # 2. Fallback: search publication list by title keyword
        if title:
            search_url = (
                f"{base}/list/model/publication/domain/{domain}"
                f"/keyword/{quote(title)}/key/{api_key}/"
            )
            try:
                resp = client.get(search_url)
                if resp.status_code == 200:
                    payload = resp.json()
                    data = payload.get("data") or []
                    items = data[1] if len(data) > 1 and isinstance(data[1], list) else []
                    title_norm = title.strip().lower()
                    for item in items:
                        if str(item.get("title", "")).strip().lower() == title_norm and item.get("pdf"):
                            return item["pdf"]
                    if items and items[0].get("pdf"):
                        return items[0]["pdf"]
            except Exception as exc:
                logger.debug(f"BPS Web API keyword search failed for '{title}': {_redact_api_key(exc, api_key)}")

    return None


def resolve_sample_pdf(
    doc_id: str,
    title: str,
    local_file_path: Optional[str],
    pdf_url: Optional[str],
) -> Tuple[Optional[Path], str]:
    """
    Returns (local_pdf_path, source_description).
    Uses local_file_path if present, else cached sample or downloads into verify_samples/.
    """
    if local_file_path:
        candidate = Path(local_file_path)
        if _is_valid_pdf_file(candidate):
            return candidate, f"local_file_path ({candidate})"

    cached_path = SAMPLE_CACHE_DIR / f"{doc_id}.pdf"
    if _is_valid_pdf_file(cached_path):
        return cached_path, f"cached sample ({cached_path})"

    # Try direct pdf_url if it is not obviously an HTML landing page
    if pdf_url and not pdf_url.lower().endswith(".html"):
        logger.info(f"[{doc_id}] Attempting direct download from pdf_url...")
        if _download_pdf_to_path(pdf_url, cached_path):
            return cached_path, f"downloaded from pdf_url -> {cached_path}"

    # Resolve official direct PDF stream via BPS Web API
    logger.info(f"[{doc_id}] Looking up official PDF stream via BPS Web API...")
    api_pdf_url = _lookup_bps_api_pdf_url(title=title, pdf_url=pdf_url)
    if api_pdf_url and _download_pdf_to_path(api_pdf_url, cached_path):
        return cached_path, f"downloaded via BPS Web API -> {cached_path}"

    return None, "PDF not available locally and download/API lookup failed"


def _format_cell_preview(value: Any) -> str:
    """Formats either a raw scalar or StatisticalCell dict for concise console comparison."""
    if isinstance(value, dict) and "raw" in value:
        raw = value.get("raw", "")
        status = value.get("status", "")
        val = value.get("value")
        return f"{raw} [{status}:{val}]"
    return str(value)


def _contains_watermark(text: str) -> bool:
    low = text.lower()
    return any(frag in low for frag in WATERMARK_FRAGMENTS)


def _print_table_block(label: str, tables: List[Dict[str, Any]], max_rows: int = 10) -> None:
    """Prints structured comparison details for either Before (DB) or After (extractor)."""
    print(f"\n--- {label} ({len(tables)} table(s)) ---")
    if not tables:
        print("  (none)")
        return

    for idx, tbl in enumerate(tables, 1):
        title = tbl.get("table_title") or tbl.get("judul_tabel") or ""
        tid = tbl.get("table_id") or tbl.get("tabel_id") or f"t{idx}"
        hal = tbl.get("halaman")
        cols = tbl.get("kolom") or []
        records = tbl.get("records") or []
        print(f"  [{idx}] id={tid} | page={hal} | title={title!r}")
        if tbl.get("satuan"):
            print(f"      satuan={tbl.get('satuan')!r} | sumber={tbl.get('sumber')!r}")
        print(f"      kolom ({len(cols)}): {cols}")
        print(f"      rows: {len(records)}")

        # Watermark check across title, columns, and records
        wm_hits: List[str] = []
        if _contains_watermark(str(title)):
            wm_hits.append(f"title:{title!r}")
        for col in cols:
            if _contains_watermark(str(col)):
                wm_hits.append(f"col:{col!r}")
        for r_idx, rec in enumerate(records):
            if _contains_watermark(json.dumps(rec, ensure_ascii=False)):
                wm_hits.append(f"row[{r_idx}]")
                break
        print(f"      watermark_leaks: {wm_hits if wm_hits else 'NONE'}")

        for r_idx, rec in enumerate(records[:max_rows], 1):
            compact = {k: _format_cell_preview(v) for k, v in rec.items()}
            print(f"        row {r_idx}: {json.dumps(compact, ensure_ascii=False)}")
        if len(records) > max_rows:
            print(f"        ... ({len(records) - max_rows} more rows)")


def _apply_extracted_updates(doc_id: str, extracted_tables: List[Dict[str, Any]]) -> int:
    """
    Updates existing matching `statistical_tables` rows in PostgreSQL when --apply is set.
    Never drops, truncates, or deletes existing database rows.
    """
    updated = 0
    with get_db_cursor(commit=True) as cur:
        for tbl in extracted_tables:
            page_num = tbl["halaman"]
            tabel_id = tbl["tabel_id"]
            full_table_id = f"{doc_id}_{tabel_id}"
            clean_kolom = _sanitize_json_value(tbl["kolom"])
            clean_records = _sanitize_json_value(tbl["records"])
            cur.execute(
                """
                UPDATE statistical_tables
                SET table_title = %s,
                    satuan = %s,
                    sumber = %s,
                    catatan = %s,
                    kolom = %s::jsonb,
                    records = %s::jsonb
                WHERE doc_id = %s AND table_id = %s AND halaman = %s
                """,
                (
                    tbl["judul_tabel"],
                    tbl.get("satuan", "N/A"),
                    tbl.get("sumber", "BPS Kabupaten Demak"),
                    tbl.get("catatan", ""),
                    json.dumps(clean_kolom, ensure_ascii=False, allow_nan=False),
                    json.dumps(clean_records, ensure_ascii=False, allow_nan=False),
                    doc_id,
                    full_table_id,
                    page_num,
                ),
            )
            if cur.rowcount == 0:
                logger.warning(
                    f"No matching statistical_tables row found for table_id={full_table_id} (doc_id={doc_id}, page={page_num})"
                )
            updated += cur.rowcount
    return updated


def verify_publication(
    doc_id: str,
    target_pages: Optional[List[int]],
    extractor: BPSTableExtractor,
    apply_changes: bool = False,
) -> Dict[str, Any]:
    """Queries DB Before state, resolves PDF, extracts After state, and prints comparison."""
    print("=" * 88)
    print(f"PUBLICATION: {doc_id}")
    print(f"MODE: {'APPLY (WRITE)' if apply_changes else 'DRY-RUN (READ-ONLY)'}")
    print(f"TARGET PAGES: {target_pages if target_pages else 'ALL'}")

    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT publication_id, title, local_file_path, pdf_url FROM publications WHERE publication_id = %s",
            (doc_id,),
        )
        pub_row = cur.fetchone()
        if not pub_row:
            print(f"[ERROR] Publication '{doc_id}' not found in PostgreSQL `publications` table.")
            return {"doc_id": doc_id, "status": "not_found", "before": [], "after": []}

        _, title, local_file_path, pdf_url = pub_row
        print(f"TITLE: {title}")

        if target_pages:
            cur.execute(
                """
                SELECT table_id, table_title, halaman, kolom, records
                FROM statistical_tables
                WHERE doc_id = %s AND halaman = ANY(%s)
                ORDER BY halaman, table_id
                """,
                (doc_id, target_pages),
            )
        else:
            cur.execute(
                """
                SELECT table_id, table_title, halaman, kolom, records
                FROM statistical_tables
                WHERE doc_id = %s
                ORDER BY halaman, table_id
                """,
                (doc_id,),
            )
        db_rows = cur.fetchall()

    before_tables = [
        {
            "table_id": row[0],
            "table_title": row[1],
            "halaman": row[2],
            "kolom": row[3] if isinstance(row[3], list) else json.loads(row[3] or "[]"),
            "records": row[4] if isinstance(row[4], list) else json.loads(row[4] or "[]"),
        }
        for row in db_rows
    ]

    pdf_path, pdf_source = resolve_sample_pdf(
        doc_id=doc_id,
        title=title,
        local_file_path=local_file_path,
        pdf_url=pdf_url,
    )
    print(f"PDF SOURCE: {pdf_source}")
    if not pdf_path:
        _print_table_block("BEFORE (PostgreSQL statistical_tables)", before_tables)
        print("\n[ERROR] Could not obtain sample PDF; skipping extraction.")
        return {"doc_id": doc_id, "status": "pdf_unavailable", "before": before_tables, "after": []}

    extracted_tables = extractor.extract_tables_from_pdf(
        pdf_path,
        pages_to_extract=target_pages,
    )

    _print_table_block("BEFORE (PostgreSQL statistical_tables)", before_tables)
    _print_table_block("AFTER (BPSTableExtractor live output)", extracted_tables)

    if not extracted_tables:
        has_fitz = importlib.util.find_spec("fitz") is not None
        has_ocr = importlib.util.find_spec("rapidocr_onnxruntime") is not None
        if not has_fitz or not has_ocr:
            print(
                "\n[INFO] 0 digital tables extracted on target page(s). If this PDF page is "
                "scanned or vector-flattened, OCR fallback requires `fitz` (PyMuPDF) and "
                f"`rapidocr_onnxruntime` (local status: fitz={has_fitz}, rapidocr={has_ocr})."
            )
        else:
            print("\n[INFO] 0 digital tables extracted on target page(s).")

    if apply_changes and extracted_tables:
        updated_count = _apply_extracted_updates(doc_id, extracted_tables)
        print(f"\n[APPLY] Updated {updated_count} row(s) in PostgreSQL `statistical_tables`.")

    return {
        "doc_id": doc_id,
        "status": "ok",
        "before": before_tables,
        "after": extracted_tables,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify BPS PDF table extraction quality against existing PostgreSQL rows (dry-run by default)."
    )
    parser.add_argument(
        "--doc-id",
        action="append",
        dest="doc_ids",
        help="Publication ID to verify (repeatable). Defaults to the 2 reported sample publications.",
    )
    parser.add_argument(
        "--pages",
        type=str,
        default=None,
        help="Comma-separated 1-based page numbers to extract (overrides per-doc defaults).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Persist re-extracted rows back to matching PostgreSQL statistical_tables rows (default: dry-run).",
    )
    args = parser.parse_args(argv)

    # Configure concise stderr logging for extractor diagnostics
    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    doc_ids = args.doc_ids or list(DEFAULT_DOC_PAGES.keys())
    explicit_pages = parse_pages_arg(args.pages)

    extractor = BPSTableExtractor()
    for doc_id in doc_ids:
        target_pages = explicit_pages if explicit_pages is not None else DEFAULT_DOC_PAGES.get(doc_id)
        verify_publication(
            doc_id=doc_id,
            target_pages=target_pages,
            extractor=extractor,
            apply_changes=args.apply,
        )

    print("=" * 88)
    print("Verification complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
