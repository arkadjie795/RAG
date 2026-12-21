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

cur.execute("""
    SELECT 
        COUNT(*) as total,
        COUNT(CASE WHEN link_source = 'pattern' THEN 1 END) as pattern,
        COUNT(CASE WHEN link_source = 'api' THEN 1 END) as api,
        COUNT(CASE WHEN link_status = 'valid' THEN 1 END) as valid,
        COUNT(CASE WHEN link_status = 'invalid' THEN 1 END) as invalid,
        COUNT(CASE WHEN link_status = 'unknown' THEN 1 END) as unknown
    FROM publications
""")
row = cur.fetchone()
print(f'Total: {row[0]}')
print(f'Source Pattern: {row[1]}')
print(f'Source API: {row[2]}')
print(f'Status Valid: {row[3]}')
print(f'Status Invalid: {row[4]}')
print(f'Status Unknown: {row[5]}')

cur.close()
conn.close()