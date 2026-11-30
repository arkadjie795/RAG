"""
Table Cleaner Module for BPS Statistical Tables.
Handles multi-index header flattening, contextual forward fill, watermark stripping,
and Indonesian BPS statistical symbol preservation.
"""
import re
from enum import Enum
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple, Union
import pandas as pd
import numpy as np
from loguru import logger


class ValueStatus(str, Enum):
    NORMAL_VALUE = "NORMAL_VALUE"
    ZERO = "ZERO"
    NIL = "NIL"                       # For '-', '–', '—' (data tidak ada / nihil)
    NEGLIGIBLE = "NEGLIGIBLE"         # For '0,0', '0,00' (sangat kecil / mendekati nol)
    NOT_AVAILABLE = "NOT_AVAILABLE"   # For '...', '…' (data belum tersedia)
    NOT_APPLICABLE = "NOT_APPLICABLE" # For 'NA', 'N/A' (tidak dapat diterapkan)
    PROVISIONAL = "PROVISIONAL"       # With '*', '*)' (angka sementara)
    REVISED = "REVISED"               # With 'r', 'R' (angka perbaikan/revisi)
    SUPPRESSED = "SUPPRESSED"         # Confidential / withheld
    TEXT = "TEXT"


@dataclass
class StatisticalCell:
    raw_value: str
    normalized_value: Optional[Union[int, float]]
    value_status: ValueStatus
    unit: Optional[str] = None
    footnote: Optional[str] = None
    revision_mark: Optional[str] = None


class TableCleaner:
    """Specialized data cleaner for BPS complex statistical tables."""

    _GLUED_PREPOSITION_STEMS = (
        "pengeluaran|pendapatan|pertumbuhan|penduduk|konsumsi|produksi|"
        "jumlah|luas|nilai|biaya|harga|rata|kapita|indeks|angka|tingkat|"
        "persentase|rasio|proporsi|kapasitas|kebutuhan|penerimaan|belanja|"
        "alokasi|realisasi|potensi|volume|berat|panjang|jarak|waktu|umur|"
        "usia|tahun|bulan|hari|jam|orang|jiwa|rumah|kepala|keluarga|desa|"
        "kecamatan|kabupaten|laki|perempuan|maksimum|minimum"
    )
    _NUMERIC_TOKEN_RE = re.compile(r"^-?\d+(?:[\.,]\d+)*(?:\*|r)?$")
    _YEAR_TOKEN_RE = re.compile(r"^(?:19\d{2}|20\d{2}|2100)$")
    _COL_INDEX_TOKEN_RE = re.compile(r"^\(\d+\)$")
    _WM_LETTERS = set("httpsdemakkabbpsgoid")
    _STAT_SYMBOLS = ("-", "–", "—", "- ", "...", "…", "NA", "N/A", "na", "n/a", "%")
    _EMBEDDED_TITLE_RE = re.compile(r"^(?:tabel|table)\s+\d+(?:\.\d+)*\b", re.IGNORECASE)

    @classmethod
    def normalize_merged_words(cls, text: str) -> str:
        """
        Splits camelCase/PascalCase merges, digit-to-word merges, and glued prepositions
        while preserving all-caps acronyms (IPG, PDRB, BPS) and units (km2, m2).
        """
        if text is None:
            return ""
        s = str(text)
        if not s.strip():
            return ""

        # Split digit immediately followed by TitleCase/Uppercase word (e.g. '2.1Batas' -> '2.1 Batas')
        s = re.sub(r"(?<=\d)(?=[A-Z])", " ", s)
        # Split camelCase/PascalCase merges (e.g. 'BatasMinimum' -> 'Batas Minimum', 'danMaksimum' -> 'dan Maksimum')
        s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
        # Split acronym followed by TitleCase word (e.g. 'BPSDemak' -> 'BPS Demak')
        s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", s)
        # Split common glued Indonesian prepositions after known statistical stems or TitleCase '-an' words
        s = re.sub(
            rf"\b({cls._GLUED_PREPOSITION_STEMS})(per|dan|atau|dari|untuk|menurut)\b",
            r"\1 \2",
            s,
            flags=re.IGNORECASE,
        )
        s = re.sub(
            r"\b([A-Z][a-z]{4,}an)(per|dan|atau|dari|untuk|menurut)\b",
            r"\1 \2",
            s,
        )
        return re.sub(r"\s+", " ", s).strip()

    @staticmethod
    def is_watermark_noise(s: str) -> bool:
        """Identifies if a string is solely BPS watermark debris (e.g. 'https://...', 'o g .', 's p', 'b .')."""
        s_clean = s.strip()
        if not s_clean:
            return True
        # Explicit URL or known artifact
        if re.search(r"https?://|demakkab\.bps\.go\.id|\bd_i__o_g\b", s_clean, re.IGNORECASE):
            return True

        # If it has digits, it's not pure watermark noise
        if any(c.isdigit() for c in s_clean):
            return False

        # Preserved statistical symbols are never noise
        if s_clean in ("-", "–", "—", "- ", "...", "…", "NA", "N/A", "na", "n/a", "%"):
            return False

        # Preserve single uppercase letters used as column headers/codes (e.g. 'A', 'B', 'L', 'P')
        if len(s_clean) == 1 and s_clean.isupper() and s_clean.isalpha():
            return False

        words = re.findall(r"[a-zA-Z]+", s_clean)
        if not words:
            # Only punctuation: e.g. '/ / :', '.', '..'
            return True

        # If all alphanumeric words are single letters (e.g. 'o g .', 's p', 'k a m e d / / :')
        if all(len(w) <= 1 for w in words):
            wm_char_set = set("https://demakkabbpsgoid")
            return set("".join(words).lower()).issubset(wm_char_set)

        return False

    @classmethod
    def _strip_leading_watermark_tokens(cls, s: str) -> str:
        """
        Strips leading scattered single-letter watermark tokens and punctuation
        (e.g. 'd i . Informasi pelayanan tersedia' -> 'Informasi pelayanan tersedia')
        when followed by a capitalized text token, while preserving real tokens like 'di' or 's/d'.
        """
        tokens = s.split()
        if len(tokens) < 2:
            return s

        idx = 0
        while idx < len(tokens):
            tok = tokens[idx]
            if re.fullmatch(r"[./:_-]+", tok):
                idx += 1
            elif len(tok) == 1 and tok.islower() and tok in cls._WM_LETTERS:
                idx += 1
            else:
                break

        if idx == 0 or idx >= len(tokens):
            return s

        next_tok = tokens[idx]
        if len(next_tok) >= 2 and next_tok[0].isupper() and any(ch.isalpha() for ch in next_tok[1:]):
            return " ".join(tokens[idx:])
        return s

    @classmethod
    def clean_cell_text(cls, val: Any) -> str:
        """Removes internal newlines, watermark artifacts, and special noise from a cell."""
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return ""

        kept_lines: List[str] = []
        for raw_ln in str(val).splitlines():
            ln = re.sub(r"\s+", " ", raw_ln).strip()
            if not ln:
                continue
            if ln in cls._STAT_SYMBOLS:
                kept_lines.append(ln)
                continue
            if cls.is_watermark_noise(ln):
                continue
            ln = re.sub(r"https?://[^\s]+", "", ln, flags=re.IGNORECASE).strip()
            ln = re.sub(r"demakkab\.bps\.go\.id", "", ln, flags=re.IGNORECASE).strip()
            ln = re.sub(r"\bd_i__o_g\b", "", ln, flags=re.IGNORECASE).strip()
            ln = cls._strip_leading_watermark_tokens(ln)
            if ln and not cls.is_watermark_noise(ln):
                kept_lines.append(ln)

        s = re.sub(r"\s+", " ", " ".join(kept_lines)).strip()
        if not s:
            return ""

        # 1. Preserve official BPS statistical symbols and metric units
        if s in cls._STAT_SYMBOLS or s.lower() in (
            "km2", "km²", "m2", "m²", "cm2", "cm²", "mm2", "mm²", "km3", "m3", "m³", "cm3",
            "ha", "kg", "ton", "kwintal", "kuintal", "s1", "s2", "s3", "d1", "d2", "d3", "d4", "co2"
        ):
            return s

        # 2. Check pure watermark noise
        if cls.is_watermark_noise(s):
            return ""

        # 3. Strip leading scattered watermark tokens after multiline join
        s = cls._strip_leading_watermark_tokens(s)

        # 4. Strip stray short noise letters prefixing a number: e.g. 'i . 82,3' -> '82,3', '. s p18,0' -> '18,0'
        m_pref = re.match(r"^[a-zA-Z\.\s/:]{1,6}\s*(-?\d+[\d\.,]*)$", s)
        if m_pref:
            prefix = s[:m_pref.start(1)].strip().lower()
            num_part = m_pref.group(1).strip()
            # Do NOT strip if prefix is a known unit like km, m, cm before 2 or 3 (e.g. km2, m2, m3)
            if not (prefix in {"km", "m", "cm", "mm"} and num_part in {"2", "3"}):
                s = num_part

        # 5. Strip stray short watermark letters suffixing a number: e.g. '82,3 o g .' -> '82,3'
        m_suff = re.match(r"^(-?\d+[\d\.,]*)\s+([a-zA-Z\.\s/:]{1,6})$", s)
        if m_suff:
            suffix_part = m_suff.group(2).strip()
            whitelisted_suffixes = {
                "kg", "ton", "ha", "km", "km2", "km²", "m", "m2", "m²", "m3", "m³",
                "th", "r", "r.", "persen", "%", "jiwa", "orang", "unit", "buah"
            }
            if suffix_part.lower() not in whitelisted_suffixes and cls.is_watermark_noise(suffix_part):
                s = m_suff.group(1).strip()

        s = re.sub(r"\s+", " ", s).strip()
        return cls.normalize_merged_words(s)

    @classmethod
    def _is_column_index_row(cls, cleaned_row: List[str]) -> bool:
        tokens = [tok for c in cleaned_row if c for tok in c.split()]
        return bool(tokens) and all(cls._COL_INDEX_TOKEN_RE.match(tok) for tok in tokens)

    @classmethod
    def _is_year_header_row(cls, cleaned_row: List[str]) -> bool:
        non_empty = [c.strip() for c in cleaned_row if c and c.strip()]
        if not non_empty:
            return False
        all_tokens = [tok for c in non_empty for tok in c.split()]
        if all_tokens and all(cls._YEAR_TOKEN_RE.match(tok) for tok in all_tokens):
            return True
        first_cell = cleaned_row[0].strip().lower() if cleaned_row else ""
        if first_cell in {"tahun", "year", "periode", ""}:
            rest_tokens = [tok for c in cleaned_row[1:] if c for tok in c.split()]
            if rest_tokens and all(cls._YEAR_TOKEN_RE.match(tok) for tok in rest_tokens):
                return True
        return False

    @classmethod
    def _has_multi_number_cell(cls, cleaned_row: List[str]) -> bool:
        for cell in cleaned_row:
            if not cell:
                continue
            tokens = cell.split()
            if len(tokens) < 2:
                continue
            num_count = sum(1 for t in tokens if cls._NUMERIC_TOKEN_RE.match(t))
            if num_count >= 2 and all(
                cls._NUMERIC_TOKEN_RE.match(t) or t in ("-", "–", "—", "...", "…")
                for t in tokens
            ):
                return True
        return False

    @classmethod
    def _strip_embedded_title_row(cls, raw_matrix: List[List[Any]]) -> List[List[Any]]:
        """Strips an embedded caption row (e.g. `['Tabel', '3.2 ...']`) from raw_matrix[0]."""
        if not raw_matrix or len(raw_matrix) < 3:
            return raw_matrix
        joined = " ".join(cls.clean_cell_text(c) for c in raw_matrix[0] if c is not None)
        joined = re.sub(r"\s+", " ", joined).strip()
        if cls._EMBEDDED_TITLE_RE.match(joined):
            return raw_matrix[1:]
        return raw_matrix

    @classmethod
    def detect_header_rows(cls, raw_matrix: List[List[Any]], max_scan: int = 8) -> int:
        """
        Determines how many top rows constitute the multi-level header.
        """
        if not raw_matrix or len(raw_matrix) <= 1:
            return 1

        num_scan = min(len(raw_matrix) - 1, max_scan)
        header_depth = 1

        for r_idx in range(1, num_scan):
            row = raw_matrix[r_idx]
            cleaned_row = [cls.clean_cell_text(c) for c in row]

            if cls._is_column_index_row(cleaned_row) or cls._is_year_header_row(cleaned_row):
                header_depth = r_idx + 1
                continue

            if cls._has_multi_number_cell(cleaned_row):
                break

            num_numeric = sum(
                1 for c in cleaned_row
                if c and (cls._NUMERIC_TOKEN_RE.match(c) or c in ("-", "–", "—", "...", "…"))
            )

            non_empty_count = sum(1 for c in cleaned_row if len(c) > 0)
            if non_empty_count > 0 and (num_numeric / non_empty_count) >= 0.5:
                break

            header_depth = r_idx + 1

        return header_depth

    @classmethod
    def flatten_multi_index_headers(
        cls, 
        header_rows: List[List[Any]]
    ) -> List[str]:
        """
        Flattens multi-row headers into clean single column names.
        """
        if not header_rows:
            return []
        
        num_cols = max(len(r) for r in header_rows)
        normalized_rows = []
        for row in header_rows:
            padded = list(row) + [""] * (num_cols - len(row))
            normalized_rows.append([cls.clean_cell_text(c) for c in padded])

        # Step 1: Forward-fill headers horizontally for merged top headers
        df_header = pd.DataFrame(normalized_rows)
        num_header_rows = len(df_header)
        for r_idx in range(num_header_rows):
            curr_val = ""
            for c_idx in range(num_cols):
                val = df_header.iloc[r_idx, c_idx]
                if val:
                    if not re.match(r"^\(\d+\)$", val):
                        curr_val = val
                elif curr_val and c_idx > 0:
                    same_parent = list(df_header.iloc[:r_idx, c_idx]) == list(df_header.iloc[:r_idx, c_idx - 1])
                    has_sibling_below = any(
                        df_header.iloc[r2, c_idx]
                        and df_header.iloc[r2, c_idx - 1]
                        and not re.match(r"^\(\d+\)$", df_header.iloc[r2, c_idx])
                        and not re.match(r"^\(\d+\)$", df_header.iloc[r2, c_idx - 1])
                        for r2 in range(r_idx + 1, num_header_rows)
                    )
                    if same_parent and has_sibling_below:
                        df_header.iloc[r_idx, c_idx] = curr_val
                    else:
                        curr_val = ""

        # Step 2: Combine vertically
        final_headers: List[str] = []
        for c_idx in range(num_cols):
            col_parts: List[str] = []
            for r_idx in range(len(df_header)):
                val = df_header.iloc[r_idx, c_idx].strip()
                if not val or re.match(r"^\(\d+\)$", val):
                    continue
                if not col_parts or val.lower() != col_parts[-1].lower():
                    col_parts.append(val)

            if not col_parts:
                col_name = f"Kolom_{c_idx + 1}"
            else:
                col_name = "_".join(col_parts)

            col_name = col_name.replace("%", "Persen")
            col_name = re.sub(r"[^\w\s-]", "", col_name)
            col_name = re.sub(r"[\s-]+", "_", col_name).strip("_")
            final_headers.append(col_name)

        seen: Dict[str, int] = {}
        unique_headers: List[str] = []
        for h in final_headers:
            if not h:
                h = "Kolom"
            if h in seen:
                seen[h] += 1
                unique_headers.append(f"{h}_{seen[h]}")
            else:
                seen[h] = 1
                unique_headers.append(h)

        return unique_headers

    @classmethod
    def parse_statistical_cell(cls, val: Any) -> StatisticalCell:
        """
        Parses a statistical table cell preserving official BPS semantics,
        footnotes, revision indicators, and exact numerical types.
        """
        if val is None or pd.isna(val):
            return StatisticalCell(
                raw_value="",
                normalized_value=None,
                value_status=ValueStatus.NOT_AVAILABLE
            )

        raw_str = cls.clean_cell_text(val)
        if not raw_str:
            return StatisticalCell(
                raw_value="",
                normalized_value=None,
                value_status=ValueStatus.NOT_AVAILABLE
            )

        # 1. BPS Nil / Empty marker: '-' is NIL, NEVER 0
        if raw_str in ("-", "–", "—", "- "):
            return StatisticalCell(
                raw_value=raw_str,
                normalized_value=None,
                value_status=ValueStatus.NIL
            )

        # 2. Missing / Not available yet
        if raw_str in ("...", "…", "null", "NULL"):
            return StatisticalCell(
                raw_value=raw_str,
                normalized_value=None,
                value_status=ValueStatus.NOT_AVAILABLE
            )

        # 3. Not applicable
        if raw_str in ("NA", "N/A", "na", "n/a"):
            return StatisticalCell(
                raw_value=raw_str,
                normalized_value=None,
                value_status=ValueStatus.NOT_APPLICABLE
            )

        # 4. Negligible zero: '0,0' or '0,00'
        if raw_str in ("0,0", "0,00", "0.0", "0.00"):
            return StatisticalCell(
                raw_value=raw_str,
                normalized_value=0.0,
                value_status=ValueStatus.NEGLIGIBLE
            )

        # 5. Absolute zero
        if raw_str == "0":
            return StatisticalCell(
                raw_value=raw_str,
                normalized_value=0,
                value_status=ValueStatus.ZERO
            )

        # 6. Extract revision marks ('r', 'R') and footnotes ('*', '**')
        revision_mark = None
        footnote = None
        s_work = raw_str

        # Check revision suffix
        if re.search(r"(\s+|^|\d)r$", s_work, re.IGNORECASE):
            revision_mark = "r"
            s_work = re.sub(r"\s*r$", "", s_work, flags=re.IGNORECASE).strip()

        # Check asterisk footnote
        if "*" in s_work:
            footnote = "*" if "**" not in s_work else "**"
            s_work = s_work.replace("*", "").strip()

        # Check percentage
        unit = None
        if "%" in s_work:
            unit = "%"
            s_work = s_work.replace("%", "").strip()

        # Clean non-digit characters except dots, commas, and minus
        s_numeric = re.sub(r"[^\d\.,\-]", "", s_work).strip()

        # Case A: Indonesian format with thousand dots and comma decimal (e.g. 1.234.567,89)
        if re.match(r"^-?\d{1,3}(\.\d{3})+(,\d+)?$", s_numeric):
            s_std = s_numeric.replace(".", "").replace(",", ".")
            try:
                f_val = float(s_std)
                norm_val = int(f_val) if f_val.is_integer() else f_val
                status = ValueStatus.REVISED if revision_mark else (ValueStatus.PROVISIONAL if footnote else ValueStatus.NORMAL_VALUE)
                return StatisticalCell(
                    raw_value=raw_str,
                    normalized_value=norm_val,
                    value_status=status,
                    unit=unit,
                    footnote=footnote,
                    revision_mark=revision_mark
                )
            except ValueError:
                pass

        # Case B: Standard Indonesian decimal (e.g. 123,45 or -5,2)
        elif re.match(r"^-?\d+(,\d+)$", s_numeric):
            s_std = s_numeric.replace(",", ".")
            try:
                f_val = float(s_std)
                norm_val = int(f_val) if f_val.is_integer() else f_val
                status = ValueStatus.REVISED if revision_mark else (ValueStatus.PROVISIONAL if footnote else ValueStatus.NORMAL_VALUE)
                return StatisticalCell(
                    raw_value=raw_str,
                    normalized_value=norm_val,
                    value_status=status,
                    unit=unit,
                    footnote=footnote,
                    revision_mark=revision_mark
                )
            except ValueError:
                pass

        # Case C: Plain integer or dot-decimal (e.g. 12345 or 123.45)
        elif re.match(r"^-?\d+(\.\d+)?$", s_numeric):
            try:
                f_val = float(s_numeric)
                norm_val = int(f_val) if f_val.is_integer() else f_val
                status = ValueStatus.REVISED if revision_mark else (ValueStatus.PROVISIONAL if footnote else ValueStatus.NORMAL_VALUE)
                return StatisticalCell(
                    raw_value=raw_str,
                    normalized_value=norm_val,
                    value_status=status,
                    unit=unit,
                    footnote=footnote,
                    revision_mark=revision_mark
                )
            except ValueError:
                pass

        # Textual / non-numeric cell
        return StatisticalCell(
            raw_value=raw_str,
            normalized_value=None,
            value_status=ValueStatus.TEXT,
            unit=unit,
            footnote=footnote,
            revision_mark=revision_mark
        )

    @classmethod
    def sanitize_indonesian_numeric(cls, val: Any) -> Any:
        """
        Backward-compatible sanitizer that uses parse_statistical_cell internally.
        Returns normalized number if available, None for NA/NIL, or raw cleaned string for text.
        """
        cell = cls.parse_statistical_cell(val)
        if cell.normalized_value is not None:
            return cell.normalized_value
        if cell.value_status in (ValueStatus.NIL, ValueStatus.NOT_AVAILABLE, ValueStatus.NOT_APPLICABLE):
            return None
        return cell.raw_value

    @classmethod
    def _is_watermark_fragment_cell(cls, val: Any) -> bool:
        """Checks whether a cell value is a watermark fragment such as 'd i', 'o g', 's p b', or '. b a'."""
        if val is None or pd.isna(val):
            return False
        s_val = str(val).strip()
        if not s_val:
            return False
        if cls.is_watermark_noise(s_val):
            return True
        tokens = [t for t in re.split(r"\s+", s_val) if t]
        alpha_tokens = [re.sub(r"[^a-zA-Z]", "", t) for t in tokens]
        alpha_tokens = [t for t in alpha_tokens if t]
        if len(alpha_tokens) >= 2 and all(len(t) == 1 for t in alpha_tokens):
            return True
        return False

    @classmethod
    def is_valid_statistical_table(cls, df: pd.DataFrame, title: str = "") -> bool:
        """
        Strict gatekeeper to ensure extracted matrix is a genuine BPS statistical table:
        1. Must have at least 2 rows and at least 2 columns.
        2. Title must not be a glossary definition, TOC entry, or generic 'Tabel Statistik' without a table number.
        3. Rejects matrices dominated (>=50%) by watermark fragments.
        4. Requires at least 2 real numeric/statistical rows and >= 35% statistical cell density.
        """
        if df is None or df.empty:
            return False
        if len(df) < 2 or len(df.columns) < 2:
            return False

        t = (title or "").strip()
        # Reject generic 'Tabel Statistik' / 'Table ...' without a table number
        if re.match(r"^(tabel|table)\b", t, re.IGNORECASE) and not re.match(r"^(tabel|table)\s*\d", t, re.IGNORECASE):
            return False
        # Reject glossary definitions
        if re.search(r"\b(adalah|merupakan|yaitu|diartikan|didefinisikan)\b", t, re.IGNORECASE):
            return False
        # Reject TOC leader dots
        if re.search(r"\.{3,}", t):
            return False
        # Reject narrative headings and preamble
        if re.search(r"^(daftar\s+(tabel|gambar|isi)|tim\s+penyusun|kata\s+pengantar|sistematika|bab\s+[\dIVXLCDM]+)", t, re.IGNORECASE):
            return False

        total_cells = 0
        watermark_cells = 0
        valid_stat_cells = 0
        stat_rows = 0

        for row in df.itertuples(index=False, name=None):
            row_has_stat = False
            for val in row:
                if val is None or pd.isna(val) or str(val).strip() == "":
                    continue
                total_cells += 1
                if cls._is_watermark_fragment_cell(val):
                    watermark_cells += 1
                    continue
                cell = cls.parse_statistical_cell(val)
                if cell.normalized_value is not None or cell.value_status in (
                    ValueStatus.NIL, ValueStatus.NEGLIGIBLE, ValueStatus.ZERO,
                    ValueStatus.NOT_AVAILABLE, ValueStatus.NOT_APPLICABLE,
                    ValueStatus.PROVISIONAL, ValueStatus.REVISED
                ):
                    valid_stat_cells += 1
                    row_has_stat = True
            if row_has_stat:
                stat_rows += 1

        if total_cells == 0:
            return False
        if (watermark_cells / total_cells) >= 0.5:
            return False

        # Check if table has an official numbered BPS table title (e.g. 'Tabel 1.1.3 ...')
        has_official_table_num = bool(re.search(r"\b(Tabel|Table)\s+[\d\.]+", t, re.IGNORECASE))
        
        # Categorical reference tables (e.g. Batas Wilayah, Letak Geografis, Nama Lembaga)
        is_categorical_ref = bool(re.search(r"\b(batas|letak|wilayah|koordinat|nama|pejabat|lembaga|organisasi)\b", t, re.IGNORECASE))
        
        if has_official_table_num and is_categorical_ref:
            # Requires clean structured matrix: short cell values (not paragraphs)
            avg_cell_len = sum(len(str(val)) for col in df.columns for val in df[col] if val) / max(1, total_cells)
            if avg_cell_len < 60:
                return True

        if stat_rows < 2:
            return False

        ratio = valid_stat_cells / total_cells
        min_ratio = 0.25 if has_official_table_num else 0.35
        return ratio >= min_ratio

    @classmethod
    def clean_table_dataframe(
        cls, 
        raw_matrix: List[List[Any]], 
        header_depth: Optional[int] = None
    ) -> Optional[pd.DataFrame]:
        """
        Transforms raw extracted table matrix into a clean, structured pandas DataFrame:
        1. Expands embedded multiline rows (e.g. all desas merged in one cell).
        2. Multi-level header extraction & flattening.
        3. Contextual merged-cell forward-fill (respecting summary rows like Jumlah/Total).
        4. Statistical symbol parsing without destructive 0-coercion.
        """
        if isinstance(raw_matrix, pd.DataFrame):
            raw_matrix = [list(raw_matrix.columns)] + raw_matrix.values.tolist()
        if not raw_matrix or len(raw_matrix) < 2:
            return None

        if header_depth is None:
            raw_matrix = cls._strip_embedded_title_row(raw_matrix)
            if len(raw_matrix) < 2:
                return None
            header_depth = cls.detect_header_rows(raw_matrix)

        header_rows = raw_matrix[:header_depth]
        data_rows = raw_matrix[header_depth:]

        if not data_rows:
            return None

        headers = cls.flatten_multi_index_headers(header_rows)
        num_cols = len(headers)

        # Step 1: Expand embedded multiline rows (ignoring watermark-only lines)
        def _clean_multiline_cell(cell: Any) -> List[str]:
            if cell is None:
                return []
            out: List[str] = []
            for ln in str(cell).splitlines():
                ln_s = re.sub(r"\s+", " ", ln).strip()
                if ln_s and not cls.is_watermark_noise(ln_s):
                    out.append(ln_s)
            return out

        expanded_data_rows = []
        for r in data_rows:
            cell_lines = [_clean_multiline_cell(c) for c in r]
            max_lines = max((len(ml) for ml in cell_lines), default=1)
            multi_cols = [i for i, ml in enumerate(cell_lines) if len(ml) > 1]

            if max_lines > 1 and len(multi_cols) >= 2 and all(len(ml) == max_lines or len(ml) <= 1 for ml in cell_lines):
                for l_idx in range(max_lines):
                    sub_row = [
                        ml[l_idx] if l_idx < len(ml) else (ml[0] if len(ml) == 1 else "")
                        for ml in cell_lines
                    ]
                    if any(sub_row):
                        expanded_data_rows.append(sub_row)
            elif (
                max_lines > 1
                and len(multi_cols) == 1
                and num_cols > 1
                and all(len(cell_lines[i]) == 0 for i in range(len(cell_lines)) if i != multi_cols[0])
                and all(len(ln.split()) >= num_cols for ln in cell_lines[multi_cols[0]])
            ):
                # One cell has all the packed lines (e.g. '1 Pilangwetan 558 2.395 4,29\n2 Kebonagung...')
                for line in cell_lines[multi_cols[0]]:
                    tokens = line.split()
                    cat = " ".join(tokens[:-(num_cols - 1)])
                    vals = tokens[-(num_cols - 1):]
                    expanded_data_rows.append([cat] + vals)
            else:
                expanded_data_rows.append(r)

        data_rows = expanded_data_rows

        normalized_data = []
        for r in data_rows:
            cleaned_r = [cls.clean_cell_text(c) for c in r]
            if len(cleaned_r) < num_cols:
                cleaned_r.extend([""] * (num_cols - len(cleaned_r)))
            elif len(cleaned_r) > num_cols:
                cleaned_r = cleaned_r[:num_cols]
            
            # Skip rows where all cells are empty or noise
            if any(cleaned_r) and not all(cls.is_watermark_noise(c) for c in cleaned_r if c):
                normalized_data.append(cleaned_r)

        if not normalized_data:
            return None

        df = pd.DataFrame(normalized_data, columns=headers)

        # Contextual forward-fill for category columns (leftmost 1 or 2 text columns)
        summary_tokens = {"jumlah", "total", "rata-rata", "ratarata", "subtotal"}

        for col_idx in range(min(2, len(df.columns))):
            if col_idx == 1:
                non_empty_col = [
                    str(v).strip() for v in df.iloc[:, col_idx]
                    if v is not None and str(v).strip() != ""
                ]
                num_like = sum(
                    1 for v in non_empty_col
                    if cls._NUMERIC_TOKEN_RE.match(v) or v in ("-", "–", "—", "...", "…")
                )
                if non_empty_col and (num_like / len(non_empty_col)) >= 0.5:
                    continue
            curr_val = ""
            for idx in range(len(df)):
                val = str(df.iloc[idx, col_idx]).strip() if df.iloc[idx, col_idx] is not None else ""
                row_str = " ".join(str(c).lower() for c in df.iloc[idx] if c is not None)
                is_summary = any(tok in row_str for tok in summary_tokens)
                
                if val:
                    curr_val = val
                elif not is_summary and curr_val:
                    df.iloc[idx, col_idx] = curr_val

        # Sanitize data cells using statistical notation parser
        for col in df.columns:
            df[col] = df[col].apply(cls.sanitize_indonesian_numeric)

        df = df.dropna(how="all", axis=1)
        return df
