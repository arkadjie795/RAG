"""Idempotent operator CLI to ensure HNSW and GIN indexes on vector_chunks."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.storage.postgres_store import PostgresVectorStore


def main() -> int:
    try:
        store = PostgresVectorStore()
        statements = store.ensure_vector_search_indexes()
        if not statements:
            print("No vector_chunks index statements executed (required columns missing).")
        else:
            for stmt in statements:
                print(stmt)
        return 0
    except Exception as exc:
        print(f"Failed to ensure vector search indexes: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
