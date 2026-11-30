import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.extraction.ocr_handler import BPSOCRHandler
import fitz, re

pdf_path = Path(r"data_publikasi\demak\2026\09\3321_2026_09_9eeef4b8_kecamatan_kebonagung_dalam_angka_2026.pdf")
ocr = BPSOCRHandler()
with fitz.open(str(pdf_path)) as doc:
    for p_num in range(35, 45):
        page = doc[p_num - 1]
        boxes = ocr.ocr_page(page)
        lines = ocr._group_into_lines(boxes, y_tolerance=14.0)
        table_lines = [l["text"] for l in lines if re.search(r"\b(tabel|table)\s+[\d\.]+", l["text"], re.I)]
        if table_lines:
            has_digits = sum(1 for b in boxes if any(c.isdigit() for c in b["text"]))
            print(f"p{p_num}: {table_lines[0]} (digit_boxes={has_digits}/{len(boxes)})")
            tbl = ocr.extract_table_from_page(boxes, p_num)
            print(f"   -> Table extracted?: {tbl is not None}")
