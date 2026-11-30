import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor

with get_db_cursor() as cur:
    cur.execute(r"SELECT 'adalah text' ~* '\y(adalah|merupakan)\y';")
    print(r"\y test:", cur.fetchone()[0])
    cur.execute(r"SELECT 'adalah text' ~* '\b(adalah|merupakan)\b';")
    print(r"\b test:", cur.fetchone()[0])
