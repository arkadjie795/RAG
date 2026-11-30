"""
BPS Table Extractor Module.
Extracts complex and borderless tables from BPS PDFs using pdfplumber, captures contextual
titles, footnotes, and units, and transforms them into cleaned DataFrames.
"""
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import pdfplumber
import pandas as pd
from loguru import logger

from modules.extraction.table_cleaner import TableCleaner
from config.settings import settings


class BPSTableExtractor:
    """Extracts and contextualizes tables from BPS publication PDFs."""

    def __init__(self):
        self.cleaner = TableCleaner()

    @staticmethod
    def is_clean_char(obj: Dict[str, Any]) -> bool:
        """Filters out rotated or oversized watermark characters without modifying genuine content."""
        if obj.get("object_type") == "char":
            m = obj.get("matrix", (1, 0, 0, 1))
            # Diagonal or rotated character (BPS watermark is diagonal dir (0.7071, -0.7071))
            if abs(m[1]) > 0.05 or abs(m[2]) > 0.05:
                return False
            # Big watermark font size (> 18 pt)
            if obj.get("size", 0) > 18:
                return False
            # Explicit domain text
            if "demakkab" in obj.get("text", "").lower():
                return False
        return True

    @staticmethod
    def _safe_extract_text(page_or_crop: Any, layout: bool = False, x_tolerance: int = 2) -> str:
        """Extracts text with x_tolerance=2 when supported, falling back gracefully for mocks/older APIs."""
        try:
            return page_or_crop.extract_text(layout=layout, x_tolerance=x_tolerance) or ""
        except TypeError:
            return page_or_crop.extract_text(layout=layout) or ""

    @staticmethod
    def _safe_extract_words(page_or_crop: Any, x_tolerance: int = 2, y_tolerance: int = 3) -> List[Dict[str, Any]]:
        """Extracts word bounding boxes with tight x_tolerance, falling back gracefully if unsupported."""
        try:
            words = page_or_crop.extract_words(x_tolerance=x_tolerance, y_tolerance=y_tolerance)
        except TypeError:
            words = page_or_crop.extract_words()
        return words if isinstance(words, list) else []

    @staticmethod
    def _effective_data_col_count(raw_matrix: List[List[Any]]) -> int:
        """Counts columns that have at least one non-empty data cell below the header."""
        if not raw_matrix or len(raw_matrix) < 2:
            return len(raw_matrix[0]) if raw_matrix and raw_matrix[0] else 0
        header_depth = TableCleaner.detect_header_rows(raw_matrix)
        data_rows = raw_matrix[header_depth:]
        if not data_rows:
            return len(raw_matrix[0]) if raw_matrix[0] else 0
        non_empty_cols = {
            c_idx
            for row in data_rows
            for c_idx, cell in enumerate(row)
            if cell is not None and str(cell).strip() != ""
        }
        return len(non_empty_cols)

    @staticmethod
    def _has_merged_numeric_cells(raw_matrix: List[List[Any]]) -> bool:
        """Returns True if >= 2 data rows contain cells with 3+ space-separated numeric tokens."""
        if not raw_matrix or len(raw_matrix) < 3:
            return False
        header_depth = TableCleaner.detect_header_rows(raw_matrix)
        data_rows = raw_matrix[header_depth:]
        if len(data_rows) < 2:
            return False

        rows_with_merged = 0
        for row in data_rows:
            has_merged = False
            for cell in row:
                if cell is None:
                    continue
                tokens = str(cell).strip().split()
                if len(tokens) < 3:
                    continue
                num_count = sum(1 for tok in tokens if TableCleaner._NUMERIC_TOKEN_RE.match(tok))
                if num_count >= 3:
                    has_merged = True
                    break
            if has_merged:
                rows_with_merged += 1
                if rows_with_merged >= 2:
                    return True
        return False

    _STAT_SYMBOL_TOKENS = {"-", "–", "—", "...", "…", "NA", "N/A", "na", "n/a"}

    @classmethod
    def _is_stat_value_token(cls, token: str) -> bool:
        """Returns True if token is a numeric value or official BPS statistical symbol."""
        t = token.strip()
        return bool(TableCleaner._NUMERIC_TOKEN_RE.match(t)) or t in cls._STAT_SYMBOL_TOKENS

    @classmethod
    def _word_band_index(cls, word: Dict[str, Any], col_bands: List[List[float]]) -> int:
        """Maps a word to its primary column band index using positive overlap or nearest center."""
        x0 = float(word["x0"])
        x1 = float(word.get("x1", x0))
        pos_overlaps = [
            (i, min(x1, bx1) - max(x0, bx0))
            for i, (bx0, bx1) in enumerate(col_bands)
            if min(x1, bx1) - max(x0, bx0) > 0.0
        ]
        if pos_overlaps:
            return max(pos_overlaps, key=lambda pair: pair[1])[0]
        xc = (x0 + x1) / 2.0
        return min(
            range(len(col_bands)),
            key=lambda i: abs(((col_bands[i][0] + col_bands[i][1]) / 2.0) - xc),
        )

    @classmethod
    def _merge_line_words_into_segments(
        cls,
        line_words: List[Dict[str, Any]],
        col_bands: Optional[List[List[float]]] = None,
    ) -> List[Dict[str, Any]]:
        """Merges contiguous text words within the same cell while preserving separate numeric/symbol columns."""
        segments: List[Dict[str, Any]] = []
        for w in sorted(line_words, key=lambda item: item["x0"]):
            if not segments:
                seg = dict(w)
                seg["_last_word"] = w
                segments.append(seg)
                continue
            prev = segments[-1]
            gap = w["x0"] - prev["x1"]
            prev_last_tok = prev["text"].split()[-1]
            prev_is_val = cls._is_stat_value_token(prev_last_tok)
            curr_is_val = cls._is_stat_value_token(w["text"])

            should_merge = False
            if prev_is_val and curr_is_val:
                should_merge = prev.get("has_x1", True) and w.get("has_x1", True) and gap <= 2.0
            elif curr_is_val or prev_is_val:
                should_merge = prev.get("has_x1", True) and w.get("has_x1", True) and gap <= 5.0
            else:
                should_merge = gap <= 4.5

            if should_merge and col_bands:
                prev_band = cls._word_band_index(prev["_last_word"], col_bands)
                curr_band = cls._word_band_index(w, col_bands)
                if prev_band != curr_band:
                    pbx0, pbx1 = col_bands[prev_band]
                    cbx0, cbx1 = col_bands[curr_band]
                    prev_inside = prev["_last_word"]["x0"] >= pbx0 - 2.0 and prev["_last_word"]["x1"] <= pbx1 + 2.0
                    curr_inside = w["x0"] >= cbx0 - 2.0 and w["x1"] <= cbx1 + 2.0
                    single_char_code = len(w["text"].strip()) <= 1 or len(prev["text"].strip()) <= 1
                    if (prev_inside and curr_inside) or single_char_code or prev_is_val or curr_is_val:
                        should_merge = False

            if should_merge:
                prev["text"] = f"{prev['text']} {w['text']}".strip()
                prev["x1"] = max(prev["x1"], w["x1"])
                prev["has_x1"] = prev.get("has_x1", False) and w.get("has_x1", False)
                prev["_last_word"] = w
            else:
                seg = dict(w)
                seg["_last_word"] = w
                segments.append(seg)

        for seg in segments:
            seg.pop("_last_word", None)
            seg["xc"] = (seg["x0"] + seg["x1"]) / 2.0
        return segments

    @classmethod
    def _build_col_bands_from_lines(
        cls,
        line_segments: List[List[Dict[str, Any]]],
    ) -> Tuple[List[List[float]], int, Optional[int]]:
        """
        Builds column X-intervals from a `(1) (2) (3) ...` index line (if >= 3 indices exist)
        or from body rows with the highest segment count so wide spanning rows do not bridge columns.
        Returns (col_bands, first_body_idx, col_idx_line).
        """
        col_idx_line: Optional[int] = None
        for idx, segs in enumerate(line_segments):
            if len(segs) >= 3 and all(TableCleaner._COL_INDEX_TOKEN_RE.match(s["text"].strip()) for s in segs):
                col_idx_line = idx
                break

        search_start = (col_idx_line + 1) if col_idx_line is not None else 0
        body_indices = [
            idx for idx in range(search_start, len(line_segments))
            if len(line_segments[idx]) >= 2 and any(
                cls._is_stat_value_token(tok)
                for seg in line_segments[idx] for tok in seg["text"].split()
            )
        ]
        if len(body_indices) < 2:
            body_indices = [
                idx for idx in range(search_start, len(line_segments))
                if len(line_segments[idx]) >= 2
            ]

        first_body_idx = body_indices[0] if body_indices else (col_idx_line + 1 if col_idx_line is not None else 1)
        max_body_segs = max((len(line_segments[idx]) for idx in body_indices), default=0)
        non_spanning_body = [idx for idx in body_indices if len(line_segments[idx]) == max_body_segs]

        if col_idx_line is not None:
            col_bands: List[List[float]] = [
                [seg["x0"], seg["x1"]]
                for seg in sorted(line_segments[col_idx_line], key=lambda s: (s["x0"], s["x1"]))
            ]
            # Safely widen bands using non-spanning body segments that do not bridge neighboring bands
            for idx in non_spanning_body:
                for seg in line_segments[idx]:
                    overlaps = [
                        i for i, (bx0, bx1) in enumerate(col_bands)
                        if min(seg["x1"], bx1) - max(seg["x0"], bx0) >= -2.0
                    ]
                    if len(overlaps) == 1:
                        k = overlaps[0]
                        new_x0 = min(col_bands[k][0], seg["x0"])
                        new_x1 = max(col_bands[k][1], seg["x1"])
                        left_ok = k == 0 or new_x0 > col_bands[k - 1][1] + 2.0
                        right_ok = k == len(col_bands) - 1 or new_x1 < col_bands[k + 1][0] - 2.0
                        if left_ok and right_ok:
                            col_bands[k][0] = new_x0
                            col_bands[k][1] = new_x1
            return col_bands, first_body_idx, col_idx_line

        seed_segs = sorted(
            [seg for idx in non_spanning_body for seg in line_segments[idx]],
            key=lambda s: (s["x0"], s["x1"]),
        )
        col_bands = []
        for seg in seed_segs:
            if not col_bands or seg["x0"] > col_bands[-1][1] + 2.0:
                col_bands.append([seg["x0"], seg["x1"]])
            else:
                col_bands[-1][1] = max(col_bands[-1][1], seg["x1"])
        return col_bands, first_body_idx, None

    @classmethod
    def _attach_wrapped_col0_labels(
        cls,
        row_entries: List[Tuple[float, List[str]]],
        header_row_count: int,
    ) -> List[List[str]]:
        """
        Attaches vertically wrapped Col 0 text-only continuation lines sitting within ~10.5 pts
        above or below a numeric body row whose Col 0 is empty.
        """
        if not row_entries:
            return []

        rows = [list(r) for _, r in row_entries]
        tops = [t for t, _ in row_entries]
        n = len(rows)

        def is_col0_text_only(idx: int) -> bool:
            r = rows[idx]
            if not r[0] or any(c for c in r[1:]):
                return False
            if TableCleaner._is_column_index_row(r) or TableCleaner._is_year_header_row(r):
                return False
            return True

        def is_numeric_body_with_empty_col0(idx: int) -> bool:
            r = rows[idx]
            if r[0]:
                return False
            return any(
                cls._is_stat_value_token(tok)
                for c in r[1:] if c for tok in c.split()
            )

        consumed = set()
        for idx in range(header_row_count, n):
            if not is_numeric_body_with_empty_col0(idx):
                continue
            parts: List[str] = []
            prev_idx = idx - 1
            if (
                prev_idx >= header_row_count
                and prev_idx not in consumed
                and is_col0_text_only(prev_idx)
                and 0.0 < (tops[idx] - tops[prev_idx]) <= 10.5
            ):
                parts.append(rows[prev_idx][0])
                consumed.add(prev_idx)

            next_idx = idx + 1
            if (
                next_idx < n
                and next_idx not in consumed
                and is_col0_text_only(next_idx)
                and 0.0 < (tops[next_idx] - tops[idx]) <= 10.5
            ):
                parts.append(rows[next_idx][0])
                consumed.add(next_idx)

            if parts:
                rows[idx][0] = re.sub(r"\s+", " ", " ".join(parts)).strip()

        return [r for i, r in enumerate(rows) if i not in consumed]

    def _split_merged_columns_from_words(
        self,
        page: Any,
        bbox: Optional[Tuple[float, float, float, float]] = None,
        raw_col_count: Optional[int] = None,
    ) -> Optional[List[List[Any]]]:
        """
        Recovers separate columns from word coordinates inside a table bbox when
        line-based table extraction collapsed semi-bordered numeric columns.
        """
        cropped = page.crop(bbox) if bbox is not None else page
        words = self._safe_extract_words(cropped, x_tolerance=2, y_tolerance=3)

        clean_words: List[Dict[str, Any]] = []
        for w in words:
            txt = str(w.get("text", "")).strip()
            if not txt:
                continue
            if "demakkab.bps.go.id" in txt.lower() or re.search(r"https?://", txt, re.IGNORECASE):
                continue
            x0 = float(w["x0"])
            has_x1 = "x1" in w and w["x1"] is not None
            x1 = float(w["x1"]) if has_x1 else x0 + max(len(txt) * 4.0, 4.0)
            clean_words.append({
                "text": txt,
                "x0": x0,
                "x1": x1,
                "top": float(w["top"]),
                "has_x1": has_x1,
            })

        heuristic_matrix: Optional[List[List[Any]]] = None
        if len(clean_words) >= 4:
            # Group words into horizontal lines
            raw_lines: List[Dict[str, Any]] = []
            for w in sorted(clean_words, key=lambda item: (item["top"], item["x0"])):
                if not raw_lines or abs(w["top"] - raw_lines[-1]["top"]) > 4.0:
                    raw_lines.append({"top": w["top"], "words": [w]})
                else:
                    raw_lines[-1]["words"].append(w)
                    raw_lines[-1]["top"] = sum(it["top"] for it in raw_lines[-1]["words"]) / len(raw_lines[-1]["words"])

            if len(raw_lines) >= 2:
                line_segments = [self._merge_line_words_into_segments(ln["words"]) for ln in raw_lines]
                col_bands, first_body_idx, col_idx_line = self._build_col_bands_from_lines(line_segments)

                if len(col_bands) >= 2:
                    num_cols = len(col_bands)
                    header_end_idx = (col_idx_line + 1) if col_idx_line is not None else first_body_idx
                    row_entries: List[Tuple[float, List[str]]] = []
                    header_row_count = 0

                    for l_idx, ln in enumerate(raw_lines):
                        is_header_line = l_idx < header_end_idx
                        segs = (
                            self._merge_line_words_into_segments(ln["words"], col_bands=col_bands)
                            if is_header_line
                            else line_segments[l_idx]
                        )
                        row = ["" for _ in range(num_cols)]
                        for seg in segs:
                            pos_overlaps = [
                                (i, min(seg["x1"], bx1) - max(seg["x0"], bx0))
                                for i, (bx0, bx1) in enumerate(col_bands)
                                if min(seg["x1"], bx1) - max(seg["x0"], bx0) > 0.0
                            ]
                            target_cols: List[int]
                            if is_header_line and pos_overlaps:
                                seg_w = max(seg["x1"] - seg["x0"], 1.0)
                                max_ov = max(ov for _, ov in pos_overlaps)
                                if len(pos_overlaps) >= 2 and max_ov < 0.5 * seg_w:
                                    # Spanning group header (e.g. 'Maksimum' centered across two subcolumns)
                                    target_cols = [i for i, _ in pos_overlaps]
                                else:
                                    target_cols = [max(pos_overlaps, key=lambda pair: pair[1])[0]]
                            elif pos_overlaps:
                                target_cols = [max(pos_overlaps, key=lambda pair: pair[1])[0]]
                            else:
                                near_overlaps = [
                                    (i, min(seg["x1"], bx1) - max(seg["x0"], bx0))
                                    for i, (bx0, bx1) in enumerate(col_bands)
                                    if min(seg["x1"], bx1) - max(seg["x0"], bx0) >= -2.0
                                ]
                                if near_overlaps:
                                    target_cols = [max(near_overlaps, key=lambda pair: pair[1])[0]]
                                else:
                                    target_cols = [min(
                                        range(num_cols),
                                        key=lambda i: abs(((col_bands[i][0] + col_bands[i][1]) / 2.0) - seg["xc"]),
                                    )]

                            for col_idx in target_cols:
                                row[col_idx] = (
                                    f"{row[col_idx]} {seg['text']}".strip() if row[col_idx] else seg["text"]
                                )

                        if any(row):
                            row_entries.append((ln["top"], row))
                            if is_header_line:
                                header_row_count += 1

                    # Coalesce a Col-0-only header line (e.g. vertically centered 'Indikator')
                    # into an adjacent header line whose Col 0 is empty so Col 0 isn't horizontally filled.
                    if header_row_count >= 2:
                        compacted: List[Tuple[float, List[str]]] = []
                        skip_idx = set()
                        for h_i in range(header_row_count):
                            if h_i in skip_idx:
                                continue
                            h_top, h_row = row_entries[h_i]
                            is_col0_only = bool(h_row[0]) and not any(h_row[1:])
                            if is_col0_only and compacted and not compacted[-1][1][0] and any(compacted[-1][1][1:]):
                                compacted[-1][1][0] = h_row[0]
                                continue
                            if (
                                is_col0_only
                                and h_i + 1 < header_row_count
                                and not row_entries[h_i + 1][1][0]
                                and any(row_entries[h_i + 1][1][1:])
                            ):
                                merged_row = list(row_entries[h_i + 1][1])
                                merged_row[0] = h_row[0]
                                compacted.append((row_entries[h_i + 1][0], merged_row))
                                skip_idx.add(h_i + 1)
                                continue
                            compacted.append((h_top, h_row))
                        row_entries = compacted + row_entries[header_row_count:]
                        header_row_count = len(compacted)

                    matrix = self._attach_wrapped_col0_labels(row_entries, header_row_count)
                    if len(matrix) >= 3 and len(matrix[0]) >= 2:
                        if raw_col_count is None or len(matrix[0]) > raw_col_count:
                            return matrix
                        heuristic_matrix = matrix

        # Fallback to pdfplumber text-strategy vertical splitting if supported
        if hasattr(cropped, "find_tables"):
            try:
                text_tables = cropped.find_tables(
                    table_settings={
                        "vertical_strategy": "text",
                        "horizontal_strategy": "lines",
                        "text_x_tolerance": 2,
                        "snap_tolerance": 3,
                        "join_tolerance": 3,
                    }
                )
                if isinstance(text_tables, list) and text_tables:
                    best_mat = None
                    for t in text_tables:
                        try:
                            mat = t.extract(x_tolerance=2)
                        except TypeError:
                            mat = t.extract()
                        if mat and len(mat) >= 3 and mat[0]:
                            if best_mat is None or len(mat[0]) > len(best_mat[0]):
                                best_mat = mat
                    if best_mat and (raw_col_count is None or len(best_mat[0]) > raw_col_count):
                        return best_mat
            except Exception as err:
                logger.debug(f"Text-strategy column split fallback failed: {err}")

        return heuristic_matrix if raw_col_count is None else None

    _SPLIT_CAPTION_NUM_RE = re.compile(r"^\d+(?:\.\d+)+\.?$")
    _CAPTION_STOP_RE = re.compile(r"^(?:Table|Tabel|Sumber|Source|Catatan|Note)\b|^(?:\(\d+\)\s*)+$", re.IGNORECASE)

    @classmethod
    def _has_table_caption(cls, text: str) -> bool:
        """Returns True if text contains either a single-line or split-line BPS table caption."""
        if not text:
            return False
        if re.search(r"\b(Tabel|Table)\s+\d+(?:\.\d+)*", text, re.IGNORECASE):
            return True
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        for i, ln in enumerate(lines):
            if re.match(r"^(?:Tabel|Table)\b", ln, re.IGNORECASE):
                for j in (i + 1, i + 2):
                    if j < len(lines) and cls._SPLIT_CAPTION_NUM_RE.match(lines[j]):
                        return True
        return False

    @classmethod
    def _extract_caption_from_text(cls, text: str) -> str:
        """
        Extracts a normalized BPS table caption from above-table or page text, supporting
        single-line (`Tabel 2.1 ...`), standalone (`Tabel 2.9\\n<title>`), and
        2-column split-line (`Tabel <title>\\n4.2.2\\n<rest>`) formats.
        """
        if not text or not text.strip():
            return ""

        lines = [l.strip() for l in text.splitlines() if l.strip()]

        # 1a. Line-start caption (`Tabel 2.9` standalone or `Tabel 2.1 <title>`)
        #     Prefer Indonesian 'Tabel' over English 'Table' if both appear
        line_start_re = re.compile(
            r"^(Tabel|Table)\s+(\d+(?:\.\d+)*)(?![\d.])\.?\s*[:\.]?\s*(.*)$",
            re.IGNORECASE,
        )
        for pref_kw in ("tabel", "table"):
            for i, ln in enumerate(lines):
                m_start = line_start_re.match(ln)
                if not m_start or m_start.group(1).lower() != pref_kw:
                    continue
                kw = m_start.group(1)
                num = m_start.group(2)
                rest = m_start.group(3).strip()
                parts = [f"{kw} {num}", rest] if rest else [f"{kw} {num}"]
                max_cont = 3 if not rest else 2
                for k in range(i + 1, min(i + 1 + max_cont, len(lines))):
                    nxt = lines[k]
                    if cls._CAPTION_STOP_RE.match(nxt) or TableCleaner.is_watermark_noise(nxt):
                        break
                    parts.append(nxt)
                if len(parts) > 1 or rest:
                    return re.sub(r"\s+", " ", " ".join(parts)).strip()

        # 1b. Mid-line BPS caption (`... Tabel 2.1 <title>`)
        for i, ln in enumerate(lines):
            m_single = re.search(
                r"\b(Tabel|Table)\s+(\d+(?:\.\d+)*)(?![\d.])\.?\s*[:\.]?\s*(.+)$",
                ln,
                re.IGNORECASE,
            )
            if m_single:
                parts = [f"{m_single.group(1)} {m_single.group(2)} {m_single.group(3)}"]
                for k in range(i + 1, min(i + 3, len(lines))):
                    nxt = lines[k]
                    if cls._CAPTION_STOP_RE.match(nxt) or TableCleaner.is_watermark_noise(nxt):
                        break
                    parts.append(nxt)
                return re.sub(r"\s+", " ", " ".join(parts)).strip()

        # 2. Split-line 2-column BPS caption (`Tabel <title>\n4.2.2\n<continuation>`)
        # Prefer Indonesian 'Tabel' over English 'Table' if both appear
        candidate_indices = [
            i for i, ln in enumerate(lines)
            if re.match(r"^Tabel\b", ln, re.IGNORECASE)
        ] or [
            i for i, ln in enumerate(lines)
            if re.match(r"^Table\b", ln, re.IGNORECASE)
        ]

        for i in candidate_indices:
            for j in (i + 1, i + 2):
                if j >= len(lines):
                    continue
                if not cls._SPLIT_CAPTION_NUM_RE.match(lines[j]):
                    continue
                kw_match = re.match(r"^(Tabel|Table)\b", lines[i], re.IGNORECASE)
                kw = kw_match.group(1) if kw_match else "Tabel"
                table_num = lines[j].rstrip(".")
                first_rest = re.sub(r"^(?:Tabel|Table)\b\s*[:\.]?\s*", "", lines[i], flags=re.IGNORECASE).strip()
                parts = [first_rest] if first_rest else []
                for mid in range(i + 1, j):
                    if lines[mid] and not TableCleaner.is_watermark_noise(lines[mid]):
                        parts.append(lines[mid])
                for k in range(j + 1, min(j + 4, len(lines))):
                    nxt = lines[k]
                    if cls._CAPTION_STOP_RE.match(nxt) or TableCleaner.is_watermark_noise(nxt):
                        break
                    parts.append(nxt)
                return re.sub(r"\s+", " ", f"{kw} {table_num} {' '.join(parts)}").strip()

        return ""

    def _extract_table_context(
        self, 
        page: pdfplumber.page.Page, 
        table_bbox: Optional[Tuple[float, float, float, float]] = None
    ) -> Dict[str, str]:
        """
        Extracts metadata surrounding a table on a PDF page:
        - Table title (above the table)
        - Unit / Satuan (e.g., '(Jiwa)', '(Rupiah)', '(Ton)')
        - Source / Footnotes (below the table)
        """
        page_height = page.height
        page_width = page.width

        if table_bbox:
            x0, top, x1, bottom = table_bbox
        else:
            top = 130.0
            bottom = page_height - 90.0

        # 1. Look for Table Title above the table (top region: y in [0, top])
        table_title = ""
        unit = "N/A"
        above_text = ""

        crop_top_y0 = max(0.0, float(top) - 130.0)
        crop_top_y1 = max(0.0, float(top))
        if crop_top_y1 > crop_top_y0:
            try:
                above_crop = page.crop((0, crop_top_y0, page_width, crop_top_y1))
                above_text = self._safe_extract_text(above_crop, layout=False, x_tolerance=2)
            except Exception as e:
                logger.debug(f"Above table crop skipped: {e}")

        table_title = self._extract_caption_from_text(above_text)
        if not table_title:
            full_txt = self._safe_extract_text(page, layout=False, x_tolerance=2)
            table_title = self._extract_caption_from_text(full_txt)
        if not table_title:
            lines = [l.strip() for l in above_text.splitlines() if l.strip()]
            if lines:
                cand = TableCleaner.normalize_merged_words(lines[-1])
                if (
                    len(cand) >= 5
                    and not re.match(r"^\d+$", cand)
                    and not TableCleaner.is_watermark_noise(cand)
                    and not re.match(r"^(tabel|table)\b(?!\s*\d)", cand, re.IGNORECASE)
                ):
                    table_title = cand

        table_title = TableCleaner.normalize_merged_words(table_title)

        # Extract unit / satuan e.g. '(Jiwa)', '(Persen)', '(Hektar)'
        unit_match = re.search(r"/\s*([A-Za-z\s%]+)|\(([A-Za-z\s%]+)\)", table_title)
        if unit_match:
            unit = (unit_match.group(1) or unit_match.group(2) or "").strip()

        # 2. Look for Source / Notes below the table
        below_text = ""
        crop_bot_y0 = min(float(page_height), max(0.0, float(bottom)))
        crop_bot_y1 = min(float(page_height), max(0.0, float(bottom) + 110.0))
        if crop_bot_y1 > crop_bot_y0:
            try:
                below_crop = page.crop((0, crop_bot_y0, page_width, crop_bot_y1))
                below_text = self._safe_extract_text(below_crop, layout=False, x_tolerance=2)
            except Exception as e:
                logger.debug(f"Below table crop skipped: {e}")

        source = "BPS"
        notes = ""

        # Check in below_text or full page
        search_text = below_text or self._safe_extract_text(page, layout=False, x_tolerance=2)
        for line in search_text.splitlines():
            line_str = line.strip()
            if re.search(r"^Sumber\s*[:\.]|^Source\s*[:\.]", line_str, re.IGNORECASE):
                source = re.sub(r"^Sumber\s*[:\.]\s*|^Source\s*[:\.]\s*", "", line_str, flags=re.IGNORECASE).strip()
            elif re.search(r"^Catatan\s*[:\.]|^Note\s*[:\.]", line_str, re.IGNORECASE):
                notes = re.sub(r"^Catatan\s*[:\.]\s*|^Note\s*[:\.]\s*", "", line_str, flags=re.IGNORECASE).strip()

        source = TableCleaner.normalize_merged_words(source) or "BPS"
        notes = TableCleaner.normalize_merged_words(notes)

        return {
            "judul_tabel": table_title,
            "satuan": unit,
            "sumber": source,
            "catatan": notes
        }

    def _find_rect_ruled_table_bboxes(
        self,
        clean_page: Any,
    ) -> List[Tuple[float, float, float, float]]:
        """
        Detects bounding boxes of Adobe InDesign rect-ruled tables whose horizontal borders
        are thin rectangles (`width >= 15`, `height <= 5`) with small column gaps (~2.6pt),
        splitting multiple tables on a page at double-rule borders or intermediate captions.
        """
        rects = getattr(clean_page, "rects", None) or []
        h_rects: List[Dict[str, float]] = []
        for r in rects:
            x0 = float(r.get("x0", 0.0))
            x1 = float(r.get("x1", x0))
            top = float(r.get("top", 0.0))
            bottom = float(r.get("bottom", top))
            w = float(r.get("width", x1 - x0))
            h = float(r.get("height", bottom - top))
            if w >= 15.0 and h <= 5.0:
                h_rects.append({"x0": x0, "x1": x1, "top": top, "bottom": bottom})

        if len(h_rects) < 2:
            return []

        # Group horizontal rule segments into rule bands by vertical proximity
        rule_bands: List[Dict[str, Any]] = []
        for r in sorted(h_rects, key=lambda item: (item["top"], item["x0"])):
            if not rule_bands or (r["top"] - rule_bands[-1]["max_top"]) > 4.0:
                rule_bands.append({
                    "min_top": r["top"],
                    "max_top": r["top"],
                    "bottom": r["bottom"],
                    "x0": r["x0"],
                    "x1": r["x1"],
                })
            else:
                b = rule_bands[-1]
                b["max_top"] = max(b["max_top"], r["top"])
                b["bottom"] = max(b["bottom"], r["bottom"])
                b["x0"] = min(b["x0"], r["x0"])
                b["x1"] = max(b["x1"], r["x1"])

        for b in rule_bands:
            b["top"] = b["min_top"]
            b["is_double"] = (b["max_top"] - b["min_top"]) >= 0.8

        if len(rule_bands) < 2:
            return []

        words = self._safe_extract_words(clean_page, x_tolerance=2, y_tolerance=3)

        def _has_caption_between(y_start: float, y_end: float) -> bool:
            between = [w for w in words if y_start < float(w.get("top", 0.0)) < y_end]
            for idx, w in enumerate(between):
                if re.match(r"^(?:Tabel|Table)$", str(w.get("text", "")), re.IGNORECASE):
                    if idx + 1 < len(between) and re.match(r"^\d+(?:\.\d+)*\.?$", str(between[idx + 1].get("text", ""))):
                        return True
            return False

        # Partition rule bands into separate table clusters
        clusters: List[List[Dict[str, Any]]] = []
        current: List[Dict[str, Any]] = []
        for band in rule_bands:
            if not current:
                current = [band]
                continue
            if (band["top"] - current[-1]["bottom"]) >= 30.0 and _has_caption_between(current[-1]["bottom"], band["top"]):
                clusters.append(current)
                current = [band]
                continue
            current.append(band)
            if len(current) >= 2 and band["is_double"] and (band["top"] - current[0]["bottom"]) >= 20.0:
                clusters.append(current)
                current = []
        if current:
            clusters.append(current)

        page_w = float(getattr(clean_page, "width", 1000.0))
        page_h = float(getattr(clean_page, "height", 1000.0))
        pad = 2.0
        bboxes: List[Tuple[float, float, float, float]] = []
        for cluster in clusters:
            if len(cluster) < 2:
                continue
            x0 = max(0.0, min(b["x0"] for b in cluster) - pad)
            top = max(0.0, cluster[0]["top"] - pad)
            x1 = min(page_w, max(b["x1"] for b in cluster) + pad)
            bottom = min(page_h, cluster[-1]["bottom"] + pad)
            if (bottom - top) >= 30.0 and (x1 - x0) >= 80.0:
                bboxes.append((x0, top, x1, bottom))
        return bboxes

    def _find_rect_ruled_table_bbox(
        self,
        clean_page: Any,
    ) -> Optional[Tuple[float, float, float, float]]:
        """Returns the primary InDesign rect-ruled table bounding box on the page, if any."""
        bboxes = self._find_rect_ruled_table_bboxes(clean_page)
        return bboxes[0] if bboxes else None

    def _extract_rect_ruled_table(
        self,
        clean_page: Any,
        bbox: Optional[Tuple[float, float, float, float]] = None,
    ) -> Optional[Tuple[List[List[Any]], int]]:
        """
        Extracts a rect-ruled InDesign table bounded strictly by its horizontal rule bbox
        so narrative sections below are excluded and columns are reconstructed from word positions.
        """
        target_bbox = bbox if bbox is not None else self._find_rect_ruled_table_bbox(clean_page)
        if target_bbox is None:
            return None

        matrix = self._split_merged_columns_from_words(clean_page, bbox=target_bbox)
        if not matrix or len(matrix) < 3:
            return None

        header_depth = TableCleaner.detect_header_rows(matrix)
        if header_depth >= len(matrix):
            return None
        return matrix, header_depth

    def _extract_borderless_table(self, clean_page: pdfplumber.page.Page) -> Optional[List[List[Any]]]:
        """
        Heuristic line-clustering extractor for borderless BPS tables (e.g. Statistik Pendidikan,
        Kecamatan Dalam Angka without vertical grid lines).
        """
        words = self._safe_extract_words(clean_page, x_tolerance=2, y_tolerance=3)
        if not words:
            return None

        # 1. Locate title position
        title_y = None
        for w in words:
            if re.search(r'^(Tabel|Table)$', w['text'], re.IGNORECASE):
                title_y = w['top']
                break
        if title_y is None:
            title_y = 60.0

        # 2. Locate source position (lower bound)
        source_y = clean_page.height - 60.0
        for w in words:
            if re.search(r'^(Sumber|Source)$', w['text'], re.IGNORECASE) and w['top'] > title_y + 100:
                source_y = min(source_y, w['top'])
                break

        # 3. Locate header lower bound using rects or words
        header_rects = [r for r in clean_page.rects if title_y <= r['top'] <= title_y + 120 and r['width'] > 20]
        if header_rects:
            header_top = min(r['top'] for r in header_rects) - 2
            header_bot = max(r['bottom'] for r in header_rects) + 2
        else:
            header_top = title_y + 20.0
            header_bot = title_y + 90.0

        # 4. Filter data words strictly inside table body
        data_words = [w for w in words if header_bot <= w['top'] < source_y]
        if not data_words:
            return None

        # 5. Group data words into lines (vertical tolerance 5 points)
        lines = []
        sorted_words = sorted(data_words, key=lambda x: x['top'])
        current_line = []
        current_top = None
        for w in sorted_words:
            if current_top is None:
                current_top = w['top']
                current_line.append(w)
            elif abs(w['top'] - current_top) <= 5:
                current_line.append(w)
            else:
                lines.append(sorted(current_line, key=lambda x: x['x0']))
                current_line = [w]
                current_top = w['top']
        if current_line:
            lines.append(sorted(current_line, key=lambda x: x['x0']))

        if len(lines) < 2:
            return None

        # Determine column count and representative column x-positions
        sample_line = max(lines, key=len)
        num_cols = len(sample_line)
        col_x = [w['x0'] for w in sample_line]

        # Extract header words into aligned header rows
        h_words = [w for w in words if header_top <= w['top'] <= header_bot]
        h_lines_dict = {}
        for w in sorted(h_words, key=lambda x: (x['top'], x['x0'])):
            top_k = round(w['top'] / 8) * 8
            h_lines_dict.setdefault(top_k, []).append(w)

        header_rows = []
        for top_k in sorted(h_lines_dict.keys()):
            h_row = ["" for _ in range(num_cols)]
            for w in h_lines_dict[top_k]:
                w_mid = (w['x0'] + w['x1']) / 2
                best_i = min(range(num_cols), key=lambda i: abs(col_x[i] - w_mid))
                h_row[best_i] = (h_row[best_i] + " " + w['text']).strip()
            header_rows.append(h_row)

        if not header_rows:
            header_rows = [[f"Kolom_{i+1}" for i in range(num_cols)]]
        header_rows[0][0] = "Wilayah_Kecamatan"

        # 6. Assemble raw matrix
        raw_matrix = []
        for l in lines:
            txts = [w['text'] for w in l]
            # Merge prefix 'Kab.' and 'Demak' if split
            if len(txts) >= 2 and txts[0] == "Kab." and txts[1] == "Demak":
                txts = ["Kab. Demak"] + txts[2:]
            while len(txts) < num_cols:
                txts.append("")
            raw_matrix.append(txts[:num_cols])

        full_matrix = header_rows + raw_matrix
        return full_matrix, len(header_rows)

    def extract_tables_from_pdf(
        self, 
        pdf_path: Path, 
        pages_to_extract: Optional[List[int]] = None
    ) -> List[Dict[str, Any]]:
        """
        Extracts all verified statistical tables from a BPS publication PDF.
        Returns a list of structured table objects with clean DataFrame and metadata.
        """
        extracted_tables: List[Dict[str, Any]] = []

        if not Path(pdf_path).exists():
            logger.error(f"PDF file not found: {pdf_path}")
            return extracted_tables

        logger.info(f"Opening PDF for table extraction: {pdf_path.name}")

        try:
            with pdfplumber.open(pdf_path) as pdf:
                total_pages = len(pdf.pages)
                max_pages = getattr(settings, "MAX_EXTRACT_PAGES", None)
                if pages_to_extract is not None:
                    page_indices = pages_to_extract
                elif max_pages:
                    page_indices = range(1, min(total_pages, max_pages) + 1)
                else:
                    page_indices = range(1, total_pages + 1)

                for page_num in page_indices:
                    if page_num > total_pages:
                        continue
                    
                    page = pdf.pages[page_num - 1]
                    clean_page = page.filter(self.is_clean_char)
                    page_text = self._safe_extract_text(clean_page, layout=False, x_tolerance=2)

                    # Quick gatekeeper: check if page contains an official BPS table caption
                    has_table_title = self._has_table_caption(page_text)
                    has_explicit_lines = len(clean_page.lines) >= 4 or len(clean_page.rects) >= 4

                    if not has_table_title and not has_explicit_lines:
                        continue

                    # 1. Try extracting with pdfplumber grid-line finder
                    found_tables = clean_page.find_tables(
                        table_settings={
                            "vertical_strategy": "lines",
                            "horizontal_strategy": "lines",
                            "snap_tolerance": 3,
                            "join_tolerance": 3,
                            "edge_min_length": 10,
                            "text_x_tolerance": 2,
                        }
                    )

                    page_table_added = False

                    if found_tables:
                        for t_idx, tbl in enumerate(found_tables):
                            try:
                                try:
                                    raw_matrix = tbl.extract(x_tolerance=2)
                                except TypeError:
                                    raw_matrix = tbl.extract()
                                if not raw_matrix or len(raw_matrix) < 3:
                                    continue

                                context = self._extract_table_context(clean_page, tbl.bbox)
                                if not context["judul_tabel"].strip():
                                    continue

                                cleaned_df = None
                                raw_eff_cols = self._effective_data_col_count(raw_matrix)
                                if (
                                    raw_matrix[0]
                                    and (len(raw_matrix[0]) <= 3 or raw_eff_cols <= 3)
                                    and self._has_merged_numeric_cells(raw_matrix)
                                ):
                                    split_matrix = self._split_merged_columns_from_words(
                                        clean_page,
                                        tbl.bbox,
                                        raw_col_count=raw_eff_cols,
                                    )
                                    if (
                                        split_matrix
                                        and len(split_matrix) >= 3
                                        and split_matrix[0]
                                        and (
                                            self._effective_data_col_count(split_matrix) > raw_eff_cols
                                            or len(split_matrix[0]) > len(raw_matrix[0])
                                        )
                                        and not self._has_merged_numeric_cells(split_matrix)
                                    ):
                                        split_df = self.cleaner.clean_table_dataframe(split_matrix)
                                        if split_df is not None and self.cleaner.is_valid_statistical_table(split_df, context["judul_tabel"]):
                                            cleaned_df = split_df

                                if cleaned_df is None:
                                    cleaned_df = self.cleaner.clean_table_dataframe(raw_matrix)

                                if cleaned_df is not None and self.cleaner.is_valid_statistical_table(cleaned_df, context["judul_tabel"]):
                                    table_obj = {
                                        "tabel_id": f"p{page_num}_t{t_idx + 1}",
                                        "halaman": page_num,
                                        "judul_tabel": context["judul_tabel"],
                                        "satuan": context["satuan"],
                                        "sumber": context["sumber"],
                                        "catatan": context["catatan"],
                                        "kolom": list(cleaned_df.columns),
                                        "jumlah_baris": len(cleaned_df),
                                        "dataframe": cleaned_df,
                                        "records": cleaned_df.to_dict(orient="records"),
                                        "bbox": tbl.bbox
                                    }
                                    extracted_tables.append(table_obj)
                                    page_table_added = True
                            except Exception as tbl_err:
                                logger.debug(f"Failed grid extraction on p{page_num}: {tbl_err}")
                                continue

                    # 2. If no valid table was extracted via grid lines, try InDesign rect-ruled extractor
                    #    before falling back to legacy borderless line-clustering extractor
                    if not page_table_added and has_table_title:
                        rect_bboxes = self._find_rect_ruled_table_bboxes(clean_page)
                        for r_idx, r_bbox in enumerate(rect_bboxes):
                            try:
                                context = self._extract_table_context(clean_page, r_bbox)
                                if not context["judul_tabel"].strip():
                                    continue
                                rect_res = self._extract_rect_ruled_table(clean_page, bbox=r_bbox)
                                if not rect_res:
                                    continue
                                raw_mat, h_depth = rect_res
                                cleaned_df = self.cleaner.clean_table_dataframe(raw_mat, header_depth=h_depth)
                                if cleaned_df is not None and self.cleaner.is_valid_statistical_table(cleaned_df, context["judul_tabel"]):
                                    extracted_tables.append({
                                        "tabel_id": f"p{page_num}_t{r_idx + 1}",
                                        "halaman": page_num,
                                        "judul_tabel": context["judul_tabel"],
                                        "satuan": context["satuan"],
                                        "sumber": context["sumber"],
                                        "catatan": context["catatan"],
                                        "kolom": list(cleaned_df.columns),
                                        "jumlah_baris": len(cleaned_df),
                                        "dataframe": cleaned_df,
                                        "records": cleaned_df.to_dict(orient="records"),
                                        "bbox": r_bbox,
                                    })
                                    page_table_added = True
                            except Exception as rect_err:
                                logger.debug(f"Failed rect-ruled extraction on p{page_num}: {rect_err}")

                    # 3. Fallback to legacy borderless table extractor
                    if not page_table_added and has_table_title:
                        try:
                            context = self._extract_table_context(clean_page)
                            if not context["judul_tabel"].strip():
                                continue
                            border_res = self._extract_borderless_table(clean_page)
                            if border_res:
                                raw_mat, h_depth = border_res
                                cleaned_df = self.cleaner.clean_table_dataframe(raw_mat, header_depth=h_depth)
                                if cleaned_df is not None and self.cleaner.is_valid_statistical_table(cleaned_df, context["judul_tabel"]):
                                    table_obj = {
                                        "tabel_id": f"p{page_num}_t1",
                                        "halaman": page_num,
                                        "judul_tabel": context["judul_tabel"],
                                        "satuan": context["satuan"],
                                        "sumber": context["sumber"],
                                        "catatan": context["catatan"],
                                        "kolom": list(cleaned_df.columns),
                                        "jumlah_baris": len(cleaned_df),
                                        "dataframe": cleaned_df,
                                        "records": cleaned_df.to_dict(orient="records"),
                                        "bbox": (80.0, 120.0, clean_page.width - 80.0, clean_page.height - 120.0)
                                    }
                                    extracted_tables.append(table_obj)
                        except Exception as border_err:
                            logger.debug(f"Failed borderless extraction on p{page_num}: {border_err}")

            logger.info(f"Successfully extracted {len(extracted_tables)} verified tables from {pdf_path.name}")

        except Exception as e:
            logger.error(f"Error extracting tables from {pdf_path.name}: {e}")

        return extracted_tables
