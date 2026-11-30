"""
Purges false-positive narrative text fragments and glossary entries
accidentally ingested as statistical tables in PostgreSQL.
"""
import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.database import get_db_cursor
from loguru import logger

def clean_junk_tables():
    logger.info("Starting cleanup of false-positive statistical tables in PostgreSQL...")
    with get_db_cursor(commit=True) as cur:
        # 1. Count before
        cur.execute("SELECT COUNT(*) FROM statistical_tables;")
        before_count = cur.fetchone()[0]

        # 2. Identify and delete junk tables
        cur.execute(r"""
            DELETE FROM statistical_tables
            WHERE table_title ~* '\y(adalah|merupakan|yaitu|diartikan|didefinisikan)\y'
               OR table_title ~ '\.{3,}'
               OR table_title ~* '^(assalamu|bupati|kata\s+pengantar|puji\s+syukur|issn|undang-undang|tim\s+penyusun|berakhlak)'
               OR table_title ~* '^bab\s+[ivxlcdm]+'
               OR table_title ~ '^[a-z]';
        """)
        deleted_count = cur.rowcount
        
        # 3. Count after
        cur.execute("SELECT COUNT(*) FROM statistical_tables;")
        after_count = cur.fetchone()[0]

        logger.info(f"Cleanup completed: {deleted_count} junk tables deleted.")
        logger.info(f"Total tables before: {before_count:,} | after: {after_count:,}")

        # 4. Synchronize total_tables in publications table
        cur.execute("""
            UPDATE publications p
            SET total_tables_extracted = s.cnt
            FROM (
                SELECT doc_id, COUNT(*) AS cnt
                FROM statistical_tables
                GROUP BY doc_id
            ) s
            WHERE p.publication_id = s.doc_id;
        """)
        logger.info(f"Synchronized publication table counts ({cur.rowcount} publications updated).")

if __name__ == "__main__":
    clean_junk_tables()
