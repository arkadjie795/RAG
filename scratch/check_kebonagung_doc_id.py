import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor

with get_db_cursor() as cur:
    for doc_id in ["9eeef4b8a98e0bef087e5cc0", "2026-09-28_kecamatan_kebonagung_dalam_angka_2026"]:
        cur.execute("SELECT COUNT(*) FROM statistical_tables WHERE doc_id = %s;", (doc_id,))
        t_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM vector_chunks WHERE doc_id = %s;", (doc_id,))
        v_cnt = cur.fetchone()[0]
        print(f"doc_id='{doc_id}': statistical_tables={t_cnt}, vector_chunks={v_cnt}")
