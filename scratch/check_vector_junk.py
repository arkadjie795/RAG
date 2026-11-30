import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor

with get_db_cursor() as cur:
    cur.execute("""
        SELECT COUNT(*)
        FROM vector_chunks
        WHERE table_id IN (
            SELECT table_id
            FROM statistical_tables
            WHERE table_title ~* '\\b(adalah|merupakan|yaitu|diartikan|didefinisikan)\\b'
               OR table_title ~ '\\.{3,}'
               OR table_title ~* '^(assalamu|bupati|kata\\s+pengantar|puji\\s+syukur|issn|undang-undang|tim\\s+penyusun|berakhlak)'
               OR table_title ~* '^bab\\s+[ivxlcdm]+'
               OR table_title ~ '^[a-z]'
        );
    """)
    vcnt = cur.fetchone()[0]
    print(f"Vector chunks corresponding to junk tables: {vcnt}")
