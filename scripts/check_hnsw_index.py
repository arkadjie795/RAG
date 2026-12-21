import psycopg2

conn = psycopg2.connect(
    host='10.133.21.24', port=5433, dbname='bps_rag3321', 
    user='bpsdemak', password='demak3321', connect_timeout=10
)
cur = conn.cursor()

cur.execute("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'vector_chunks'")
for r in cur.fetchall():
    print('INDEX:', r[0])
    print(r[1][:300])
    print()

cur.execute("SELECT COUNT(*) FROM vector_chunks")
print('Total chunks:', cur.fetchone()[0])

cur.close()
conn.close()