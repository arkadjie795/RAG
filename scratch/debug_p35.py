import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.extraction.ocr_handler import BPSOCRHandler
import fitz

pdf_path = Path(r"data_publikasi\demak\2026\09\3321_2026_09_9eeef4b8_kecamatan_kebonagung_dalam_angka_2026.pdf")
ocr = BPSOCRHandler()
with fitz.open(str(pdf_path)) as doc:
    boxes = ocr.ocr_page(doc[34]) # page 35
    lines = ocr._group_into_lines(boxes, y_tolerance=12.0)
    for idx, l in enumerate(lines[:15]):
        print(f"Line {idx} (yc={l['yc']:.1f}): {l['text']}")
    
    # check where it returns None
    tbl = ocr.extract_table_from_page(boxes, 35)
    print("tbl:", tbl)
