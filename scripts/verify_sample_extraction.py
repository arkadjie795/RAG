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

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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


def parse_target_arg(target_raw: str) -> Tuple[str, Optional[List[int]]]:
    """Parses '<doc_id>:<p1,p2>' (or '<doc_id>') into (doc_id, pages)."""
    if not target_raw or not target_raw.strip():
        raise ValueError("Empty --target value")
    raw = target_raw.strip()
    if ":" in raw:
        doc_part, pages_part = raw.rsplit(":", 1)
        doc_id = doc_part.strip()
        pages = parse_pages_arg(pages_part)
    else:
        doc_id = raw
        pages = None
    if not doc_id:
        raise ValueError(f"Missing doc_id in --target value: {target_raw!r}")
    return doc_id, pages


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
        raw_str = str(local_file_path).strip()
        raw_candidate = Path(raw_str)
        candidates = [raw_candidate, PROJECT_ROOT / raw_candidate]
        norm = raw_str.replace("\\", "/")
        lower = norm.lower()
        if "/data_publikasi/" in lower:
            idx = lower.rfind("/data_publikasi/") + len("/data_publikasi/")
            sub = norm[idx:].lstrip("/")
            if sub and ".." not in sub.split("/"):
                candidates.append(settings.DATA_DIR / sub)
        for candidate in candidates:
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


def _strip_null_bytes(obj: Any) -> Any:
    """Recursively strips NUL bytes from strings so PostgreSQL text/JSONB inserts never fail."""
    if isinstance(obj, str):
        return obj.replace("\x00", "")
    if isinstance(obj, dict):
        return {_strip_null_bytes(k): _strip_null_bytes(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strip_null_bytes(v) for v in obj]
    return obj


def _extract_table_number(table_title: str) -> str:
    """Extracts dotted table number (e.g. '2.9' or '4.2.2') from a table caption."""
    m = re.match(r"^(?:tabel|table)\s+(\d+(?:\.\d+)*)\b", (table_title or "").strip(), re.IGNORECASE)
    return m.group(1) if m else ""


def _extract_year_hint(table_title: str, doc_title: str, release_date: Optional[str]) -> str:
    """Derives a 4-digit statistical year hint from table title, document title, or release_date."""
    for text in (table_title or "", doc_title or ""):
        years = re.findall(r"\b(19\d{2}|20\d{2})\b", text)
        if years:
            return years[-1]
    if release_date:
        m = re.match(r"^(\d{4})", str(release_date).strip())
        if m:
            return m.group(1)
    return ""


def _extract_kecamatan_hint(doc_title: str, table_title: str) -> str:
    """Infers Kecamatan scope from publication/table title, defaulting to Kabupaten Demak."""
    for text in (doc_title or "", table_title or ""):
        m = re.search(r"\bKecamatan\s+([A-Za-z]+)\b", text)
        if m:
            return f"Kecamatan {m.group(1)}"
    return "Kabupaten Demak"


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
            clean_kolom = _strip_null_bytes(_sanitize_json_value(tbl["kolom"]))
            clean_records = _strip_null_bytes(_sanitize_json_value(tbl["records"]))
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
                    _strip_null_bytes(tbl["judul_tabel"]),
                    _strip_null_bytes(tbl.get("satuan", "N/A")),
                    _strip_null_bytes(tbl.get("sumber", "BPS Kabupaten Demak")),
                    _strip_null_bytes(tbl.get("catatan", "")),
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


def _apply_full_publication_tables(
    doc_id: str,
    doc_title: str,
    release_date: Optional[str],
    extracted_tables: List[Dict[str, Any]],
) -> int:
    """
    Non-destructively upserts full-document extracted tables into `statistical_tables`
    when `--reextract-doc` is combined with `--apply`.
    Never executes DROP, TRUNCATE, or DELETE.
    """
    if not extracted_tables:
        return 0

    upserted = 0
    clean_doc_title = _strip_null_bytes(doc_title or doc_id)
    upsert_sql = """
        INSERT INTO statistical_tables (
            table_id, doc_id, doc_title, table_number, table_title,
            halaman, kecamatan, tahun, satuan, sumber, catatan, kolom, records, source_type
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, 'pdf_extraction')
        ON CONFLICT (table_id) DO UPDATE SET
            doc_title = COALESCE(NULLIF(EXCLUDED.doc_title, ''), statistical_tables.doc_title),
            table_number = COALESCE(NULLIF(EXCLUDED.table_number, ''), statistical_tables.table_number),
            table_title = EXCLUDED.table_title,
            halaman = EXCLUDED.halaman,
            kecamatan = COALESCE(NULLIF(statistical_tables.kecamatan, ''), EXCLUDED.kecamatan),
            tahun = COALESCE(NULLIF(statistical_tables.tahun, ''), EXCLUDED.tahun),
            satuan = EXCLUDED.satuan,
            sumber = EXCLUDED.sumber,
            catatan = EXCLUDED.catatan,
            kolom = EXCLUDED.kolom,
            records = EXCLUDED.records,
            source_type = 'pdf_extraction'
    """
    with get_db_cursor(commit=True) as cur:
        for tbl in extracted_tables:
            page_num = int(tbl["halaman"])
            tabel_id = tbl["tabel_id"]
            full_table_id = f"{doc_id}_{tabel_id}"
            table_title = _strip_null_bytes(tbl["judul_tabel"])
            table_number = _extract_table_number(table_title)
            tahun = _extract_year_hint(table_title, clean_doc_title, release_date)
            kecamatan = _extract_kecamatan_hint(clean_doc_title, table_title)
            clean_kolom = _strip_null_bytes(_sanitize_json_value(tbl["kolom"]))
            clean_records = _strip_null_bytes(_sanitize_json_value(tbl["records"]))

            cur.execute(
                upsert_sql,
                (
                    full_table_id,
                    doc_id,
                    clean_doc_title,
                    table_number,
                    table_title,
                    page_num,
                    kecamatan,
                    tahun,
                    _strip_null_bytes(tbl.get("satuan", "N/A")),
                    _strip_null_bytes(tbl.get("sumber", "BPS Kabupaten Demak")),
                    _strip_null_bytes(tbl.get("catatan", "")),
                    json.dumps(clean_kolom, ensure_ascii=False, allow_nan=False),
                    json.dumps(clean_records, ensure_ascii=False, allow_nan=False),
                ),
            )
            upserted += cur.rowcount
    return upserted


def verify_publication(
    doc_id: str,
    target_pages: Optional[List[int]],
    extractor: BPSTableExtractor,
    apply_changes: bool = False,
    full_upsert: bool = False,
) -> Dict[str, Any]:
    """Queries DB Before state, resolves PDF, extracts After state, and prints comparison."""
    print("=" * 88)
    print(f"PUBLICATION: {doc_id}")
    mode_label = "APPLY (UPSERT)" if (apply_changes and full_upsert) else ("APPLY (WRITE)" if apply_changes else "DRY-RUN (READ-ONLY)")
    print(f"MODE: {mode_label}")
    print(f"TARGET PAGES: {target_pages if target_pages else 'ALL'}")

    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT publication_id, title, local_file_path, pdf_url, release_date FROM publications WHERE publication_id = %s",
            (doc_id,),
        )
        pub_row = cur.fetchone()
        if not pub_row:
            print(f"[ERROR] Publication '{doc_id}' not found in PostgreSQL `publications` table.")
            return {"doc_id": doc_id, "status": "not_found", "before": [], "after": []}

        _, title, local_file_path, pdf_url, release_date = pub_row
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

    preview_rows = 3 if (full_upsert and len(extracted_tables) > 10) else 10
    _print_table_block("BEFORE (PostgreSQL statistical_tables)", before_tables, max_rows=preview_rows)
    _print_table_block("AFTER (BPSTableExtractor live output)", extracted_tables, max_rows=preview_rows)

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
        if full_upsert:
            upserted_count = _apply_full_publication_tables(
                doc_id=doc_id,
                doc_title=title or doc_id,
                release_date=release_date,
                extracted_tables=extracted_tables,
            )
            print(f"\n[APPLY] Upserted {upserted_count} row(s) in PostgreSQL `statistical_tables`.")
        else:
            updated_count = _apply_extracted_updates(doc_id, extracted_tables)
            print(f"\n[APPLY] Updated {updated_count} row(s) in PostgreSQL `statistical_tables`.")
    elif full_upsert and not apply_changes:
        print("\n[DRY-RUN] Re-extraction preview complete; pass --apply to upsert into `statistical_tables`.")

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
        help="Comma-separated 1-based page numbers to extract (overrides per-doc defaults for --doc-id).",
    )
    parser.add_argument(
        "--target",
        action="append",
        dest="targets",
        metavar="DOC_ID:PAGES",
        help="Repeatable '<doc_id>:<p1,p2>' target specification so multiple publications can each specify their own pages.",
    )
    parser.add_argument(
        "--reextract-doc",
        action="append",
        dest="reextract_docs",
        metavar="DOC_ID",
        help="Full-document table extraction for <doc_id> (dry-run by default; non-destructive upsert into statistical_tables only when --apply is also passed).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Persist re-extracted rows back to PostgreSQL statistical_tables (default: dry-run).",
    )
    args = parser.parse_args(argv)

    # Configure concise stderr logging for extractor diagnostics
    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    try:
        explicit_pages = parse_pages_arg(args.pages)
        parsed_targets = [parse_target_arg(t) for t in (args.targets or [])]
    except ValueError as exc:
        parser.error(str(exc))

    work_items: List[Tuple[str, Optional[List[int]], bool]] = []
    for doc_id, pages in parsed_targets:
        work_items.append((doc_id, pages, False))

    for doc_id in (args.doc_ids or []):
        target_pages = explicit_pages if explicit_pages is not None else DEFAULT_DOC_PAGES.get(doc_id)
        work_items.append((doc_id, target_pages, False))

    for doc_id in (args.reextract_docs or []):
        work_items.append((doc_id.strip(), None, True))

    if not work_items:
        work_items = [(doc_id, pages, False) for doc_id, pages in DEFAULT_DOC_PAGES.items()]

    extractor = BPSTableExtractor()
    for doc_id, target_pages, full_upsert in work_items:
        verify_publication(
            doc_id=doc_id,
            target_pages=target_pages,
            extractor=extractor,
            apply_changes=args.apply,
            full_upsert=full_upsert,
        )

    print("=" * 88)
    print("Verification complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
