import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor
import re

with get_db_cursor() as cur:
    cur.execute("SELECT COUNT(*) FROM statistical_tables;")
    total = cur.fetchone()[0]
    print(f"Total tables in PostgreSQL: {total}")

    cur.execute("""
        SELECT table_id, table_title, doc_id
        FROM statistical_tables
        WHERE table_title ~* '\\b(adalah|merupakan|yaitu|diartikan|didefinisikan)\\b'
           OR table_title ~ '\\.{3,}'
           OR table_title ~* '^(assalamu|bupati|halaman|daftar|bab\\s+[ivxlcdm]+|kata\\s+pengantar|puji\\s+syukur|issn|undang-undang|gambar\\s+\\d+|tim\\s+penyusun|berakhlak)'
           OR table_title ~* '^\\d+\\.\\d+\\.?\\s*(latar|maksud|tujuan|metodologi|ruang\\s+lingkup|sistematika|kesimpulan|saran)'
           OR table_title ~* '^[a-z]'
           OR table_title ~ '[\\-\\,\\/]$'
           OR jsonb_array_length(records) = 0;
    """)
    junk = cur.fetchall()
    print(f"Junk / false-positive tables identified: {len(junk)}")
    print(f"Valid statistical tables that will remain: {total - len(junk)}")
    print("Sample junk titles:")
    for j in junk[:10]:
        print(" ", j[0], "->", j[1][:70])
