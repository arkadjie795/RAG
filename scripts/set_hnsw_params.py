import psycopg2

conn = psycopg2.connect(
    host='10.133.21.24', port=5433, dbname='bps_rag3321',
    user='bpsdemak', password='demak3321', connect_timeout=10
)
conn.autocommit = True
cur = conn.cursor()

# Check current HNSW index settings
cur.execute("""
    SELECT indexname, indexdef 
    FROM pg_indexes 
    WHERE tablename = 'vector_chunks' AND indexname = 'idx_chunks_embedding_hnsw'
""")
row = cur.fetchone()
print("Current HNSW index:")
print(row[1])
print()

# Check if we can set ef_search at session level
print("Testing ef_search setting...")
cur.execute("SET hnsw.ef_search = 50")
print("SET hnsw.ef_search = 50 : OK")

cur.execute("SHOW hnsw.ef_search")
print(f"Current ef_search: {cur.fetchone()[0]}")

# Test a simple vector search timing
import time
cur.execute("SELECT embedding FROM vector_chunks LIMIT 1")
test_emb = cur.fetchone()[0]

# Warmup
cur.execute("SELECT chunk_id FROM vector_chunks ORDER BY embedding <=> %s LIMIT 3", (test_emb,))
_ = cur.fetchall()

# Timed search with ef_search=50
times = []
for _ in range(5):
    t0 = time.perf_counter()
    cur.execute("SELECT chunk_id FROM vector_chunks ORDER BY embedding <=> %s LIMIT 3", (test_emb,))
    _ = cur.fetchall()
    times.append(time.perf_counter() - t0)

print(f"\nSearch times (ef_search=50, 5 runs): {[f'{t:.4f}s' for t in times]}")
print(f"Average: {sum(times)/len(times):.4f}s")

# Reset to default
cur.execute("SET hnsw.ef_search = 40")
print("Reset ef_search to default (40)")

cur.close()
conn.close()