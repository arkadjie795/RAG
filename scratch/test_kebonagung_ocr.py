import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.extraction.ocr_handler import BPSOCRHandler
import fitz

pdf_path = Path(r"data_publikasi\demak\2026\09\3321_2026_09_9eeef4b8_kecamatan_kebonagung_dalam_angka_2026.pdf")
ocr = BPSOCRHandler()
with fitz.open(str(pdf_path)) as doc:
    for p_num in [28, 30, 32, 35, 40, 45]:
        boxes = ocr.ocr_page(doc[p_num - 1])
        print(f"Page {p_num} OCR boxes count: {len(boxes)}")
        sample_texts = [b['text'] for b in boxes[:6]]
        print("Sample:", sample_texts)
        tbl = ocr.extract_table_from_page(boxes, p_num)
        if tbl:
            print(f"SUCCESS Table on p{p_num}: {tbl['judul_tabel']} with {tbl['jumlah_baris']} rows, cols={tbl['kolom']}")
        else:
            narratives = ocr.extract_narratives_from_page(boxes, p_num)
            print(f"No table on p{p_num}, narratives count: {len(narratives)}")
