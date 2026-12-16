"""
Unit tests for non-destructive Audit PostgreSQL schema and AuditStore registry.
Uses mocked DB cursors so tests run deterministically without mutating live PostgreSQL.
"""
from contextlib import contextmanager
from pathlib import Path
import re
import pytest

from modules.audit.audit_store import AuditStore, VALID_FINDING_STATUSES


class FakeAuditCursor:
    """Minimal in-memory fake psycopg2 cursor tailored for AuditStore SQL operations."""

    def __init__(self, state):
        self.state = state
        self._rows = []
        self._idx = 0
        self.rowcount = 0
        self.description = None

    def execute(self, sql, params=None):
        self.state["executed"].append((sql, params))
        norm = " ".join(sql.split()).strip()
        upper = norm.upper()
        self._rows = []
        self._idx = 0
        self.rowcount = 0

        if upper.startswith("CREATE TABLE IF NOT EXISTS") or upper.startswith("CREATE INDEX IF NOT EXISTS"):
            return

        if upper.startswith("INSERT INTO DATA_AUDIT_RUNS"):
            run_id, status, trigger_type = params
            self.state["runs"][run_id] = {
                "run_id": run_id,
                "status": status,
                "trigger_type": trigger_type,
                "total_tables_scanned": 0,
                "total_messages_scanned": 0,
                "total_findings": 0,
                "open_findings": 0,
                "error_message": None,
                "started_at": "2026-12-16T01:00:00Z",
                "finished_at": None,
            }
            self.rowcount = 1
            return

        if upper.startswith("UPDATE DATA_AUDIT_RUNS"):
            status, tables_scanned, msgs_scanned, total_findings, open_findings, error_message, run_id = params
            if run_id in self.state["runs"]:
                self.state["runs"][run_id].update(
                    {
                        "status": status,
                        "total_tables_scanned": tables_scanned,
                        "total_messages_scanned": msgs_scanned,
                        "total_findings": total_findings,
                        "open_findings": open_findings,
                        "error_message": error_message,
                        "finished_at": "2026-12-16T01:01:00Z",
                    }
                )
                self.rowcount = 1
            return

        if "FROM DATA_INCONSISTENCIES" in upper and "WHERE STATUS <> 'OPEN'" in upper:
            self._rows = [
                (
                    r["finding_fingerprint"],
                    r["status"],
                    r["resolution_note"],
                    r["resolved_by"],
                )
                for r in self.state["inconsistencies"].values()
                if r["status"] != "OPEN"
            ]
            return

        if upper.startswith("DELETE FROM DATA_INCONSISTENCIES WHERE STATUS = 'OPEN'"):
            to_del = [fid for fid, r in self.state["inconsistencies"].items() if r["status"] == "OPEN"]
            for fid in to_del:
                del self.state["inconsistencies"][fid]
            self.rowcount = len(to_del)
            return

        if upper.startswith("DELETE FROM DATA_INCONSISTENCIES WHERE FINDING_FINGERPRINT = ANY"):
            fps = set(params[0] or [])
            to_del = [fid for fid, r in self.state["inconsistencies"].items() if r["finding_fingerprint"] in fps]
            for fid in to_del:
                del self.state["inconsistencies"][fid]
            self.rowcount = len(to_del)
            return

        if upper.startswith("INSERT INTO DATA_INCONSISTENCIES"):
            (
                finding_id,
                run_id,
                finding_fingerprint,
                finding_type,
                severity,
                indicator_key,
                tahun,
                kecamatan,
                doc_id_a,
                doc_title_a,
                halaman_a,
                table_id_a,
                table_number_a,
                table_title_a,
                doc_id_b,
                doc_title_b,
                halaman_b,
                table_id_b,
                table_number_b,
                table_title_b,
                row_label,
                col_label,
                value_a,
                value_b,
                diff_display,
                sample_question,
                occurrence_count,
                candidate_doc_ids,
                details,
                status,
                resolution_note,
                resolved_by,
            ) = params
            self.state["inconsistencies"][finding_id] = {
                "finding_id": finding_id,
                "run_id": run_id,
                "finding_fingerprint": finding_fingerprint,
                "finding_type": finding_type,
                "severity": severity,
                "indicator_key": indicator_key,
                "tahun": tahun,
                "kecamatan": kecamatan,
                "doc_id_a": doc_id_a,
                "doc_title_a": doc_title_a,
                "halaman_a": halaman_a,
                "table_id_a": table_id_a,
                "table_number_a": table_number_a,
                "table_title_a": table_title_a,
                "doc_id_b": doc_id_b,
                "doc_title_b": doc_title_b,
                "halaman_b": halaman_b,
                "table_id_b": table_id_b,
                "table_number_b": table_number_b,
                "table_title_b": table_title_b,
                "row_label": row_label,
                "col_label": col_label,
                "value_a": value_a,
                "value_b": value_b,
                "diff_display": diff_display,
                "sample_question": sample_question,
                "occurrence_count": occurrence_count,
                "candidate_doc_ids": candidate_doc_ids,
                "details": details,
                "status": status,
                "resolution_note": resolution_note,
                "resolved_by": resolved_by,
                "created_at": "2026-12-16T01:01:00Z",
                "updated_at": "2026-12-16T01:01:00Z",
            }
            self.rowcount = 1
            return

        if "GROUP BY STATUS" in upper and "FROM DATA_INCONSISTENCIES" in upper:
            counts = {}
            for r in self.state["inconsistencies"].values():
                counts[r["status"]] = counts.get(r["status"], 0) + 1
            self._rows = list(counts.items())
            return

        if "GROUP BY FINDING_TYPE" in upper and "FROM DATA_INCONSISTENCIES" in upper:
            counts = {}
            for r in self.state["inconsistencies"].values():
                key = (r["finding_type"], r["status"])
                counts[key] = counts.get(key, 0) + 1
            self._rows = [(ft, st, cnt) for (ft, st), cnt in counts.items()]
            return

        if "FROM DATA_AUDIT_RUNS" in upper and "ORDER BY STARTED_AT DESC" in upper:
            runs = list(self.state["runs"].values())
            if not runs:
                self._rows = []
            else:
                r = runs[-1]
                self._rows = [
                    (
                        r["run_id"],
                        r["started_at"],
                        r["finished_at"],
                        r["status"],
                        r["trigger_type"],
                        r["total_tables_scanned"],
                        r["total_messages_scanned"],
                        r["total_findings"],
                        r["open_findings"],
                        r["error_message"],
                    )
                ]
            return

        if "SELECT COUNT(*) FROM DATA_AUTHORITY_RULES" in upper:
            active_cnt = sum(1 for r in self.state["authority_rules"].values() if r["is_active"])
            self._rows = [(active_cnt,)]
            return

        if "SELECT COUNT(*) FROM DATA_INCONSISTENCIES" in upper:
            matched = self._filter_inconsistencies(norm, params or [])
            self._rows = [(len(matched),)]
            return

        if "FROM DATA_INCONSISTENCIES" in upper and "WHERE FINDING_ID = %S" in upper:
            fid = params[0]
            r = self.state["inconsistencies"].get(fid)
            if r:
                self._rows = [self._inconsistency_tuple(r)]
            return

        if "FROM DATA_INCONSISTENCIES" in upper:
            matched = self._filter_inconsistencies(norm, params[:-2] if params else [])
            limit, offset = params[-2], params[-1]
            page = matched[offset : offset + limit]
            self._rows = [self._inconsistency_tuple(r) for r in page]
            return

        if upper.startswith("UPDATE DATA_INCONSISTENCIES"):
            status, resolution_note, resolved_by, finding_id = params
            r = self.state["inconsistencies"].get(finding_id)
            if r:
                r["status"] = status
                r["resolution_note"] = resolution_note
                r["resolved_by"] = resolved_by
                r["updated_at"] = "2026-12-16T01:05:00Z"
                self.rowcount = 1
                self._rows = [self._inconsistency_tuple(r)]
            return

        if "FROM DATA_AUTHORITY_RULES" in upper and upper.startswith("SELECT"):
            rules = list(self.state["authority_rules"].values())
            if "WHERE IS_ACTIVE = TRUE" in upper:
                rules = [r for r in rules if r["is_active"]]
            self._rows = [self._rule_tuple(r) for r in rules]
            return

        if upper.startswith("INSERT INTO DATA_AUTHORITY_RULES"):
            (
                rule_id,
                indicator_key,
                tahun,
                kecamatan,
                preferred_doc_id,
                preferred_doc_title,
                preferred_table_id,
                reason,
                is_active,
                created_by,
            ) = params
            # Deactivate or replace matching rule_id
            self.state["authority_rules"][rule_id] = {
                "rule_id": rule_id,
                "indicator_key": indicator_key,
                "tahun": tahun,
                "kecamatan": kecamatan,
                "preferred_doc_id": preferred_doc_id,
                "preferred_doc_title": preferred_doc_title,
                "preferred_table_id": preferred_table_id,
                "reason": reason,
                "is_active": is_active,
                "created_by": created_by,
                "created_at": "2026-12-16T01:05:00Z",
                "updated_at": "2026-12-16T01:05:00Z",
            }
            self.rowcount = 1
            self._rows = [self._rule_tuple(self.state["authority_rules"][rule_id])]
            return

        if upper.startswith("UPDATE DATA_AUTHORITY_RULES SET IS_ACTIVE = FALSE"):
            rule_id = params[0]
            rule = self.state["authority_rules"].get(rule_id)
            if rule and rule["is_active"]:
                rule["is_active"] = False
                self.rowcount = 1
            else:
                self.rowcount = 0
            return

    def _filter_inconsistencies(self, norm_sql, filter_params):
        rows = list(self.state["inconsistencies"].values())
        idx = 0
        if "finding_type = %s" in norm_sql:
            ft = filter_params[idx]
            idx += 1
            rows = [r for r in rows if r["finding_type"] == ft]
        if "status = %s" in norm_sql:
            st = filter_params[idx]
            idx += 1
            rows = [r for r in rows if r["status"] == st]
        if "severity = %s" in norm_sql:
            sev = filter_params[idx]
            idx += 1
            rows = [r for r in rows if r["severity"] == sev]
        if "tahun = %s" in norm_sql:
            th = filter_params[idx]
            idx += 1
            rows = [r for r in rows if r["tahun"] == th]
        if "ILIKE %s" in norm_sql:
            term = filter_params[idx].strip("%").lower()
            rows = [
                r
                for r in rows
                if term in (r.get("indicator_key") or "").lower()
                or term in (r.get("doc_title_a") or "").lower()
                or term in (r.get("doc_title_b") or "").lower()
                or term in (r.get("row_label") or "").lower()
                or term in (r.get("sample_question") or "").lower()
            ]
        return rows

    def _inconsistency_tuple(self, r):
        return (
            r["finding_id"],
            r["run_id"],
            r["finding_fingerprint"],
            r["finding_type"],
            r["severity"],
            r["indicator_key"],
            r["tahun"],
            r["kecamatan"],
            r["doc_id_a"],
            r["doc_title_a"],
            r["halaman_a"],
            r["table_id_a"],
            r["table_number_a"],
            r["table_title_a"],
            r["doc_id_b"],
            r["doc_title_b"],
            r["halaman_b"],
            r["table_id_b"],
            r["table_number_b"],
            r["table_title_b"],
            r["row_label"],
            r["col_label"],
            r["value_a"],
            r["value_b"],
            r["diff_display"],
            r["sample_question"],
            r["occurrence_count"],
            r["candidate_doc_ids"],
            r["details"],
            r["status"],
            r["resolution_note"],
            r["resolved_by"],
            r["created_at"],
            r["updated_at"],
        )

    def _rule_tuple(self, r):
        return (
            r["rule_id"],
            r["indicator_key"],
            r["tahun"],
            r["kecamatan"],
            r["preferred_doc_id"],
            r["preferred_doc_title"],
            r["preferred_table_id"],
            r["reason"],
            r["is_active"],
            r["created_by"],
            r["created_at"],
            r["updated_at"],
        )

    def fetchone(self):
        if self._idx < len(self._rows):
            row = self._rows[self._idx]
            self._idx += 1
            return row
        return None

    def fetchall(self):
        rest = self._rows[self._idx :]
        self._idx = len(self._rows)
        return rest


def _make_fake_db(monkeypatch, initial_state=None):
    state = initial_state or {
        "runs": {},
        "inconsistencies": {},
        "authority_rules": {},
        "executed": [],
    }

    @contextmanager
    def fake_get_db_cursor(database=None, commit=False):
        yield FakeAuditCursor(state)

    monkeypatch.setattr("modules.audit.audit_store.get_db_cursor", fake_get_db_cursor)
    return state


def test_valid_finding_statuses_include_workflow_states():
    assert {
        "OPEN",
        "VERIFIED_REVISION",
        "NEEDS_REUPLOAD",
        "NEEDS_REEXTRACT",
        "RESOLVED",
    } <= VALID_FINDING_STATUSES


def test_postgres_schema_sql_contains_non_destructive_audit_ddl():
    schema_path = Path(__file__).resolve().parent.parent / "modules" / "storage" / "postgres_schema.sql"
    sql = schema_path.read_text(encoding="utf-8")
    upper = sql.upper()

    assert "CREATE TABLE IF NOT EXISTS DATA_AUDIT_RUNS" in upper
    assert "CREATE TABLE IF NOT EXISTS DATA_INCONSISTENCIES" in upper
    assert "CREATE TABLE IF NOT EXISTS DATA_AUTHORITY_RULES" in upper
    assert "CREATE INDEX IF NOT EXISTS" in upper
    assert not re.search(r"\b(DROP|TRUNCATE)\b", upper)


def test_ensure_audit_schema_executes_non_destructive_ddl(monkeypatch):
    state = _make_fake_db(monkeypatch)
    store = AuditStore()
    store.ensure_audit_schema()

    statements = [sql.upper() for sql, _ in state["executed"]]
    create_tables = [s for s in statements if s.startswith("CREATE TABLE IF NOT EXISTS")]
    create_indexes = [s for s in statements if s.startswith("CREATE INDEX IF NOT EXISTS")]

    assert len(statements) == 7
    assert len(create_tables) == 3
    assert len(create_indexes) == 4

    joined = "\n".join(statements)
    assert "CREATE TABLE IF NOT EXISTS DATA_AUDIT_RUNS" in joined
    assert "CREATE TABLE IF NOT EXISTS DATA_INCONSISTENCIES" in joined
    assert "CREATE TABLE IF NOT EXISTS DATA_AUTHORITY_RULES" in joined
    assert "IDX_INCONSISTENCIES_STATUS_TYPE" in joined
    assert "IDX_INCONSISTENCIES_FINGERPRINT" in joined
    assert "IDX_INCONSISTENCIES_INDICATOR_TAHUN" in joined
    assert "IDX_AUTHORITY_ACTIVE_INDICATOR" in joined
    assert "EMBEDDING_CACHE" not in joined
    assert not re.search(r"\b(DROP|TRUNCATE|DELETE\s+FROM)\b", joined)


def test_create_run_and_finish_run(monkeypatch):
    state = _make_fake_db(monkeypatch)
    store = AuditStore()

    run_id = store.create_run(trigger_type="scheduled")
    assert run_id.startswith("run_")
    assert state["runs"][run_id]["status"] == "RUNNING"
    assert state["runs"][run_id]["trigger_type"] == "scheduled"

    store.finish_run(
        run_id,
        status="COMPLETED",
        stats={
            "total_tables_scanned": 42,
            "total_messages_scanned": 120,
            "total_findings": 5,
            "open_findings": 3,
        },
    )
    assert state["runs"][run_id]["status"] == "COMPLETED"
    assert state["runs"][run_id]["total_tables_scanned"] == 42
    assert state["runs"][run_id]["total_messages_scanned"] == 120
    assert state["runs"][run_id]["total_findings"] == 5
    assert state["runs"][run_id]["open_findings"] == 3


def test_replace_run_findings_preserves_resolved_status_by_fingerprint(monkeypatch):
    state = _make_fake_db(
        monkeypatch,
        initial_state={
            "runs": {"run_prev": {"run_id": "run_prev", "status": "COMPLETED"}},
            "inconsistencies": {
                "f_old_tpt": {
                    "finding_id": "f_old_tpt",
                    "run_id": "run_prev",
                    "finding_fingerprint": "fp_tpt_2024",
                    "finding_type": "CROSS_PUBLICATION",
                    "severity": "HIGH",
                    "indicator_key": "tpt",
                    "tahun": "2024",
                    "kecamatan": "Kabupaten Demak",
                    "doc_id_a": "doc_kesra_2024",
                    "doc_title_a": "Kesra 2024",
                    "halaman_a": 58,
                    "table_id_a": "t1",
                    "table_number_a": "4.1",
                    "table_title_a": "TPT",
                    "doc_id_b": "doc_kesra_2025",
                    "doc_title_b": "Kesra 2025",
                    "halaman_b": 61,
                    "table_id_b": "t2",
                    "table_number_b": "4.2",
                    "table_title_b": "TPT",
                    "row_label": "Kabupaten Demak",
                    "col_label": "2024",
                    "value_a": "5,03%",
                    "value_b": "4,75%",
                    "diff_display": "0.28%",
                    "sample_question": None,
                    "occurrence_count": 1,
                    "candidate_doc_ids": [],
                    "details": {},
                    "status": "VERIFIED_REVISION",
                    "resolution_note": "Edisi 2025 adalah angka final",
                    "resolved_by": "admin_bps",
                },
                "f_stale_open": {
                    "finding_id": "f_stale_open",
                    "run_id": "run_prev",
                    "finding_fingerprint": "fp_stale_open",
                    "finding_type": "EMPTY_EXTRACTION",
                    "severity": "MEDIUM",
                    "indicator_key": "penduduk",
                    "tahun": "2024",
                    "kecamatan": "Kabupaten Demak",
                    "doc_id_a": "doc_x",
                    "doc_title_a": "Doc X",
                    "halaman_a": 1,
                    "table_id_a": None,
                    "table_number_a": None,
                    "table_title_a": None,
                    "doc_id_b": None,
                    "doc_title_b": None,
                    "halaman_b": None,
                    "table_id_b": None,
                    "table_number_b": None,
                    "table_title_b": None,
                    "row_label": None,
                    "col_label": None,
                    "value_a": None,
                    "value_b": None,
                    "diff_display": None,
                    "sample_question": None,
                    "occurrence_count": 1,
                    "candidate_doc_ids": [],
                    "details": {},
                    "status": "OPEN",
                    "resolution_note": "",
                    "resolved_by": None,
                },
            },
            "authority_rules": {
                "rule_existing": {
                    "rule_id": "rule_existing",
                    "indicator_key": "tpt",
                    "tahun": "2024",
                    "kecamatan": "Kabupaten Demak",
                    "preferred_doc_id": "doc_kesra_2025",
                    "preferred_doc_title": "Kesra 2025",
                    "preferred_table_id": "t2",
                    "reason": "Revisi resmi",
                    "is_active": True,
                    "created_by": "admin_bps",
                }
            },
            "executed": [],
        },
    )

    store = AuditStore()
    stats = store.replace_run_findings(
        "run_new",
        [
            {
                "finding_fingerprint": "fp_tpt_2024",
                "finding_type": "CROSS_PUBLICATION",
                "severity": "HIGH",
                "indicator_key": "tpt",
                "tahun": "2024",
                "kecamatan": "Kabupaten Demak",
                "doc_id_a": "doc_kesra_2024",
                "doc_title_a": "Kesra 2024",
                "halaman_a": 58,
                "table_id_a": "t1",
                "table_number_a": "4.1",
                "table_title_a": "TPT",
                "doc_id_b": "doc_kesra_2025",
                "doc_title_b": "Kesra 2025",
                "halaman_b": 61,
                "table_id_b": "t2",
                "table_number_b": "4.2",
                "table_title_b": "TPT",
                "row_label": "Kabupaten Demak",
                "col_label": "2024",
                "value_a": "5,03%",
                "value_b": "4,75%",
                "diff_display": "0.28%",
            },
            {
                "finding_fingerprint": "fp_blind_spot_2024",
                "finding_type": "CHAT_BLIND_SPOT",
                "severity": "MEDIUM",
                "indicator_key": "jumlah_penduduk",
                "tahun": "2024",
                "kecamatan": "Kabupaten Demak",
                "sample_question": "Berapa jumlah penduduk Demak 2024?",
                "occurrence_count": 4,
                "candidate_doc_ids": ["doc_dda_2024"],
            },
        ],
    )

    assert stats["total_findings"] == 2
    assert stats["open_findings"] == 1
    assert stats["preserved_findings"] == 1

    by_fp = {r["finding_fingerprint"]: r for r in state["inconsistencies"].values()}
    assert "fp_stale_open" not in by_fp
    assert by_fp["fp_tpt_2024"]["status"] == "VERIFIED_REVISION"
    assert by_fp["fp_tpt_2024"]["resolution_note"] == "Edisi 2025 adalah angka final"
    assert by_fp["fp_tpt_2024"]["resolved_by"] == "admin_bps"
    assert by_fp["fp_tpt_2024"]["run_id"] == "run_new"
    assert by_fp["fp_blind_spot_2024"]["status"] == "OPEN"
    # Authority rules untouched
    assert "rule_existing" in state["authority_rules"]
    assert state["authority_rules"]["rule_existing"]["is_active"] is True


def test_list_get_summary_and_update_finding_status(monkeypatch):
    state = _make_fake_db(monkeypatch)
    store = AuditStore()
    run_id = store.create_run("manual")
    store.replace_run_findings(
        run_id,
        [
            {
                "finding_id": "find_1",
                "finding_fingerprint": "fp_1",
                "finding_type": "CROSS_PUBLICATION",
                "severity": "HIGH",
                "indicator_key": "tpt",
                "tahun": "2024",
                "doc_title_a": "Kesra 2024",
                "doc_title_b": "Kesra 2025",
            },
            {
                "finding_id": "find_2",
                "finding_fingerprint": "fp_2",
                "finding_type": "CHAT_BLIND_SPOT",
                "severity": "MEDIUM",
                "indicator_key": "penduduk",
                "tahun": "2023",
                "sample_question": "Jumlah penduduk 2023?",
            },
        ],
    )
    store.finish_run(
        run_id,
        status="COMPLETED",
        stats={
            "total_tables_scanned": 10,
            "total_messages_scanned": 20,
            "total_findings": 2,
            "open_findings": 2,
        },
    )

    with pytest.raises(ValueError):
        store.update_finding_status("find_1", "INVALID_STATUS", "note", "admin")

    updated = store.update_finding_status("find_1", "RESOLVED", "Sudah dicek", "admin_bps")
    assert updated is not None
    assert updated["status"] == "RESOLVED"
    assert updated["resolution_note"] == "Sudah dicek"

    fetched = store.get_finding("find_1")
    assert fetched is not None
    assert fetched["status"] == "RESOLVED"
    assert store.get_finding("missing_id") is None

    filtered = store.list_findings(finding_type="CHAT_BLIND_SPOT", status="OPEN", tahun="2023", search="penduduk")
    assert filtered["total"] == 1
    assert filtered["items"][0]["finding_id"] == "find_2"

    summary = store.get_summary()
    assert summary["open_total"] == 1
    assert summary["resolved_total"] == 1
    assert summary["latest_run"]["run_id"] == run_id


def test_authority_rules_upsert_list_and_deactivate(monkeypatch):
    _make_fake_db(monkeypatch)
    store = AuditStore()

    created = store.upsert_authority_rule(
        {
            "indicator_key": "tpt",
            "tahun": "2024",
            "kecamatan": "Kabupaten Demak",
            "preferred_doc_id": "doc_kesra_2025",
            "preferred_doc_title": "Kesra 2025",
            "preferred_table_id": "tbl_4_2",
            "reason": "Revisi resmi BPS",
            "created_by": "admin_bps",
        }
    )
    assert created["rule_id"].startswith("rule_")
    assert created["is_active"] is True

    active_rules = store.list_authority_rules(active_only=True)
    assert len(active_rules) == 1
    assert active_rules[0]["preferred_doc_id"] == "doc_kesra_2025"

    assert store.deactivate_authority_rule(created["rule_id"]) is True
    assert store.deactivate_authority_rule(created["rule_id"]) is False
    assert store.list_authority_rules(active_only=True) == []
    assert len(store.list_authority_rules(active_only=False)) == 1


def test_audit_store_edge_cases_and_validation(monkeypatch):
    state = _make_fake_db(monkeypatch)
    store = AuditStore()

    run_id = store.create_run()
    # Duplicate fingerprints in one replace call are deduplicated; empty list clears only OPEN rows
    stats = store.replace_run_findings(
        run_id,
        [
            {
                "finding_fingerprint": "fp_dup",
                "finding_type": "CROSS_PUBLICATION",
                "severity": "HIGH",
                "occurrence_count": 0,
            },
            {"finding_fingerprint": "fp_dup", "finding_type": "CROSS_PUBLICATION", "severity": "LOW"},
        ],
    )
    assert stats == {"total_findings": 1, "open_findings": 1, "preserved_findings": 0}
    saved_row = next(iter(state["inconsistencies"].values()))
    assert saved_row["occurrence_count"] == 0

    empty_stats = store.replace_run_findings(run_id, [])
    assert empty_stats == {"total_findings": 0, "open_findings": 0, "preserved_findings": 0}
    assert state["inconsistencies"] == {}

    store.finish_run(
        run_id,
        status="FAILED",
        stats={"total_tables_scanned": 3},
        error_message="Connection timeout",
    )
    assert state["runs"][run_id]["status"] == "FAILED"
    assert state["runs"][run_id]["error_message"] == "Connection timeout"

    with pytest.raises(ValueError):
        store.upsert_authority_rule({"indicator_key": "", "preferred_doc_id": "doc_1"})
    with pytest.raises(ValueError):
        store.upsert_authority_rule({"indicator_key": "tpt", "preferred_doc_id": ""})


def test_update_finding_with_authority_is_single_transaction_and_rolls_back(monkeypatch):
    import modules.audit.audit_store as audit_store_mod

    state = _make_fake_db(monkeypatch)
    store = AuditStore()
    run_id = store.create_run()
    store.replace_run_findings(
        run_id,
        [
            {
                "finding_id": "fnd_atomic_1",
                "finding_fingerprint": "fp_atomic_1",
                "finding_type": "CROSS_PUBLICATION",
                "severity": "HIGH",
                "indicator_key": "jumlah penduduk",
                "tahun": "2025",
            }
        ],
    )

    tx_opens = 0
    tx_commits = 0
    fail_on_rule_insert = False

    @contextmanager
    def transactional_fake_cursor(database=None, commit=False):
        nonlocal tx_opens, tx_commits
        tx_opens += 1
        inconsistencies_backup = {k: dict(v) for k, v in state["inconsistencies"].items()}
        rules_backup = {k: dict(v) for k, v in state["authority_rules"].items()}
        cur = FakeAuditCursor(state)
        orig_execute = cur.execute

        def guarded_execute(sql, params=None):
            if fail_on_rule_insert and "INSERT INTO DATA_AUTHORITY_RULES" in " ".join(sql.split()).upper():
                raise RuntimeError("Simulated DB constraint error on authority rule")
            return orig_execute(sql, params)

        cur.execute = guarded_execute
        try:
            yield cur
            if commit:
                tx_commits += 1
        except Exception:
            state["inconsistencies"] = inconsistencies_backup
            state["authority_rules"] = rules_backup
            raise

    monkeypatch.setattr(audit_store_mod, "get_db_cursor", transactional_fake_cursor)

    # 1. Failure during authority rule insert must roll back finding status update
    fail_on_rule_insert = True
    with pytest.raises(RuntimeError, match="Simulated DB constraint error"):
        store.update_finding_with_authority(
            finding_id="fnd_atomic_1",
            status="VERIFIED_REVISION",
            resolution_note="Should roll back",
            resolved_by="admin_bps",
            authority_rule={
                "rule_id": "rule_det_1",
                "indicator_key": "jumlah penduduk",
                "tahun": "2025",
                "kecamatan": "Kabupaten Demak",
                "preferred_doc_id": "doc_b",
            },
        )
    assert tx_opens == 1
    assert tx_commits == 0
    assert state["inconsistencies"]["fnd_atomic_1"]["status"] == "OPEN"
    assert state["authority_rules"] == {}

    # 2. Success executes both UPDATE and UPSERT inside 1 transaction and updates same rule_id on retry
    fail_on_rule_insert = False
    res_a = store.update_finding_with_authority(
        finding_id="fnd_atomic_1",
        status="VERIFIED_REVISION",
        resolution_note="Side A first",
        resolved_by="admin_bps",
        authority_rule={
            "rule_id": "rule_det_1",
            "indicator_key": "jumlah penduduk",
            "tahun": "2025",
            "kecamatan": "Kabupaten Demak",
            "preferred_doc_id": "doc_a",
        },
    )
    assert tx_opens == 2
    assert tx_commits == 1
    assert res_a["finding"]["status"] == "VERIFIED_REVISION"
    assert res_a["authority_rule"]["preferred_doc_id"] == "doc_a"

    res_b = store.update_finding_with_authority(
        finding_id="fnd_atomic_1",
        status="VERIFIED_REVISION",
        resolution_note="Switch to Side B",
        resolved_by="admin_bps",
        authority_rule={
            "rule_id": "rule_det_1",
            "indicator_key": "jumlah penduduk",
            "tahun": "2025",
            "kecamatan": "Kabupaten Demak",
            "preferred_doc_id": "doc_b",
        },
    )
    assert tx_opens == 3
    assert tx_commits == 2
    assert res_b["authority_rule"]["preferred_doc_id"] == "doc_b"
    assert len(state["authority_rules"]) == 1


def test_ensure_schema_once_runs_lazily_resets_on_failure_and_skips_non_postgres(monkeypatch):
    import modules.audit.audit_store as audit_store_mod

    state = _make_fake_db(monkeypatch)
    monkeypatch.setattr(AuditStore, "_schema_ensured", False)
    monkeypatch.setattr(audit_store_mod.settings, "DB_CONNECTION", "pgsql", raising=False)

    ensure_calls = []
    orig_ensure = AuditStore.ensure_audit_schema

    def counting_ensure(self):
        ensure_calls.append(True)
        return orig_ensure(self)

    monkeypatch.setattr(AuditStore, "ensure_audit_schema", counting_ensure)

    store = AuditStore()
    store.get_summary()
    store.list_findings()
    store.get_finding("missing")
    store.list_authority_rules()
    assert len(ensure_calls) == 1
    assert AuditStore._schema_ensured is True

    # Failure during _ensure_schema_once leaves _schema_ensured=False so next call retries
    monkeypatch.setattr(AuditStore, "_schema_ensured", False)
    ensure_calls.clear()
    should_fail = True

    def flaky_ensure(self):
        ensure_calls.append(True)
        if should_fail:
            raise RuntimeError("PostgreSQL booting")
        return orig_ensure(self)

    monkeypatch.setattr(AuditStore, "ensure_audit_schema", flaky_ensure)
    with pytest.raises(RuntimeError, match="PostgreSQL booting"):
        store.get_summary()
    assert AuditStore._schema_ensured is False
    assert len(ensure_calls) == 1

    should_fail = False
    store.get_summary()
    assert AuditStore._schema_ensured is True
    assert len(ensure_calls) == 2

    # Non-PostgreSQL DB_CONNECTION skips DDL entirely
    monkeypatch.setattr(AuditStore, "_schema_ensured", False)
    monkeypatch.setattr(audit_store_mod.settings, "DB_CONNECTION", "sqlite", raising=False)
    ensure_calls.clear()
    store.get_summary()
    assert len(ensure_calls) == 0
    assert AuditStore._schema_ensured is False
