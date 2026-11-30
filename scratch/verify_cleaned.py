import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor

with get_db_cursor() as cur:
    cur.execute("SELECT * FROM statistical_tables WHERE table_id = '2026-09-30_statistik_pendidikan_kabupaten_demak_2025_p21_t1';")
    row = cur.fetchone()
    print("Does 2026-09-30_statistik_pendidikan_kabupaten_demak_2025_p21_t1 exist?:", row is not None)

    cur.execute("SELECT * FROM statistical_tables WHERE table_title ILIKE '%tidak punya ijazah%';")
    row2 = cur.fetchone()
    print("Does any table title contain 'tidak punya ijazah'?:", row2 is not None)
