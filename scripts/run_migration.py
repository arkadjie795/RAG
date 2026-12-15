import psycopg2

conn = psycopg2.connect(
    host='10.133.21.24',
    port=5433,
    dbname='bps_rag3321',
    user='bpsdemak',
    password='demak3321',
    connect_timeout=10
)
cur = conn.cursor()

# Migration SQL
sql_commands = """
BEGIN;

ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_source VARCHAR(20) DEFAULT 'pattern';

ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_status VARCHAR(20) DEFAULT 'unknown';

ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_last_checked TIMESTAMPTZ;

ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_verified_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_publications_link_status ON publications(link_status);
CREATE INDEX IF NOT EXISTS idx_publications_link_source ON publications(link_source);

COMMIT;
"""

cur.execute(sql_commands)
conn.commit()
print("Migration executed successfully")

# Verify
cur.execute("""
    SELECT column_name, data_type, is_nullable, column_default
    FROM information_schema.columns
    WHERE table_name = 'publications' 
      AND column_name IN ('link_source', 'link_status', 'link_last_checked', 'link_verified_at')
    ORDER BY column_name
""")
print("\nKolom audit yang ditambahkan:")
for row in cur.fetchall():
    print(f"  {row[0]} | {row[1]} | nullable={row[2]} | default={row[3]}")

cur.close()
conn.close()