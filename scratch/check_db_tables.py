import sys
from pathlib import Path
sys.path.insert(0, ".")
from config.database import get_db_cursor

with get_db_cursor() as cur:
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'statistical_tables';")
    cols = [r[0] for r in cur.fetchall()]
    print("Columns in statistical_tables:", cols)

    cur.execute("SELECT table_id, doc_id, table_title FROM statistical_tables WHERE table_title ILIKE '%adalah%' OR table_title ILIKE '%merupakan%' OR table_title ILIKE '%ijazah%';")
    rows = cur.fetchall()
    print("Found invalid tables with definitions/glossary in PostgreSQL:", len(rows))
    for r in rows:
        print(" ", r)

    # Check publications columns
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'publications';")
    print("Publications columns:", [r[0] for r in cur.fetchall()])

    # Check Kecamatan Kebonagung
    cur.execute("SELECT * FROM publications WHERE title ILIKE '%kebonagung%';")
    keb = cur.fetchall()
    print("\nKebonagung publications in PostgreSQL:")
    for k in keb:
        print(" ", k)
