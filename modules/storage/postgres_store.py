"""
PostgreSQL Unified Vector and Metadata Store with pgvector HNSW Indexing.
Zero-dependency on C++ MSVC DLLs; high concurrency and ACID guarantees.
"""
import json
from typing import List, Dict, Any, Optional
from loguru import logger

from config.database import get_db_connection


class PostgresVectorStore:
    """Manages Vector Storage and HNSW Semantic Search in PostgreSQL."""

    def __init__(self):
        pass

    def _sanitize_metadata(self, chunk: Dict[str, Any]) -> Dict[str, Any]:
        """Flattens and extracts metadata payload."""
        payload = {
            "dokumen_id": str(chunk.get("dokumen_id", "")),
            "dokumen_sumber": str(chunk.get("dokumen_sumber", "")),
            "daerah": str(chunk.get("daerah", "")),
            "kategori": str(chunk.get("kategori", "")),
            "tahun": str(chunk.get("tahun", "")),
            "tanggal_publikasi": str(chunk.get("tanggal_publikasi", "")),
            "halaman": int(chunk.get("halaman", 1)),
            "tipe_konten": str(chunk.get("tipe_konten", "")),
            "judul_tabel": str(chunk.get("judul_tabel", "")),
            "tabel_id": str(chunk.get("tabel_id", "")),
            "file_json_tabel": str(chunk.get("file_json_tabel", "")),
            "file_json_dokumen": str(chunk.get("file_json_dokumen", "")),
            "file_json_naratif": str(chunk.get("file_json_naratif", "")),
            "satuan": str(chunk.get("satuan", "")),
            "sumber": str(chunk.get("sumber", "")),
            "bab": str(chunk.get("bab", "")),
            "sub_bab": str(chunk.get("sub_bab", "")),
            "source_type": str(chunk.get("source_type", "")),
            "menu_name": str(chunk.get("menu_name", "")),
            "submenu_name": str(chunk.get("submenu_name", "")),
            "subsubmenu_name": str(chunk.get("subsubmenu_name", "")),
        }
        return {k: v for k, v in payload.items() if v != ""}

    def ensure_reextraction_schema(self) -> None:
        """Non-destructively ensures audit columns for re-extraction exist on publications."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = 'publications';"
                )
                existing = {r[0] for r in cur.fetchall()}
                needed = []
                if "reextracted_at" not in existing:
                    needed.append("ALTER TABLE publications ADD COLUMN IF NOT EXISTS reextracted_at TIMESTAMPTZ;")
                if "extraction_version" not in existing:
                    needed.append("ALTER TABLE publications ADD COLUMN IF NOT EXISTS extraction_version TEXT;")
                if "needs_review" not in existing:
                    needed.append("ALTER TABLE publications ADD COLUMN IF NOT EXISTS needs_review BOOLEAN DEFAULT FALSE;")
                for stmt in needed:
                    cur.execute(stmt)
                if needed:
                    conn.commit()

    def mark_publication_reextracted(
        self,
        publication_id: str,
        extraction_version: str,
        needs_review: bool = False,
    ) -> None:
        """Records re-extraction timestamp, parser version, and review flag."""
        self.ensure_reextraction_schema()
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE publications
                    SET reextracted_at = NOW(),
                        extraction_version = %s,
                        needs_review = %s,
                        updated_at = NOW()
                    WHERE publication_id = %s;
                    """,
                    (extraction_version, needs_review, publication_id),
                )
                conn.commit()

    def ensure_taxonomy_schema(self) -> None:
        """Non-destructively ensures BPS Web API source_type and Menu/Submenu columns exist."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = 'statistical_tables';"
                )
                existing = {r[0] for r in cur.fetchall()}
                if {"source_type", "menu_name", "submenu_name", "subsubmenu_name", "api_hierarchy"}.issubset(existing):
                    return
                ddl_statements = [
                    "ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS source_type TEXT DEFAULT 'pdf_extraction';",
                    "ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS menu_name TEXT;",
                    "ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS submenu_name TEXT;",
                    "ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS subsubmenu_name TEXT;",
                    "ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS api_hierarchy JSONB DEFAULT '{}'::jsonb;",
                    "CREATE INDEX IF NOT EXISTS idx_st_source_type ON statistical_tables (source_type);",
                    "CREATE INDEX IF NOT EXISTS idx_st_menu_name ON statistical_tables (menu_name);",
                    "CREATE INDEX IF NOT EXISTS idx_st_submenu_name ON statistical_tables (submenu_name);",
                ]
                for stmt in ddl_statements:
                    cur.execute(stmt)
                conn.commit()

    def ensure_vector_search_indexes(self) -> List[str]:
        """Non-destructively ensures HNSW and GIN search indexes exist on vector_chunks."""
        statements: List[str] = []
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = 'vector_chunks';"
                )
                existing = {r[0] for r in cur.fetchall()}
                if "embedding" in existing:
                    statements.append(
                        "CREATE INDEX IF NOT EXISTS idx_vector_chunks_embedding_hnsw "
                        "ON vector_chunks USING hnsw (embedding vector_cosine_ops);"
                    )
                if "tsv" in existing:
                    statements.append(
                        "CREATE INDEX IF NOT EXISTS idx_vector_chunks_tsv_gin "
                        "ON vector_chunks USING gin (tsv);"
                    )
                for stmt in statements:
                    cur.execute(stmt)
                if statements:
                    conn.commit()
        return statements

    def upsert_api_statistical_tables(
        self,
        parent_pub_id: str,
        parent_title: str,
        tables: List[Dict[str, Any]],
        parent_category: str = "Web API BPS",
        chunks_count: int = 0,
    ) -> int:
        """
        Non-destructively registers virtual parent publication FK and upserts BPS Web API tables
        with full Menu -> Submenu -> Subsubmenu taxonomy metadata into PostgreSQL.
        """
        if not tables:
            return 0

        self.ensure_taxonomy_schema()
        saved = 0
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO publications (
                        publication_id, title, release_date, category,
                        download_status, extraction_status,
                        total_tables_extracted, total_chunks_indexed, updated_at
                    ) VALUES (%s, %s, CURRENT_DATE::text, %s, 'API_SYNCED', 'PROCESSED', %s, %s, NOW())
                    ON CONFLICT (publication_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        extraction_status = 'PROCESSED',
                        total_tables_extracted = GREATEST(publications.total_tables_extracted, EXCLUDED.total_tables_extracted),
                        total_chunks_indexed = GREATEST(publications.total_chunks_indexed, EXCLUDED.total_chunks_indexed),
                        updated_at = NOW();
                    """,
                    (parent_pub_id, parent_title, parent_category, len(tables), chunks_count),
                )

                for tbl in tables:
                    table_id = str(tbl.get("table_id") or tbl.get("tabel_id") or "")
                    if not table_id:
                        continue
                    cur.execute(
                        """
                        INSERT INTO statistical_tables (
                            table_id, doc_id, doc_title, table_number, table_title,
                            halaman, kecamatan, tahun, satuan, sumber, catatan,
                            kolom, records, source_type, menu_name, submenu_name, subsubmenu_name, api_hierarchy
                        ) VALUES (
                            %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s,
                            %s::jsonb, %s::jsonb, %s, %s, %s, %s, %s::jsonb
                        )
                        ON CONFLICT (table_id) DO UPDATE SET
                            doc_title = EXCLUDED.doc_title,
                            table_number = EXCLUDED.table_number,
                            table_title = EXCLUDED.table_title,
                            halaman = EXCLUDED.halaman,
                            kecamatan = EXCLUDED.kecamatan,
                            tahun = EXCLUDED.tahun,
                            satuan = EXCLUDED.satuan,
                            sumber = EXCLUDED.sumber,
                            catatan = EXCLUDED.catatan,
                            kolom = EXCLUDED.kolom,
                            records = EXCLUDED.records,
                            source_type = EXCLUDED.source_type,
                            menu_name = EXCLUDED.menu_name,
                            submenu_name = EXCLUDED.submenu_name,
                            subsubmenu_name = EXCLUDED.subsubmenu_name,
                            api_hierarchy = EXCLUDED.api_hierarchy;
                        """,
                        (
                            table_id,
                            parent_pub_id,
                            parent_title,
                            str(tbl.get("table_number") or ""),
                            str(tbl.get("table_title") or tbl.get("judul_tabel") or "Tabel Statistik"),
                            int(tbl.get("halaman") or 1),
                            str(tbl.get("kecamatan") or "Kabupaten Demak"),
                            str(tbl.get("tahun") or ""),
                            str(tbl.get("satuan") or "N/A"),
                            str(tbl.get("sumber") or "BPS Kabupaten Demak"),
                            str(tbl.get("catatan") or ""),
                            json.dumps(tbl.get("kolom") or [], ensure_ascii=False),
                            json.dumps(tbl.get("records") or [], ensure_ascii=False),
                            str(tbl.get("source_type") or "bps_api_statictable"),
                            tbl.get("menu_name"),
                            tbl.get("submenu_name"),
                            tbl.get("subsubmenu_name"),
                            json.dumps(tbl.get("api_hierarchy") or {}, ensure_ascii=False),
                        ),
                    )
                    saved += 1
                conn.commit()
        return saved

    def get_existing_api_table_ids(self, source_type: str) -> set:
        """Returns existing table_ids in PostgreSQL for resumable incremental API ingestion."""
        self.ensure_taxonomy_schema()
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT table_id FROM statistical_tables WHERE source_type = %s;",
                    (source_type,),
                )
                return {str(r[0]) for r in cur.fetchall() if r and r[0]}

    def upsert_chunks(self, chunks: List[Dict[str, Any]], batch_size: int = 100) -> int:
        """
        Upserts structured RAG chunks with 384-d pgvector embeddings and FTS tsvectors.
        """
        if not chunks:
            return 0

        total_upserted = 0
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                for i in range(0, len(chunks), batch_size):
                    batch = chunks[i:i + batch_size]
                    for c in batch:
                        meta = self._sanitize_metadata(c)
                        raw_emb = c.get("embedding", [])
                        emb_literal = "[" + ",".join(str(x) for x in raw_emb) + "]" if raw_emb else None

                        rep_text = c.get("representasi_teks", "")
                        halaman = c.get("halaman", 1)
                        try:
                            halaman = int(halaman)
                        except (ValueError, TypeError):
                            halaman = 1

                        cur.execute(
                            """
                            INSERT INTO vector_chunks (
                                chunk_id, doc_id, table_id, tipe_konten, daerah, kategori,
                                tahun, halaman, judul_tabel, satuan, sumber,
                                representasi_teks, metadata, embedding, tsv
                            ) VALUES (
                                %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s,
                                %s, %s::jsonb, %s::vector, to_tsvector('indonesian', %s)
                            )
                            ON CONFLICT (chunk_id) DO UPDATE SET
                                doc_id = EXCLUDED.doc_id,
                                table_id = EXCLUDED.table_id,
                                tipe_konten = EXCLUDED.tipe_konten,
                                daerah = EXCLUDED.daerah,
                                kategori = EXCLUDED.kategori,
                                tahun = EXCLUDED.tahun,
                                halaman = EXCLUDED.halaman,
                                judul_tabel = EXCLUDED.judul_tabel,
                                satuan = EXCLUDED.satuan,
                                sumber = EXCLUDED.sumber,
                                representasi_teks = EXCLUDED.representasi_teks,
                                metadata = EXCLUDED.metadata,
                                embedding = EXCLUDED.embedding,
                                tsv = EXCLUDED.tsv;
                            """,
                            (
                                c["chunk_id"],
                                meta.get("dokumen_id", ""),
                                meta.get("tabel_id", ""),
                                meta.get("tipe_konten", "tabel_baris"),
                                meta.get("daerah", "Kabupaten Demak"),
                                meta.get("kategori", "Umum"),
                                str(meta.get("tahun", "")),
                                halaman,
                                meta.get("judul_tabel", ""),
                                meta.get("satuan", "N/A"),
                                meta.get("sumber", "BPS Kabupaten Demak"),
                                rep_text,
                                json.dumps(meta, ensure_ascii=False),
                                emb_literal,
                                rep_text
                            )
                        )
                    conn.commit()
                    total_upserted += len(batch)

        logger.info(f"[PostgresVectorStore] Upserted {total_upserted} chunks into PostgreSQL.")
        return total_upserted

    def search_with_prefilter(
        self,
        query_embedding: List[float],
        daerah: Optional[str] = None,
        tahun: Optional[str] = None,
        kategori: Optional[str] = None,
        tipe_konten: Optional[str] = None,
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Executes metadata-filtered dense cosine vector search using pgvector HNSW index.
        Returns top-N results with semantic similarity score (1 - cosine distance).
        """
        if not query_embedding:
            return []

        emb_literal = "[" + ",".join(str(x) for x in query_embedding) + "]"

        where_clauses = ["embedding IS NOT NULL"]
        filter_params = []

        if daerah:
            where_clauses.append("daerah ILIKE %s")
            filter_params.append(f"%{daerah}%")
        if tahun:
            where_clauses.append("tahun = %s")
            filter_params.append(str(tahun))
        if kategori:
            where_clauses.append("kategori ILIKE %s")
            filter_params.append(f"%{kategori}%")
        if tipe_konten:
            where_clauses.append("tipe_konten = %s")
            filter_params.append(tipe_konten)

        where_sql = " AND ".join(where_clauses)
        params = [emb_literal] + filter_params + [emb_literal, n_results]

        sql = f"""
            SELECT 
                chunk_id,
                representasi_teks,
                metadata,
                (1.0 - (embedding <=> %s::vector)) AS score
            FROM vector_chunks
            WHERE {where_sql}
            ORDER BY embedding <=> %s::vector ASC
            LIMIT %s;
        """

        results = []
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, tuple(params))
                rows = cur.fetchall()
                for cid, rep_text, meta, score in rows:
                    results.append({
                        "chunk_id": cid,
                        "score": float(score) if score is not None else 0.0,
                        "representasi_teks": rep_text,
                        "metadata": meta if isinstance(meta, dict) else json.loads(meta or "{}")
                    })

        return results
