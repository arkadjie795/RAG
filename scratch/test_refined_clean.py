import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor

with get_db_cursor() as cur:
    cur.execute("""
        SELECT COUNT(*)
        FROM statistical_tables
        WHERE table_title ~* '\\b(adalah|merupakan|yaitu|diartikan|didefinisikan)\\b'
           OR table_title ~ '\\.{3,}'
           OR table_title ~* '^(assalamu|bupati|kata\\s+pengantar|puji\\s+syukur|issn|undang-undang|tim\\s+penyusun|berakhlak)'
           OR table_title ~* '^bab\\s+[ivxlcdm]+'
           OR table_title ~* '^[a-z]'
           OR records IS NULL
           OR jsonb_array_length(records) = 0;
    """)
    cnt = cur.fetchone()[0]
    print(f"Definite junk / false-positive tables matching strict criteria: {cnt}")

    cur.execute("""
        SELECT table_id, table_title
        FROM statistical_tables
        WHERE table_title ~* '\\b(adalah|merupakan|yaitu|diartikan|didefinisikan)\\b'
           OR table_title ~ '\\.{3,}'
           OR table_title ~* '^(assalamu|bupati|kata\\s+pengantar|puji\\s+syukur|issn|undang-undang|tim\\s+penyusun|berakhlak)'
           OR table_title ~* '^bab\\s+[ivxlcdm]+'
           OR table_title ~* '^[a-z]'
           OR records IS NULL
           OR jsonb_array_length(records) = 0
        LIMIT 15;
    """)
    for r in cur.fetchall():
        print(" ", r[0], "->", r[1][:80])
