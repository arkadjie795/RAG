"""
Non-destructive PostgreSQL persistence layer for Data Consistency & Blind Spot Audits.
"""
import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.database import get_db_cursor
from config.settings import settings


VALID_FINDING_STATUSES = frozenset({
    "OPEN",
    "VERIFIED_REVISION",
    "NEEDS_REUPLOAD",
    "NEEDS_REEXTRACT",
    "RESOLVED",
})

_SCHEMA_SQL_PATH = Path(__file__).resolve().parent.parent / "storage" / "postgres_schema.sql"
_AUDIT_SCHEMA_MARKER = "-- === AUDIT & CONSISTENCY MONITORING SCHEMA ==="


def _load_audit_ddl_statements() -> List[str]:
    """Reads non-destructive audit DDL statements from postgres_schema.sql."""
    sql_text = _SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    if _AUDIT_SCHEMA_MARKER not in sql_text:
        raise RuntimeError(f"Audit schema marker '{_AUDIT_SCHEMA_MARKER}' not found in {_SCHEMA_SQL_PATH}")

    audit_section = sql_text.split(_AUDIT_SCHEMA_MARKER, 1)[1]
    statements: List[str] = []
    for raw_chunk in audit_section.split(";"):
        lines = [line for line in raw_chunk.splitlines() if not line.strip().startswith("--")]
        stmt = "\n".join(lines).strip()
        if stmt:
            statements.append(stmt + ";")
    return statements

_FINDING_COLUMNS = (
    "finding_id, run_id, finding_fingerprint, finding_type, severity, "
    "indicator_key, tahun, kecamatan, "
    "doc_id_a, doc_title_a, halaman_a, table_id_a, table_number_a, table_title_a, "
    "doc_id_b, doc_title_b, halaman_b, table_id_b, table_number_b, table_title_b, "
    "row_label, col_label, value_a, value_b, diff_display, sample_question, "
    "occurrence_count, candidate_doc_ids, details, status, resolution_note, "
    "resolved_by, created_at, updated_at"
)

_RULE_COLUMNS = (
    "rule_id, indicator_key, tahun, kecamatan, preferred_doc_id, "
    "preferred_doc_title, preferred_table_id, reason, is_active, "
    "created_by, created_at, updated_at"
)


def _serialize_ts(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _parse_json_field(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (list, dict)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default
    return default


def _row_to_finding(row: tuple) -> Dict[str, Any]:
    return {
        "finding_id": row[0],
        "run_id": row[1],
        "finding_fingerprint": row[2],
        "finding_type": row[3],
        "severity": row[4],
        "indicator_key": row[5],
        "tahun": row[6],
        "kecamatan": row[7],
        "doc_id_a": row[8],
        "doc_title_a": row[9],
        "halaman_a": row[10],
        "table_id_a": row[11],
        "table_number_a": row[12],
        "table_title_a": row[13],
        "doc_id_b": row[14],
        "doc_title_b": row[15],
        "halaman_b": row[16],
        "table_id_b": row[17],
        "table_number_b": row[18],
        "table_title_b": row[19],
        "row_label": row[20],
        "col_label": row[21],
        "value_a": row[22],
        "value_b": row[23],
        "diff_display": row[24],
        "sample_question": row[25],
        "occurrence_count": row[26] if row[26] is not None else 1,
        "candidate_doc_ids": _parse_json_field(row[27], []),
        "details": _parse_json_field(row[28], {}),
        "status": row[29] or "OPEN",
        "resolution_note": row[30] or "",
        "resolved_by": row[31],
        "created_at": _serialize_ts(row[32]),
        "updated_at": _serialize_ts(row[33]),
    }


def _row_to_rule(row: tuple) -> Dict[str, Any]:
    return {
        "rule_id": row[0],
        "indicator_key": row[1],
        "tahun": row[2],
        "kecamatan": row[3],
        "preferred_doc_id": row[4],
        "preferred_doc_title": row[5],
        "preferred_table_id": row[6],
        "reason": row[7] or "",
        "is_active": bool(row[8]),
        "created_by": row[9],
        "created_at": _serialize_ts(row[10]),
        "updated_at": _serialize_ts(row[11]),
    }


class AuditStore:
    """Manages audit runs, inconsistency findings, and chatbot authority rules in PostgreSQL."""

    _schema_lock = threading.Lock()
    _schema_ensured = False

    def ensure_audit_schema(self) -> None:
        """Non-destructively creates audit tables and indexes from postgres_schema.sql."""
        statements = _load_audit_ddl_statements()
        with get_db_cursor(commit=True) as cur:
            for stmt in statements:
                cur.execute(stmt)
        AuditStore._schema_ensured = True

    def _ensure_schema_once(self) -> None:
        """Lazily creates audit tables once per process when PostgreSQL is configured."""
        if getattr(settings, "DB_CONNECTION", "").lower() not in ("pgsql", "postgres", "postgresql"):
            return
        if AuditStore._schema_ensured:
            return
        with AuditStore._schema_lock:
            if AuditStore._schema_ensured:
                return
            try:
                self.ensure_audit_schema()
            except Exception:
                AuditStore._schema_ensured = False
                raise

    def create_run(self, trigger_type: str = "manual") -> str:
        """Creates a new audit run record in RUNNING state and returns its run_id."""
        self._ensure_schema_once()
        run_id = f"run_{uuid.uuid4().hex[:12]}"
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO data_audit_runs (run_id, status, trigger_type)
                VALUES (%s, %s, %s);
                """,
                (run_id, "RUNNING", trigger_type or "manual"),
            )
        return run_id

    def finish_run(
        self,
        run_id: str,
        status: str,
        stats: Dict[str, int],
        error_message: Optional[str] = None,
    ) -> None:
        """Marks an audit run as COMPLETED or FAILED with scan statistics."""
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """
                UPDATE data_audit_runs
                SET finished_at = NOW(),
                    status = %s,
                    total_tables_scanned = %s,
                    total_messages_scanned = %s,
                    total_findings = %s,
                    open_findings = %s,
                    error_message = %s
                WHERE run_id = %s;
                """,
                (
                    status,
                    int(stats.get("total_tables_scanned", 0)),
                    int(stats.get("total_messages_scanned", 0)),
                    int(stats.get("total_findings", 0)),
                    int(stats.get("open_findings", 0)),
                    error_message,
                    run_id,
                ),
            )

    def replace_run_findings(
        self,
        run_id: str,
        findings: List[Dict[str, Any]],
    ) -> Dict[str, int]:
        """
        Replaces snapshot rows in data_inconsistencies while carrying forward any
        existing non-OPEN triage state keyed by finding_fingerprint. Never modifies
        data_authority_rules or core RAG tables.
        """
        deduped: List[Dict[str, Any]] = []
        seen_fps = set()
        for item in findings:
            fp = str(item.get("finding_fingerprint") or "").strip()
            if not fp or fp in seen_fps:
                continue
            seen_fps.add(fp)
            deduped.append(item)

        fingerprints = [str(f["finding_fingerprint"]) for f in deduped]
        open_count = 0
        preserved_count = 0

        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """
                SELECT finding_fingerprint, status, resolution_note, resolved_by
                FROM data_inconsistencies
                WHERE status <> 'OPEN'
                ORDER BY updated_at DESC;
                """
            )
            prior_triage: Dict[str, Dict[str, Any]] = {}
            for fp, status_val, note_val, resolved_by_val in cur.fetchall():
                if fp and fp not in prior_triage and status_val in VALID_FINDING_STATUSES:
                    prior_triage[fp] = {
                        "status": status_val,
                        "resolution_note": note_val or "",
                        "resolved_by": resolved_by_val,
                    }

            cur.execute("DELETE FROM data_inconsistencies WHERE status = 'OPEN';")
            if fingerprints:
                cur.execute(
                    "DELETE FROM data_inconsistencies WHERE finding_fingerprint = ANY(%s);",
                    (fingerprints,),
                )

            for item in deduped:
                fp = str(item["finding_fingerprint"])
                finding_id = str(item.get("finding_id") or f"fnd_{uuid.uuid4().hex[:12]}")
                triage = prior_triage.get(fp)
                if triage:
                    status_val = triage["status"]
                    note_val = triage["resolution_note"]
                    resolved_by_val = triage["resolved_by"]
                    preserved_count += 1
                else:
                    requested_status = str(item.get("status") or "OPEN")
                    status_val = requested_status if requested_status in VALID_FINDING_STATUSES else "OPEN"
                    note_val = str(item.get("resolution_note") or "")
                    resolved_by_val = item.get("resolved_by")

                if status_val == "OPEN":
                    open_count += 1

                cur.execute(
                    """
                    INSERT INTO data_inconsistencies (
                        finding_id, run_id, finding_fingerprint, finding_type, severity,
                        indicator_key, tahun, kecamatan,
                        doc_id_a, doc_title_a, halaman_a, table_id_a, table_number_a, table_title_a,
                        doc_id_b, doc_title_b, halaman_b, table_id_b, table_number_b, table_title_b,
                        row_label, col_label, value_a, value_b, diff_display, sample_question,
                        occurrence_count, candidate_doc_ids, details,
                        status, resolution_note, resolved_by
                    ) VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s,
                        %s, %s::jsonb, %s::jsonb,
                        %s, %s, %s
                    );
                    """,
                    (
                        finding_id,
                        run_id,
                        fp,
                        str(item.get("finding_type") or "CROSS_PUBLICATION"),
                        str(item.get("severity") or "MEDIUM"),
                        item.get("indicator_key"),
                        item.get("tahun"),
                        item.get("kecamatan"),
                        item.get("doc_id_a"),
                        item.get("doc_title_a"),
                        item.get("halaman_a"),
                        item.get("table_id_a"),
                        item.get("table_number_a"),
                        item.get("table_title_a"),
                        item.get("doc_id_b"),
                        item.get("doc_title_b"),
                        item.get("halaman_b"),
                        item.get("table_id_b"),
                        item.get("table_number_b"),
                        item.get("table_title_b"),
                        item.get("row_label"),
                        item.get("col_label"),
                        item.get("value_a"),
                        item.get("value_b"),
                        item.get("diff_display"),
                        item.get("sample_question"),
                        1 if item.get("occurrence_count") is None else int(item["occurrence_count"]),
                        json.dumps(item.get("candidate_doc_ids") or [], ensure_ascii=False),
                        json.dumps(item.get("details") or {}, ensure_ascii=False),
                        status_val,
                        note_val,
                        resolved_by_val,
                    ),
                )

        return {
            "total_findings": len(deduped),
            "open_findings": open_count,
            "preserved_findings": preserved_count,
        }

    def get_summary(self) -> Dict[str, Any]:
        """Returns aggregated audit KPI counts, breakdown by type/status, and latest run info."""
        self._ensure_schema_once()
        by_status: Dict[str, int] = {}
        by_type: Dict[str, int] = {}
        open_by_type: Dict[str, int] = {}
        active_rules_count = 0
        latest_run: Optional[Dict[str, Any]] = None

        with get_db_cursor() as cur:
            cur.execute("SELECT status, COUNT(*) FROM data_inconsistencies GROUP BY status;")
            for st, cnt in cur.fetchall():
                by_status[str(st)] = int(cnt)

            cur.execute(
                "SELECT finding_type, status, COUNT(*) FROM data_inconsistencies GROUP BY finding_type, status;"
            )
            for ft, st, cnt in cur.fetchall():
                ft_key = str(ft)
                cnt_int = int(cnt)
                by_type[ft_key] = by_type.get(ft_key, 0) + cnt_int
                if st == "OPEN":
                    open_by_type[ft_key] = open_by_type.get(ft_key, 0) + cnt_int

            cur.execute("SELECT COUNT(*) FROM data_authority_rules WHERE is_active = TRUE;")
            row = cur.fetchone()
            if row:
                active_rules_count = int(row[0] or 0)

            cur.execute(
                """
                SELECT run_id, started_at, finished_at, status, trigger_type,
                       total_tables_scanned, total_messages_scanned,
                       total_findings, open_findings, error_message
                FROM data_audit_runs
                ORDER BY started_at DESC
                LIMIT 1;
                """
            )
            run_row = cur.fetchone()
            if run_row:
                latest_run = {
                    "run_id": run_row[0],
                    "started_at": _serialize_ts(run_row[1]),
                    "finished_at": _serialize_ts(run_row[2]),
                    "status": run_row[3],
                    "trigger_type": run_row[4],
                    "total_tables_scanned": int(run_row[5] or 0),
                    "total_messages_scanned": int(run_row[6] or 0),
                    "total_findings": int(run_row[7] or 0),
                    "open_findings": int(run_row[8] or 0),
                    "error_message": run_row[9],
                }

        open_total = by_status.get("OPEN", 0)
        resolved_total = by_status.get("RESOLVED", 0) + by_status.get("VERIFIED_REVISION", 0)
        total_findings = sum(by_status.values())

        return {
            "total_findings": total_findings,
            "open_total": open_total,
            "resolved_total": resolved_total,
            "by_status": by_status,
            "by_type": by_type,
            "open_by_type": open_by_type,
            "active_authority_rules": active_rules_count,
            "latest_run": latest_run,
        }

    def list_findings(
        self,
        finding_type: Optional[str] = None,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        tahun: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """Lists paginated audit findings filtered by type, status, severity, year, or search text."""
        self._ensure_schema_once()
        safe_limit = max(1, min(int(limit), 200))
        safe_offset = max(0, int(offset))

        clauses: List[str] = []
        params: List[Any] = []

        if finding_type:
            clauses.append("finding_type = %s")
            params.append(finding_type)
        if status:
            clauses.append("status = %s")
            params.append(status)
        if severity:
            clauses.append("severity = %s")
            params.append(severity)
        if tahun:
            clauses.append("tahun = %s")
            params.append(tahun)
        if search and search.strip():
            like_term = f"%{search.strip()}%"
            clauses.append(
                "(indicator_key ILIKE %s OR doc_title_a ILIKE %s OR doc_title_b ILIKE %s "
                "OR table_title_a ILIKE %s OR table_title_b ILIKE %s "
                "OR row_label ILIKE %s OR sample_question ILIKE %s)"
            )
            params.extend([like_term] * 7)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM data_inconsistencies {where_sql};", tuple(params))
            count_row = cur.fetchone()
            total = int(count_row[0] or 0) if count_row else 0

            cur.execute(
                f"""
                SELECT {_FINDING_COLUMNS}
                FROM data_inconsistencies
                {where_sql}
                ORDER BY CASE WHEN status = 'OPEN' THEN 0 ELSE 1 END,
                         occurrence_count DESC,
                         updated_at DESC
                LIMIT %s OFFSET %s;
                """,
                tuple(params + [safe_limit, safe_offset]),
            )
            items = [_row_to_finding(r) for r in cur.fetchall()]

        return {
            "items": items,
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
        }

    def get_finding(self, finding_id: str) -> Optional[Dict[str, Any]]:
        """Fetches a single audit finding by finding_id, or None if missing."""
        self._ensure_schema_once()
        with get_db_cursor() as cur:
            cur.execute(
                f"SELECT {_FINDING_COLUMNS} FROM data_inconsistencies WHERE finding_id = %s;",
                (finding_id,),
            )
            row = cur.fetchone()
            return _row_to_finding(row) if row else None

    @staticmethod
    def _validate_status(status: str) -> None:
        if status not in VALID_FINDING_STATUSES:
            raise ValueError(
                f"Invalid finding status '{status}'. Must be one of: {sorted(VALID_FINDING_STATUSES)}"
            )

    @staticmethod
    def _validate_authority_rule(rule: Dict[str, Any]) -> Dict[str, Any]:
        indicator_key = str(rule.get("indicator_key") or "").strip()
        preferred_doc_id = str(rule.get("preferred_doc_id") or "").strip()
        if not indicator_key or not preferred_doc_id:
            raise ValueError("indicator_key and preferred_doc_id are required")
        return {
            "rule_id": str(rule.get("rule_id") or f"rule_{uuid.uuid4().hex[:12]}"),
            "indicator_key": indicator_key,
            "tahun": rule.get("tahun"),
            "kecamatan": str(rule.get("kecamatan") or "Kabupaten Demak"),
            "preferred_doc_id": preferred_doc_id,
            "preferred_doc_title": rule.get("preferred_doc_title"),
            "preferred_table_id": rule.get("preferred_table_id"),
            "reason": str(rule.get("reason") or ""),
            "is_active": bool(rule.get("is_active", True)),
            "created_by": rule.get("created_by"),
        }

    def _update_finding_status_on_cursor(
        self,
        cur,
        finding_id: str,
        status: str,
        resolution_note: str,
        resolved_by: str,
    ) -> Optional[Dict[str, Any]]:
        cur.execute(
            f"""
            UPDATE data_inconsistencies
            SET status = %s,
                resolution_note = %s,
                resolved_by = %s,
                updated_at = NOW()
            WHERE finding_id = %s
            RETURNING {_FINDING_COLUMNS};
            """,
            (status, resolution_note or "", resolved_by, finding_id),
        )
        row = cur.fetchone()
        return _row_to_finding(row) if row else None

    def _upsert_authority_rule_on_cursor(
        self,
        cur,
        normalized_rule: Dict[str, Any],
    ) -> Dict[str, Any]:
        cur.execute(
            f"""
            INSERT INTO data_authority_rules (
                rule_id, indicator_key, tahun, kecamatan,
                preferred_doc_id, preferred_doc_title, preferred_table_id,
                reason, is_active, created_by
            ) VALUES (
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s
            )
            ON CONFLICT (rule_id) DO UPDATE SET
                indicator_key = EXCLUDED.indicator_key,
                tahun = EXCLUDED.tahun,
                kecamatan = EXCLUDED.kecamatan,
                preferred_doc_id = EXCLUDED.preferred_doc_id,
                preferred_doc_title = EXCLUDED.preferred_doc_title,
                preferred_table_id = EXCLUDED.preferred_table_id,
                reason = EXCLUDED.reason,
                is_active = EXCLUDED.is_active,
                created_by = COALESCE(EXCLUDED.created_by, data_authority_rules.created_by),
                updated_at = NOW()
            RETURNING {_RULE_COLUMNS};
            """,
            (
                normalized_rule["rule_id"],
                normalized_rule["indicator_key"],
                normalized_rule["tahun"],
                normalized_rule["kecamatan"],
                normalized_rule["preferred_doc_id"],
                normalized_rule["preferred_doc_title"],
                normalized_rule["preferred_table_id"],
                normalized_rule["reason"],
                normalized_rule["is_active"],
                normalized_rule["created_by"],
            ),
        )
        row = cur.fetchone()
        return _row_to_rule(row)

    def update_finding_status(
        self,
        finding_id: str,
        status: str,
        resolution_note: str,
        resolved_by: str,
    ) -> Optional[Dict[str, Any]]:
        """Updates a finding's triage status and resolution note after validating status."""
        self._validate_status(status)
        with get_db_cursor(commit=True) as cur:
            return self._update_finding_status_on_cursor(
                cur,
                finding_id=finding_id,
                status=status,
                resolution_note=resolution_note,
                resolved_by=resolved_by,
            )

    def upsert_authority_rule(self, rule: Dict[str, Any]) -> Dict[str, Any]:
        """Creates or updates an authoritative source rule for the public RAG chatbot."""
        normalized_rule = self._validate_authority_rule(rule)
        with get_db_cursor(commit=True) as cur:
            return self._upsert_authority_rule_on_cursor(cur, normalized_rule)

    def update_finding_with_authority(
        self,
        finding_id: str,
        status: str,
        resolution_note: str,
        resolved_by: str,
        authority_rule: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Atomically updates a finding's status and optionally upserts an authority rule in one transaction."""
        self._validate_status(status)
        normalized_rule = self._validate_authority_rule(authority_rule) if authority_rule is not None else None

        with get_db_cursor(commit=True) as cur:
            updated_finding = self._update_finding_status_on_cursor(
                cur,
                finding_id=finding_id,
                status=status,
                resolution_note=resolution_note,
                resolved_by=resolved_by,
            )
            if not updated_finding:
                return {"finding": None, "authority_rule": None}

            upserted_rule = (
                self._upsert_authority_rule_on_cursor(cur, normalized_rule)
                if normalized_rule is not None
                else None
            )
            return {
                "finding": updated_finding,
                "authority_rule": upserted_rule,
            }

    def list_authority_rules(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """Lists admin-configured chatbot authority rules."""
        self._ensure_schema_once()
        where_sql = "WHERE is_active = TRUE" if active_only else ""
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                SELECT {_RULE_COLUMNS}
                FROM data_authority_rules
                {where_sql}
                ORDER BY updated_at DESC, created_at DESC;
                """
            )
            return [_row_to_rule(r) for r in cur.fetchall()]

    def deactivate_authority_rule(self, rule_id: str) -> bool:
        """Soft-deactivates an authority rule without deleting historical audit metadata."""
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """
                UPDATE data_authority_rules
                SET is_active = FALSE,
                    updated_at = NOW()
                WHERE rule_id = %s AND is_active = TRUE;
                """,
                (rule_id,),
            )
            return cur.rowcount > 0
