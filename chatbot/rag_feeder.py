"""
RAG Feeder Module for BPS AI Chatbot.
Acts as the bridge between BPS Knowledge Base (PostgreSQL / Chroma / SQLite),
granular statistical tables, and the AI Chatbot context window.
"""
import json
import re
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from loguru import logger

from config.settings import settings
from config.database import get_db_cursor
from chatbot.config import bot_config
from chatbot.prompt_templates import format_rag_context
from modules.audit.normalizer import (
    CANONICAL_INDICATOR_KEYS,
    extract_kecamatan,
    normalize_indicator_key,
    normalize_kecamatan,
)
from modules.storage.vector_store import BPSVectorStore
from modules.vectorization.embedder import VectorEmbedder


class RAGFeeder:
    """
    Retrieves and feeds relevant BPS publication data (tables and narratives)
    into the AI Chatbot context.
    """

    def __init__(
        self,
        vector_store: Optional[BPSVectorStore] = None,
        embedder: Optional[VectorEmbedder] = None
    ):
        self.vector_store = vector_store or BPSVectorStore()
        self.embedder = embedder or VectorEmbedder()
        self.hybrid_retriever = None

        if getattr(settings, "DB_CONNECTION", "").lower() in ("pgsql", "postgres", "postgresql"):
            try:
                from modules.retrieval.hybrid_search import HybridRetriever
                self.hybrid_retriever = HybridRetriever(embedder=self.embedder)
                logger.info("[RAGFeeder] Initialized native PostgreSQL HybridRetriever.")
            except Exception as e:
                logger.warning(f"[RAGFeeder] HybridRetriever init skipped: {e}")

    def warm_up(self) -> None:
        """Pre-loads the embedding model into memory in the background."""
        try:
            self.embedder._init_model()
        except Exception as e:
            logger.warning(f"[RAGFeeder] Pre-warming embedder encountered: {e}")

    def _extract_year_from_query(self, query: str) -> Optional[str]:
        """Detects 4-digit years in query (e.g. 2018-2026) for optional pre-filtering."""
        match = re.search(r"\b(201[0-9]|202[0-9])\b", query)
        return match.group(1) if match else None

    def _build_table_candidates(
        self,
        json_path_str: Optional[str] = None,
        doc_id: Optional[str] = None,
        table_id: Optional[str] = None
    ) -> List[str]:
        """
        Builds the ordered, de-duplicated list of `statistical_tables.table_id`
        candidates for one table chunk (same priority as the original lookup):

        1. the raw `table_id`;
        2. `f"{doc_id}_{table_id}"` when both exist;
        3. `f"{group1}_{group2}"` and `f"{group1}_table_{group2}"` derived from
           the table JSON path (`database/tables/<pub>/table_<n>.json`).
        """
        candidates: List[str] = []
        if table_id:
            candidates.append(table_id)
        if doc_id and table_id:
            candidates.append(f"{doc_id}_{table_id}")
        if json_path_str:
            m = re.search(r"database[\\/]tables[\\/]([^\\/]+)[\\/](?:table_|tabel_)?([^\.]+)\.json", json_path_str)
            if m:
                candidates.append(f"{m.group(1)}_{m.group(2)}")
                candidates.append(f"{m.group(1)}_table_{m.group(2)}")

        seen = set()
        ordered: List[str] = []
        for candidate in candidates:
            if candidate not in seen:
                seen.add(candidate)
                ordered.append(candidate)
        return ordered

    def _load_table_from_disk(self, json_path_str: Optional[str]) -> Optional[dict]:
        """Loads a granular table JSON from disk (no DB); None when unavailable."""
        if not json_path_str:
            return None

        table_path = Path(json_path_str)
        if not table_path.is_absolute():
            table_path = settings.PROJECT_ROOT / table_path
        if not table_path.exists():
            return None

        try:
            with open(table_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to read disk table JSON at {table_path}: {e}")
            return None

    def _load_table_previews_batch(
        self,
        items: List[dict],
        max_rows: int = 35
    ) -> Dict[str, dict]:
        """
        Resolves many table-preview candidates with one SQL statement.

        Each item is `{"key": <unique str>, "candidates": [<table_id>, ...]}`
        with candidates in priority order. Returns a dict keyed by `item["key"]`
        holding the raw table dict (`kolom`, `records`, `satuan`, `sumber`,
        `table_title`) for the first candidate that exists in
        `statistical_tables`. Items with no matching candidate are omitted.

        A DB failure logs a warning and yields `{}` so callers fall back to
        `representasi_teks` instead of failing the chat.

        `max_rows` is part of the shared interface; formatting (which applies
        the row cap) stays in `_format_table_preview` so this method returns
        raw table data only.
        """
        if not items:
            return {}

        candidate_ids: List[str] = []
        seen = set()
        for item in items:
            for candidate in item.get("candidates") or []:
                if candidate and candidate not in seen:
                    seen.add(candidate)
                    candidate_ids.append(candidate)
        if not candidate_ids:
            return {}

        rows_by_id: Dict[str, dict] = {}
        try:
            ids = tuple(candidate_ids)
            placeholders = ",".join(["%s"] * len(ids))
            with get_db_cursor() as cur:
                cur.execute(f"""
                    SELECT table_id, kolom, records, satuan, sumber, table_title
                    FROM statistical_tables
                    WHERE table_id IN ({placeholders})
                """, ids)
                for row in cur.fetchall():
                    rows_by_id[row[0]] = {
                        "kolom": row[1],
                        "records": row[2],
                        "satuan": row[3] or "N/A",
                        "sumber": row[4] or "BPS Kabupaten Demak",
                        "table_title": row[5]
                    }
        except Exception as ex:
            logger.warning(f"[RAGFeeder] PostgreSQL table batch lookup error: {ex}")
            return {}

        previews: Dict[str, dict] = {}
        for item in items:
            for candidate in item.get("candidates") or []:
                if candidate in rows_by_id:
                    previews[item.get("key")] = rows_by_id[candidate]
                    break
        return previews

    def _format_table_preview(self, data: Optional[dict], max_rows: int = 35) -> Optional[str]:
        """Formats a raw table dict into the compact Markdown preview for the LLM."""
        if not data:
            return None

        columns = data.get("kolom", [])
        records = data.get("records", [])
        satuan = data.get("satuan", "N/A")
        sumber = data.get("sumber", "BPS Kabupaten Demak")

        if not columns or not records:
            return None

        clean_cols = [c.replace("_", " ") for c in columns]
        lines = [
            f"Satuan: {satuan} | Sumber: {sumber}",
            "| " + " | ".join(clean_cols) + " |",
            "| " + " | ".join(["---"] * len(clean_cols)) + " |"
        ]

        for row in records[:max_rows]:
            row_vals = [str(row.get(col, "")).replace("\n", " ").strip() for col in columns]
            lines.append("| " + " | ".join(row_vals) + " |")

        if len(records) > max_rows:
            lines.append(f"... (dan {len(records) - max_rows} baris lainnya)")

        return "\n".join(lines)

    def _load_granular_table_preview(
        self,
        json_path_str: Optional[str] = None,
        doc_id: Optional[str] = None,
        table_id: Optional[str] = None,
        max_rows: int = 35
    ) -> Optional[str]:
        """
        Reads granular table JSON directly from disk or PostgreSQL statistical_tables,
        and formats it into a readable Markdown table for the LLM.

        Kept as the single-chunk entry point; it reuses the disk loader, the
        batched DB lookup and the shared Markdown formatter.
        """
        data = self._load_table_from_disk(json_path_str)

        # Fallback to PostgreSQL statistical_tables (30,272 tables).
        if not data and (table_id or doc_id or json_path_str):
            candidates = self._build_table_candidates(json_path_str, doc_id, table_id)
            if candidates:
                previews = self._load_table_previews_batch(
                    [{"key": "preview", "candidates": candidates}],
                    max_rows=max_rows
                )
                data = previews.get("preview")

        return self._format_table_preview(data, max_rows)

    def _resolve_publication_links(
        self,
        doc_ids: set[str],
        doc_titles: set[str]
    ) -> Dict[str, str]:
        """
        Resolves `publications.link_publikasi` for the retrieved documents using
        at most two SQL statements on a single connection:

        1. one `publication_id IN (...)` query, keyed by publication_id;
        2. one `title IN (...)` query, keyed by the exact publication title.

        Callers prefer the id entry and fall back to the title entry. The id
        query only runs when doc ids exist, and the title query only runs when
        some titles are still unmatched, so no query is ever issued per title.
        """
        link_map: Dict[str, str] = {}
        if not doc_ids and not doc_titles:
            return link_map

        try:
            with get_db_cursor() as cur:
                # 1. Exact match by publication_id (doc_id).
                if doc_ids:
                    ids = tuple(doc_ids)
                    placeholders = ",".join(["%s"] * len(ids))
                    cur.execute(f"""
                        SELECT publication_id, link_publikasi
                        FROM publications
                        WHERE publication_id IN ({placeholders})
                          AND link_publikasi IS NOT NULL
                          AND link_publikasi <> ''
                    """, ids)
                    for row in cur.fetchall():
                        link_map[row[0]] = row[1]

                # 2. Fallback: match by title (dokumen_sumber) for titles not yet matched.
                missing_titles = [t for t in doc_titles if t not in link_map]
                if missing_titles:
                    titles = tuple(missing_titles)
                    placeholders = ",".join(["%s"] * len(titles))
                    cur.execute(f"""
                        SELECT title, link_publikasi
                        FROM publications
                        WHERE title IN ({placeholders})
                          AND link_publikasi IS NOT NULL
                          AND link_publikasi <> ''
                        ORDER BY title, publication_id
                    """, titles)
                    # Keep the first publication per title (deterministic LIMIT 1).
                    for row in cur.fetchall():
                        link_map.setdefault(row[0], row[1])
        except Exception as e:
            logger.warning(f"[RAGFeeder] Gagal mengambil link_publikasi: {e}")

        return link_map

    @staticmethod
    def _parse_json_list(value: Any) -> List[Any]:
        """Normalizes a JSON/JSONB column (list, tuple, or JSON string) into a list."""
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                return parsed if isinstance(parsed, list) else []
            except json.JSONDecodeError:
                return []
        return []

    def _lookup_authority_rules(
        self,
        query: str,
        tahun: Optional[str] = None,
        daerah: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Looks up active admin authority overrides from `data_authority_rules`.
        Degrades gracefully (returns []) on non-PostgreSQL backends, missing table,
        or any DB failure so public chat never crashes.
        """
        if getattr(settings, "DB_CONNECTION", "").lower() not in ("pgsql", "postgres", "postgresql"):
            logger.debug("[RAGFeeder] Skipping authority rule lookup: DB_CONNECTION is not PostgreSQL.")
            return []

        if not query or not str(query).strip():
            return []

        query_str = str(query).strip()
        query_lower = query_str.lower()
        indicator_key = normalize_indicator_key(query_str)
        target_tahun = str(tahun).strip() if tahun else self._extract_year_from_query(query_str)
        target_kecamatan = (
            normalize_kecamatan(daerah, fallback="Kabupaten Demak")
            if daerah
            else extract_kecamatan(query_str, fallback="Kabupaten Demak")
        )

        try:
            with get_db_cursor() as cur:
                if indicator_key in CANONICAL_INDICATOR_KEYS:
                    cur.execute(
                        """
                        SELECT rule_id, indicator_key, tahun, kecamatan,
                               preferred_doc_id, preferred_doc_title, preferred_table_id,
                               reason, is_active, created_by
                        FROM data_authority_rules
                        WHERE is_active = TRUE
                          AND indicator_key = %s
                        ORDER BY updated_at DESC, created_at DESC;
                        """,
                        (indicator_key,),
                    )
                else:
                    cur.execute(
                        """
                        SELECT rule_id, indicator_key, tahun, kecamatan,
                               preferred_doc_id, preferred_doc_title, preferred_table_id,
                               reason, is_active, created_by
                        FROM data_authority_rules
                        WHERE is_active = TRUE
                        ORDER BY updated_at DESC, created_at DESC;
                        """
                    )
                rows = cur.fetchall()
        except Exception as e:
            logger.debug(f"[RAGFeeder] Authority rule lookup skipped: {e}")
            return []

        matched: List[Tuple[Tuple[int, int, int], Dict[str, Any]]] = []
        for row in rows:
            if not row or len(row) < 9:
                continue
            if not bool(row[8]):
                continue

            pref_doc_id = str(row[4] or "").strip()
            pref_table_id = str(row[6] or "").strip() if row[6] else ""
            if not pref_doc_id and not pref_table_id:
                continue

            r_ind = str(row[1] or "").strip().lower()
            if not r_ind or r_ind == "unknown_indicator":
                continue
            ind_phrase = r_ind.replace("_", " ")
            if r_ind != indicator_key:
                if indicator_key in CANONICAL_INDICATOR_KEYS:
                    continue
                if not (ind_phrase and ind_phrase in query_lower):
                    continue

            r_tahun = str(row[2] or "").strip()
            if r_tahun and target_tahun and r_tahun != target_tahun:
                continue

            r_kec_raw = str(row[3] or "").strip()
            r_kec = normalize_kecamatan(r_kec_raw, fallback="") if r_kec_raw else ""
            if r_kec and r_kec != target_kecamatan:
                continue

            specificity = (
                1 if (r_tahun and target_tahun and r_tahun == target_tahun) else 0,
                1 if (r_kec and r_kec == target_kecamatan) else 0,
                1 if pref_table_id else 0,
            )
            matched.append((
                specificity,
                {
                    "rule_id": row[0],
                    "indicator_key": row[1],
                    "tahun": row[2],
                    "kecamatan": row[3],
                    "preferred_doc_id": pref_doc_id,
                    "preferred_doc_title": row[5],
                    "preferred_table_id": pref_table_id or None,
                    "reason": row[7] or "",
                    "is_active": bool(row[8]),
                    "created_by": row[9] if len(row) > 9 else None,
                },
            ))

        matched.sort(key=lambda item: item[0], reverse=True)
        return [rule for _, rule in matched]

    def _fetch_table_row_by_id(self, cur: Any, table_id: str) -> Optional[Dict[str, Any]]:
        """Fetches and validates a single `statistical_tables` row by `table_id`."""
        cur.execute(
            """
            SELECT table_id, doc_id, doc_title, table_number, table_title,
                   halaman, kecamatan, tahun, satuan, sumber, kolom, records
            FROM statistical_tables
            WHERE table_id = %s
            LIMIT 1;
            """,
            (table_id,),
        )
        rows = cur.fetchall()
        if not rows:
            return None
        row = rows[0]
        if not row or len(row) < 12:
            return None
        kolom = self._parse_json_list(row[10])
        records = self._parse_json_list(row[11])
        if not kolom or not records:
            return None
        return {
            "table_id": row[0],
            "doc_id": row[1],
            "doc_title": row[2],
            "table_number": row[3],
            "table_title": row[4],
            "halaman": row[5],
            "kecamatan": row[6],
            "tahun": row[7],
            "satuan": row[8] or "N/A",
            "sumber": row[9] or "BPS Kabupaten Demak",
            "kolom": kolom,
            "records": records,
        }

    def _load_authoritative_table_row(self, rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Loads a single authoritative table row from `statistical_tables` for a rule
        when retrieval did not include it in top-K. Returns None on missing/deleted
        table, no indicator match for doc-only rules, or DB error.
        """
        pref_table_id = str(rule.get("preferred_table_id") or "").strip()
        pref_doc_id = str(rule.get("preferred_doc_id") or "").strip()
        if not pref_table_id and not pref_doc_id:
            return None

        try:
            with get_db_cursor() as cur:
                if pref_table_id:
                    return self._fetch_table_row_by_id(cur, pref_table_id)

                rule_indicator = str(rule.get("indicator_key") or "").strip().lower()
                if not rule_indicator:
                    return None
                rule_tahun = str(rule.get("tahun") or "").strip()
                ind_phrase = rule_indicator.replace("_", " ").strip()
                phrase_pattern = (
                    re.compile(rf"\b{re.escape(ind_phrase)}\b")
                    if ind_phrase
                    else None
                )

                cur.execute(
                    """
                    SELECT table_id, table_title, tahun, halaman
                    FROM statistical_tables
                    WHERE doc_id = %s
                    ORDER BY halaman ASC, table_id ASC;
                    """,
                    (pref_doc_id,),
                )
                meta_rows = cur.fetchall()
                if not meta_rows:
                    return None

                scored_candidates: List[Tuple[Tuple[int, int], str]] = []
                for mrow in meta_rows:
                    if not mrow or len(mrow) < 4:
                        continue
                    cand_table_id = str(mrow[0] or "").strip()
                    if not cand_table_id:
                        continue
                    table_title = str(mrow[1] or "")
                    row_tahun = str(mrow[2] or "").strip()
                    row_ind = normalize_indicator_key(table_title)

                    ind_score = 0
                    if row_ind == rule_indicator:
                        ind_score = 2
                    elif phrase_pattern is not None:
                        norm_title = re.sub(r"[_\s]+", " ", table_title.lower())
                        if phrase_pattern.search(norm_title):
                            ind_score = 1

                    if ind_score <= 0:
                        continue

                    year_score = 1 if (rule_tahun and row_tahun == rule_tahun) else 0
                    scored_candidates.append(((ind_score, year_score), cand_table_id))

                if not scored_candidates:
                    return None

                scored_candidates.sort(key=lambda item: item[0], reverse=True)
                for _, winning_table_id in scored_candidates:
                    loaded = self._fetch_table_row_by_id(cur, winning_table_id)
                    if loaded is not None:
                        return loaded
                return None
        except Exception as e:
            logger.debug(f"[RAGFeeder] Authoritative table load skipped: {e}")
            return None

    @staticmethod
    def _build_citation_key(dokumen: Any, halaman: Any, judul_tabel: Any) -> str:
        """Builds a consistent citation key across blocks and citations."""
        doc_label = str(dokumen or "").strip() or "Publikasi BPS"
        hal_label = "-" if halaman is None or str(halaman).strip() == "" else str(halaman)
        title_label = str(judul_tabel or "")
        return f"{doc_label}_{hal_label}_{title_label}"

    def _inject_authoritative_blocks(
        self,
        rules: List[Dict[str, Any]],
        enriched_blocks: List[Dict[str, Any]],
        citations: List[Dict[str, Any]],
        seen_citations: set,
        link_map: Dict[str, str],
        max_table_rows: int,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Pins retrieved chunks matching active authority rules to the front of
        `enriched_blocks`, and injects synthetic authoritative blocks from
        `statistical_tables` when the preferred source was absent from top-K.
        """
        if not rules:
            return enriched_blocks, citations

        leadership_blocks = [b for b in enriched_blocks if b.get("chunk_id") == "bps_leadership_profile"]
        retrieval_blocks = [b for b in enriched_blocks if b.get("chunk_id") != "bps_leadership_profile"]

        leadership_citations = [c for c in citations if c.get("tipe") == "profil_pimpinan"]
        retrieval_citations = [c for c in citations if c.get("tipe") != "profil_pimpinan"]

        block_candidates_cache = [
            set(
                self._build_table_candidates(
                    b.get("file_json_tabel"),
                    b.get("doc_id"),
                    b.get("table_id"),
                )
            )
            for b in retrieval_blocks
        ]

        pinned_indices: List[int] = []
        pinned_set: set = set()
        synthetic_blocks: List[Dict[str, Any]] = []
        synthetic_citations: List[Dict[str, Any]] = []
        seen_synthetic_tables: set = set()

        def _pin_indices(indices: List[int], reason_text: str) -> None:
            for idx in indices:
                retrieval_blocks[idx]["is_authoritative"] = True
                if not retrieval_blocks[idx].get("authority_reason"):
                    retrieval_blocks[idx]["authority_reason"] = reason_text
                if idx not in pinned_set:
                    pinned_set.add(idx)
                    pinned_indices.append(idx)

        for rule in rules:
            pref_doc_id = str(rule.get("preferred_doc_id") or "").strip()
            pref_table_id = str(rule.get("preferred_table_id") or "").strip()
            reason = str(rule.get("reason") or "").strip()

            exact_table_matches: List[int] = []
            doc_matches: List[int] = []
            for idx, block in enumerate(retrieval_blocks):
                b_doc_id = str(block.get("doc_id") or "").strip()
                b_table_id = str(block.get("table_id") or "").strip()
                if pref_table_id and (pref_table_id in block_candidates_cache[idx] or b_table_id == pref_table_id):
                    exact_table_matches.append(idx)
                elif pref_doc_id and b_doc_id == pref_doc_id:
                    if not pref_table_id or not b_table_id:
                        doc_matches.append(idx)

            if exact_table_matches:
                _pin_indices(exact_table_matches, reason)
                continue

            if not pref_table_id and doc_matches:
                _pin_indices(doc_matches, reason)
                continue

            # Preferred table (or doc tables when preferred_table_id is omitted) was not retrieved:
            # try loading directly from statistical_tables and injecting a synthetic block.
            table_row = self._load_authoritative_table_row(rule)
            if table_row:
                preview_text = self._format_table_preview(table_row, max_rows=max_table_rows)
                row_table_id = str(table_row.get("table_id") or pref_table_id or "").strip()
                if preview_text and row_table_id not in seen_synthetic_tables:
                    seen_synthetic_tables.add(row_table_id)
                    eff_doc_id = str(table_row.get("doc_id") or pref_doc_id).strip()
                    eff_doc_title = str(
                        table_row.get("doc_title") or rule.get("preferred_doc_title") or "Publikasi BPS"
                    ).strip()
                    eff_halaman = table_row.get("halaman") if table_row.get("halaman") is not None else "-"
                    eff_tahun = str(table_row.get("tahun") or rule.get("tahun") or "-")
                    eff_kecamatan = str(table_row.get("kecamatan") or rule.get("kecamatan") or "Kabupaten Demak")
                    eff_table_title = str(table_row.get("table_title") or "")

                    synthetic_blocks.append({
                        "chunk_id": f"auth_{row_table_id}",
                        "score": 1.0,
                        "doc_id": eff_doc_id,
                        "table_id": row_table_id,
                        "dokumen_sumber": eff_doc_title,
                        "tahun": eff_tahun,
                        "halaman": eff_halaman,
                        "daerah": eff_kecamatan,
                        "kategori": "Data Prioritas Admin BPS",
                        "tipe_konten": "tabel_baris",
                        "judul_tabel": eff_table_title,
                        "representasi_teks": preview_text,
                        "konten_lengkap": preview_text,
                        "file_json_tabel": "",
                        "is_authoritative": True,
                        "authority_reason": reason,
                        "authority_rule_id": rule.get("rule_id"),
                    })

                    cit_key = self._build_citation_key(eff_doc_title, eff_halaman, eff_table_title)
                    if cit_key not in seen_citations:
                        seen_citations.add(cit_key)
                        link = ""
                        if eff_doc_id and eff_doc_id in link_map:
                            link = link_map[eff_doc_id]
                        elif eff_doc_title and eff_doc_title in link_map:
                            link = link_map[eff_doc_title]
                        elif eff_doc_id or eff_doc_title:
                            extra_links = self._resolve_publication_links(
                                {eff_doc_id} if eff_doc_id else set(),
                                {eff_doc_title} if eff_doc_title else set(),
                            )
                            link_map.update(extra_links)
                            link = extra_links.get(eff_doc_id) or extra_links.get(eff_doc_title) or ""

                        synthetic_citations.append({
                            "dokumen": eff_doc_title,
                            "tahun": eff_tahun,
                            "halaman": eff_halaman,
                            "judul_tabel": eff_table_title,
                            "tipe": "tabel_baris",
                            "doc_id": eff_doc_id,
                            "link_publikasi": link,
                            "is_authoritative": True,
                        })
                    continue

            # If statistical_tables had no row (e.g. deleted table or doc-level rule),
            # still pin any chunk matching preferred_doc_id without a conflicting table_id.
            _pin_indices(doc_matches, reason)

        pinned_blocks = [retrieval_blocks[i] for i in pinned_indices]
        unpinned_blocks = [b for i, b in enumerate(retrieval_blocks) if i not in pinned_set]
        ordered_blocks = leadership_blocks + synthetic_blocks + pinned_blocks + unpinned_blocks

        pinned_cit_keys = {
            self._build_citation_key(
                retrieval_blocks[i].get("dokumen_sumber"),
                retrieval_blocks[i].get("halaman"),
                retrieval_blocks[i].get("judul_tabel"),
            )
            for i in pinned_indices
        }
        pinned_citations: List[Dict[str, Any]] = []
        remaining_citations: List[Dict[str, Any]] = []
        for cit in retrieval_citations:
            c_key = self._build_citation_key(
                cit.get("dokumen"),
                cit.get("halaman"),
                cit.get("judul_tabel"),
            )
            if c_key in pinned_cit_keys:
                cit_copy = dict(cit)
                cit_copy["is_authoritative"] = True
                pinned_citations.append(cit_copy)
            else:
                remaining_citations.append(cit)

        ordered_citations = leadership_citations + synthetic_citations + pinned_citations + remaining_citations
        return ordered_blocks, ordered_citations

    def feed_context(
        self,
        query: str,
        daerah: Optional[str] = None,
        tahun: Optional[str] = None,
        kategori: Optional[str] = None,
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Retrieves relevant statistical knowledge and compiles a feedable context package.
        Uses Hybrid Search (Dense pgvector + FTS with RRF) on PostgreSQL,
        with automatic fallback to local vector store.
        """
        top_k = top_k or bot_config.TOP_K_CHUNKS
        threshold = score_threshold if score_threshold is not None else bot_config.SCORE_THRESHOLD

        t_start = time.perf_counter()

        detected_year = tahun or self._extract_year_from_query(query)

        enriched_blocks = []
        citations = []
        seen_citations = set()

        # Step -1: Institutional BPS Profile & Leadership Match
        ql_lower = query.lower().replace("damak", "demak")
        if any(w in ql_lower for w in ['kepala bps', 'pimpinan bps', 'nama kepala', 'ketua bps', 'pejabat bps', 'siapa kepala', 'pemimpin bps']):
            leadership_chunk = {
                "chunk_id": "bps_leadership_profile",
                "score": 1.0,
                "dokumen_sumber": "Profil Pejabat Struktural BPS Kabupaten Demak (Publikasi Resmi BPS 2024-2025)",
                "tahun": "2025",
                "halaman": "Kata Pengantar & Profil Pimpinan",
                "daerah": "Kabupaten Demak",
                "kategori": "Profil Kelembagaan",
                "tipe_konten": "profil_pimpinan",
                "judul_tabel": "Profil Kepala BPS Kabupaten Demak",
                "representasi_teks": "Profil Kepala BPS Kabupaten Demak",
                "konten_lengkap": (
                    "PROFIL RESMI PIMPINAN BADAN PUSAT STATISTIK (BPS) KABUPATEN DEMAK:\n"
                    "1. Kepala BPS Kabupaten Demak saat ini (Tahun 2025 - Sekarang): Bapak Khomarudin, S.ST.\n"
                    "   (Tercatat secara resmi dalam Publikasi 'Kabupaten Demak Dalam Angka 2025' Halaman 9 dan 'Indikator Kesejahteraan Rakyat Kabupaten Demak 2025' Halaman 7).\n"
                    "2. Kepala BPS Kabupaten Demak periode sebelumnya (Tahun 2022 - 2024): Bapak Henri Wagiyanto, S.Pt., M.Ec.Dev., M.A.\n"
                    "   (Tercatat dalam 'Laporan Kinerja BPS Kabupaten Demak 2023' dan 'Indikator Kesejahteraan Rakyat Kabupaten Demak 2023-2024').\n"
                    "3. Kasubbag Umum: Moh Saiful Hidayah Brotowiyono, S.Si., M.M."
                ),
                "file_json_tabel": ""
            }
            enriched_blocks.append(leadership_chunk)
            citations.append({
                "dokumen": "Kabupaten Demak Dalam Angka 2025",
                "dokumen_sumber": "Kabupaten Demak Dalam Angka 2025",
                "tahun": "2025",
                "halaman": "Kata Pengantar (Hal. 9)",
                "judul_tabel": "Profil Kepala BPS Kabupaten Demak",
                "tipe": "profil_pimpinan",
                "tipe_konten": "profil_pimpinan"
            })

        # Step 1: Hybrid Retrieval (PostgreSQL) or Dense Vector Search
        results = []
        t_search_start = time.perf_counter()
        if self.hybrid_retriever is not None:
            results = self.hybrid_retriever.search(
                query=query,
                top_k=top_k,
                daerah=daerah,
                tahun=detected_year,
                kategori=kategori
            )
        else:
            logger.debug(f"[RAGFeeder] Vectorizing query: '{query}'")
            query_vector = self.embedder.generate_embeddings([query])[0]
            try:
                results = self.vector_store.search_with_prefilter(
                    query_embedding=query_vector,
                    daerah=daerah,
                    tahun=detected_year,
                    kategori=kategori,
                    n_results=top_k
                )
            except Exception as exc:
                from config.database import DatabaseUnavailableError, is_db_connection_error
                if is_db_connection_error(exc):
                    raise DatabaseUnavailableError(
                        "Layanan basis data statistik sedang tidak tersedia. Silakan coba beberapa saat lagi."
                    ) from exc
                raise

        search_ms = (time.perf_counter() - t_search_start) * 1000.0
        t_enrich_start = time.perf_counter()

        # Kumpulkan dokumen_sumber (judul) unik dan ambil link_publikasi dari tabel publications
        # Prioritas: 1) exact match publication_id, 2) match by title (dokumen_sumber)
        doc_ids: set = set()
        doc_titles: set = set()
        for res in results:
            meta = res.get("metadata", {})
            doc_id = meta.get("dokumen_id") or res.get("doc_id")
            if doc_id:
                doc_ids.add(doc_id)
            doc_title = meta.get("dokumen_sumber")
            if doc_title:
                doc_titles.add(doc_title)

        # Satu koneksi, maksimal dua statement (IN by id + IN by title) — tanpa N+1.
        link_map = self._resolve_publication_links(doc_ids, doc_titles)

        # Filter by score first (unchanged rules), so previews are only loaded
        # for chunks that actually reach the context.
        kept_results = []
        for res in results:
            score = res.get("score")
            # In PostgreSQL Hybrid Retrieval, score is RRF (Reciprocal Rank Fusion, ~0.005 - 0.033).
            # Only apply cosine threshold (e.g. >= 0.30) if using local vector store fallback.
            if self.hybrid_retriever is not None:
                if score is not None and score < 0.001:
                    continue
            else:
                if score is not None and score < threshold:
                    continue
            kept_results.append(res)

        # Table previews: disk first (cheap, local), then ONE batched DB query
        # for the chunks whose JSON file is missing/unreadable.
        max_table_rows = bot_config.MAX_TABLE_ROWS_IN_CONTEXT
        previews_by_index: Dict[int, Optional[str]] = {}
        batch_items: List[dict] = []
        if bot_config.INCLUDE_FULL_TABLE_JSON:
            for idx, res in enumerate(kept_results):
                meta = res.get("metadata", {})
                if "tabel" not in meta.get("tipe_konten", "teks"):
                    continue

                json_path_str = meta.get("file_json_tabel")
                disk_data = self._load_table_from_disk(json_path_str)
                if disk_data:
                    previews_by_index[idx] = self._format_table_preview(disk_data, max_table_rows)
                    continue

                candidates = self._build_table_candidates(
                    json_path_str,
                    meta.get("dokumen_id") or res.get("doc_id"),
                    meta.get("tabel_id") or res.get("table_id")
                )
                if candidates:
                    batch_items.append({"key": str(idx), "candidates": candidates})

        if batch_items:
            for key, data in self._load_table_previews_batch(
                batch_items, max_rows=max_table_rows
            ).items():
                previews_by_index[int(key)] = self._format_table_preview(data, max_table_rows)

        for idx, res in enumerate(kept_results):
            score = res.get("score")
            meta = res.get("metadata", {})
            tipe_konten = meta.get("tipe_konten", "teks")
            table_json_path = meta.get("file_json_tabel")

            full_content = previews_by_index.get(idx)
            if not full_content:
                full_content = res.get("representasi_teks", "")

            doc_id = meta.get("dokumen_id") or res.get("doc_id")
            table_id = meta.get("tabel_id") or res.get("table_id")
            doc_title = meta.get("dokumen_sumber")
            eff_doc_title = str(doc_title or "").strip() or "Publikasi BPS"
            eff_halaman = meta.get("halaman", "-")
            if eff_halaman is None or str(eff_halaman).strip() == "":
                eff_halaman = "-"
            eff_judul_tabel = meta.get("judul_tabel") or ""

            block_info = {
                "chunk_id": res.get("chunk_id"),
                "score": score,
                "doc_id": doc_id or "",
                "table_id": table_id or "",
                "dokumen_sumber": eff_doc_title,
                "tahun": meta.get("tahun", "-"),
                "halaman": eff_halaman,
                "daerah": meta.get("daerah", "Kabupaten Demak"),
                "kategori": meta.get("kategori", "-"),
                "tipe_konten": tipe_konten,
                "judul_tabel": eff_judul_tabel,
                "representasi_teks": res.get("representasi_teks", ""),
                "konten_lengkap": full_content,
                "file_json_tabel": table_json_path
            }
            enriched_blocks.append(block_info)

            cit_key = self._build_citation_key(eff_doc_title, eff_halaman, eff_judul_tabel)
            if cit_key not in seen_citations:
                seen_citations.add(cit_key)
                # Coba lookup link: prioritas doc_id, lalu title
                link = ""
                if doc_id and doc_id in link_map:
                    link = link_map[doc_id]
                elif doc_title and doc_title in link_map:
                    link = link_map[doc_title]
                citations.append({
                    "dokumen": eff_doc_title,
                    "tahun": meta.get("tahun", "-"),
                    "halaman": eff_halaman,
                    "judul_tabel": eff_judul_tabel,
                    "tipe": tipe_konten,
                    "doc_id": doc_id or "",
                    "link_publikasi": link
                })

        authority_rules = self._lookup_authority_rules(
            query=query,
            tahun=detected_year,
            daerah=daerah,
        )
        if authority_rules:
            enriched_blocks, citations = self._inject_authoritative_blocks(
                rules=authority_rules,
                enriched_blocks=enriched_blocks,
                citations=citations,
                seen_citations=seen_citations,
                link_map=link_map,
                max_table_rows=max_table_rows,
            )

        context_text = format_rag_context(enriched_blocks)
        enrich_ms = (time.perf_counter() - t_enrich_start) * 1000.0
        total_ms = (time.perf_counter() - t_start) * 1000.0
        logger.info(
            f"[RAGFeeder] timings total={total_ms:.1f}ms search={search_ms:.1f}ms "
            f"enrich={enrich_ms:.1f}ms chunks={len(enriched_blocks)}"
        )

        return {
            "context_text": context_text,
            "chunks": enriched_blocks,
            "citations": citations,
            "total_retrieved": len(enriched_blocks),
            "timings": {
                "search_ms": round(search_ms, 2),
                "enrich_ms": round(enrich_ms, 2),
                "total_ms": round(total_ms, 2),
            },
        }
