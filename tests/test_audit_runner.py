"""
Unit tests for AuditRunner orchestrator and thread-safe AuditJobState.
Uses in-memory fake DB cursors/stores so tests run deterministically without live PostgreSQL.
"""
from contextlib import contextmanager
import json
import threading
import pytest

from modules.audit import (
    AuditAlreadyRunningError,
    AuditJobState,
    AuditRunner,
    audit_job_state,
)


class FakeRunnerCursor:
    """Minimal fake psycopg2 cursor serving publications, statistical_tables, and chat_messages."""

    def __init__(self, publications, tables, messages):
        self.publications = publications
        self.tables = tables
        self.messages = messages
        self.executed = []
        self._rows = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        upper = " ".join(sql.split()).upper()
        if "FROM PUBLICATIONS" in upper:
            self._rows = [
                (
                    p.get("publication_id"),
                    p.get("title"),
                    p.get("release_date"),
                    p.get("category"),
                    p.get("extraction_status"),
                    p.get("total_tables_extracted"),
                )
                for p in self.publications
            ]
        elif "FROM STATISTICAL_TABLES" in upper:
            self._rows = [
                (
                    t.get("table_id"),
                    t.get("doc_id"),
                    t.get("doc_title"),
                    t.get("table_number"),
                    t.get("table_title"),
                    t.get("halaman"),
                    t.get("kecamatan"),
                    t.get("tahun"),
                    t.get("satuan"),
                    t.get("sumber"),
                    t.get("catatan"),
                    json.dumps(t.get("kolom") or []),
                    json.dumps(t.get("records") or []),
                    t.get("source_type") or "pdf_extraction",
                    t.get("menu_name"),
                    t.get("submenu_name"),
                    t.get("subsubmenu_name"),
                )
                for t in self.tables
            ]
        elif "FROM CHAT_MESSAGES" in upper:
            self._rows = [
                (
                    m.get("message_id"),
                    m.get("session_id"),
                    m.get("role"),
                    m.get("content"),
                    m.get("created_at"),
                )
                for m in self.messages
            ]
        else:
            self._rows = []

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


class RecordingAuditStore:
    """In-memory stub implementing the AuditStore contract."""

    def __init__(self, fail_on_replace=False):
        self.schema_ensured = False
        self.created_runs = []
        self.replaced_calls = []
        self.finished_runs = []
        self.fail_on_replace = fail_on_replace

    def ensure_audit_schema(self):
        self.schema_ensured = True

    def create_run(self, trigger_type="manual"):
        run_id = f"run_test_{len(self.created_runs) + 1}"
        self.created_runs.append({"run_id": run_id, "trigger_type": trigger_type})
        return run_id

    def replace_run_findings(self, run_id, findings):
        if self.fail_on_replace:
            raise RuntimeError("Simulated persistence failure")
        self.replaced_calls.append({"run_id": run_id, "findings": list(findings)})
        return {
            "total_findings": len(findings),
            "open_findings": len(findings),
            "preserved_findings": 0,
        }

    def finish_run(self, run_id, status, stats, error_message=None):
        self.finished_runs.append(
            {
                "run_id": run_id,
                "status": status,
                "stats": dict(stats),
                "error_message": error_message,
            }
        )


def _sample_dataset():
    publications = [
        {
            "publication_id": "pub_empty_2024",
            "title": "Statistik Daerah Kabupaten Demak 2024",
            "release_date": "2024-11-01",
            "category": "Umum",
            "extraction_status": "PROCESSED",
            "total_tables_extracted": 0,
        },
        {
            "publication_id": "pub_dda_2024",
            "title": "Kabupaten Demak Dalam Angka 2024",
            "release_date": "2024-02-28",
            "category": "Statistik Daerah",
            "extraction_status": "PROCESSED",
            "total_tables_extracted": 2,
        },
    ]
    tables = [
        # Cross-publication conflict pair on TPT 2024
        {
            "table_id": "tbl_tpt_a",
            "doc_id": "doc_a",
            "doc_title": "Statistik Kesejahteraan Rakyat Kabupaten Demak 2024",
            "table_number": "4.1",
            "table_title": "Tabel 4.1 Tingkat Pengangguran Terbuka (TPT) Kabupaten Demak",
            "halaman": 58,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "sumber": "BPS",
            "catatan": "",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "4,75%"}],
            "source_type": "pdf_extraction",
        },
        {
            "table_id": "tbl_tpt_b",
            "doc_id": "doc_b",
            "doc_title": "Kabupaten Demak Dalam Angka 2024",
            "table_number": "3.2",
            "table_title": "Tabel 3.2 Tingkat Pengangguran Terbuka Kabupaten Demak",
            "halaman": 112,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Persen",
            "sumber": "BPS",
            "catatan": "",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "5.12"}],
            "source_type": "pdf_extraction",
        },
        # PDF vs API conflict pair on IPM 2024 + merged column anomaly
        {
            "table_id": "tbl_ipm_pdf",
            "doc_id": "pub_dda_2024",
            "doc_title": "Kabupaten Demak Dalam Angka 2024",
            "table_number": "5.1",
            "table_title": "Tabel 5.1 Indeks Pembangunan Manusia (IPM) Kabupaten Demak",
            "halaman": 80,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Indeks",
            "sumber": "BPS",
            "catatan": "",
            "kolom": ["Wilayah", "2024"],
            "records": [
                {"Wilayah": "Kabupaten Demak", "2024": "73,10"},
                {"Wilayah": "Catatan Multi", "2024": "18 18 0 0"},
            ],
            "source_type": "pdf_extraction",
        },
        {
            "table_id": "tbl_ipm_api",
            "doc_id": "bps_api_ipm",
            "doc_title": "Web API BPS - IPM",
            "table_number": "",
            "table_title": "Indeks Pembangunan Manusia Kabupaten Demak",
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Indeks",
            "sumber": "Web API BPS",
            "catatan": "",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "74.05"}],
            "source_type": "bps_api_statictable",
            "menu_name": "Sosial",
            "submenu_name": "IPM",
        },
    ]
    messages = [
        {
            "message_id": 1,
            "session_id": "sess_1",
            "role": "user",
            "content": "Berapa jumlah penduduk Kabupaten Demak tahun 2024?",
            "created_at": "2026-12-16T00:10:00Z",
        },
        {
            "message_id": 2,
            "session_id": "sess_1",
            "role": "assistant",
            "content": "Maaf, data jumlah penduduk tahun 2024 tidak tersedia dalam konteks saat ini.",
            "created_at": "2026-12-16T00:10:05Z",
        },
    ]
    return publications, tables, messages


def test_runner_persists_all_four_detector_outputs(monkeypatch):
    publications, tables, messages = _sample_dataset()
    fake_cur = FakeRunnerCursor(publications, tables, messages)

    @contextmanager
    def fake_get_db_cursor(database=None, commit=False):
        yield fake_cur

    monkeypatch.setattr("modules.audit.runner.get_db_cursor", fake_get_db_cursor)

    store = RecordingAuditStore()
    job_state = AuditJobState()
    runner = AuditRunner(store=store, job_state=job_state)

    result = runner.run_full_audit(trigger_type="manual")

    assert store.schema_ensured is True
    assert len(store.created_runs) == 1
    assert store.created_runs[0]["trigger_type"] == "manual"
    assert len(store.replaced_calls) == 1
    persisted = store.replaced_calls[0]["findings"]
    finding_types = {f["finding_type"] for f in persisted}
    assert finding_types == {
        "CROSS_PUBLICATION",
        "PDF_VS_API",
        "EXTRACTION_ANOMALY",
        "CHAT_BLIND_SPOT",
    }

    assert len(store.finished_runs) == 1
    finished = store.finished_runs[0]
    assert finished["status"] == "COMPLETED"
    assert finished["error_message"] is None
    assert finished["stats"]["total_tables_scanned"] == len(tables)
    assert finished["stats"]["total_messages_scanned"] == len(messages)
    assert finished["stats"]["total_findings"] == len(persisted)

    assert result["status"] == "COMPLETED"
    assert result["run_id"] == finished["run_id"]
    assert result["total_findings"] == len(persisted)

    snap = job_state.to_dict()
    assert snap["status"] == "COMPLETED"
    assert snap["run_id"] == finished["run_id"]
    assert snap["progress_pct"] == 100
    assert snap["total_tables_scanned"] == len(tables)
    assert snap["total_messages_scanned"] == len(messages)
    assert snap["total_findings"] == len(persisted)
    assert snap["error_message"] is None
    assert snap["started_at"] is not None
    assert snap["finished_at"] is not None


def test_runner_filters_watermark_garbage_pdf_tables_while_keeping_api_tables(monkeypatch):
    publications, tables, messages = _sample_dataset()
    tables.append(
        {
            "table_id": "tbl_watermark_garbage",
            "doc_id": "pub_dda_2024",
            "doc_title": "Kabupaten Demak Dalam Angka 2024",
            "table_number": "9.9",
            "table_title": "Tabel 9.9 Air Bersih",
            "halaman": 99,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "",
            "sumber": "BPS",
            "catatan": "",
            "kolom": ["d i", "o g"],
            "records": [{"d i": "s p b", "o g": ". b a"}],
            "source_type": "pdf_extraction",
        }
    )
    fake_cur = FakeRunnerCursor(publications, tables, messages)

    @contextmanager
    def fake_get_db_cursor(database=None, commit=False):
        yield fake_cur

    monkeypatch.setattr("modules.audit.runner.get_db_cursor", fake_get_db_cursor)

    store = RecordingAuditStore()
    job_state = AuditJobState()
    runner = AuditRunner(store=store, job_state=job_state)
    result = runner.run_full_audit()

    # Watermark table was filtered out; the 4 valid tables remain
    assert result["total_tables_scanned"] == 4
    sql_text = " ".join(sql for sql, _ in fake_cur.executed)
    assert "bps_api_statictable" in sql_text
    assert "table_title" in sql_text


def test_runner_deduplicates_findings_by_fingerprint(monkeypatch):
    publications, tables, messages = _sample_dataset()
    fake_cur = FakeRunnerCursor(publications, tables, messages)

    @contextmanager
    def fake_get_db_cursor(database=None, commit=False):
        yield fake_cur

    monkeypatch.setattr("modules.audit.runner.get_db_cursor", fake_get_db_cursor)

    duplicate_finding = {
        "finding_fingerprint": "fp_shared_dup",
        "finding_type": "CROSS_PUBLICATION",
        "severity": "HIGH",
        "indicator_key": "tpt",
    }
    monkeypatch.setattr(
        "modules.audit.runner.detect_cross_publication_conflicts",
        lambda _t: [dict(duplicate_finding), dict(duplicate_finding)],
    )
    monkeypatch.setattr("modules.audit.runner.detect_pdf_vs_api_conflicts", lambda _t: [])
    monkeypatch.setattr("modules.audit.runner.detect_extraction_anomalies", lambda _t, _p: [])
    monkeypatch.setattr("modules.audit.runner.detect_chat_blind_spots", lambda _m, _p, _t: [])

    store = RecordingAuditStore()
    job_state = AuditJobState()
    runner = AuditRunner(store=store, job_state=job_state)
    result = runner.run_full_audit()

    assert result["total_findings"] == 1
    assert len(store.replaced_calls[0]["findings"]) == 1


def test_runner_rejects_concurrent_audit_run():
    audit_job_state.reset()
    try:
        with audit_job_state.lock:
            audit_job_state.status = "RUNNING"

        runner = AuditRunner(store=RecordingAuditStore(), job_state=audit_job_state)
        with pytest.raises(AuditAlreadyRunningError):
            runner.run_full_audit()
    finally:
        audit_job_state.reset()


def test_runner_concurrency_guard_blocks_parallel_threads(monkeypatch):
    publications, tables, messages = _sample_dataset()
    fake_cur = FakeRunnerCursor(publications, tables, messages)

    entered_detectors = threading.Event()
    allow_finish = threading.Event()

    @contextmanager
    def fake_get_db_cursor(database=None, commit=False):
        yield fake_cur

    def slow_cross_detector(tbls):
        entered_detectors.set()
        allow_finish.wait(timeout=5)
        return []

    monkeypatch.setattr("modules.audit.runner.get_db_cursor", fake_get_db_cursor)
    monkeypatch.setattr("modules.audit.runner.detect_cross_publication_conflicts", slow_cross_detector)
    monkeypatch.setattr("modules.audit.runner.detect_pdf_vs_api_conflicts", lambda _t: [])
    monkeypatch.setattr("modules.audit.runner.detect_extraction_anomalies", lambda _t, _p: [])
    monkeypatch.setattr("modules.audit.runner.detect_chat_blind_spots", lambda _m, _p, _t: [])

    store = RecordingAuditStore()
    job_state = AuditJobState()
    runner = AuditRunner(store=store, job_state=job_state)

    results = []

    def first_worker():
        results.append(runner.run_full_audit())

    t1 = threading.Thread(target=first_worker)
    t1.start()
    assert entered_detectors.wait(timeout=3)

    with pytest.raises(AuditAlreadyRunningError):
        runner.run_full_audit()

    allow_finish.set()
    t1.join(timeout=5)
    assert len(results) == 1
    assert job_state.to_dict()["status"] == "COMPLETED"


def test_runner_transitions_to_failed_on_exception_and_marks_run_failed(monkeypatch):
    publications, tables, messages = _sample_dataset()
    fake_cur = FakeRunnerCursor(publications, tables, messages)

    @contextmanager
    def fake_get_db_cursor(database=None, commit=False):
        yield fake_cur

    monkeypatch.setattr("modules.audit.runner.get_db_cursor", fake_get_db_cursor)

    store = RecordingAuditStore(fail_on_replace=True)
    job_state = AuditJobState()
    runner = AuditRunner(store=store, job_state=job_state)

    with pytest.raises(RuntimeError, match="Simulated persistence failure"):
        runner.run_full_audit(trigger_type="scheduled")

    snap = job_state.to_dict()
    assert snap["status"] == "FAILED"
    assert "Simulated persistence failure" in (snap["error_message"] or "")
    assert snap["finished_at"] is not None

    assert len(store.finished_runs) == 1
    assert store.finished_runs[0]["status"] == "FAILED"
    assert "Simulated persistence failure" in (store.finished_runs[0]["error_message"] or "")

    # Ensure a failed run does not leave the runner permanently locked
    store.fail_on_replace = False
    recovery = runner.run_full_audit(trigger_type="manual")
    assert recovery["status"] == "COMPLETED"
    assert job_state.to_dict()["status"] == "COMPLETED"


def test_audit_job_state_to_dict_has_expected_keys():
    state = AuditJobState()
    snap = state.to_dict()
    expected_keys = {
        "status",
        "run_id",
        "progress_pct",
        "current_phase",
        "total_tables_scanned",
        "total_messages_scanned",
        "total_findings",
        "error_message",
        "started_at",
        "finished_at",
    }
    assert expected_keys.issubset(snap.keys())
    assert snap["status"] == "IDLE"
    assert snap["progress_pct"] == 0


def test_runner_survives_missing_chat_messages_table_and_runs_detectors_1_to_3(monkeypatch):
    publications, tables, _ = _sample_dataset()

    class MissingChatTableCursor(FakeRunnerCursor):
        def execute(self, sql, params=None):
            if "FROM CHAT_MESSAGES" in " ".join(sql.split()).upper():
                raise RuntimeError('relation "chat_messages" does not exist')
            return super().execute(sql, params)

    fake_cur = MissingChatTableCursor(publications, tables, [])

    @contextmanager
    def fake_get_db_cursor(database=None, commit=False):
        yield fake_cur

    monkeypatch.setattr("modules.audit.runner.get_db_cursor", fake_get_db_cursor)

    store = RecordingAuditStore()
    job_state = AuditJobState()
    runner = AuditRunner(store=store, job_state=job_state)
    result = runner.run_full_audit(trigger_type="manual")

    assert result["status"] == "COMPLETED"
    assert result["total_tables_scanned"] == len(tables)
    assert result["total_messages_scanned"] == 0
    persisted_types = {f["finding_type"] for f in store.replaced_calls[0]["findings"]}
    assert persisted_types == {
        "CROSS_PUBLICATION",
        "PDF_VS_API",
        "EXTRACTION_ANOMALY",
    }
