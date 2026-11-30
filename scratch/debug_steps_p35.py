import sys
from pathlib import Path
sys.path.insert(0, ".")
from modules.extraction.ocr_handler import BPSOCRHandler
import fitz
import pandas as pd
import re
from modules.extraction.table_cleaner import TableCleaner

pdf_path = Path(r"data_publikasi\demak\2026\09\3321_2026_09_9eeef4b8_kecamatan_kebonagung_dalam_angka_2026.pdf")
ocr = BPSOCRHandler()
with fitz.open(str(pdf_path)) as doc:
    boxes = ocr.ocr_page(doc[34])
    lines = ocr._group_into_lines(boxes, 14.0)

    has_table_title = False
    title_parts = []
    num_row_idx = -1
    col_x_anchors = []

    for idx, l in enumerate(lines):
        line_txt = l["text"]
        matches = re.findall(r"\(\s*([0-9a-zA-Z])\s*\)", line_txt)
        if len(matches) >= 2 and matches[0] == "1":
            num_row_idx = idx
            for b in l["boxes"]:
                m = re.match(r"^\(?\s*([0-9a-zA-Z])\s*\)?$", b["text"])
                if m:
                    col_x_anchors.append(b["xc"])
            break

    for idx, l in enumerate(lines):
        ltxt = l["text"]
        if any(w in ltxt.lower() for w in ["tabel", "table", "lanjutan tabel", "continued table"]):
            has_table_title = True
            break

    print("Step 1: has_table_title=", has_table_title, "num_row_idx=", num_row_idx)

    title_lines = []
    header_lines = []
    data_lines = []
    title_bottom_yc = 0.0
    num_row_yc = lines[num_row_idx]["yc"] if num_row_idx != -1 else 0.0

    for idx, l in enumerate(lines):
        ltxt = l["text"].strip()
        if "demakkab.bps.go.id" in ltxt.lower() or TableCleaner.is_watermark_noise(ltxt):
            continue
        if re.match(r"^(bab\s+[ivxlcdm]+|\d+\s+[a-z\s]+)$", ltxt, re.IGNORECASE):
            continue
        if "geografi" in ltxt.lower() and "iklim" in ltxt.lower() or "geography and climate" in ltxt.lower():
            continue

        if num_row_idx != -1:
            if idx < num_row_idx:
                if any(w in ltxt.lower() for w in ["tabel", "table", "lanjutan"]):
                    title_parts.append(ltxt)
                    title_bottom_yc = max(title_bottom_yc, l["yc"])
                elif not title_parts:
                    continue
                elif l["yc"] <= title_bottom_yc + 80 and not any(w in ltxt.lower() for w in ["desa", "kelurahan", "persentase", "jumlah", "luas"]):
                    title_parts.append(ltxt)
                    title_bottom_yc = max(title_bottom_yc, l["yc"])
                elif (num_row_yc - l["yc"]) <= 140:
                    header_lines.append(l)
            elif idx > num_row_idx:
                data_lines.append(l)

    table_title = " ".join(title_parts).strip()
    print("Step 2: table_title=", table_title, "data_lines_count=", len(data_lines))

    valid_dl = [l for l in data_lines if len(l["boxes"]) >= 2]
    num_cols = len(col_x_anchors)
    print("Step 3: num_cols=", num_cols)

    bounds = [(col_x_anchors[i] + col_x_anchors[i+1]) / 2 for i in range(len(col_x_anchors) - 1)]

    rows = []
    for l in data_lines:
        ltxt = l["text"].strip()
        if ltxt.lower().startswith("sumber") or ltxt.lower().startswith("source") or "bps" in ltxt.lower() and len(ltxt) < 15:
            continue
        if "demakkab.bps.go.id" in ltxt.lower():
            continue

        row_cells = ["" for _ in range(num_cols)]
        for b in l["boxes"]:
            xc = b["xc"]
            col_idx = 0
            for b_idx, bound in enumerate(bounds):
                if xc > bound:
                    col_idx = b_idx + 1
            cleaned_val = TableCleaner.clean_cell_text(b["text"])
            if row_cells[col_idx]:
                row_cells[col_idx] += " " + cleaned_val
            else:
                row_cells[col_idx] = cleaned_val

        filled = [c for c in row_cells if c]
        if len(filled) == 1 and not any(ch.isdigit() for ch in filled[0]):
            continue

        if any(row_cells):
            rows.append(row_cells)

    print("Step 4: rows_count=", len(rows))

    col_headers = [[] for _ in range(num_cols)]
    for hl in header_lines:
        for b in hl["boxes"]:
            xc = b["xc"]
            col_idx = 0
            for b_idx, bound in enumerate(bounds):
                if xc > bound:
                    col_idx = b_idx + 1
            col_headers[col_idx].append(TableCleaner.clean_cell_text(b["text"]))

    final_headers = []
    for i, h in enumerate(col_headers):
        h_text = " ".join(h).strip()
        if not h_text or h_text in ["(1)", "(2)", "(3)", "(4)", "(5)"]:
            h_text = f"Kolom_{i+1}"
        final_headers.append(h_text)

    if final_headers and ("desa" in final_headers[0].lower() or "kelurahan" in final_headers[0].lower() or final_headers[0].startswith("Kolom_1")):
        final_headers[0] = "Desa_Kelurahan"

    print("Step 5: final_headers=", final_headers)

    raw_matrix = [final_headers] + rows
    cleaned_df = ocr.cleaner.clean_table_dataframe(raw_matrix, header_depth=1)
    print("Step 6: cleaned_df is None? ", cleaned_df is None, "len=", len(cleaned_df) if cleaned_df is not None else 0)

    if cleaned_df is not None:
        is_valid = ocr.cleaner.is_valid_statistical_table(cleaned_df, table_title)
        print("Step 7: is_valid_statistical_table=", is_valid)
