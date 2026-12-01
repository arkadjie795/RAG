"""
Parser & Normalizer for Official BPS Web API Static & Dynamic Statistical Tables.
Resolves full Menu (subcat) -> Submenu (subject) -> Subsubmenu (subcsa) hierarchy,
parses HTML excel tables with colspan/rowspan via Python stdlib HTMLParser,
decodes dynamic datacontent composite keys, and preserves BPS NIL ('-') vs ZERO (0).
"""
import html
import re
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple

from modules.extraction.table_cleaner import TableCleaner


class _TableHTMLGridParser(HTMLParser):
    """Lightweight stdlib HTML <table> parser resolving colspan and rowspan into a 2D grid."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.grid: List[List[str]] = []
        self._in_table = False
        self._table_done = False
        self._in_row = False
        self._in_cell = False
        self._cell_chunks: List[str] = []
        self._colspan = 1
        self._rowspan = 1
        self._cur_row: List[Optional[str]] = []
        self._pending_spans: Dict[Tuple[int, int], str] = {}
        self._row_idx = 0
        self._col_idx = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t == "table" and not self._table_done:
            self._in_table = True
            return
        if not self._in_table or self._table_done:
            return
        if t == "tr":
            self._in_row = True
            self._cur_row = []
            self._col_idx = 0
        elif t in ("td", "th") and self._in_row:
            self._in_cell = True
            self._cell_chunks = []
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            try:
                self._colspan = max(1, int(attr_map.get("colspan") or 1))
            except ValueError:
                self._colspan = 1
            try:
                self._rowspan = max(1, int(attr_map.get("rowspan") or 1))
            except ValueError:
                self._rowspan = 1
        elif t == "br" and self._in_cell:
            self._cell_chunks.append(" ")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if not self._in_table or self._table_done:
            return
        if t in ("td", "th") and self._in_cell:
            self._in_cell = False
            raw_text = "".join(self._cell_chunks).replace("\xa0", " ")
            cell_text = re.sub(r"\s+", " ", raw_text).strip()

            # Advance past cells already filled by previous rowspans
            while (self._row_idx, self._col_idx) in self._pending_spans:
                self._cur_row.append(self._pending_spans.pop((self._row_idx, self._col_idx)))
                self._col_idx += 1

            for r_off in range(self._rowspan):
                for c_off in range(self._colspan):
                    target_c = self._col_idx + c_off
                    if r_off == 0:
                        self._cur_row.append(cell_text)
                    else:
                        self._pending_spans[(self._row_idx + r_off, target_c)] = cell_text
            self._col_idx += self._colspan
        elif t == "tr" and self._in_row:
            while (self._row_idx, self._col_idx) in self._pending_spans:
                self._cur_row.append(self._pending_spans.pop((self._row_idx, self._col_idx)))
                self._col_idx += 1
            if self._cur_row:
                self.grid.append([c or "" for c in self._cur_row])
                self._row_idx += 1
            self._in_row = False
        elif t == "table":
            self._in_table = False
            self._table_done = True

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cell_chunks.append(data)


def _normalize_api_cell(val: Any) -> Any:
    """Preserves BPS statistical symbols ('-', '0', float/int) and strips noise cleanly."""
    if val is None:
        return "-"
    if isinstance(val, bool):
        return str(val)
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(val) if val.is_integer() else val

    text = re.sub(r"\s+", " ", str(val).replace("\xa0", " ")).strip()
    if text in ("", "-", "–", "—"):
        return "-"
    if text in ("...", "…", "NA", "N/A"):
        return text
    if text == "0":
        return 0
    if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
        num = float(text)
        return int(num) if num.is_integer() else num
    return TableCleaner.normalize_merged_words(text)


def _infer_year_from_texts(*texts: Optional[str]) -> str:
    for txt in texts:
        if not txt:
            continue
        years = re.findall(r"\b(19\d{2}|20\d{2})\b", str(txt))
        if years:
            return years[-1]
    return ""


def _infer_kecamatan_from_title(title: str) -> str:
    m = re.search(r"\bKecamatan\s+([A-Za-z]+)\b", title or "", re.IGNORECASE)
    if m:
        return f"Kecamatan {m.group(1).title()}"
    return "Kabupaten Demak"


class BPSTableApiParser:
    """Transforms BPS Web API static and dynamic tables into normalized JSONB + taxonomy records."""

    @staticmethod
    def build_taxonomy_lookup(
        subcategories: Optional[List[Dict[str, Any]]] = None,
        subjects: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Builds lookup maps from sub_id -> subject -> subcat for Menu/Submenu resolution."""
        subcat_by_id: Dict[int, str] = {}
        for sc in subcategories or []:
            if sc.get("subcat_id") is not None:
                subcat_by_id[int(sc["subcat_id"])] = str(sc.get("title") or "").strip()

        subject_by_id: Dict[int, Dict[str, Any]] = {}
        for subj in subjects or []:
            if subj.get("sub_id") is None:
                continue
            sid = int(subj["sub_id"])
            sc_id = subj.get("subcat_id")
            sc_name = str(subj.get("subcat") or "").strip()
            if not sc_name and sc_id is not None:
                sc_name = subcat_by_id.get(int(sc_id), "")
            subject_by_id[sid] = {
                "sub_id": sid,
                "submenu_name": str(subj.get("title") or "").strip(),
                "subcat_id": sc_id,
                "menu_name": sc_name or "Umum",
            }
        return {"subcat_by_id": subcat_by_id, "subject_by_id": subject_by_id}

    @staticmethod
    def resolve_hierarchy(
        sub_id: Any = None,
        subcsa_id: Any = None,
        subcsa_name: Optional[str] = None,
        fallback_sub_name: Optional[str] = None,
        turvar_labels: Optional[List[str]] = None,
        taxonomy_lookup: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Resolves Menu (subcat) -> Submenu (subject) -> Subsubmenu (subcsa) breadcrumbs."""
        subject_map = (taxonomy_lookup or {}).get("subject_by_id", {})
        subj_entry = None
        if sub_id is not None:
            try:
                subj_entry = subject_map.get(int(sub_id))
            except (TypeError, ValueError):
                subj_entry = None

        menu_name = (subj_entry or {}).get("menu_name") or "Umum"
        submenu_name = (subj_entry or {}).get("submenu_name") or (fallback_sub_name or "").strip() or "Umum"
        subsubmenu_name = (subcsa_name or "").strip() or submenu_name

        cleaned_turvars = [
            str(lbl).strip()
            for lbl in (turvar_labels or [])
            if str(lbl).strip() and str(lbl).strip().lower() != "tidak ada"
        ]

        return {
            "menu_name": menu_name,
            "submenu_name": submenu_name,
            "subsubmenu_name": subsubmenu_name,
            "api_hierarchy": {
                "subcat_id": (subj_entry or {}).get("subcat_id"),
                "menu_name": menu_name,
                "sub_id": sub_id,
                "submenu_name": submenu_name,
                "subcsa_id": subcsa_id,
                "subsubmenu_name": subsubmenu_name,
                "turvar_labels": cleaned_turvars,
            },
        }

    def _parse_html_grid(self, raw_html: str) -> Tuple[List[List[str]], str, str]:
        """Parses escaped BPS Excel HTML <table> into trimmed matrix plus extracted sumber/catatan."""
        unescaped = html.unescape(raw_html or "")
        parser = _TableHTMLGridParser()
        parser.feed(unescaped)
        parser.close()

        grid = parser.grid
        if not grid:
            return [], "", ""

        max_cols = max(len(r) for r in grid)
        padded = [r + [""] * (max_cols - len(r)) for r in grid]

        # Drop completely empty columns
        non_empty_col_indices = [
            c for c in range(max_cols) if any(str(row[c]).strip() for row in padded)
        ]
        if not non_empty_col_indices:
            return [], "", ""
        trimmed = [[row[c].strip() for c in non_empty_col_indices] for row in padded]

        # Drop completely empty rows
        non_empty_rows = [row for row in trimmed if any(cell for cell in row)]
        if not non_empty_rows:
            return [], "", ""

        # Extract bottom Sumber / Catatan footer rows
        sumber = ""
        catatan_parts: List[str] = []
        while non_empty_rows:
            last = non_empty_rows[-1]
            non_blank_cells = [c for c in last if c]
            first_low = non_blank_cells[0].lower() if non_blank_cells else ""
            if len(non_blank_cells) == 1 and (
                first_low.startswith("sumber")
                or first_low.startswith("source")
                or first_low.startswith("catatan")
                or first_low.startswith("keterangan")
            ):
                txt = non_blank_cells[0]
                if first_low.startswith(("sumber", "source")):
                    sumber = re.sub(r"^(?:sumber|source)\s*:\s*", "", txt, flags=re.IGNORECASE).strip()
                else:
                    catatan_parts.insert(0, re.sub(r"^(?:catatan|keterangan)\s*:\s*", "", txt, flags=re.IGNORECASE).strip())
                non_empty_rows.pop()
            else:
                break

        # Drop top full-width title banner row if row 0 is a single repeating title phrase
        if len(non_empty_rows) >= 3:
            unique_top = {c for c in non_empty_rows[0] if c}
            if len(unique_top) == 1 and len(non_empty_rows[0]) > 1:
                non_empty_rows.pop(0)

        return non_empty_rows, sumber, " | ".join(catatan_parts)

    def _split_headers_and_body(self, matrix: List[List[str]]) -> Tuple[List[str], List[List[str]]]:
        """Detects multi-level header depth vs numeric/data body rows and flattens column headers."""
        if len(matrix) < 2:
            return [], []

        num_re = re.compile(r"^-?\d+(?:[\.,]\d+)?%?$")
        header_end = 1
        for idx in range(1, min(4, len(matrix) - 1)):
            row = matrix[idx]
            # Data starts once we see numeric cells or typical '-' data cells (excluding 4-digit header years)
            data_like = sum(
                1
                for c in row[1:]
                if c and (
                    (num_re.match(c) and not re.fullmatch(r"(?:19|20)\d{2}", c))
                    or c in ("-", "–", "—", "...", "…")
                )
            )
            if data_like > 0:
                break
            # Heuristic: another header row if any adjacent cells in this row match top row's span
            if idx == 1 and (len(set(matrix[0][1:])) < len(matrix[0][1:]) or any(matrix[0][c] == matrix[1][c] for c in range(len(row)))):
                header_end = 2
            else:
                break

        header_rows = matrix[:header_end]
        body_rows = matrix[header_end:]

        ncols = len(matrix[0])
        kolom: List[str] = []
        seen_cols: Dict[str, int] = {}
        for col_idx in range(ncols):
            parts: List[str] = []
            for h_row in header_rows:
                val = (h_row[col_idx] or "").strip()
                if val and (not parts or val != parts[-1]):
                    parts.append(val)
            col_name = " - ".join(parts) if parts else f"Kolom {col_idx + 1}"
            if col_name in seen_cols:
                seen_cols[col_name] += 1
                col_name = f"{col_name} ({seen_cols[col_name]})"
            else:
                seen_cols[col_name] = 1
            kolom.append(col_name)

        return kolom, body_rows

    def parse_statictable_payload(
        self,
        meta: Dict[str, Any],
        view_payload: Dict[str, Any],
        taxonomy_lookup: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Parses a BPS static table detail payload into a standard database/RAG table record."""
        table_id_raw = view_payload.get("table_id") or meta.get("table_id")
        if table_id_raw is None:
            return None

        title = str(view_payload.get("title") or meta.get("title") or "").strip()
        if not title:
            return None

        raw_html = str(view_payload.get("table") or "")
        matrix, sumber, catatan = self._parse_html_grid(raw_html)
        if not matrix or len(matrix) < 2:
            return None

        kolom, body_rows = self._split_headers_and_body(matrix)
        if not kolom or not body_rows:
            return None

        records: List[Dict[str, Any]] = []
        for row in body_rows:
            if not any(cell.strip() for cell in row):
                continue
            rec = {kolom[i]: _normalize_api_cell(row[i] if i < len(row) else "") for i in range(len(kolom))}
            records.append(rec)

        if not records:
            return None

        hierarchy = self.resolve_hierarchy(
            sub_id=view_payload.get("sub_id"),
            subcsa_id=view_payload.get("subcsa_id") or meta.get("subj_id"),
            subcsa_name=view_payload.get("subcsa") or meta.get("subj"),
            fallback_sub_name=meta.get("subj"),
            taxonomy_lookup=taxonomy_lookup,
        )
        hierarchy["api_hierarchy"].update({
            "api_table_id": str(table_id_raw),
            "updt_date": view_payload.get("updt_date") or meta.get("updt_date"),
            "excel_url": view_payload.get("excel") or meta.get("excel"),
        })

        return {
            "table_id": f"bps_static_{table_id_raw}",
            "tabel_id": f"bps_static_{table_id_raw}",
            "table_number": f"API-S-{table_id_raw}",
            "judul_tabel": title,
            "table_title": title,
            "source_type": "bps_api_statictable",
            "halaman": 1,
            "kecamatan": _infer_kecamatan_from_title(title),
            "tahun": _infer_year_from_texts(title, view_payload.get("updt_date"), meta.get("updt_date")),
            "satuan": "Lihat Header/Judul",
            "sumber": sumber or "BPS Kabupaten Demak (Web API Tabel Statis)",
            "catatan": catatan,
            "kolom": kolom,
            "jumlah_baris": len(records),
            "records": records,
            **hierarchy,
        }

    def parse_dynamic_data_payload(
        self,
        var_meta: Dict[str, Any],
        data_payload: Dict[str, Any],
        taxonomy_lookup: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Decodes BPS dynamic model/data composite keys into a 2D table with full taxonomy."""
        if not data_payload or data_payload.get("status") != "OK":
            return None

        var_items = data_payload.get("var") or []
        var_info = var_items[0] if var_items else {}
        var_val = var_info.get("val", var_meta.get("var_id"))
        if var_val is None:
            return None

        title = str(var_info.get("label") or var_meta.get("title") or "").strip()
        vervar_list = data_payload.get("vervar") or []
        turvar_list = data_payload.get("turvar") or [{"val": "0", "label": "Tidak ada"}]
        tahun_list = data_payload.get("tahun") or []
        turtahun_list = data_payload.get("turtahun") or [{"val": 0, "label": "Tahun"}]
        datacontent = data_payload.get("datacontent") or {}

        if not vervar_list or not tahun_list:
            return None

        row_dim_label = str(data_payload.get("labelvervar") or "Kategori").strip() or "Kategori"
        has_real_turvar = len(turvar_list) > 1 or (
            len(turvar_list) == 1
            and str(turvar_list[0].get("val", "0")) != "0"
            and str(turvar_list[0].get("label", "")).strip().lower() != "tidak ada"
        )
        has_real_turtahun = len(turtahun_list) > 1 or (
            len(turtahun_list) == 1
            and str(turtahun_list[0].get("val", "0")) != "0"
            and str(turtahun_list[0].get("label", "")).strip().lower() != "tahun"
        )

        # Build ordered column specs: (col_name, turvar_val, tahun_val, turtahun_val)
        col_specs: List[Tuple[str, str, str, str]] = []
        for tv in turvar_list:
            tv_val = str(tv.get("val", "0"))
            tv_lbl = str(tv.get("label") or "").strip()
            for yr in tahun_list:
                yr_val = str(yr.get("val"))
                yr_lbl = str(yr.get("label") or yr.get("th") or yr_val).strip()
                for ty in turtahun_list:
                    ty_val = str(ty.get("val", "0"))
                    ty_lbl = str(ty.get("label") or "").strip()
                    parts: List[str] = []
                    if has_real_turvar and tv_lbl:
                        parts.append(tv_lbl)
                    if yr_lbl:
                        parts.append(yr_lbl)
                    if has_real_turtahun and ty_lbl:
                        parts.append(ty_lbl)
                    col_name = " - ".join(parts) if parts else yr_val
                    col_specs.append((col_name, tv_val, yr_val, ty_val))

        kolom = [row_dim_label] + [spec[0] for spec in col_specs]
        records: List[Dict[str, Any]] = []
        var_str = str(var_val)

        for vv in vervar_list:
            vv_val = str(vv.get("val"))
            vv_lbl = str(vv.get("label") or vv_val).strip()
            rec: Dict[str, Any] = {row_dim_label: vv_lbl}
            for col_name, tv_val, yr_val, ty_val in col_specs:
                composite_key = f"{vv_val}{var_str}{tv_val}{yr_val}{ty_val}"
                raw_val = datacontent.get(composite_key)
                rec[col_name] = "-" if raw_val is None else _normalize_api_cell(raw_val)
            records.append(rec)

        subject_items = data_payload.get("subject") or []
        subcsa_from_data = subject_items[0] if subject_items else {}
        hierarchy = self.resolve_hierarchy(
            sub_id=var_meta.get("sub_id"),
            subcsa_id=var_meta.get("subcsa_id") or subcsa_from_data.get("val"),
            subcsa_name=var_meta.get("subcsa_name") or subcsa_from_data.get("label"),
            fallback_sub_name=var_meta.get("sub_name") or var_info.get("subj"),
            turvar_labels=[str(tv.get("label") or "") for tv in turvar_list],
            taxonomy_lookup=taxonomy_lookup,
        )
        hierarchy["api_hierarchy"].update({
            "var_id": str(var_val),
            "labelvervar": row_dim_label,
            "tahun_labels": [str(yr.get("label") or yr.get("th") or "") for yr in tahun_list],
            "last_update": data_payload.get("last_update"),
        })

        years_str = [str(yr.get("label") or yr.get("th") or "") for yr in tahun_list]
        tahun_summary = years_str[-1] if len(years_str) == 1 else f"{years_str[0]}-{years_str[-1]}" if years_str else ""

        return {
            "table_id": f"bps_dyn_{var_val}",
            "tabel_id": f"bps_dyn_{var_val}",
            "table_number": f"API-D-{var_val}",
            "judul_tabel": title,
            "table_title": title,
            "source_type": "bps_api_dynamic",
            "halaman": 1,
            "kecamatan": _infer_kecamatan_from_title(title),
            "tahun": tahun_summary or _infer_year_from_texts(title),
            "satuan": str(var_info.get("unit") or var_meta.get("unit") or "N/A").strip() or "N/A",
            "sumber": str(var_info.get("note") or var_meta.get("notes") or "BPS Kabupaten Demak (Web API Tabel Dinamis)").strip(),
            "catatan": str(var_info.get("def") or var_meta.get("def") or "").strip(),
            "kolom": kolom,
            "jumlah_baris": len(records),
            "records": records,
            **hierarchy,
        }
