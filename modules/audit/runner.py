"""
Audit Runner orchestrator and thread-safe snapshot job state for Data Consistency Audits.
Loads publications, valid statistical tables (PDF & Web API), and recent chat turns,
executes all 4 deterministic detectors, deduplicates findings, and persists snapshot runs.
"""
from datetime import datetime, timezone
import json
import math
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from config.database import get_db_cursor
from modules.audit.audit_store import AuditStore
from modules.audit.detectors import (
    API_SOURCE_TYPES,
    _NIL_CELL_MARKERS,
    _iter_record_cells,
    detect_chat_blind_spots,
    detect_cross_publication_conflicts,
    detect_extraction_anomalies,
    detect_pdf_vs_api_conflicts,
)

_WATERMARK_TOKENS = frozenset({
    "d i", "o g", "s p b", ". b a", "k k", "a m e", ". o", "g .",
})
_NUMERIC_TOKEN_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)*%?$")
_PLACEHOLDER_COL_RE = re.compile(r"^kolom\s*\d+$", re.IGNORECASE)
_TOC_DOTS_RE = re.compile(r"\.{3,}")


class AuditAlreadyRunningError(RuntimeError):
    """Raised when an audit run is triggered while another audit run is already in progress."""


class AuditJobState:
    """Thread-safe singleton tracking background/manual audit execution status."""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.status: str = "IDLE"
        self.run_id: Optional[str] = None
        self.progress_pct: int = 0
        self.current_phase: str = "Siap dijalankan"
        self.total_tables_scanned: int = 0
        self.total_messages_scanned: int = 0
        self.total_findings: int = 0
        self.error_message: Optional[str] = None
        self.started_at: Optional[str] = None
        self.finished_at: Optional[str] = None

    def reset(self) -> None:
        """Resets job state back to IDLE."""
        with self.lock:
            self.status = "IDLE"
            self.run_id = None
            self.progress_pct = 0
            self.current_phase = "Siap dijalankan"
            self.total_tables_scanned = 0
            self.total_messages_scanned = 0
            self.total_findings = 0
            self.error_message = None
            self.started_at = None
            self.finished_at = None

    def try_start(self) -> bool:
        """Atomically transitions IDLE/COMPLETED/FAILED -> RUNNING; returns False if already RUNNING."""
        with self.lock:
            if self.status == "RUNNING":
                return False
            self.status = "RUNNING"
            self.run_id = None
            self.progress_pct = 5
            self.current_phase = "Memulai audit konsistensi data..."
            self.total_tables_scanned = 0
            self.total_messages_scanned = 0
            self.total_findings = 0
            self.error_message = None
            self.started_at = datetime.now(timezone.utc).isoformat()
            self.finished_at = None
            return True

    def set_run_id(self, run_id: str) -> None:
        """Records the PostgreSQL run_id for the active run."""
        with self.lock:
            self.run_id = run_id

    def update(
        self,
        phase: str,
        progress_pct: int,
        total_tables_scanned: Optional[int] = None,
        total_messages_scanned: Optional[int] = None,
        total_findings: Optional[int] = None,
    ) -> None:
        """Updates current progress and scan telemetry under the state lock."""
        with self.lock:
            self.current_phase = phase
            self.progress_pct = max(0, min(100, int(progress_pct)))
            if total_tables_scanned is not None:
                self.total_tables_scanned = int(total_tables_scanned)
            if total_messages_scanned is not None:
                self.total_messages_scanned = int(total_messages_scanned)
            if total_findings is not None:
                self.total_findings = int(total_findings)

    def finish(
        self,
        success: bool = True,
        total_findings: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> None:
        """Marks the audit job as COMPLETED or FAILED."""
        with self.lock:
            self.status = "COMPLETED" if success else "FAILED"
            self.finished_at = datetime.now(timezone.utc).isoformat()
            if total_findings is not None:
                self.total_findings = int(total_findings)
            if success:
                self.progress_pct = 100
                self.current_phase = "Audit selesai"
                self.error_message = None
            else:
                self.current_phase = f"Audit gagal: {error_message}" if error_message else "Audit gagal"
                self.error_message = error_message

    def to_dict(self) -> Dict[str, Any]:
        """Returns a JSON-serializable snapshot of the current audit job state."""
        with self.lock:
            return {
                "status": self.status,
                "run_id": self.run_id,
                "progress_pct": self.progress_pct,
                "current_phase": self.current_phase,
                "total_tables_scanned": self.total_tables_scanned,
                "total_messages_scanned": self.total_messages_scanned,
                "total_findings": self.total_findings,
                "error_message": self.error_message,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
            }


audit_job_state = AuditJobState()


def _parse_json_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        try:
            parsed = json.loads(stripped)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def _is_real_statistical_number(val: Any) -> bool:
    if val is None or isinstance(val, bool):
        return False
    if isinstance(val, int):
        return True
    if isinstance(val, float):
        return not (math.isnan(val) or math.isinf(val))
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return False
        if _NUMERIC_TOKEN_RE.match(s):
            return True
        parts = s.split()
        if len(parts) >= 2 and all(_NUMERIC_TOKEN_RE.match(p) or p.lower() in _NIL_CELL_MARKERS for p in parts):
            return any(_NUMERIC_TOKEN_RE.match(p) for p in parts)
    return False


def _is_watermark_garbage_table(cols: List[Any], records: List[Any]) -> bool:
    """Detects BPS diagonal watermark fragment tables or short non-numeric garbage tables."""
    cells = list(_iter_record_cells(records))
    if not cols and not cells:
        return False

    for val in list(cols) + cells:
        if val is None:
            continue
        norm = re.sub(r"\s+", " ", str(val).strip().lower())
        if norm in _WATERMARK_TOKENS:
            return True

    if any(_is_real_statistical_number(cell) for cell in cells):
        return False

    total_tokens = 0
    short_non_numeric = 0
    inspect_values = [
        c for c in cols
        if c is not None and not _PLACEHOLDER_COL_RE.match(str(c).strip())
    ] + cells

    for val in inspect_values:
        if val is None or isinstance(val, bool):
            continue
        for tok in str(val).strip().split():
            if not tok or tok.lower() in _NIL_CELL_MARKERS:
                continue
            total_tokens += 1
            if not _NUMERIC_TOKEN_RE.match(tok) and 1 <= len(tok) <= 2:
                short_non_numeric += 1

    return total_tokens > 0 and (short_non_numeric / total_tokens) >= 0.60


def _is_valid_pdf_table_payload(cols: List[Any], records: List[Any]) -> bool:
    """Filters out TOC leader-dot tables and diagonal watermark garbage from PDF extractions."""
    if cols:
        cols_str = " ".join(str(c) for c in cols).lower()
        if "daftar_tabel" in cols_str:
            return False
    if records and _TOC_DOTS_RE.search(json.dumps(records, ensure_ascii=False)):
        return False
    if _is_watermark_garbage_table(cols, records):
        return False
    return True


def _valid_pdf_table_sql(alias: str = "st") -> str:
    """SQL predicate mirroring data_viewer._valid_table_sql for PDF-extracted statistical tables."""
    prefix = f"{alias.strip().rstrip('.')}." if alias and alias.strip() else ""
    col = f"{prefix}table_title"
    return (
        f"({col} IS NOT NULL "
        f"AND LENGTH(TRIM({col})) >= 5 "
        f"AND TRIM({col}) !~ '^[a-z]' "
        f"AND TRIM({col}) !~ '[\\-\\,\\/]$' "
        f"AND TRIM({col}) !~* '\\y(yaitu|sebagai|adalah|bahwa|sehingga|namun|dengan|untuk|yang)\\s*$' "
        f"AND {col} !~* '\\y(adalah|merupakan|yaitu|diartikan|didefinisikan)\\y' "
        f"AND {col} !~ '\\.{{3,}}' "
        f"AND TRIM({col}) !~* '^(assalamu|bupati|halaman|daftar|bab\\s+[ivxlcdm]+|kata\\s+pengantar|puji\\s+syukur|issn|undang-undang|gambar\\s+\\d+|tim\\s+penyusun|berakhlak)' "
        f"AND TRIM({col}) !~* '^\\d+\\.\\d+\\.?\\s*(latar|maksud|tujuan|metodologi|ruang\\s+lingkup|sistematika|kesimpulan|saran)' "
        f"AND {col} !~* '(badan pusat statistik|sistematika penulisan|tim penyusun|berakhlak)' "
        f"AND TRIM({col}) !~* '^tabel\\s+statistik$' "
        f"AND (TRIM({col}) ~* '^(tabel|table)\\s+\\d' "
        f"OR (TRIM({col}) ~* '^(jumlah|luas|banyaknya|persentase|produksi|populasi|rata-rata|distribusi|indikator|perkembangan|proyeksi)\\s+' "
        f"AND {col} !~* '[a-zA-Z]\\.\\s+[a-zA-Z]')))"
    )


class AuditRunner:
    """Orchestrates full-snapshot data consistency and blind-spot audit runs."""

    def __init__(
        self,
        store: Optional[AuditStore] = None,
        job_state: Optional[AuditJobState] = None,
        max_chat_messages: int = 2000,
    ) -> None:
        self.store = store or AuditStore()
        self.job_state = job_state or audit_job_state
        self.max_chat_messages = max(1, int(max_chat_messages))

    def _load_publications(self, cur) -> List[Dict[str, Any]]:
        cur.execute(
            """
            SELECT publication_id, title, release_date, category,
                   extraction_status, total_tables_extracted
            FROM publications
            ORDER BY created_at DESC;
            """
        )
        return [
            {
                "publication_id": row[0],
                "title": row[1],
                "release_date": row[2],
                "category": row[3],
                "extraction_status": row[4],
                "total_tables_extracted": row[5],
            }
            for row in cur.fetchall()
        ]

    def _load_statistical_tables(self, cur) -> List[Dict[str, Any]]:
        api_types_sql = ", ".join(f"'{src}'" for src in sorted(API_SOURCE_TYPES))
        cur.execute(
            f"""
            SELECT st.table_id, st.doc_id,
                   COALESCE(NULLIF(st.doc_title, ''), p.title, st.doc_id) AS doc_title,
                   COALESCE(st.table_number, '') AS table_number,
                   st.table_title, st.halaman, st.kecamatan, st.tahun,
                   st.satuan, st.sumber, st.catatan, st.kolom, st.records,
                   COALESCE(st.source_type, 'pdf_extraction') AS source_type,
                   st.menu_name, st.submenu_name, st.subsubmenu_name
            FROM statistical_tables st
            LEFT JOIN publications p ON st.doc_id = p.publication_id
            WHERE (
                (COALESCE(st.source_type, 'pdf_extraction') IN ({api_types_sql})
                 AND st.table_title IS NOT NULL
                 AND LENGTH(TRIM(st.table_title)) >= 3)
                OR
                (COALESCE(st.source_type, 'pdf_extraction') NOT IN ({api_types_sql})
                 AND {_valid_pdf_table_sql('st')})
            )
            ORDER BY st.created_at DESC, st.table_id ASC;
            """
        )
        tables: List[Dict[str, Any]] = []
        for row in cur.fetchall():
            source_type = str(row[13] or "pdf_extraction").strip().lower()
            kolom = _parse_json_list(row[11])
            records = _parse_json_list(row[12])
            if source_type not in API_SOURCE_TYPES and not _is_valid_pdf_table_payload(kolom, records):
                continue
            tables.append(
                {
                    "table_id": row[0],
                    "doc_id": row[1],
                    "doc_title": row[2],
                    "table_number": row[3] or "",
                    "table_title": row[4],
                    "halaman": row[5],
                    "kecamatan": row[6],
                    "tahun": row[7],
                    "satuan": row[8],
                    "sumber": row[9],
                    "catatan": row[10],
                    "kolom": kolom,
                    "records": records,
                    "source_type": source_type,
                    "menu_name": row[14],
                    "submenu_name": row[15],
                    "subsubmenu_name": row[16],
                }
            )
        return tables

    def _load_chat_messages(self, cur) -> List[Dict[str, Any]]:
        try:
            cur.execute(
                """
                SELECT message_id, session_id, role, content, created_at
                FROM (
                    SELECT message_id, session_id, role, content, created_at
                    FROM chat_messages
                    ORDER BY created_at DESC, message_id DESC
                    LIMIT %s
                ) recent_msgs
                ORDER BY session_id ASC, created_at ASC, message_id ASC;
                """,
                (self.max_chat_messages,),
            )
            return [
                {
                    "message_id": row[0],
                    "session_id": row[1],
                    "role": row[2],
                    "content": row[3],
                    "created_at": row[4],
                }
                for row in cur.fetchall()
            ]
        except Exception as exc:
            logger.warning(
                f"[AuditRunner] Skipping chat_messages scan (blind-spot detector uses 0 messages): {exc}"
            )
            return []

    def _load_inputs(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            publications = self._load_publications(cur)
            tables = self._load_statistical_tables(cur)
            messages = self._load_chat_messages(cur)
        return publications, tables, messages

    def run_full_audit(self, trigger_type: str = "manual") -> Dict[str, Any]:
        """
        Executes a full consistency & blind-spot audit snapshot.
        Raises AuditAlreadyRunningError if another run is currently active.
        """
        if not self.job_state.try_start():
            raise AuditAlreadyRunningError(
                "Audit konsistensi data sedang berjalan. Tunggu hingga proses selesai."
            )

        run_id: Optional[str] = None
        tables_count = 0
        messages_count = 0

        try:
            self.job_state.update("Memastikan skema audit PostgreSQL...", progress_pct=10)
            self.store.ensure_audit_schema()

            run_id = self.store.create_run(trigger_type=trigger_type)
            self.job_state.set_run_id(run_id)

            self.job_state.update("Memuat publikasi, tabel statistik, dan riwayat chat...", progress_pct=25)
            publications, tables, messages = self._load_inputs()
            tables_count = len(tables)
            messages_count = len(messages)

            self.job_state.update(
                "Mendeteksi konflik lintas publikasi...",
                progress_pct=40,
                total_tables_scanned=tables_count,
                total_messages_scanned=messages_count,
            )
            cross_findings = detect_cross_publication_conflicts(tables)

            self.job_state.update("Mendeteksi konflik PDF vs Web API BPS...", progress_pct=55)
            pdf_api_findings = detect_pdf_vs_api_conflicts(tables)

            self.job_state.update("Mendeteksi anomali ekstraksi PDF...", progress_pct=70)
            extraction_findings = detect_extraction_anomalies(tables, publications)

            self.job_state.update("Mendeteksi blind-spot percakapan chatbot...", progress_pct=85)
            blind_spot_findings = detect_chat_blind_spots(messages, publications, tables)

            deduped_findings: List[Dict[str, Any]] = []
            seen_fps = set()
            for finding in cross_findings + pdf_api_findings + extraction_findings + blind_spot_findings:
                fp = str(finding.get("finding_fingerprint") or "").strip()
                if not fp or fp in seen_fps:
                    continue
                seen_fps.add(fp)
                deduped_findings.append(finding)

            self.job_state.update(
                "Menyimpan snapshot temuan ke PostgreSQL...",
                progress_pct=92,
                total_findings=len(deduped_findings),
            )
            persist_stats = self.store.replace_run_findings(run_id, deduped_findings)

            stats = {
                "total_tables_scanned": tables_count,
                "total_messages_scanned": messages_count,
                "total_findings": int(persist_stats.get("total_findings", len(deduped_findings))),
                "open_findings": int(persist_stats.get("open_findings", len(deduped_findings))),
                "preserved_findings": int(persist_stats.get("preserved_findings", 0)),
            }
            self.store.finish_run(run_id, "COMPLETED", stats)
            self.job_state.finish(success=True, total_findings=stats["total_findings"])

            return {
                "run_id": run_id,
                "status": "COMPLETED",
                "trigger_type": trigger_type,
                **stats,
                "by_type": {
                    "CROSS_PUBLICATION": len(cross_findings),
                    "PDF_VS_API": len(pdf_api_findings),
                    "EXTRACTION_ANOMALY": len(extraction_findings),
                    "CHAT_BLIND_SPOT": len(blind_spot_findings),
                },
            }
        except Exception as exc:
            logger.error(f"[AuditRunner] Full audit run failed (run_id={run_id}): {exc}")
            if run_id is not None:
                try:
                    self.store.finish_run(
                        run_id,
                        "FAILED",
                        {
                            "total_tables_scanned": tables_count,
                            "total_messages_scanned": messages_count,
                            "total_findings": 0,
                            "open_findings": 0,
                        },
                        error_message=str(exc),
                    )
                except Exception as finish_exc:
                    logger.warning(f"[AuditRunner] Failed to mark run {run_id} as FAILED: {finish_exc}")
            self.job_state.finish(success=False, error_message=str(exc))
            raise
