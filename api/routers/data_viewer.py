"""
Publication and Granular Statistical Data Explorer Router for BPS Demak.
Serves interactive data grid, search/filter per kecamatan, and Proof of Data drawer.
"""
import os
import io
import csv
import math
import hashlib
import re
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from loguru import logger
from api.routers.ingestion import check_ingestion_auth
from config.database import get_db_connection, get_db_cursor
from config.settings import settings

router = APIRouter(prefix="/api/data", tags=["Publication & Data Explorer"])


KECAMATAN_NAMES = [
    'Sayung', 'Karangtengah', 'Bonang', 'Wonosalam',
    'Dempet', 'Gajah', 'Karanganyar', 'Mijen', 'Wedung',
    'Guntur', 'Karangawen', 'Mranggen', 'Kebonagung'
]

def _clean_param(val: Any) -> Optional[str]:
    if val is None:
        return None
    if hasattr(val, "default"):
        val = val.default
        if val is None:
            return None
    s = str(val).strip()
    if s.lower() in ("", "none", "null", "undefined", "semua"):
        return None
    return s

def detect_daerah_from_title(title: str) -> str:
    if not title:
        return "Kabupaten Demak"
    t_lower = title.lower()
    for kec in KECAMATAN_NAMES:
        if kec.lower() in t_lower:
            return f"Kecamatan {kec}"
    if "kecamatan demak" in t_lower:
        return "Kecamatan Demak"
    return "Kabupaten Demak"

_WATERMARK_TOKENS = frozenset({
    "d i", "o g", "s p b", ". b a", "k k", "a m e", ". o", "g ."
})
_NIL_CELL_MARKERS = frozenset({"-", "–", "—", "...", "…", "na", "n/a"})
_NUMERIC_TOKEN_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)*%?$")
_MERGED_CELL_TOKEN_RE = _NUMERIC_TOKEN_RE
_PLACEHOLDER_COL_RE = re.compile(r"^kolom\s*\d+$", re.IGNORECASE)


def _iter_record_cells(records: Optional[List[Any]]):
    """Yields individual cell values from dict, list/tuple, or scalar record rows."""
    for row in records or []:
        if isinstance(row, dict):
            for val in row.values():
                yield val
        elif isinstance(row, (list, tuple)):
            for val in row:
                yield val
        else:
            yield row


def _is_real_statistical_number(val: Any) -> bool:
    """Returns True if val represents a genuine numeric value (including 0 and merged numbers)."""
    if val is None or isinstance(val, bool):
        return False
    if isinstance(val, int):
        return True
    if isinstance(val, float):
        return not (math.isnan(val) or math.isinf(val))
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return False
        if _NUMERIC_TOKEN_RE.match(s):
            return True
        parts = s.split()
        if len(parts) >= 2 and all(_NUMERIC_TOKEN_RE.match(p) or p.lower() in _NIL_CELL_MARKERS for p in parts):
            return any(_NUMERIC_TOKEN_RE.match(p) for p in parts)
    return False


def is_watermark_garbage_table(
    cols: Optional[List[Any]],
    records: Optional[List[Any]],
) -> bool:
    """
    Detects tables produced from BPS diagonal PDF watermark fragments ('d i', 'o g', 's p b', etc.)
    or tables dominated (>=60%) by 1-2 char non-numeric fragments with zero real statistical numbers.
    """
    col_list = list(cols or [])
    cells = list(_iter_record_cells(records))
    if not col_list and not cells:
        return False

    for val in col_list + cells:
        if val is None:
            continue
        norm = re.sub(r"\s+", " ", str(val).strip().lower())
        if norm in _WATERMARK_TOKENS:
            return True

    if any(_is_real_statistical_number(cell) for cell in cells):
        return False

    total_tokens = 0
    short_non_numeric = 0
    inspect_values = [
        c for c in col_list
        if c is not None and not _PLACEHOLDER_COL_RE.match(str(c).strip())
    ] + cells

    for val in inspect_values:
        if val is None or isinstance(val, bool):
            continue
        for tok in str(val).strip().split():
            if not tok or tok.lower() in _NIL_CELL_MARKERS:
                continue
            total_tokens += 1
            if not _NUMERIC_TOKEN_RE.match(tok) and 1 <= len(tok) <= 2:
                short_non_numeric += 1

    return total_tokens > 0 and (short_non_numeric / total_tokens) >= 0.60


def detect_merged_column_warning(records: Optional[List[Any]]) -> Optional[str]:
    """
    Returns a human-readable quality warning if any cell contains 3+ space-separated numbers
    (e.g. '18 18 0 0') or 2+ formatted Indonesian numbers (e.g. '26.572.352 1.007.436'),
    indicating merged columns from legacy PDF extraction.
    """
    for cell in _iter_record_cells(records):
        if not isinstance(cell, str):
            continue
        parts = cell.strip().split()
        if len(parts) < 2:
            continue
        if all(_MERGED_CELL_TOKEN_RE.match(p) or p.lower() in _NIL_CELL_MARKERS for p in parts):
            num_tokens = [p for p in parts if _MERGED_CELL_TOKEN_RE.match(p)]
            has_multi_sep_merged = len(num_tokens) >= 2 and any(
                "." in tok or "," in tok for tok in num_tokens
            )
            if len(num_tokens) >= 3 or has_multi_sep_merged:
                return (
                    "Terindikasi kolom tergabung dari ekstraksi PDF lama "
                    "(beberapa nilai angka berada dalam satu sel). "
                    "Gunakan tombol 'Lihat PDF Asli' untuk verifikasi."
                )
    return None


def _valid_table_sql(alias: str = "") -> str:
    """
    Single SQL predicate enforcing consistent valid statistical table filtering across all endpoints.
    Requires 'Tabel/Table <digit>' or clean statistical indicator prefix, and rejects generic
    'Tabel Statistik', TOC leader dots, preambles, and narrative fragments.
    """
    prefix = f"{alias.strip().rstrip('.')}." if alias and alias.strip() else ""
    col = f"{prefix}table_title"
    return (
        f"({col} IS NOT NULL "
        f"AND LENGTH(TRIM({col})) >= 5 "
        f"AND TRIM({col}) !~ '^[a-z]' "
        f"AND TRIM({col}) !~ '[\\-\\,\\/]$' "
        f"AND TRIM({col}) !~* '\\y(yaitu|sebagai|adalah|bahwa|sehingga|namun|dengan|untuk|yang)\\s*$' "
        f"AND {col} !~* '\\y(adalah|merupakan|yaitu|diartikan|didefinisikan)\\y' "
        f"AND {col} !~ '\\.{{3,}}' "
        f"AND TRIM({col}) !~* '^(assalamu|bupati|halaman|daftar|bab\\s+[ivxlcdm]+|kata\\s+pengantar|puji\\s+syukur|issn|undang-undang|gambar\\s+\\d+|tim\\s+penyusun|berakhlak)' "
        f"AND TRIM({col}) !~* '^\\d+\\.\\d+\\.?\\s*(latar|maksud|tujuan|metodologi|ruang\\s+lingkup|sistematika|kesimpulan|saran)' "
        f"AND {col} !~* '(badan pusat statistik|sistematika penulisan|tim penyusun|berakhlak)' "
        f"AND TRIM({col}) !~* '^tabel\\s+statistik$' "
        f"AND (TRIM({col}) ~* '^(tabel|table)\\s+\\d' "
        f"OR (TRIM({col}) ~* '^(jumlah|luas|banyaknya|persentase|produksi|populasi|rata-rata|distribusi|indikator|perkembangan|proyeksi)\\s+' "
        f"AND {col} !~* '[a-zA-Z]\\.\\s+[a-zA-Z]')))"
    )


def is_valid_statistical_table(
    title: str, 
    row_count: int = 1, 
    col_count: int = 1,
    cols: Optional[List[Any]] = None,
    records: Optional[List[Any]] = None
) -> bool:
    """
    Validates whether a table record is a real statistical table or a false-positive narrative/watermark fragment.
    Filters out prose sentences, headings, glossaries, TOC fragments, generic 'Tabel Statistik', and watermark tables.
    """
    if not title or len(title.strip()) < 5:
        return False
    s = title.strip()

    # 0. Reject generic 'Tabel Statistik' placeholder
    if re.match(r'^tabel\s+statistik$', s, re.IGNORECASE):
        return False

    # 1. Reject sentence fragments starting with lowercase
    if s[0].islower():
        return False

    # 2. Reject sentence fragments ending with trailing hyphen, comma, slash, or conjunction
    if re.search(r'[\-\,\/]$', s):
        return False
    if re.search(r'\b(yaitu|sebagai|adalah|bahwa|sehingga|namun|dengan|untuk|yang)\s*$', s, re.IGNORECASE):
        return False

    # 3. Reject glossary / concept definitions (e.g. "10. Tidak Punya Ijazah SD adalah jika...")
    if re.search(r'\b(adalah|merupakan|yaitu|diartikan|didefinisikan)\b', s, re.IGNORECASE):
        return False

    # 4. Reject Table of Contents dots in title (e.g. "Tabel 17. ... ...... 53")
    if re.search(r'\.{3,}', s):
        return False

    # 5. Reject document headings, preamble, and non-table metadata
    reject_patterns = [
        r'^(assalamu|bupati|halaman|daftar|bab\s+[ivxlcdm]+|kata\s+pengantar|puji\s+syukur|issn|undang-undang|gambar\s+\d+)',
        r'^\d+\.\d+\.?\s*(latar|maksud|tujuan|metodologi|ruang\s+lingkup|sistematika|kesimpulan|saran)',
        r'badan pusat statistik',
        r'sistematika penulisan',
        r'tim penyusun',
        r'berakhlak'
    ]
    for p in reject_patterns:
        if re.search(p, s, re.IGNORECASE):
            return False

    # 6. Reject Table of Contents (Daftar Tabel) parsed as table:
    # A Table of Contents contains leader dots like '......' in row cells
    if records:
        recs_str = json.dumps(records)
        if re.search(r'\.{3,}', recs_str):
            return False

    if cols:
        cols_str = " ".join(str(c) for c in cols).lower()
        if 'daftar_tabel' in cols_str:
            return False

    # 6b. Reject BPS diagonal watermark garbage tables
    if is_watermark_garbage_table(cols, records):
        return False

    # 7. Positive match: Standard official BPS table numbering (Tabel 1, Table 2.1, 3.15.)
    # Strictly requires 'Tabel' or 'Table' followed by a digit.
    if re.search(r'^(tabel|table)\s+\d', s, re.IGNORECASE):
        return True

    # Positive match 2: Clean statistical titles without sentence punctuation in middle
    if not re.search(r'[a-zA-Z]\.\s+[a-zA-Z]', s):
        if re.search(r'^(jumlah|luas|banyaknya|persentase|produksi|populasi|rata-rata|distribusi|indikator|perkembangan|proyeksi)\s+', s, re.IGNORECASE):
            return True

    return False


@router.get("/publications")
def get_publications_list(
    search: Optional[str] = Query(None, description="Pencarian judul atau ID publikasi"),
    kecamatan: Optional[str] = Query(None, description="Filter nama kecamatan"),
    tahun: Optional[str] = Query(None, description="Filter tahun rilis publikasi"),
    kategori: Optional[str] = Query(None, description="Filter kategori data"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Returns list of official BPS publications with metadata,
    file verification info (size, sha256 checksum, local path), and extracted table count.
    """
    try:
        limit_val = getattr(limit, "default", limit) if hasattr(limit, "default") else limit
        offset_val = getattr(offset, "default", offset) if hasattr(offset, "default") else offset
        if not isinstance(limit_val, int):
            limit_val = 50
        if not isinstance(offset_val, int):
            offset_val = 0

        clean_search = _clean_param(search)
        clean_kecamatan = _clean_param(kecamatan)
        clean_tahun = _clean_param(tahun)
        clean_kategori = _clean_param(kategori)

        with get_db_cursor() as cur:
            where_clauses = ["COALESCE(p.download_status, '') != 'API_SYNCED'"]
            params: List[Any] = []

            if clean_search:
                where_clauses.append("(p.title ILIKE %s OR p.publication_id ILIKE %s)")
                params.extend([f"%{clean_search}%", f"%{clean_search}%"])
            if clean_kecamatan:
                where_clauses.append("p.title ILIKE %s")
                params.append(f"%{clean_kecamatan}%")
            if clean_tahun:
                where_clauses.append("(p.release_date ILIKE %s OR p.title ILIKE %s)")
                params.extend([f"%{clean_tahun}%", f"%{clean_tahun}%"])
            if clean_kategori:
                where_clauses.append("p.category ILIKE %s")
                params.append(f"%{clean_kategori}%")

            where_sql = " AND ".join(where_clauses)

            valid_table_cond = _valid_table_sql()

            # CTE for deduplicated publications (unifies slug and hex duplicate rows)
            cte_sql = f"""
                WITH ranked_pubs AS (
                    SELECT 
                        p.publication_id, 
                        p.title, 
                        p.release_date, 
                        p.category, 
                        COALESCE(s.t_count, p.total_tables_extracted, 0) AS table_count, 
                        p.total_chunks_indexed,
                        p.local_file_path, 
                        p.file_size_bytes, 
                        p.checksum_sha256, 
                        p.download_status, 
                        p.extraction_status, 
                        p.pdf_url,
                        p.link_publikasi,
                        p.needs_review,
                        p.created_at,
                        ROW_NUMBER() OVER (
                            PARTITION BY LOWER(TRIM(p.title)), p.release_date 
                            ORDER BY 
                                CASE WHEN p.publication_id ~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}' THEN 0 ELSE 1 END,
                                COALESCE(s.t_count, p.total_tables_extracted, 0) DESC,
                                p.total_chunks_indexed DESC,
                                p.created_at DESC
                        ) as rn
                    FROM publications p
                    LEFT JOIN (
                        SELECT doc_id, COUNT(*) FILTER (WHERE {valid_table_cond}) AS t_count
                        FROM statistical_tables
                        GROUP BY doc_id
                    ) s ON p.publication_id = s.doc_id
                    WHERE {where_sql}
                )
            """

            # Total matching unique publications
            cur.execute(f"{cte_sql} SELECT COUNT(*) FROM ranked_pubs WHERE rn = 1", tuple(params))
            total = cur.fetchone()[0]

            # Overall total valid PDF tables across the database
            cur.execute(f"""
                SELECT COUNT(*) FROM statistical_tables
                WHERE {valid_table_cond}
                  AND COALESCE(source_type, 'pdf_extraction') = 'pdf_extraction';
            """)
            total_tables_overall = cur.fetchone()[0]

            # Query publications with table count from statistical_tables (using COALESCE)
            query = f"""
                {cte_sql}
                SELECT 
                    publication_id, 
                    title, 
                    release_date, 
                    category, 
                    table_count, 
                    total_chunks_indexed,
                    local_file_path, 
                    file_size_bytes, 
                    checksum_sha256, 
                    download_status, 
                    extraction_status, 
                    pdf_url,
                    link_publikasi,
                    needs_review,
                    created_at
                FROM ranked_pubs
                WHERE rn = 1
                ORDER BY release_date DESC NULLS LAST, created_at DESC NULLS LAST
                LIMIT %s OFFSET %s
            """
            cur.execute(query, tuple(params + [limit_val, offset_val]))
            rows = cur.fetchall()

            items = []
            for r in rows:
                daerah = detect_daerah_from_title(r[1])
                items.append({
                    "doc_id": r[0],
                    "publication_id": r[0],
                    "judul": r[1],
                    "tahun": r[2] or "-",
                    "kategori": r[3] or "Umum",
                    "daerah": daerah,
                    "total_tabel": r[4] or 0,
                    "total_chunks": r[5] or 0,
                    "file_path": r[6] or "",
                    "file_size_bytes": r[7] or 0,
                    "checksum_sha256": r[8] or "",
                    "download_status": r[9] or "completed",
                    "extraction_status": r[10] or "completed",
                    "pdf_url": r[11] or "",
                    "link_publikasi": (r[11] or r[12] or ""),
                    "needs_review": bool(r[13]) if r[13] is not None else False,
                    "created_at": r[14].isoformat() if r[14] else None
                })

            return {
                "success": True,
                "total": total,
                "total_tables_overall": total_tables_overall,
                "items": items,
                "limit": limit_val,
                "offset": offset_val
            }
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error fetching publications: {ex}")
        return {"success": False, "total": 0, "total_tables_overall": 0, "items": [], "error": str(ex)}


@router.get("/publication/{doc_id}/tables")
def get_publication_tables(
    doc_id: str,
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Returns list of granular statistical tables belonging to a specific publication.
    Sorted by page number (halaman).
    Filters out false-positive narrative fragments.
    """
    try:
        with get_db_cursor() as cur:
            cur.execute(f"""
                SELECT table_id, doc_id, table_title, halaman, tahun, kecamatan,
                       jsonb_array_length(records) AS row_count, jsonb_array_length(kolom) AS column_count,
                       satuan, sumber, created_at, kolom, records
                FROM statistical_tables
                WHERE doc_id = %s AND {_valid_table_sql()}
                ORDER BY halaman ASC, table_id ASC;
            """, (doc_id,))
            rows = cur.fetchall()

            items = []
            for r in rows:
                title = r[2] or ""
                # Strict statistical table validation filter
                if not is_valid_statistical_table(title, r[6] or 0, r[7] or 0, cols=r[11], records=r[12]):
                    continue

                items.append({
                    "table_id": r[0],
                    "doc_id": r[1],
                    "judul_tabel": title,
                    "halaman": r[3],
                    "tahun": r[4],
                    "daerah": r[5] or "Kabupaten Demak",
                    "row_count": r[6] or 0,
                    "column_count": r[7] or 0,
                    "satuan": r[8] or "",
                    "sumber": r[9] or "BPS Kabupaten Demak",
                    "created_at": r[10].isoformat() if r[10] else None
                })

            return {
                "success": True,
                "doc_id": doc_id,
                "total": len(items),
                "items": items
            }
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error fetching tables for publication {doc_id}: {ex}")
        return {"success": False, "doc_id": doc_id, "total": 0, "items": [], "error": str(ex)}


@router.get("/publication/{doc_id}/verify")
def verify_publication(
    doc_id: str,
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Verifies the physical publication file on disk, its checksum, page count,
    and PostgreSQL ingestion completeness.
    """
    try:
        with get_db_cursor() as cur:
            cur.execute(f"""
                SELECT 
                    p.publication_id, p.title, p.release_date, p.category, 
                    p.local_file_path, p.file_size_bytes, p.checksum_sha256,
                    p.download_status, p.extraction_status, p.pdf_url,
                    COALESCE(s.t_count, p.total_tables_extracted, 0) AS total_tables,
                    p.total_chunks_indexed, p.created_at
                FROM publications p
                LEFT JOIN (
                    SELECT doc_id, COUNT(*) FILTER (WHERE {_valid_table_sql()}) AS t_count
                    FROM statistical_tables
                    GROUP BY doc_id
                ) s ON p.publication_id = s.doc_id
                WHERE p.publication_id = %s
            """, (doc_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Publikasi '{doc_id}' tidak ditemukan di database.")

            file_path = row[4] or ""
            resolved_pdf = resolve_safe_publication_pdf_path(file_path)
            file_exists = resolved_pdf is not None
            actual_size = row[5] or 0
            sha256_hash = row[6] or ""
            page_count = None

            if resolved_pdf is not None:
                actual_size = resolved_pdf.stat().st_size

                # Compute SHA256 if missing
                if not sha256_hash:
                    h = hashlib.sha256()
                    with open(resolved_pdf, "rb") as f:
                        for chunk in iter(lambda: f.read(65536), b""):
                            h.update(chunk)
                    sha256_hash = h.hexdigest()

                # Get page count using PyMuPDF if possible
                try:
                    import pymupdf
                    doc = pymupdf.open(str(resolved_pdf))
                    page_count = len(doc)
                    doc.close()
                except Exception:
                    pass

            daerah = detect_daerah_from_title(row[1])

            return {
                "success": True,
                "data": {
                    "doc_id": row[0],
                    "title": row[1],
                    "release_date": row[2] or "-",
                    "category": row[3] or "Umum",
                    "daerah": daerah,
                    "local_file_path": file_path,
                    "file_exists": file_exists,
                    "file_size_bytes": actual_size,
                    "file_size_formatted": f"{actual_size / (1024*1024):.2f} MB" if actual_size > 0 else "0 MB",
                    "checksum_sha256": sha256_hash,
                    "page_count": page_count,
                    "download_status": row[7] or "PROCESSED",
                    "extraction_status": row[8] or "PROCESSED",
                    "pdf_url": row[9] or "",
                    "total_tables": row[10] or 0,
                    "total_chunks": row[11] or 0,
                    "created_at": row[12].isoformat() if row[12] else None
                }
            }
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error verifying publication {doc_id}: {ex}")
        raise HTTPException(status_code=500, detail=str(ex))


def strip_rag_narrative_prefix(raw_text: str) -> str:
    """Strips AI chunk header tags like '[Doc - Daerah | Bab - Subbab (Hal. N)]: ' for human reading."""
    if not raw_text:
        return ""
    cleaned = re.sub(r"^\[[^\]]*\(Hal\.\s*\d+\)\]:\s*", "", raw_text.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _get_allowed_pdf_roots() -> List[Path]:
    """Returns canonical allowed directories for serving publication PDFs."""
    return [
        Path(settings.DATA_DIR).resolve(),
        Path(settings.PROJECT_ROOT).resolve(),
    ]


def resolve_safe_publication_pdf_path(
    local_file_path: Optional[str],
    allowed_roots: Optional[List[Path]] = None,
) -> Optional[Path]:
    """
    Validates that local_file_path points to an existing .pdf inside allowed directories.
    Also remaps stored cross-machine/container 'data_publikasi/...' paths onto local storage roots
    while strictly protecting against path traversal outside allowed directories.
    """
    if not local_file_path:
        return None
    raw_str = str(local_file_path).strip()
    raw_path = Path(raw_str)
    roots = allowed_roots if allowed_roots is not None else _get_allowed_pdf_roots()
    candidates: List[Path] = [raw_path] if raw_path.is_absolute() else [Path(settings.PROJECT_ROOT) / raw_path]

    normalized = raw_str.replace("\\", "/")
    marker = "/data_publikasi/"
    lower_norm = normalized.lower()
    if marker in lower_norm:
        idx = lower_norm.rfind(marker) + len(marker)
        rel_subpath = normalized[idx:].lstrip("/")
    elif lower_norm.startswith("data_publikasi/"):
        rel_subpath = normalized[len("data_publikasi/"):].lstrip("/")
    else:
        rel_subpath = ""

    if rel_subpath and ".." not in rel_subpath.split("/"):
        for root in roots:
            candidates.append(root / rel_subpath)
            if root.name.lower() != "data_publikasi":
                candidates.append(root / "data_publikasi" / rel_subpath)

    for cand in candidates:
        try:
            resolved = cand.resolve()
        except Exception:
            continue
        if resolved.suffix.lower() != ".pdf" or not resolved.is_file():
            continue
        for root in roots:
            try:
                resolved.relative_to(root.resolve())
                return resolved
            except ValueError:
                continue
    return None


@router.get("/publication/{doc_id}/conversion-preview")
def get_publication_conversion_preview(
    doc_id: str,
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Returns a human-readable conversion preview of a publication:
    - Clean narrative prose grouped by page & chapter (from vector_chunks tipe_konten='teks_naratif')
    - Valid statistical tables with Indonesian-formatted preview rows (first 5 rows per table)
    """
    try:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT publication_id, title, release_date, category, total_tables_extracted, total_chunks_indexed, pdf_url
                FROM publications
                WHERE publication_id = %s
                """,
                (doc_id,),
            )
            pub_row = cur.fetchone()
            if not pub_row:
                raise HTTPException(status_code=404, detail=f"Publikasi '{doc_id}' tidak ditemukan di database.")

            # 1. Fetch narrative prose chunks
            cur.execute(
                """
                SELECT chunk_id, halaman, representasi_teks, metadata
                FROM vector_chunks
                WHERE doc_id = %s AND tipe_konten = 'teks_naratif'
                ORDER BY halaman ASC, chunk_id ASC
                LIMIT 200
                """,
                (doc_id,),
            )
            narrative_rows = cur.fetchall()
            narratives = []
            for n_row in narrative_rows:
                meta = n_row[3] if isinstance(n_row[3], dict) else (json.loads(n_row[3]) if n_row[3] else {})
                teks_bersih = strip_rag_narrative_prefix(n_row[2] or "")
                if not teks_bersih:
                    continue
                narratives.append({
                    "chunk_id": n_row[0],
                    "halaman": n_row[1] or 1,
                    "bab": meta.get("bab") or "Bagian Dokumen",
                    "sub_bab": meta.get("sub_bab") or "Umum",
                    "teks_bersih": teks_bersih,
                })

            # 2. Fetch extracted statistical tables with 5-row human-formatted preview
            cur.execute(
                f"""
                SELECT table_id, table_title, halaman, tahun, kecamatan,
                       jsonb_array_length(records) AS row_count, jsonb_array_length(kolom) AS column_count,
                       satuan, sumber, kolom, records
                FROM statistical_tables
                WHERE doc_id = %s AND {_valid_table_sql()}
                ORDER BY halaman ASC, table_id ASC
                """,
                (doc_id,),
            )
            table_rows = cur.fetchall()
            tables = []
            for t_row in table_rows:
                title = t_row[1] or ""
                headers_json = t_row[9] if isinstance(t_row[9], list) else (json.loads(t_row[9]) if t_row[9] else [])
                raw_data_json = t_row[10] if isinstance(t_row[10], list) else (json.loads(t_row[10]) if t_row[10] else [])
                if not is_valid_statistical_table(title, t_row[5] or 0, t_row[6] or 0, cols=headers_json, records=raw_data_json):
                    continue
                if not headers_json and raw_data_json and isinstance(raw_data_json[0], dict):
                    headers_json = list(raw_data_json[0].keys())
                clean_headers = clean_column_headers(headers_json)
                preview_structured = normalize_table_rows(headers_json, raw_data_json[:5])
                quality_warning = detect_merged_column_warning(raw_data_json)
                tables.append({
                    "table_id": t_row[0],
                    "judul_tabel": title,
                    "halaman": t_row[2] or 1,
                    "tahun": t_row[3] or "-",
                    "daerah": t_row[4] or "Kabupaten Demak",
                    "row_count": t_row[5] or 0,
                    "column_count": t_row[6] or len(clean_headers),
                    "satuan": t_row[7] or "",
                    "sumber": t_row[8] or "BPS Kabupaten Demak",
                    "headers": clean_headers,
                    "preview_rows": preview_structured,
                    "quality_warning": quality_warning,
                })

            return {
                "success": True,
                "publication": {
                    "doc_id": pub_row[0],
                    "title": pub_row[1],
                    "release_date": pub_row[2] or "-",
                    "category": pub_row[3] or "Umum",
                    "daerah": detect_daerah_from_title(pub_row[1]),
                    "total_tables": len(tables),
                    "total_narratives": len(narratives),
                    "total_chunks": pub_row[5] or 0,
                    "pdf_url": pub_row[6] or "",
                },
                "narratives": narratives,
                "tables": tables,
            }
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error generating conversion preview for {doc_id}: {ex}")
        raise HTTPException(status_code=500, detail=str(ex))


def _resolve_publication_pdf_response_info(doc_id: str) -> Tuple[Path, str]:
    """Resolves validated local PDF path and safe download slug for a publication, or raises 404."""
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT publication_id, title, local_file_path, pdf_url
            FROM publications
            WHERE publication_id = %s
            """,
            (doc_id,),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Publikasi '{doc_id}' tidak ditemukan di database.")

        resolved_pdf = resolve_safe_publication_pdf_path(row[2])
        if not resolved_pdf:
            raise HTTPException(
                status_code=404,
                detail="Berkas PDF fisik tidak tersedia di penyimpanan lokal server."
            )

        safe_slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", str(row[1] or doc_id))[:60].strip("_") or "publikasi_bps"
        return resolved_pdf, safe_slug


@router.head("/publication/{doc_id}/pdf")
def head_publication_pdf(doc_id: str) -> Response:
    """Checks availability of local official BPS PDF without streaming its body."""
    try:
        resolved_pdf, safe_slug = _resolve_publication_pdf_response_info(doc_id)
        return Response(
            status_code=200,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{safe_slug}.pdf"',
                "Content-Length": str(resolved_pdf.stat().st_size),
            },
        )
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error checking PDF HEAD for {doc_id}: {ex}")
        raise HTTPException(status_code=500, detail=str(ex))


@router.get("/publication/{doc_id}/pdf")
def view_publication_pdf(doc_id: str) -> FileResponse:
    """
    Streams the local official BPS PDF inline for viewing in the Admin PDF Viewer Modal.
    """
    try:
        resolved_pdf, safe_slug = _resolve_publication_pdf_response_info(doc_id)
        return FileResponse(
            path=str(resolved_pdf),
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="{safe_slug}.pdf"'}
        )
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error streaming PDF for {doc_id}: {ex}")
        raise HTTPException(status_code=500, detail=str(ex))


@router.get("/tables")
def get_statistical_tables(
    search: Optional[str] = Query(None, description="Pencarian judul atau topik tabel"),
    kecamatan: Optional[str] = Query(None, description="Filter nama kecamatan"),
    tahun: Optional[str] = Query(None, description="Filter tahun rujukan"),
    kategori: Optional[str] = Query(None, description="Filter kategori data"),
    doc_id: Optional[str] = Query(None, description="Filter berdasarkan ID publikasi"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Returns granular statistical tables extracted from BPS publications.
    Supports filtering by kecamatan, year, category, publication doc_id, and keyword search.
    """
    try:
        limit_val = getattr(limit, "default", limit) if hasattr(limit, "default") else limit
        offset_val = getattr(offset, "default", offset) if hasattr(offset, "default") else offset
        if not isinstance(limit_val, int):
            limit_val = 20
        if not isinstance(offset_val, int):
            offset_val = 0

        clean_search = _clean_param(search)
        clean_kecamatan = _clean_param(kecamatan)
        clean_tahun = _clean_param(tahun)
        clean_kategori = _clean_param(kategori)
        clean_doc_id = _clean_param(doc_id)

        with get_db_cursor() as cur:
            where_clauses = ["COALESCE(p.download_status, '') != 'API_SYNCED'"]
            params: List[Any] = []

            if clean_search:
                where_clauses.append("(st.table_title ILIKE %s OR st.catatan ILIKE %s OR st.doc_title ILIKE %s)")
                params.extend([f"%{clean_search}%", f"%{clean_search}%", f"%{clean_search}%"])
            if clean_kecamatan:
                where_clauses.append("st.kecamatan ILIKE %s")
                params.append(f"%{clean_kecamatan}%")
            if clean_tahun:
                where_clauses.append("st.tahun = %s")
                params.append(clean_tahun)
            if clean_kategori:
                where_clauses.append("(st.doc_title ILIKE %s OR p.category ILIKE %s)")
                params.extend([f"%{clean_kategori}%", f"%{clean_kategori}%"])
            if clean_doc_id:
                where_clauses.append("st.doc_id = %s")
                params.append(clean_doc_id)

            # Isolate PDF-extracted tables from official BPS Web API tables (which have their own dedicated view)
            where_clauses.append("COALESCE(st.source_type, 'pdf_extraction') = 'pdf_extraction'")

            # Exclude false-positive narrative text paragraphs and generic watermark placeholders
            where_clauses.append(_valid_table_sql("st"))

            where_sql = " AND ".join(where_clauses)

            cur.execute(
                f"SELECT COUNT(*) FROM statistical_tables st LEFT JOIN publications p ON st.doc_id = p.publication_id WHERE {where_sql}",
                tuple(params),
            )
            total = cur.fetchone()[0]

            query = f"""
                SELECT st.table_id, st.doc_id,
                       COALESCE(NULLIF(st.doc_title, ''), p.title, st.doc_id) AS doc_title,
                       COALESCE(st.table_number, '') AS table_number,
                       st.table_title, st.halaman, st.tahun,
                       COALESCE(NULLIF(p.category, ''), 'Umum') AS kategori,
                       st.kecamatan AS daerah,
                       jsonb_array_length(st.records) AS row_count,
                       jsonb_array_length(st.kolom) AS column_count,
                       st.satuan, st.sumber, st.created_at
                FROM statistical_tables st
                LEFT JOIN publications p ON st.doc_id = p.publication_id
                WHERE {where_sql}
                ORDER BY st.tahun DESC, st.created_at DESC
                LIMIT %s OFFSET %s
            """
            cur.execute(query, tuple(params + [limit_val, offset_val]))
            rows = cur.fetchall()

            items = []
            for r in rows:
                items.append({
                    "table_id": r[0],
                    "doc_id": r[1],
                    "doc_title": r[2] or r[1],
                    "table_number": r[3] or "",
                    "judul_tabel": r[4],
                    "halaman": r[5],
                    "tahun": r[6],
                    "kategori": r[7],
                    "daerah": r[8],
                    "row_count": r[9] or 0,
                    "column_count": r[10] or 0,
                    "satuan": r[11] or "",
                    "sumber": r[12] or "BPS Kabupaten Demak",
                    "created_at": r[13].isoformat() if r[13] else None
                })

            return {
                "success": True,
                "total": total,
                "items": items,
                "limit": limit_val,
                "offset": offset_val
            }
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error fetching statistical tables: {ex}")
        return {"success": False, "total": 0, "items": [], "error": str(ex)}


def clean_column_headers(raw_headers: List[Any]) -> List[str]:
    """Formats raw column names into human-readable labels while preserving exact column count."""
    cleaned: List[str] = []
    for idx, h in enumerate(raw_headers or []):
        h_str = str(h or "").strip()
        h_clean = re.sub(r"__+", " ", h_str).replace("_", " ")
        h_clean = re.sub(r"\s+", " ", h_clean).strip()
        cleaned.append(h_clean if h_clean else f"Kolom {idx + 1}")
    return cleaned


_YEAR_HEADER_RE = re.compile(r"\b(tahun|thn|year|periode)\b", re.IGNORECASE)


def format_indonesian_number(val: Any, is_year_col: bool = False) -> Tuple[str, str]:
    """
    Formats a statistical cell value for human reading in Indonesian standard:
    - Preserves 0 / 0.0 as ('0', 'ZERO')
    - Preserves None / '-' / '...' / 'NA' as ('-', 'NIL') or ('...', 'NIL')
    - Preserves 4-digit years (1900..2100) without thousand separators when is_year_col=True
    - Formats integers/floats with '.' thousand separator and ',' decimal separator
    """
    if val is None:
        return ("-", "NIL")
    if isinstance(val, bool):
        return (str(val), "TEXT")
    if isinstance(val, int):
        if val == 0:
            return ("0", "ZERO")
        if is_year_col and 1900 <= val <= 2100:
            return (str(int(val)), "NORMAL")
        return (f"{val:,}".replace(",", "."), "NORMAL")
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return ("-", "NIL")
        if val == 0.0:
            return ("0", "ZERO")
        if val.is_integer():
            if is_year_col and 1900 <= val <= 2100:
                return (str(int(val)), "NORMAL")
            return (f"{int(val):,}".replace(",", "."), "NORMAL")
        parts = f"{val:,.4f}".split(".")
        int_part = parts[0].replace(",", ".")
        dec_part = parts[1].rstrip("0") if len(parts) > 1 else ""
        formatted = f"{int_part},{dec_part}" if dec_part else int_part
        return (formatted, "NORMAL")

    s = str(val).strip()
    if s in ("", "-", "–", "—", "NA", "N/A", "na", "n/a"):
        return ("-", "NIL")
    if s in ("...", "…"):
        return ("...", "NIL")
    return (s, "TEXT")


def _lookup_dict_cell(row_dict: Dict[str, Any], raw_col: Any, clean_col: str, col_idx: int) -> Any:
    """Finds a cell value in a dict row using raw key, cleaned key, or case-insensitive fallback."""
    raw_key = str(raw_col) if raw_col is not None else ""
    if raw_key in row_dict:
        return row_dict[raw_key]
    if clean_col in row_dict:
        return row_dict[clean_col]
    lower_map = {str(k).strip().lower(): v for k, v in row_dict.items()}
    if raw_key.strip().lower() in lower_map:
        return lower_map[raw_key.strip().lower()]
    if clean_col.lower() in lower_map:
        return lower_map[clean_col.lower()]
    values = list(row_dict.values())
    if col_idx < len(values) and len(row_dict) > 0 and not raw_key:
        return values[col_idx]
    return None


def normalize_table_rows(raw_headers: List[Any], raw_rows: List[Any]) -> List[Dict[str, Any]]:
    """
    Aligns dict or list rows strictly to raw_headers order and produces human-formatted cells.
    Returns list of {"cells": [{"raw": Any, "display": str, "status": str}]}.
    """
    headers_list = list(raw_headers or [])
    clean_headers = clean_column_headers(headers_list)
    year_cols = [bool(_YEAR_HEADER_RE.search(h)) for h in clean_headers]
    normalized: List[Dict[str, Any]] = []

    for row in raw_rows or []:
        cells: List[Dict[str, Any]] = []
        if isinstance(row, dict):
            if not headers_list:
                headers_list = list(row.keys())
                clean_headers = clean_column_headers(headers_list)
                year_cols = [bool(_YEAR_HEADER_RE.search(h)) for h in clean_headers]
            for idx, raw_col in enumerate(headers_list):
                raw_val = _lookup_dict_cell(row, raw_col, clean_headers[idx], idx)
                is_year_col = year_cols[idx] if idx < len(year_cols) else False
                display, status = format_indonesian_number(raw_val, is_year_col=is_year_col)
                cells.append({"raw": raw_val, "display": display, "status": status})
        elif isinstance(row, (list, tuple)):
            target_len = len(headers_list) if headers_list else len(row)
            for idx in range(target_len):
                raw_val = row[idx] if idx < len(row) else None
                is_year_col = year_cols[idx] if idx < len(year_cols) else False
                display, status = format_indonesian_number(raw_val, is_year_col=is_year_col)
                cells.append({"raw": raw_val, "display": display, "status": status})
        else:
            display, status = format_indonesian_number(row)
            cells.append({"raw": row, "display": display, "status": status})

        normalized.append({"cells": cells})

    return normalized


def _sanitize_csv_cell(val: str) -> str:
    """Prevents Excel formula injection while keeping valid negative numbers/dashes intact."""
    if not val:
        return ""
    if val in ("-", "–", "—", "..."):
        return val
    if val[0] in ("=", "+", "@", "\t", "\r"):
        return f"'{val}"
    if val[0] == "-" and not (
        re.match(r"^-\d+(?:\.\d{3})*(?:,\d+)?$", val)
        or re.match(r"^-\d+(?:\.\d+)?$", val)
    ):
        return f"'{val}"
    return val


@router.get("/table/{table_id}")
def get_table_detail(
    table_id: str,
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Returns full granular table data for Proof of Data Drawer.
    Includes headers, aligned human-readable cells with exact NIL vs 0 status, and natural language text.
    """
    try:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT st.table_id, st.doc_id, st.table_title, st.halaman, st.tahun, 'Umum' AS kategori, st.kecamatan AS daerah,
                       jsonb_array_length(st.records) AS row_count, jsonb_array_length(st.kolom) AS column_count,
                       st.kolom, st.records, st.satuan, st.sumber, st.catatan, st.created_at, p.pdf_url,
                       COALESCE(st.source_type, 'pdf_extraction'), st.menu_name, st.submenu_name, st.subsubmenu_name, st.api_hierarchy
                FROM statistical_tables st
                LEFT JOIN publications p ON st.doc_id = p.publication_id
                WHERE st.table_id = %s
                """,
                (table_id,)
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Tabel '{table_id}' tidak ditemukan.")

            headers_json = row[9] if isinstance(row[9], list) else (json.loads(row[9]) if row[9] else [])
            raw_data_json = row[10] if isinstance(row[10], list) else (json.loads(row[10]) if row[10] else [])
            if not headers_json and raw_data_json and isinstance(raw_data_json[0], dict):
                headers_json = list(raw_data_json[0].keys())

            clean_headers = clean_column_headers(headers_json)
            structured_rows = normalize_table_rows(headers_json, raw_data_json)
            aligned_plain_rows = [[c["raw"] for c in r["cells"]] for r in structured_rows]
            quality_warning = detect_merged_column_warning(raw_data_json)

            source_type = row[16] if len(row) > 16 and row[16] else "pdf_extraction"
            menu_name = row[17] if len(row) > 17 else None
            submenu_name = row[18] if len(row) > 18 else None
            subsubmenu_name = row[19] if len(row) > 19 else None
            api_hierarchy = row[20] if len(row) > 20 and isinstance(row[20], dict) else (json.loads(row[20]) if len(row) > 20 and row[20] else {})

            # Fetch natural language representation from vector_chunks
            cur.execute(
                """
                SELECT representasi_teks FROM vector_chunks 
                WHERE doc_id = %s AND (table_id ILIKE %s OR halaman = %s)
                ORDER BY CASE WHEN table_id ILIKE %s THEN 0 ELSE 1 END
                LIMIT 1
                """,
                (row[1], f"%{row[0].split('_p')[-1]}%", row[3], f"%{row[0].split('_p')[-1]}%")
            )
            rep_row = cur.fetchone()
            representasi_teks = rep_row[0] if (rep_row and rep_row[0]) else f"Tabel Statistik: {row[2]} (Halaman {row[3]}, Tahun {row[4]}). Memuat {row[7]} baris data."
            satuan_label = row[11] if (row[11] and row[11] != "N/A") else "tidak dicantumkan"
            summary_text_human = (
                f"Tabel ini memuat {len(structured_rows)} baris dan {len(clean_headers)} kolom data "
                f"untuk wilayah {row[6] or 'Kabupaten Demak'} tahun {row[4] or '-'} "
                f"(halaman {row[3] or '-'}, satuan: {satuan_label})."
            )

            return {
                "success": True,
                "data": {
                    "table_id": row[0],
                    "doc_id": row[1],
                    "judul_tabel": row[2],
                    "halaman": row[3],
                    "tahun": row[4],
                    "kategori": row[5],
                    "daerah": row[6],
                    "row_count": row[7],
                    "column_count": row[8],
                    "headers": clean_headers,
                    "rows": aligned_plain_rows,
                    "structured_rows": structured_rows,
                    "summary_text_human": summary_text_human,
                    "representasi_teks": representasi_teks,
                    "satuan": row[11],
                    "sumber": row[12],
                    "catatan": row[13],
                    "created_at": row[14].isoformat() if row[14] else None,
                    "pdf_url": row[15] if len(row) > 15 and row[15] else "",
                    "source_type": source_type,
                    "menu_name": menu_name,
                    "submenu_name": submenu_name,
                    "subsubmenu_name": subsubmenu_name,
                    "api_hierarchy": api_hierarchy,
                    "quality_warning": quality_warning,
                }
            }
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error fetching table detail '{table_id}': {ex}")
        raise HTTPException(status_code=500, detail=str(ex))


@router.get("/table/{table_id}/export")
def export_table_csv(table_id: str) -> Response:
    """
    Exports a statistical table as UTF-8 BOM CSV ready to open cleanly in Microsoft Excel.
    """
    try:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT table_id, doc_id, table_title, halaman, tahun, kecamatan AS daerah,
                       jsonb_array_length(records) AS row_count, jsonb_array_length(kolom) AS column_count,
                       kolom, records, satuan, sumber, catatan, created_at
                FROM statistical_tables
                WHERE table_id = %s
                """,
                (table_id,)
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Tabel '{table_id}' tidak ditemukan.")

            headers_json = row[8] if isinstance(row[8], list) else (json.loads(row[8]) if row[8] else [])
            raw_data_json = row[9] if isinstance(row[9], list) else (json.loads(row[9]) if row[9] else [])
            if not headers_json and raw_data_json and isinstance(raw_data_json[0], dict):
                headers_json = list(raw_data_json[0].keys())

            clean_headers = clean_column_headers(headers_json)
            structured_rows = normalize_table_rows(headers_json, raw_data_json)

            buf = io.StringIO()
            writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_MINIMAL)
            writer.writerow([_sanitize_csv_cell(h) for h in clean_headers])
            for s_row in structured_rows:
                writer.writerow([_sanitize_csv_cell(c["display"]) for c in s_row["cells"]])

            csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
            safe_slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", str(row[2] or table_id))[:60].strip("_") or "tabel_bps"
            filename = f"{safe_slug}.csv"

            return Response(
                content=csv_bytes,
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'}
            )
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error exporting CSV for '{table_id}': {ex}")
        raise HTTPException(status_code=500, detail=str(ex))


_CROSSCHECK_STOPWORDS = frozenset({
    "tabel", "table", "menurut", "di", "dan", "yang", "dari", "ke", "pada",
    "kabupaten", "demak", "kecamatan", "tahun", "jumlah", "banyaknya",
    "persentase", "rata-rata", "rata", "data", "dalam", "angka", "menjelaskan",
})


def _extract_crosscheck_keywords(title: str, submenu_name: Optional[str] = None) -> List[str]:
    """Extracts informative Indonesian statistical keywords for matching API tables against PDF tables."""
    raw_words = re.findall(r"[a-zA-Z0-9]+", f"{title or ''} {submenu_name or ''}".lower())
    seen: set = set()
    keywords: List[str] = []
    for w in raw_words:
        if len(w) < 3 or w in _CROSSCHECK_STOPWORDS or w.isdigit() or w in seen:
            continue
        seen.add(w)
        keywords.append(w)
    if not keywords:
        for w in raw_words:
            if len(w) >= 3 and w not in seen:
                seen.add(w)
                keywords.append(w)
    return keywords[:5]


def _normalize_entity_key(val: Any) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", str(val or "").lower())).strip()


def _build_crosscheck_row_comparison(
    api_headers: List[str],
    api_structured_rows: List[Dict[str, Any]],
    pdf_headers: List[str],
    pdf_structured_rows: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Aligns rows sharing the same first-column entity label between API BPS and PDF tables."""
    pdf_by_key: Dict[str, List[Dict[str, Any]]] = {}
    for row in pdf_structured_rows:
        cells = row.get("cells") or []
        if not cells:
            continue
        key = _normalize_entity_key(cells[0].get("display"))
        if key and key not in pdf_by_key:
            pdf_by_key[key] = cells

    comparisons: List[Dict[str, Any]] = []
    for row in api_structured_rows[:50]:
        cells = row.get("cells") or []
        if not cells:
            continue
        entity = cells[0].get("display") or ""
        key = _normalize_entity_key(entity)
        pdf_cells = pdf_by_key.get(key)
        api_vals = [
            {"col": api_headers[i] if i < len(api_headers) else f"Kolom {i+1}", "display": c.get("display"), "status": c.get("status")}
            for i, c in enumerate(cells[1:], 1)
        ]
        pdf_vals = (
            [
                {"col": pdf_headers[i] if i < len(pdf_headers) else f"Kolom {i+1}", "display": c.get("display"), "status": c.get("status")}
                for i, c in enumerate(pdf_cells[1:], 1)
            ]
            if pdf_cells
            else []
        )
        comparisons.append({
            "entity": entity,
            "matched_in_pdf": pdf_cells is not None,
            "api_values": api_vals,
            "pdf_values": pdf_vals,
        })
    return comparisons


@router.get("/bps-tables")
def get_bps_api_tables(
    search: Optional[str] = Query(None, description="Pencarian judul atau topik tabel Web API BPS"),
    source_type: Optional[str] = Query(None, description="all_api | bps_api_statictable | bps_api_dynamic"),
    menu_name: Optional[str] = Query(None, description="Filter Menu Utama (subcat BPS)"),
    submenu_name: Optional[str] = Query(None, description="Filter Submenu (subject BPS)"),
    subsubmenu_name: Optional[str] = Query(None, description="Filter Subsubmenu (subcsa BPS)"),
    tahun: Optional[str] = Query(None, description="Filter tahun rujukan"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Returns Official BPS Web API tables (Static & Dynamic) separated from PDF-extracted tables,
    along with cascading Menu -> Submenu -> Subsubmenu taxonomy facets.
    """
    try:
        limit_val = getattr(limit, "default", limit) if hasattr(limit, "default") else limit
        offset_val = getattr(offset, "default", offset) if hasattr(offset, "default") else offset
        if not isinstance(limit_val, int):
            limit_val = 25
        if not isinstance(offset_val, int):
            offset_val = 0

        clean_search = _clean_param(search)
        clean_source = _clean_param(source_type)
        clean_menu = _clean_param(menu_name)
        clean_submenu = _clean_param(submenu_name)
        clean_subsubmenu = _clean_param(subsubmenu_name)
        clean_tahun = _clean_param(tahun)

        with get_db_cursor() as cur:
            where_clauses = ["COALESCE(st.source_type, 'pdf_extraction') IN ('bps_api_statictable', 'bps_api_dynamic')"]
            params: List[Any] = []

            if clean_source in ("bps_api_statictable", "bps_api_dynamic"):
                where_clauses.append("st.source_type = %s")
                params.append(clean_source)
            if clean_menu:
                where_clauses.append("COALESCE(st.menu_name, 'Umum') = %s")
                params.append(clean_menu)
            if clean_submenu:
                where_clauses.append("COALESCE(st.submenu_name, 'Umum') = %s")
                params.append(clean_submenu)
            if clean_subsubmenu:
                where_clauses.append("COALESCE(st.subsubmenu_name, '') = %s")
                params.append(clean_subsubmenu)
            if clean_tahun:
                where_clauses.append("st.tahun ILIKE %s")
                params.append(f"%{clean_tahun}%")
            if clean_search:
                where_clauses.append(
                    "(st.table_title ILIKE %s OR st.menu_name ILIKE %s OR st.submenu_name ILIKE %s OR st.subsubmenu_name ILIKE %s)"
                )
                params.extend([f"%{clean_search}%"] * 4)

            where_sql = " AND ".join(where_clauses)
            cur.execute(f"SELECT COUNT(*) FROM statistical_tables st WHERE {where_sql}", tuple(params))
            total = cur.fetchone()[0]

            cur.execute(
                f"""
                SELECT st.table_id, st.doc_id,
                       COALESCE(NULLIF(st.doc_title, ''), p.title, st.doc_id) AS doc_title,
                       COALESCE(st.table_number, '') AS table_number,
                       st.table_title, st.tahun, st.kecamatan AS daerah,
                       jsonb_array_length(st.records) AS row_count,
                       jsonb_array_length(st.kolom) AS column_count,
                       st.satuan, st.sumber,
                       st.source_type, st.menu_name, st.submenu_name, st.subsubmenu_name,
                       st.api_hierarchy, st.created_at
                FROM statistical_tables st
                LEFT JOIN publications p ON st.doc_id = p.publication_id
                WHERE {where_sql}
                ORDER BY st.menu_name ASC NULLS LAST, st.submenu_name ASC NULLS LAST, st.table_title ASC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit_val, offset_val]),
            )
            rows = cur.fetchall()

            items = []
            for r in rows:
                hier = r[15] if isinstance(r[15], dict) else (json.loads(r[15]) if r[15] else {})
                items.append({
                    "table_id": r[0],
                    "doc_id": r[1],
                    "doc_title": r[2],
                    "table_number": r[3] or "",
                    "judul_tabel": r[4],
                    "tahun": r[5] or "-",
                    "daerah": r[6] or "Kabupaten Demak",
                    "row_count": r[7] or 0,
                    "column_count": r[8] or 0,
                    "satuan": r[9] or "",
                    "sumber": r[10] or "BPS Kabupaten Demak",
                    "source_type": r[11] or "bps_api_statictable",
                    "menu_name": r[12] or "Umum",
                    "submenu_name": r[13] or "Umum",
                    "subsubmenu_name": r[14] or r[13] or "Umum",
                    "api_hierarchy": hier,
                    "created_at": r[16].isoformat() if r[16] else None,
                })

            # Collect taxonomy facets across all synced API tables
            cur.execute(
                """
                SELECT COALESCE(menu_name, 'Umum'),
                       COALESCE(submenu_name, 'Umum'),
                       COALESCE(subsubmenu_name, ''),
                       source_type,
                       COUNT(*)
                FROM statistical_tables
                WHERE COALESCE(source_type, 'pdf_extraction') IN ('bps_api_statictable', 'bps_api_dynamic')
                GROUP BY 1, 2, 3, 4
                ORDER BY 1, 2, 3
                """
            )
            facet_rows = cur.fetchall()
            menus: List[str] = []
            submenus: List[str] = []
            subsubmenus: List[str] = []
            counts_by_type = {"bps_api_statictable": 0, "bps_api_dynamic": 0}
            for m_name, sm_name, ssm_name, stype, cnt in facet_rows:
                if m_name and m_name not in menus:
                    menus.append(m_name)
                if sm_name and (not clean_menu or m_name == clean_menu) and sm_name not in submenus:
                    submenus.append(sm_name)
                if ssm_name and (not clean_submenu or sm_name == clean_submenu) and ssm_name not in subsubmenus:
                    subsubmenus.append(ssm_name)
                if stype in counts_by_type:
                    counts_by_type[stype] += int(cnt or 0)

            return {
                "success": True,
                "total": total,
                "items": items,
                "facets": {
                    "menus": menus,
                    "submenus": submenus,
                    "subsubmenus": subsubmenus,
                    "counts_by_type": counts_by_type,
                },
                "limit": limit_val,
                "offset": offset_val,
            }
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error fetching BPS API tables: {ex}")
        return {
            "success": False,
            "total": 0,
            "items": [],
            "facets": {"menus": [], "submenus": [], "subsubmenus": [], "counts_by_type": {}},
            "error": str(ex),
        }


@router.get("/bps-tables/{table_id}/cross-check")
def cross_check_bps_table_with_pdf(
    table_id: str,
    pdf_table_id: Optional[str] = Query(None, description="ID tabel hasil ekstraksi PDF pembanding"),
    search_pdf: Optional[str] = Query(None, description="Kata kunci pencarian manual tabel PDF pembanding"),
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """
    Compares an Official BPS Web API table against matching PDF-extracted publication tables
    side-by-side so admins can verify publication extraction consistency against API ground truth.
    """
    try:
        clean_pdf_id = _clean_param(pdf_table_id)
        clean_search_pdf = _clean_param(search_pdf)

        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT st.table_id, st.doc_id,
                       COALESCE(NULLIF(st.doc_title, ''), p.title, st.doc_id) AS doc_title,
                       st.table_title, st.tahun, st.kecamatan, st.kolom, st.records,
                       st.satuan, st.sumber, st.catatan,
                       st.source_type, st.menu_name, st.submenu_name, st.subsubmenu_name, st.api_hierarchy
                FROM statistical_tables st
                LEFT JOIN publications p ON st.doc_id = p.publication_id
                WHERE st.table_id = %s
                """,
                (table_id,),
            )
            api_row = cur.fetchone()
            if not api_row:
                raise HTTPException(status_code=404, detail=f"Tabel API BPS '{table_id}' tidak ditemukan.")

            api_headers_raw = api_row[6] if isinstance(api_row[6], list) else (json.loads(api_row[6]) if api_row[6] else [])
            api_records_raw = api_row[7] if isinstance(api_row[7], list) else (json.loads(api_row[7]) if api_row[7] else [])
            api_headers = clean_column_headers(api_headers_raw)
            api_structured = normalize_table_rows(api_headers_raw, api_records_raw)
            api_hier = api_row[15] if isinstance(api_row[15], dict) else (json.loads(api_row[15]) if api_row[15] else {})

            keywords = (
                _extract_crosscheck_keywords(clean_search_pdf)
                if clean_search_pdf
                else _extract_crosscheck_keywords(api_row[3], api_row[13])
            )

            valid_pdf_sql = _valid_table_sql("st")
            cand_where = [
                "COALESCE(st.source_type, 'pdf_extraction') = 'pdf_extraction'",
                valid_pdf_sql,
            ]
            cand_params: List[Any] = []
            if keywords:
                or_parts = []
                for kw in keywords:
                    or_parts.append("(st.table_title ILIKE %s OR st.doc_title ILIKE %s)")
                    cand_params.extend([f"%{kw}%", f"%{kw}%"])
                cand_where.append("(" + " OR ".join(or_parts) + ")")

            cur.execute(
                f"""
                SELECT st.table_id, st.doc_id,
                       COALESCE(NULLIF(st.doc_title, ''), p.title, st.doc_id) AS doc_title,
                       st.table_title, st.halaman, st.tahun, st.kecamatan,
                       jsonb_array_length(st.records) AS row_count,
                       jsonb_array_length(st.kolom) AS column_count,
                       st.satuan, st.sumber, st.records
                FROM statistical_tables st
                LEFT JOIN publications p ON st.doc_id = p.publication_id
                WHERE {' AND '.join(cand_where)}
                ORDER BY st.tahun DESC, st.created_at DESC
                LIMIT 40
                """,
                tuple(cand_params),
            )
            raw_candidates = cur.fetchall()

            scored_candidates: List[Dict[str, Any]] = []
            api_year_tokens = set(re.findall(r"(?:19|20)\d{2}", str(api_row[4] or "")))
            for cr in raw_candidates:
                haystack = f"{cr[3] or ''} {cr[2] or ''}".lower()
                matched_kws = [kw for kw in keywords if kw in haystack]
                score = len(matched_kws) * 20
                if cr[5] and str(cr[5]) in api_year_tokens:
                    score += 15
                if (cr[6] or "").lower() == (api_row[5] or "").lower():
                    score += 5
                cand_recs = cr[11] if isinstance(cr[11], list) else []
                scored_candidates.append({
                    "table_id": cr[0],
                    "doc_id": cr[1],
                    "doc_title": cr[2] or cr[1],
                    "judul_tabel": cr[3],
                    "halaman": cr[4],
                    "tahun": cr[5],
                    "daerah": cr[6],
                    "row_count": cr[7] or 0,
                    "column_count": cr[8] or 0,
                    "satuan": cr[9] or "",
                    "sumber": cr[10] or "",
                    "match_score": min(100, score),
                    "matched_keywords": matched_kws,
                    "quality_warning": detect_merged_column_warning(cand_recs),
                })

            scored_candidates.sort(key=lambda c: (-c["match_score"], -(c["row_count"] or 0)))
            top_candidates = scored_candidates[:10]

            selected_pdf_id = clean_pdf_id or (top_candidates[0]["table_id"] if top_candidates else None)
            selected_pdf_table: Optional[Dict[str, Any]] = None
            row_comparison: List[Dict[str, Any]] = []

            if selected_pdf_id:
                cur.execute(
                    """
                    SELECT st.table_id, st.doc_id,
                           COALESCE(NULLIF(st.doc_title, ''), p.title, st.doc_id) AS doc_title,
                           st.table_title, st.halaman, st.tahun, st.kecamatan,
                           st.kolom, st.records, st.satuan, st.sumber, st.catatan
                    FROM statistical_tables st
                    LEFT JOIN publications p ON st.doc_id = p.publication_id
                    WHERE st.table_id = %s
                    """,
                    (selected_pdf_id,),
                )
                pdf_row = cur.fetchone()
                if pdf_row:
                    pdf_headers_raw = pdf_row[7] if isinstance(pdf_row[7], list) else (json.loads(pdf_row[7]) if pdf_row[7] else [])
                    pdf_records_raw = pdf_row[8] if isinstance(pdf_row[8], list) else (json.loads(pdf_row[8]) if pdf_row[8] else [])
                    pdf_headers = clean_column_headers(pdf_headers_raw)
                    pdf_structured = normalize_table_rows(pdf_headers_raw, pdf_records_raw)
                    selected_pdf_table = {
                        "table_id": pdf_row[0],
                        "doc_id": pdf_row[1],
                        "doc_title": pdf_row[2] or pdf_row[1],
                        "judul_tabel": pdf_row[3],
                        "halaman": pdf_row[4],
                        "tahun": pdf_row[5],
                        "daerah": pdf_row[6],
                        "headers": pdf_headers,
                        "structured_rows": pdf_structured,
                        "row_count": len(pdf_structured),
                        "column_count": len(pdf_headers),
                        "satuan": pdf_row[9] or "",
                        "sumber": pdf_row[10] or "",
                        "catatan": pdf_row[11] or "",
                        "quality_warning": detect_merged_column_warning(pdf_records_raw),
                    }
                    row_comparison = _build_crosscheck_row_comparison(
                        api_headers, api_structured, pdf_headers, pdf_structured
                    )

            return {
                "success": True,
                "keywords_used": keywords,
                "api_table": {
                    "table_id": api_row[0],
                    "doc_id": api_row[1],
                    "doc_title": api_row[2],
                    "judul_tabel": api_row[3],
                    "tahun": api_row[4] or "-",
                    "daerah": api_row[5] or "Kabupaten Demak",
                    "headers": api_headers,
                    "structured_rows": api_structured,
                    "row_count": len(api_structured),
                    "column_count": len(api_headers),
                    "satuan": api_row[8] or "",
                    "sumber": api_row[9] or "",
                    "catatan": api_row[10] or "",
                    "source_type": api_row[11] or "bps_api_statictable",
                    "menu_name": api_row[12] or "Umum",
                    "submenu_name": api_row[13] or "Umum",
                    "subsubmenu_name": api_row[14] or api_row[13] or "Umum",
                    "api_hierarchy": api_hier,
                },
                "candidates": top_candidates,
                "selected_pdf_table": selected_pdf_table,
                "row_comparison": row_comparison,
            }
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[DataViewerRouter] Error cross-checking table '{table_id}': {ex}")
        raise HTTPException(status_code=500, detail=str(ex))
