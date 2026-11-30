import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.extraction.table_extractor import BPSTableExtractor
from modules.extraction.text_extractor import BPSTextExtractor
from modules.extraction.ocr_handler import BPSOCRHandler

pdf_path = Path(r"data_publikasi\demak\2026\09\3321_2026_09_9eeef4b8_kecamatan_kebonagung_dalam_angka_2026.pdf")
print("PDF exists:", pdf_path.exists())

text_ext = BPSTextExtractor()
texts = text_ext.extract_text_chunks_from_pdf(pdf_path, pages_to_extract=list(range(1, 15)))
print("Extracted texts (pages 1-14):", len(texts))
for t in texts[:5]:
    print("Sample text:", repr(t.get("teks", "")[:100]))

table_ext = BPSTableExtractor()
tables = table_ext.extract_tables_from_pdf(pdf_path, pages_to_extract=list(range(1, 15)))
print("Extracted tables (pages 1-14):", len(tables))
