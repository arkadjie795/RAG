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
    def _merge_line_words_into_segments(cls, line_words: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Merges contiguous text words within the same cell while preserving separate numeric/symbol columns."""
        segments: List[Dict[str, Any]] = []
        for w in sorted(line_words, key=lambda item: item["x0"]):
            if not segments:
                segments.append(dict(w))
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
                should_merge = gap <= 10.0

            if should_merge:
                prev["text"] = f"{prev['text']} {w['text']}".strip()
                prev["x1"] = max(prev["x1"], w["x1"])
                prev["has_x1"] = prev.get("has_x1", False) and w.get("has_x1", False)
            else:
                segments.append(dict(w))

        for seg in segments:
            seg["xc"] = (seg["x0"] + seg["x1"]) / 2.0
        return segments

    def _split_merged_columns_from_words(
        self,
        page: Any,
        bbox: Optional[Tuple[float, float, float, float]] = None,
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

                # Build column x-intervals from body rows (rows containing numeric or statistical symbol tokens)
                body_indices = [
                    idx for idx, segs in enumerate(line_segments)
                    if len(segs) >= 2 and any(
                        self._is_stat_value_token(tok)
                        for seg in segs for tok in seg["text"].split()
                    )
                ]
                if len(body_indices) < 2:
                    body_indices = [idx for idx, segs in enumerate(line_segments) if len(segs) >= 2]

                first_body_idx = body_indices[0] if body_indices else 1
                body_segs = sorted(
                    [seg for idx in body_indices for seg in line_segments[idx]],
                    key=lambda s: (s["x0"], s["x1"]),
                )

                col_bands: List[List[float]] = []
                for seg in body_segs:
                    if not col_bands or seg["x0"] > col_bands[-1][1] + 2.0:
                        col_bands.append([seg["x0"], seg["x1"]])
                    else:
                        col_bands[-1][1] = max(col_bands[-1][1], seg["x1"])

                if len(col_bands) >= 2:
                    num_cols = len(col_bands)
                    matrix: List[List[Any]] = []
                    for l_idx, segs in enumerate(line_segments):
                        row = ["" for _ in range(num_cols)]
                        is_header_line = l_idx < first_body_idx
                        for seg in segs:
                            overlaps = [
                                (i, min(seg["x1"], bx1) - max(seg["x0"], bx0))
                                for i, (bx0, bx1) in enumerate(col_bands)
                                if min(seg["x1"], bx1) - max(seg["x0"], bx0) >= -2.0
                            ]
                            if overlaps:
                                if is_header_line:
                                    col_idx = overlaps[0][0]
                                else:
                                    col_idx = max(overlaps, key=lambda pair: pair[1])[0]
                            else:
                                col_idx = min(
                                    range(num_cols),
                                    key=lambda i: abs(((col_bands[i][0] + col_bands[i][1]) / 2.0) - seg["xc"]),
                                )
                            row[col_idx] = f"{row[col_idx]} {seg['text']}".strip() if row[col_idx] else seg["text"]
                        if any(row):
                            matrix.append(row)

                    if len(matrix) >= 3 and len(matrix[0]) >= 2:
                        return matrix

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
                    if best_mat:
                        return best_mat
            except Exception as err:
                logger.debug(f"Text-strategy column split fallback failed: {err}")

        return None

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

        # Regex to capture BPS table naming pattern (e.g., "Tabel 3.1.1 Jumlah Penduduk...")
        title_match = re.search(
            r"(Tabel|Table)\s+[\d\.]+\s*[:\.]?\s*[^\n]+(?:\n[^\n]+)?",
            above_text,
            re.IGNORECASE
        )
        if title_match:
            table_title = re.sub(r"\s+", " ", title_match.group(0)).strip()
        else:
            # Fallback to the whole page text searching for Tabel pattern
            full_txt = self._safe_extract_text(page, layout=False, x_tolerance=2)
            page_title_match = re.search(r"(Tabel|Table)\s+[\d\.]+\s*[:\.]?\s*[^\n]+", full_txt, re.IGNORECASE)
            if page_title_match:
                table_title = re.sub(r"\s+", " ", page_title_match.group(0)).strip()
            else:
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
                    has_table_title = bool(re.search(r'\b(Tabel|Table)\s+[\d\.]+', page_text, re.IGNORECASE))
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
                                if (
                                    raw_matrix[0]
                                    and len(raw_matrix[0]) <= 3
                                    and self._has_merged_numeric_cells(raw_matrix)
                                ):
                                    split_matrix = self._split_merged_columns_from_words(clean_page, tbl.bbox)
                                    if (
                                        split_matrix
                                        and len(split_matrix) >= 3
                                        and split_matrix[0]
                                        and len(split_matrix[0]) > len(raw_matrix[0])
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

                    # 2. If no valid table was extracted via grid lines, but page has an official Table title:
                    # Fallback to borderless table extractor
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
