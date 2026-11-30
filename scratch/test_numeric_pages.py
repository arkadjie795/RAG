import sys
from pathlib import Path
sys.path.insert(0, ".")
from modules.extraction.ocr_handler import BPSOCRHandler
import fitz

pdf_path = Path(r"data_publikasi\demak\2026\09\3321_2026_09_9eeef4b8_kecamatan_kebonagung_dalam_angka_2026.pdf")
ocr = BPSOCRHandler()
with fitz.open(str(pdf_path)) as doc:
    for p in [36, 37, 38, 41, 42]:
        boxes = ocr.ocr_page(doc[p - 1])
        tbl = ocr.extract_table_from_page(boxes, p)
        if tbl:
            title = tbl["judul_tabel"]
            rows = tbl["jumlah_baris"]
            print(f"p{p} SUCCESS: {title} ({rows} rows)")
        else:
            txts = [b["text"] for b in boxes if "tabel" in b["text"].lower() or "table" in b["text"].lower()]
            print(f"p{p} None, table keywords: {txts}")
