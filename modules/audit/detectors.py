"""
Four pure-function deterministic consistency and blind-spot detectors for BPS RAG3321.
Operates on in-memory dicts (zero DB I/O and zero imports from api/).
"""
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from modules.audit.normalizer import (
    CANONICAL_INDICATOR_KEYS,
    build_finding_fingerprint,
    extract_kecamatan,
    extract_subperiod_tag,
    extract_years,
    normalize_indicator_key,
    normalize_kecamatan,
    normalize_row_label,
    normalize_stat_value,
    normalize_unit,
)

API_SOURCE_TYPES = frozenset({
    "api_statictable",
    "api_dynamic",
    "bps_api_statictable",
    "bps_api_dynamic",
})

_NIL_CELL_MARKERS = frozenset({"-", "–", "—", "...", "…", "na", "n/a"})
_MERGED_CELL_TOKEN_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)*%?$")
_INDEX_COL_NAMES = frozenset({"no", "no.", "nomor", "id"})
_GENERIC_VALUE_COL_SLUGS = frozenset({
    "", "nilai", "jumlah", "total", "angka", "persen", "persentase", "data",
})
_KNOWN_INFERRED_UNITS = frozenset({
    "persen", "orang", "ribu_orang", "juta_orang",
    "rupiah", "ribu_rupiah", "juta_rupiah", "miliar_rupiah",
    "hektar", "ton", "kuintal", "km2", "indeks", "unit", "tahun", "hari",
})
_TITLE_STOPWORDS = frozenset({
    "tabel", "table", "menurut", "di", "dan", "yang", "dari", "ke", "pada",
    "kabupaten", "demak", "kecamatan", "tahun", "jumlah", "banyaknya",
    "persentase", "rata", "data", "dalam", "angka", "statistik", "indikator",
    "wilayah", "daerah", "provinsi", "jawa", "tengah", "berapa", "berapakah",
    "sebutkan", "tampilkan", "bagaimana", "apa", "apakah", "bps",
})
_MISSING_DATA_RE = re.compile(
    r"(?:tidak\s+tersedia|tidak\s+ditemukan|belum\s+tersedia|tidak\s+tercantum|"
    r"tidak\s+ada\s+data|belum\s+ada\s+data|tidak\s+dapat\s+ditemukan|tidak\s+memuat\s+data)",
    re.IGNORECASE,
)


def _ensure_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        try:
            parsed = json.loads(stripped)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def _is_api_table(table: Dict[str, Any]) -> bool:
    src = str(table.get("source_type") or "pdf_extraction").strip().lower()
    return src in API_SOURCE_TYPES


def _iter_record_cells(records: Optional[List[Any]]) -> Iterable[Any]:
    for row in _ensure_list(records):
        if isinstance(row, dict):
            for val in row.values():
                yield val
        elif isinstance(row, (list, tuple)):
            for val in row:
                yield val
        else:
            yield row


def _detect_merged_column_warning(records: Optional[List[Any]]) -> Optional[str]:
    """
    Detects cells containing 3+ space-separated numbers (e.g. '18 18 0 0') or
    2+ formatted Indonesian numbers (e.g. '26.572.352 1.007.436'), indicating
    merged columns from legacy PDF extraction.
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


def _infer_table_unit(table: Dict[str, Any]) -> Tuple[str, str]:
    raw_satuan = str(table.get("satuan") or "").strip()
    norm_satuan = normalize_unit(raw_satuan)
    if norm_satuan:
        return norm_satuan, raw_satuan

    title = str(table.get("table_title") or "")
    for grp in re.findall(r"\(([^)]+)\)", title):
        cand = normalize_unit(grp)
        if cand in _KNOWN_INFERRED_UNITS:
            return cand, grp.strip()
    return "", raw_satuan


def _col_metric_slug(col_name: str, is_single_value_col: bool) -> str:
    cleaned = re.sub(r"\([^)]*\)", " ", str(col_name or ""))
    cleaned = re.sub(r"\b(?:201\d|202\d)\b", " ", cleaned)
    cleaned = re.sub(
        r"\b(?:januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember|"
        r"triwulan\s*(?:iv|iii|ii|i|[1-4])|semester\s*(?:ii|i|[1-2])|tahun|year)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    slug = "_".join(re.findall(r"[a-z0-9]+", cleaned.lower())).strip("_")
    if re.fullmatch(r"kolom_?\d+", slug):
        return "" if is_single_value_col else slug
    if is_single_value_col and slug in _GENERIC_VALUE_COL_SLUGS:
        return ""
    return slug


def _extract_table_rows(table: Dict[str, Any]) -> Tuple[List[str], List[Tuple[str, Dict[str, Any]]]]:
    """
    Normalizes table `kolom` and `records` (dict rows or list rows) into
    (value_col_names, [(row_label, {col_name: raw_value}), ...]).
    """
    cols = [str(c).strip() for c in _ensure_list(table.get("kolom")) if str(c).strip()]
    records = _ensure_list(table.get("records"))
    if not records:
        return [], []

    if isinstance(records[0], dict):
        if not cols:
            cols = [str(k).strip() for k in records[0].keys()]
        if not cols:
            return [], []
        label_idx = 1 if (len(cols) > 1 and cols[0].lower() in _INDEX_COL_NAMES) else 0
        label_col = cols[label_idx]
        value_cols = [c for idx, c in enumerate(cols) if idx > label_idx]
        extracted: List[Tuple[str, Dict[str, Any]]] = []
        for row in records:
            if not isinstance(row, dict):
                continue
            row_label = str(row.get(label_col) or "").strip()
            if not row_label:
                continue
            vals = {c: row.get(c) for c in value_cols if c in row}
            extracted.append((row_label, vals))
        return value_cols, extracted

    # List/tuple rows
    max_len = max((len(r) for r in records if isinstance(r, (list, tuple))), default=0)
    if not cols:
        cols = [f"Kolom {i + 1}" for i in range(max_len)]
    label_idx = 1 if (len(cols) > 1 and cols[0].lower() in _INDEX_COL_NAMES) else 0
    value_cols = [cols[i] if i < len(cols) else f"Kolom {i + 1}" for i in range(label_idx + 1, max(len(cols), max_len))]
    extracted_list: List[Tuple[str, Dict[str, Any]]] = []
    for row in records:
        if not isinstance(row, (list, tuple)) or len(row) <= label_idx:
            continue
        row_label = str(row[label_idx] or "").strip()
        if not row_label:
            continue
        vals: Dict[str, Any] = {}
        for offset, col_name in enumerate(value_cols):
            cell_idx = label_idx + 1 + offset
            if cell_idx < len(row):
                vals[col_name] = row[cell_idx]
        extracted_list.append((row_label, vals))
    return value_cols, extracted_list


def _effective_table_kecamatan(table: Dict[str, Any]) -> str:
    """
    Resolves effective kecamatan for a table, falling back to table_title/doc_title
    when metadata `kecamatan` is empty or holds the DB default 'Kabupaten Demak'.
    """
    raw_kec = str(table.get("kecamatan") or "").strip()
    norm_kec = normalize_kecamatan(raw_kec) if raw_kec else "Kabupaten Demak"
    if not raw_kec or norm_kec == "Kabupaten Demak":
        title = str(table.get("table_title") or "")
        doc_title = str(table.get("doc_title") or "")
        inferred = extract_kecamatan(title, fallback="") or extract_kecamatan(doc_title, fallback="")
        if inferred:
            return inferred
    return norm_kec


def _index_table_cells(table: Dict[str, Any]) -> Dict[Tuple[str, str, str, str, str], Dict[str, Any]]:
    """
    Indexes a table's numeric/nil cells by:
      (tahun, subperiod_tag, metric_slug, effective_kecamatan, normalized_row_key)
    """
    value_cols, rows = _extract_table_rows(table)
    if not value_cols or not rows:
        return {}

    table_title = str(table.get("table_title") or "")
    catatan = str(table.get("catatan") or "")
    table_subperiod = extract_subperiod_tag(f"{table_title} {catatan}")
    table_kec = _effective_table_kecamatan(table)
    table_years = extract_years(table.get("tahun") or "") or extract_years(table_title)
    single_table_year = table_years[0] if len(set(table_years)) == 1 else ""
    unit_norm, unit_raw = _infer_table_unit(table)
    is_single_val = len(value_cols) == 1

    col_meta: Dict[str, Tuple[str, str, str]] = {}
    for col_name in value_cols:
        col_years = extract_years(col_name)
        if len(col_years) == 1:
            cell_year = col_years[0]
        elif not col_years and single_table_year:
            cell_year = single_table_year
        else:
            continue
        col_subperiod = extract_subperiod_tag(col_name) or table_subperiod
        metric_slug = _col_metric_slug(col_name, is_single_val)
        col_meta[col_name] = (cell_year, col_subperiod, metric_slug)

    indexed: Dict[Tuple[str, str, str, str, str], Dict[str, Any]] = {}
    for row_label, val_map in rows:
        row_key = normalize_row_label(row_label)
        if not row_key:
            continue
        row_subperiod = extract_subperiod_tag(row_label)
        # If table is Kabupaten-level and row explicitly names a Demak kecamatan, scope to that kecamatan
        if table_kec == "Kabupaten Demak":
            row_kec = extract_kecamatan(row_label, fallback=table_kec)
        else:
            row_kec = table_kec

        for col_name, raw_val in val_map.items():
            if col_name not in col_meta:
                continue
            cell_year, col_subperiod, metric_slug = col_meta[col_name]
            eff_subperiod = row_subperiod or col_subperiod
            norm_val = normalize_stat_value(raw_val)
            if norm_val["kind"] == "text":
                continue
            key = (cell_year, eff_subperiod, metric_slug, row_kec.lower(), row_key)
            if key not in indexed:
                indexed[key] = {
                    "tahun": cell_year,
                    "subperiod": eff_subperiod,
                    "kecamatan": row_kec,
                    "row_label": row_label,
                    "col_label": col_name,
                    "raw_value": norm_val["raw"],
                    "norm_val": norm_val,
                    "unit_norm": unit_norm,
                    "unit_raw": unit_raw,
                }
    return indexed


def _format_diff_display(diff: float, is_percent: bool) -> str:
    if is_percent:
        return f"{diff:.2f}%"
    if diff >= 1000 or diff.is_integer():
        return f"{diff:,.2f}".rstrip("0").rstrip(".")
    return f"{diff:.4f}".rstrip("0").rstrip(".")


def _compare_cells(cell_a: Dict[str, Any], cell_b: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    unit_a = cell_a["unit_norm"]
    unit_b = cell_b["unit_norm"]
    if unit_a and unit_b and unit_a != unit_b:
        return {
            "severity": "MEDIUM",
            "diff_display": f"Satuan berbeda: {cell_a['unit_raw'] or unit_a} vs {cell_b['unit_raw'] or unit_b}",
            "details": {
                "conflict_kind": "UNIT_MISMATCH",
                "unit_a": unit_a,
                "unit_b": unit_b,
                "raw_unit_a": cell_a["unit_raw"],
                "raw_unit_b": cell_b["unit_raw"],
            },
        }

    va = cell_a["norm_val"]
    vb = cell_b["norm_val"]
    if va["kind"] == "nil" and vb["kind"] == "nil":
        return None

    if (va["kind"] == "nil" and vb["kind"] == "number" and vb["num"] == 0.0) or (
        vb["kind"] == "nil" and va["kind"] == "number" and va["num"] == 0.0
    ):
        return {
            "severity": "MEDIUM",
            "diff_display": "NIL (-) vs Nol (0)",
            "details": {"conflict_kind": "NIL_VS_ZERO"},
        }

    if va["kind"] == "nil" or vb["kind"] == "nil":
        return {
            "severity": "MEDIUM",
            "diff_display": f"{cell_a['raw_value'] or 'NIL'} vs {cell_b['raw_value'] or 'NIL'}",
            "details": {"conflict_kind": "NIL_VS_VALUE"},
        }

    num_a = float(va["num"])
    num_b = float(vb["num"])
    diff = abs(num_a - num_b)
    if diff <= 1e-6:
        return None

    rel = diff / max(abs(num_a), abs(num_b), 1e-9)
    is_percent = (
        unit_a == "persen"
        or unit_b == "persen"
        or "%" in cell_a["raw_value"]
        or "%" in cell_b["raw_value"]
    )
    if rel >= 0.05 or (is_percent and diff >= 0.2) or diff >= 100:
        severity = "HIGH"
    elif rel >= 0.01 or diff >= 0.05:
        severity = "MEDIUM"
    else:
        severity = "LOW"

    return {
        "severity": severity,
        "diff_display": _format_diff_display(diff, is_percent),
        "details": {
            "conflict_kind": "VALUE_MISMATCH",
            "num_a": num_a,
            "num_b": num_b,
            "abs_diff": round(diff, 6),
            "rel_diff": round(rel, 6),
        },
    }


def _build_finding(
    *,
    finding_type: str,
    severity: str,
    indicator_key: str,
    tahun: Optional[str] = None,
    kecamatan: Optional[str] = None,
    table_a: Optional[Dict[str, Any]] = None,
    table_b: Optional[Dict[str, Any]] = None,
    row_label: Optional[str] = None,
    col_label: Optional[str] = None,
    value_a: Optional[str] = None,
    value_b: Optional[str] = None,
    diff_display: Optional[str] = None,
    sample_question: Optional[str] = None,
    occurrence_count: int = 1,
    candidate_doc_ids: Optional[List[str]] = None,
    details: Optional[Dict[str, Any]] = None,
    subperiod: str = "",
) -> Dict[str, Any]:
    ta = table_a or {}
    tb = table_b or {}
    merged_details = dict(details or {})
    if subperiod and "subperiod" not in merged_details:
        merged_details["subperiod"] = subperiod
    finding: Dict[str, Any] = {
        "finding_type": finding_type,
        "severity": severity,
        "indicator_key": indicator_key,
        "tahun": tahun,
        "kecamatan": kecamatan,
        "doc_id_a": ta.get("doc_id"),
        "doc_title_a": ta.get("doc_title"),
        "halaman_a": ta.get("halaman"),
        "table_id_a": ta.get("table_id"),
        "table_number_a": ta.get("table_number"),
        "table_title_a": ta.get("table_title"),
        "doc_id_b": tb.get("doc_id"),
        "doc_title_b": tb.get("doc_title"),
        "halaman_b": tb.get("halaman"),
        "table_id_b": tb.get("table_id"),
        "table_number_b": tb.get("table_number"),
        "table_title_b": tb.get("table_title"),
        "row_label": row_label,
        "col_label": col_label,
        "value_a": value_a,
        "value_b": value_b,
        "diff_display": diff_display,
        "sample_question": sample_question,
        "occurrence_count": occurrence_count,
        "candidate_doc_ids": list(candidate_doc_ids or []),
        "details": merged_details,
    }
    fp = build_finding_fingerprint(finding, subperiod=subperiod)
    finding["finding_fingerprint"] = fp
    finding["finding_id"] = f"fnd_{fp[:12]}"
    return finding


def detect_cross_publication_conflicts(tables: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Detects statistical value, NIL-vs-zero, and unit/scale conflicts across different
    PDF publications sharing the same (indicator_key, kecamatan, subperiod_tag, year, row).
    """
    pdf_tables = [t for t in tables if not _is_api_table(t)]
    groups: Dict[Tuple[str, str, str], List[Tuple[Dict[str, Any], Dict[Any, Dict[str, Any]]]]] = {}

    for tbl in pdf_tables:
        title = str(tbl.get("table_title") or "")
        ind_key = normalize_indicator_key(title)
        kec = _effective_table_kecamatan(tbl)
        subperiod = extract_subperiod_tag(f"{title} {tbl.get('catatan') or ''}")
        cells = _index_table_cells(tbl)
        if not cells:
            continue
        groups.setdefault((ind_key, kec.lower(), subperiod), []).append((tbl, cells))

    findings: List[Dict[str, Any]] = []
    seen_fps = set()

    for (ind_key, _kec_low, _subperiod), entries in groups.items():
        if len(entries) < 2:
            continue
        for i in range(len(entries)):
            t_i, cells_i = entries[i]
            for j in range(i + 1, len(entries)):
                t_j, cells_j = entries[j]
                doc_i = str(t_i.get("doc_id") or "")
                doc_j = str(t_j.get("doc_id") or "")
                if not doc_i or not doc_j or doc_i == doc_j:
                    continue

                # Canonical pair ordering so findings & fingerprints stay deterministic
                if (doc_i, str(t_i.get("table_id") or "")) <= (doc_j, str(t_j.get("table_id") or "")):
                    ta, ca, tb, cb = t_i, cells_i, t_j, cells_j
                else:
                    ta, ca, tb, cb = t_j, cells_j, t_i, cells_i

                for key in set(ca.keys()) & set(cb.keys()):
                    cell_a = ca[key]
                    cell_b = cb[key]
                    cmp_res = _compare_cells(cell_a, cell_b)
                    if not cmp_res:
                        continue
                    finding = _build_finding(
                        finding_type="CROSS_PUBLICATION",
                        severity=cmp_res["severity"],
                        indicator_key=ind_key,
                        tahun=cell_a["tahun"],
                        kecamatan=cell_a["kecamatan"],
                        table_a=ta,
                        table_b=tb,
                        row_label=cell_a["row_label"],
                        col_label=cell_a["col_label"],
                        value_a=cell_a["raw_value"],
                        value_b=cell_b["raw_value"],
                        diff_display=cmp_res["diff_display"],
                        details=cmp_res["details"],
                        subperiod=cell_a["subperiod"],
                    )
                    if finding["finding_fingerprint"] not in seen_fps:
                        seen_fps.add(finding["finding_fingerprint"])
                        findings.append(finding)

    return findings


def _informative_tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", str(text or "").lower())
    return {
        w for w in words
        if len(w) >= 3 and w not in _TITLE_STOPWORDS and not w.isdigit()
    }


def _tables_match_pdf_vs_api(pdf_tbl: Dict[str, Any], api_tbl: Dict[str, Any]) -> Tuple[bool, str]:
    pdf_title = str(pdf_tbl.get("table_title") or "")
    api_title = str(api_tbl.get("table_title") or "")

    pdf_kec = _effective_table_kecamatan(pdf_tbl)
    api_kec = _effective_table_kecamatan(api_tbl)
    if pdf_kec != api_kec and "Kabupaten Demak" not in (pdf_kec, api_kec):
        return False, ""

    pdf_sub = extract_subperiod_tag(f"{pdf_title} {pdf_tbl.get('catatan') or ''}")
    api_sub = extract_subperiod_tag(f"{api_title} {api_tbl.get('catatan') or ''}")
    if pdf_sub != api_sub:
        return False, ""

    ind_pdf = normalize_indicator_key(pdf_title)
    ind_api = normalize_indicator_key(api_title)
    if ind_pdf == ind_api and ind_pdf != "unknown_indicator":
        return True, ind_pdf

    # Guard: never pair two tables that explicitly belong to different canonical indicators
    if ind_pdf in CANONICAL_INDICATOR_KEYS and ind_api in CANONICAL_INDICATOR_KEYS and ind_pdf != ind_api:
        return False, ""

    pdf_tokens = _informative_tokens(pdf_title)
    api_tokens = _informative_tokens(f"{api_title} {api_tbl.get('submenu_name') or ''}")
    if not pdf_tokens or not api_tokens:
        return False, ""

    overlap = pdf_tokens & api_tokens
    union = pdf_tokens | api_tokens
    jaccard = len(overlap) / len(union) if union else 0.0
    if len(overlap) >= 2 and jaccard >= 0.40:
        return True, ind_api
    return False, ""


def detect_pdf_vs_api_conflicts(tables: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Pairs Official BPS Web API tables against PDF-extracted tables and flags
    cell-level discrepancies with exact publication/page vs API table locations.
    """
    pdf_entries = [(t, _index_table_cells(t)) for t in tables if not _is_api_table(t)]
    api_entries = [(t, _index_table_cells(t)) for t in tables if _is_api_table(t)]

    findings: List[Dict[str, Any]] = []
    seen_fps = set()

    for api_tbl, api_cells in api_entries:
        if not api_cells:
            continue
        for pdf_tbl, pdf_cells in pdf_entries:
            if not pdf_cells:
                continue
            matched, ind_key = _tables_match_pdf_vs_api(pdf_tbl, api_tbl)
            if not matched:
                continue

            for key in set(pdf_cells.keys()) & set(api_cells.keys()):
                cell_pdf = pdf_cells[key]
                cell_api = api_cells[key]
                cmp_res = _compare_cells(cell_pdf, cell_api)
                if not cmp_res:
                    continue
                details = dict(cmp_res["details"])
                details["source_type_a"] = pdf_tbl.get("source_type") or "pdf_extraction"
                details["source_type_b"] = api_tbl.get("source_type")

                finding = _build_finding(
                    finding_type="PDF_VS_API",
                    severity=cmp_res["severity"],
                    indicator_key=ind_key,
                    tahun=cell_pdf["tahun"],
                    kecamatan=cell_pdf["kecamatan"],
                    table_a=pdf_tbl,
                    table_b=api_tbl,
                    row_label=cell_pdf["row_label"],
                    col_label=cell_pdf["col_label"],
                    value_a=cell_pdf["raw_value"],
                    value_b=cell_api["raw_value"],
                    diff_display=cmp_res["diff_display"],
                    details=details,
                    subperiod=cell_pdf["subperiod"],
                )
                if finding["finding_fingerprint"] not in seen_fps:
                    seen_fps.add(finding["finding_fingerprint"])
                    findings.append(finding)

    return findings


def _check_year_sequence_anomaly(kolom: List[Any]) -> Optional[str]:
    """Detects duplicate identical year columns or mixed-direction (non-monotonic) year sequences."""
    cols = [str(c).strip() for c in _ensure_list(kolom) if str(c).strip()]
    seen_cols = set()
    by_series: Dict[Tuple[str, str], List[int]] = {}

    for col in cols:
        years = extract_years(col)
        if len(years) != 1:
            continue
        yr = int(years[0])
        sub = extract_subperiod_tag(col)
        slug = _col_metric_slug(col, is_single_value_col=False)
        sig = (yr, sub, slug)
        if sig in seen_cols:
            return f"Kolom tahun duplikat terdeteksi: '{col}'"
        seen_cols.add(sig)

        series_key = (sub, slug)
        by_series.setdefault(series_key, []).append(yr)

    for years_seq in by_series.values():
        if len(years_seq) >= 3:
            is_asc = all(years_seq[idx] < years_seq[idx + 1] for idx in range(len(years_seq) - 1))
            is_desc = all(years_seq[idx] > years_seq[idx + 1] for idx in range(len(years_seq) - 1))
            if not (is_asc or is_desc):
                seq_str = " -> ".join(str(y) for y in years_seq)
                return f"Urutan kolom tahun tidak monoton ({seq_str})"

    return None


def detect_extraction_anomalies(
    tables: List[Dict[str, Any]],
    publications: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Flags processed publications with 0 extracted tables, plus PDF tables with
    merged numeric columns or duplicate/out-of-order year sequences.
    """
    findings: List[Dict[str, Any]] = []
    seen_fps = set()

    for pub in publications or []:
        pub_id = str(pub.get("publication_id") or pub.get("doc_id") or "")
        category = str(pub.get("category") or "")
        if not pub_id or category == "Web API BPS" or pub_id.startswith("bps_api"):
            continue
        status = str(pub.get("extraction_status") or "").upper()
        total_extracted = pub.get("total_tables_extracted")
        if status == "PROCESSED" and (total_extracted == 0 or total_extracted is None):
            title = str(pub.get("title") or "")
            years = extract_years(pub.get("release_date") or title)
            pub_as_table = {
                "doc_id": pub_id,
                "doc_title": title,
                "halaman": None,
                "table_id": None,
                "table_number": None,
                "table_title": None,
            }
            finding = _build_finding(
                finding_type="EXTRACTION_ANOMALY",
                severity="HIGH",
                indicator_key="empty_extraction",
                tahun=years[0] if years else None,
                kecamatan=extract_kecamatan(title),
                table_a=pub_as_table,
                diff_display="0 tabel terekstrak (PROCESSED)",
                details={
                    "anomaly_type": "EMPTY_EXTRACTION",
                    "extraction_status": status,
                    "total_tables_extracted": 0,
                },
            )
            if finding["finding_fingerprint"] not in seen_fps:
                seen_fps.add(finding["finding_fingerprint"])
                findings.append(finding)

    for tbl in tables or []:
        if _is_api_table(tbl):
            continue
        title = str(tbl.get("table_title") or "")
        ind_key = normalize_indicator_key(title)
        years = extract_years(tbl.get("tahun") or title)
        tahun = years[0] if years else None
        kec = _effective_table_kecamatan(tbl)

        merged_warning = _detect_merged_column_warning(tbl.get("records"))
        if merged_warning:
            finding = _build_finding(
                finding_type="EXTRACTION_ANOMALY",
                severity="HIGH",
                indicator_key=ind_key,
                tahun=tahun,
                kecamatan=kec,
                table_a=tbl,
                diff_display="Terindikasi kolom tergabung (merged columns)",
                details={
                    "anomaly_type": "MERGED_COLUMNS",
                    "warning": merged_warning,
                },
            )
            if finding["finding_fingerprint"] not in seen_fps:
                seen_fps.add(finding["finding_fingerprint"])
                findings.append(finding)

        year_reason = _check_year_sequence_anomaly(tbl.get("kolom"))
        if year_reason:
            finding = _build_finding(
                finding_type="EXTRACTION_ANOMALY",
                severity="MEDIUM",
                indicator_key=ind_key,
                tahun=tahun,
                kecamatan=kec,
                table_a=tbl,
                diff_display=year_reason,
                details={
                    "anomaly_type": "YEAR_SEQUENCE_ANOMALY",
                    "reason": year_reason,
                    "kolom": _ensure_list(tbl.get("kolom")),
                },
            )
            if finding["finding_fingerprint"] not in seen_fps:
                seen_fps.add(finding["finding_fingerprint"])
                findings.append(finding)

    return findings


def _pair_chat_turns(messages: List[Dict[str, Any]]) -> List[Tuple[str, str]]:
    """Pairs consecutive user->assistant turns per session_id (or pre-paired dicts)."""
    turns: List[Tuple[str, str]] = []
    last_user_by_session: Dict[str, str] = {}

    for msg in messages or []:
        if "question" in msg and "answer" in msg:
            q = str(msg.get("question") or "").strip()
            a = str(msg.get("answer") or "").strip()
            if q and a:
                turns.append((q, a))
            continue

        sid = str(msg.get("session_id") or "_default")
        role = str(msg.get("role") or "").strip().lower()
        content = str(msg.get("content") or "").strip()
        if not content:
            continue
        if role == "user":
            last_user_by_session[sid] = content
        elif role == "assistant" and sid in last_user_by_session:
            turns.append((last_user_by_session.pop(sid), content))

    return turns


def _find_candidate_docs(
    question: str,
    indicator_key: str,
    target_year: str,
    target_kec: str,
    publications: List[Dict[str, Any]],
    tables: List[Dict[str, Any]],
) -> List[str]:
    q_tokens = _informative_tokens(question)
    doc_scores: Dict[str, int] = {}

    for tbl in tables or []:
        doc_id = str(tbl.get("doc_id") or "").strip()
        if not doc_id:
            continue
        tbl_title = str(tbl.get("table_title") or "")
        doc_title = str(tbl.get("doc_title") or "")
        tbl_ind = normalize_indicator_key(tbl_title)
        tbl_years = set(extract_years(f"{tbl.get('tahun') or ''} {tbl_title} {doc_title}"))
        tbl_tokens = _informative_tokens(f"{tbl_title} {doc_title}")

        topic_match = (indicator_key != "unknown_indicator" and tbl_ind == indicator_key) or bool(q_tokens & tbl_tokens)
        if not topic_match:
            continue

        score = 2 if (indicator_key != "unknown_indicator" and tbl_ind == indicator_key) else 1
        if target_year and target_year in tbl_years:
            score += 3
        elif target_year and tbl_years and target_year not in tbl_years:
            continue

        if target_kec != "Kabupaten Demak" and _effective_table_kecamatan(tbl) == target_kec:
            score += 1
        doc_scores[doc_id] = max(doc_scores.get(doc_id, 0), score)

    for pub in publications or []:
        doc_id = str(pub.get("publication_id") or pub.get("doc_id") or "").strip()
        if not doc_id:
            continue
        title = str(pub.get("title") or "")
        pub_years = set(extract_years(f"{title} {pub.get('release_date') or ''}"))
        pub_tokens = _informative_tokens(title)

        if target_year and pub_years and target_year not in pub_years:
            continue

        is_general_dda = "dalam angka" in title.lower()
        topic_overlap = bool(q_tokens & pub_tokens) or (
            indicator_key != "unknown_indicator" and normalize_indicator_key(title) == indicator_key
        )
        if not topic_overlap and not (is_general_dda and target_year and target_year in pub_years):
            continue

        score = 2 if topic_overlap else 1
        if target_year and target_year in pub_years:
            score += 2
        doc_scores[doc_id] = max(doc_scores.get(doc_id, 0), score)

    ranked = sorted(doc_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [doc_id for doc_id, _ in ranked[:5]]


def detect_chat_blind_spots(
    messages: List[Dict[str, Any]],
    publications: List[Dict[str, Any]],
    tables: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Aggregates user->assistant turns where the assistant reported missing data,
    counting frequency per (indicator_key, tahun, kecamatan) and attaching matching
    candidate_doc_ids from publications/tables.
    """
    turns = _pair_chat_turns(messages)
    grouped: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    for question, answer in turns:
        if not _MISSING_DATA_RE.search(answer):
            continue
        years = extract_years(question)
        tahun = years[0] if years else ""
        kecamatan = extract_kecamatan(question)
        ind_key = normalize_indicator_key(question)
        candidates = _find_candidate_docs(
            question=question,
            indicator_key=ind_key,
            target_year=tahun,
            target_kec=kecamatan,
            publications=publications,
            tables=tables,
        )

        g_key = (ind_key, tahun, kecamatan)
        bucket = grouped.get(g_key)
        if not bucket:
            grouped[g_key] = {
                "indicator_key": ind_key,
                "tahun": tahun or None,
                "kecamatan": kecamatan,
                "sample_question": question,
                "occurrence_count": 1,
                "candidate_doc_ids": list(candidates),
            }
        else:
            bucket["occurrence_count"] += 1
            for cid in candidates:
                if cid not in bucket["candidate_doc_ids"]:
                    bucket["candidate_doc_ids"].append(cid)

    findings: List[Dict[str, Any]] = []
    for bucket in grouped.values():
        candidates = bucket["candidate_doc_ids"][:5]
        occ = bucket["occurrence_count"]
        severity = "HIGH" if (candidates or occ >= 3) else "MEDIUM"
        diff_display = (
            f"{occ}x pertanyaan gagal dijawab; {len(candidates)} dokumen kandidat"
            if candidates
            else f"{occ}x pertanyaan gagal dijawab (belum ada dokumen kandidat)"
        )
        findings.append(
            _build_finding(
                finding_type="CHAT_BLIND_SPOT",
                severity=severity,
                indicator_key=bucket["indicator_key"],
                tahun=bucket["tahun"],
                kecamatan=bucket["kecamatan"],
                diff_display=diff_display,
                sample_question=bucket["sample_question"],
                occurrence_count=occ,
                candidate_doc_ids=candidates,
                details={
                    "candidate_count": len(candidates),
                    "occurrence_count": occ,
                },
            )
        )

    return findings
