import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor
import re

with get_db_cursor() as cur:
    cur.execute("SELECT table_title FROM statistical_tables WHERE table_id = '2026-04-01_2026_04_06_produk_domestik_regional_bruto_kabupaten_demak_me_p100_t1';")
    row = cur.fetchone()
    if row:
        t = row[0]
        print("Title:", repr(t))
        print("has adalah/merupakan:", bool(re.search(r"\b(adalah|merupakan|yaitu|diartikan|didefinisikan)\b", t, re.I)))
        print("has leader dots:", bool(re.search(r"\.{3,}", t)))
        print("has preamble:", bool(re.search(r"^(assalamu|bupati|kata\s+pengantar|puji\s+syukur|issn|undang-undang|tim\s+penyusun|berakhlak)", t, re.I)))
        print("starts bab:", bool(re.search(r"^bab\s+[ivxlcdm]+", t, re.I)))
        print("starts lower:", bool(re.search(r"^[a-z]", t)))
