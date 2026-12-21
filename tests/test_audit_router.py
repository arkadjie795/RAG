"""
Unit tests for Task 6: Audit FastAPI Router (/api/audit/*) & CORS configuration.
Uses monkeypatched AuditStore, AuditRunner, and in-memory state so tests run deterministically
without requiring a live PostgreSQL instance.
"""
from contextlib import contextmanager
import threading
from fastapi.testclient import TestClient

from chatbot.api import app
from modules.audit.audit_store import AuditStore
from modules.audit.runner import AuditAlreadyRunningError, audit_job_state

client = TestClient(app)
ADMIN_HEADERS = {"Authorization": "Bearer dev_token_bps_3321"}


@contextmanager
def _preserve_audit_job_state():
    with audit_job_state.lock:
        snapshot = {
            "status": audit_job_state.status,
            "run_id": audit_job_state.run_id,
            "progress_pct": audit_job_state.progress_pct,
            "current_phase": audit_job_state.current_phase,
            "total_tables_scanned": audit_job_state.total_tables_scanned,
            "total_messages_scanned": audit_job_state.total_messages_scanned,
            "total_findings": audit_job_state.total_findings,
            "error_message": audit_job_state.error_message,
            "started_at": audit_job_state.started_at,
            "finished_at": audit_job_state.finished_at,
        }
    try:
        yield audit_job_state
    finally:
        with audit_job_state.lock:
            for key, value in snapshot.items():
                setattr(audit_job_state, key, value)


def test_audit_summary_and_findings_endpoints(monkeypatch):
    summary_payload = {
        "total_findings": 7,
        "open_total": 5,
        "resolved_total": 2,
        "by_status": {"OPEN": 5, "VERIFIED_REVISION": 1, "RESOLVED": 1},
        "by_type": {"CROSS_PUBLICATION": 4, "CHAT_BLIND_SPOT": 3},
        "open_by_type": {"CROSS_PUBLICATION": 3, "CHAT_BLIND_SPOT": 2},
        "active_authority_rules": 2,
        "latest_run": {"run_id": "run_abc123", "status": "COMPLETED"},
    }
    captured_filter_calls = []

    def fake_get_summary(self):
        return summary_payload

    def fake_list_findings(
        self,
        finding_type=None,
        status=None,
        severity=None,
        tahun=None,
        search=None,
        limit=50,
        offset=0,
    ):
        captured_filter_calls.append(
            {
                "finding_type": finding_type,
                "status": status,
                "severity": severity,
                "tahun": tahun,
                "search": search,
                "limit": limit,
                "offset": offset,
            }
        )
        return {
            "items": [
                {
                    "finding_id": "fnd_001",
                    "finding_type": "CROSS_PUBLICATION",
                    "severity": "HIGH",
                    "indicator_key": "jumlah penduduk",
                    "tahun": "2025",
                    "status": "OPEN",
                }
            ],
            "total": 1,
            "limit": limit,
            "offset": offset,
        }

    monkeypatch.setattr(AuditStore, "get_summary", fake_get_summary)
    monkeypatch.setattr(AuditStore, "list_findings", fake_list_findings)

    summary_resp = client.get("/api/audit/summary", headers=ADMIN_HEADERS)
    assert summary_resp.status_code == 200
    assert summary_resp.json() == summary_payload

    findings_resp = client.get(
        "/api/audit/findings",
        params={
            "finding_type": "CROSS_PUBLICATION",
            "status": "OPEN",
            "severity": "HIGH",
            "tahun": "2025",
            "search": "penduduk",
            "limit": 15,
            "offset": 5,
        },
        headers=ADMIN_HEADERS,
    )
    assert findings_resp.status_code == 200
    body = findings_resp.json()
    assert body["total"] == 1
    assert body["items"][0]["finding_id"] == "fnd_001"
    assert captured_filter_calls == [
        {
            "finding_type": "CROSS_PUBLICATION",
            "status": "OPEN",
            "severity": "HIGH",
            "tahun": "2025",
            "search": "penduduk",
            "limit": 15,
            "offset": 5,
        }
    ]


def test_audit_finding_detail_and_404(monkeypatch):
    sample_finding = {
        "finding_id": "fnd_detail_1",
        "finding_type": "CROSS_PUBLICATION",
        "severity": "HIGH",
        "indicator_key": "jumlah penduduk",
        "tahun": "2025",
        "kecamatan": "Sayung",
        "doc_id_a": "doc_a",
        "doc_title_a": "DDA 2025",
        "table_id_a": "tbl_a",
        "doc_id_b": "doc_b",
        "doc_title_b": "Sayung Dalam Angka 2025",
        "table_id_b": "tbl_b",
        "row_label": "Sayung",
        "value_a": "105000",
        "value_b": "105400",
        "status": "OPEN",
    }

    monkeypatch.setattr(
        AuditStore,
        "get_finding",
        lambda self, fid: sample_finding if fid == "fnd_detail_1" else None,
    )

    missing_resp = client.get("/api/audit/findings/nonexistent_id", headers=ADMIN_HEADERS)
    assert missing_resp.status_code == 404

    # Simulate DB failure during optional table context enrichment -> should gracefully degrade
    import api.routers.audit as audit_router_mod

    @contextmanager
    def failing_cursor():
        raise RuntimeError("DB offline")
        yield

    monkeypatch.setattr(audit_router_mod, "get_db_cursor", failing_cursor)

    ok_resp = client.get("/api/audit/findings/fnd_detail_1", headers=ADMIN_HEADERS)
    assert ok_resp.status_code == 200
    detail = ok_resp.json()
    assert detail["finding_id"] == "fnd_detail_1"
    assert detail["value_a"] == "105000"
    assert "table_context" in detail
    assert detail["table_context"] == {"side_a": None, "side_b": None}

    # Happy path: DB returns side A and side B statistical_tables rows
    class FakeCtxCursor:
        def execute(self, sql, params=None):
            self._rows = [
                (
                    "tbl_a",
                    "doc_a",
                    "DDA 2025",
                    "3.1",
                    "Penduduk Menurut Kecamatan",
                    42,
                    "2025",
                    "Kabupaten Demak",
                    "Jiwa",
                    "BPS",
                    "pdf_extraction",
                    ["Kecamatan", "Jumlah"],
                    [{"Kecamatan": "Sayung", "Jumlah": "105000"}, {"Kecamatan": "Mranggen", "Jumlah": "180000"}],
                ),
                (
                    "tbl_b",
                    "doc_b",
                    "Sayung Dalam Angka 2025",
                    "2.1",
                    "Penduduk Sayung",
                    15,
                    "2025",
                    "Kecamatan Sayung",
                    "Jiwa",
                    "BPS",
                    "bps_api_statictable",
                    ["Wilayah", "Penduduk"],
                    [{"Wilayah": "Sayung", "Penduduk": "105400"}],
                ),
            ]

        def fetchall(self):
            return self._rows

    @contextmanager
    def working_cursor():
        yield FakeCtxCursor()

    monkeypatch.setattr(audit_router_mod, "get_db_cursor", working_cursor)
    enriched_resp = client.get("/api/audit/findings/fnd_detail_1", headers=ADMIN_HEADERS)
    assert enriched_resp.status_code == 200
    enriched = enriched_resp.json()
    assert enriched["table_context"]["side_a"]["total_rows"] == 2
    assert len(enriched["table_context"]["side_a"]["matched_rows"]) == 1
    assert enriched["table_context"]["side_b"]["source_type"] == "bps_api_statictable"


def test_audit_mutating_endpoints_require_auth():
    assert client.post("/api/audit/run").status_code == 401
    assert client.patch("/api/audit/findings/f1", json={"status": "RESOLVED"}).status_code == 401
    assert client.delete("/api/audit/authority-rules/r1").status_code == 401

    bad_headers = {"Authorization": "Bearer invalid_token_xyz"}
    assert client.post("/api/audit/run", headers=bad_headers).status_code == 403
    assert client.patch("/api/audit/findings/f1", json={"status": "RESOLVED"}, headers=bad_headers).status_code == 403
    assert client.delete("/api/audit/authority-rules/r1", headers=bad_headers).status_code == 403


def test_audit_run_status_and_409_when_already_running(monkeypatch):
    with _preserve_audit_job_state() as state:
        with state.lock:
            state.status = "RUNNING"
            state.progress_pct = 40
            state.current_phase = "Mendeteksi konflik..."

        status_resp = client.get("/api/audit/run-status", headers=ADMIN_HEADERS)
        assert status_resp.status_code == 200
        assert status_resp.json()["status"] == "RUNNING"
        assert status_resp.json()["progress_pct"] == 40

        conflict_resp = client.post("/api/audit/run", headers=ADMIN_HEADERS)
        assert conflict_resp.status_code == 409


def test_audit_run_triggers_background_execution(monkeypatch):
    import api.routers.audit as audit_router_mod

    with _preserve_audit_job_state() as state:
        # Seed stale FAILED state from a previous run to ensure it is never leaked while pending
        with state.lock:
            state.status = "FAILED"
            state.progress_pct = 45
            state.current_phase = "Audit gagal: timeout"
            state.error_message = "Old error"
            state.started_at = "2026-12-16T00:00:00Z"
            state.finished_at = "2026-12-16T00:01:00Z"

        triggered_calls = []
        entered = threading.Event()
        release = threading.Event()

        class FakeRunner:
            def run_full_audit(self, trigger_type="manual"):
                triggered_calls.append(trigger_type)
                entered.set()
                release.wait(timeout=5)
                return {"run_id": "run_bg_1", "status": "COMPLETED"}

        monkeypatch.setattr(audit_router_mod, "AuditRunner", FakeRunner)

        responses = []

        def invoke_first_post():
            responses.append(client.post("/api/audit/run", headers=ADMIN_HEADERS))

        t1 = threading.Thread(target=invoke_first_post)
        t1.start()
        assert entered.wait(timeout=3)

        # Immediate poll while pending/in-flight must report RUNNING (5%, cleared error), not stale FAILED
        poll_resp = client.get("/api/audit/run-status", headers=ADMIN_HEADERS)
        assert poll_resp.status_code == 200
        poll_json = poll_resp.json()
        assert poll_json["status"] == "RUNNING"
        assert poll_json["progress_pct"] == 5
        assert poll_json["current_phase"] == "Menjadwalkan pemindaian audit..."
        assert poll_json["error_message"] is None
        assert poll_json["finished_at"] is None

        # Concurrent second POST must fail with 409 Conflict without touching private state
        double_resp = client.post("/api/audit/run", headers=ADMIN_HEADERS)
        assert double_resp.status_code == 409

        release.set()
        t1.join(timeout=3)
        assert len(responses) == 1
        resp = responses[0]
        assert resp.status_code == 200
        resp_body = resp.json()
        assert resp_body["status"] == "RUNNING"
        assert resp_body["job"]["status"] == "RUNNING"
        assert resp_body["job"]["progress_pct"] == 5
        assert resp_body["job"]["current_phase"] == "Menjadwalkan pemindaian audit..."
        assert resp_body["job"]["error_message"] is None
        assert triggered_calls == ["manual"]


def test_audit_run_handles_already_running_error_in_background_gracefully(monkeypatch):
    import api.routers.audit as audit_router_mod

    with _preserve_audit_job_state() as state:
        state.reset()

        class RacingRunner:
            def run_full_audit(self, trigger_type="manual"):
                raise AuditAlreadyRunningError("Already running")

        monkeypatch.setattr(audit_router_mod, "AuditRunner", RacingRunner)

        resp = client.post("/api/audit/run", headers=ADMIN_HEADERS)
        assert resp.status_code == 200

        # Ensure pending flag was cleaned up in finally block so subsequent POST works
        class OkRunner:
            def run_full_audit(self, trigger_type="manual"):
                return {"run_id": "run_ok", "status": "COMPLETED"}

        monkeypatch.setattr(audit_router_mod, "AuditRunner", OkRunner)
        resp2 = client.post("/api/audit/run", headers=ADMIN_HEADERS)
        assert resp2.status_code == 200


def test_audit_patch_finding_validation_404_and_authority_rule(monkeypatch):
    sample_finding = {
        "finding_id": "fnd_conflict_1",
        "finding_type": "CROSS_PUBLICATION",
        "severity": "HIGH",
        "indicator_key": "jumlah penduduk miskin",
        "tahun": "2024",
        "kecamatan": "Kabupaten Demak",
        "doc_id_a": "doc_old",
        "doc_title_a": "Publikasi Lama 2024",
        "table_id_a": "tbl_old",
        "doc_id_b": "doc_new",
        "doc_title_b": "Demak Dalam Angka 2025",
        "table_id_b": "tbl_new",
        "status": "OPEN",
    }
    no_doc_b_finding = {
        **sample_finding,
        "finding_id": "fnd_no_b",
        "doc_id_b": None,
        "doc_title_b": None,
        "table_id_b": None,
    }

    atomic_calls = []

    def fake_get_finding(self, fid):
        if fid == "fnd_conflict_1":
            return sample_finding
        if fid == "fnd_no_b":
            return no_doc_b_finding
        return None

    def fake_update_with_authority(
        self,
        finding_id,
        status,
        resolution_note,
        resolved_by,
        authority_rule=None,
    ):
        atomic_calls.append(
            {
                "finding_id": finding_id,
                "status": status,
                "resolution_note": resolution_note,
                "resolved_by": resolved_by,
                "authority_rule": authority_rule,
            }
        )
        updated = {
            **sample_finding,
            "finding_id": finding_id,
            "status": status,
            "resolution_note": resolution_note,
            "resolved_by": resolved_by,
        }
        return {
            "finding": updated,
            "authority_rule": dict(authority_rule) if authority_rule is not None else None,
        }

    monkeypatch.setattr(AuditStore, "get_finding", fake_get_finding)
    monkeypatch.setattr(AuditStore, "update_finding_with_authority", fake_update_with_authority)

    # Invalid status -> 400
    bad_status_resp = client.patch(
        "/api/audit/findings/fnd_conflict_1",
        json={"status": "BOGUS_STATUS"},
        headers=ADMIN_HEADERS,
    )
    assert bad_status_resp.status_code == 400

    # set_authority_side with status != VERIFIED_REVISION -> 400 before touching store
    disallowed_side_resp = client.patch(
        "/api/audit/findings/fnd_conflict_1",
        json={"status": "RESOLVED", "set_authority_side": "B"},
        headers=ADMIN_HEADERS,
    )
    assert disallowed_side_resp.status_code == 400
    assert atomic_calls == []

    # Missing finding -> 404
    not_found_resp = client.patch(
        "/api/audit/findings/missing_fnd",
        json={"status": "RESOLVED"},
        headers=ADMIN_HEADERS,
    )
    assert not_found_resp.status_code == 404

    # set_authority_side="B" when side B lacks doc_id -> 400 before mutating finding
    missing_doc_resp = client.patch(
        "/api/audit/findings/fnd_no_b",
        json={"status": "VERIFIED_REVISION", "set_authority_side": "B"},
        headers=ADMIN_HEADERS,
    )
    assert missing_doc_resp.status_code == 400
    assert atomic_calls == []

    # Valid status update without authority rule
    plain_patch = client.patch(
        "/api/audit/findings/fnd_conflict_1",
        json={"status": "NEEDS_REEXTRACT", "resolution_note": "Tabel perlu ekstraksi ulang"},
        headers=ADMIN_HEADERS,
    )
    assert plain_patch.status_code == 200
    plain_body = plain_patch.json()
    assert plain_body["finding"]["status"] == "NEEDS_REEXTRACT"
    assert plain_body["authority_rule"] is None
    assert len(atomic_calls) == 1
    assert atomic_calls[0]["authority_rule"] is None

    # Valid status update WITH set_authority_side="B"
    auth_patch = client.patch(
        "/api/audit/findings/fnd_conflict_1",
        json={
            "status": "VERIFIED_REVISION",
            "resolution_note": "Gunakan DDA 2025 sebagai angka revisi resmi",
            "set_authority_side": "B",
        },
        headers=ADMIN_HEADERS,
    )
    assert auth_patch.status_code == 200
    auth_body = auth_patch.json()
    assert auth_body["finding"]["status"] == "VERIFIED_REVISION"
    rule_b = auth_body["authority_rule"]
    assert rule_b["rule_id"].startswith("rule_")
    assert len(rule_b["rule_id"]) == len("rule_") + 16
    assert rule_b["preferred_doc_id"] == "doc_new"
    assert rule_b["preferred_doc_title"] == "Demak Dalam Angka 2025"
    assert rule_b["preferred_table_id"] == "tbl_new"
    assert rule_b["indicator_key"] == "jumlah penduduk miskin"
    assert rule_b["tahun"] == "2024"
    assert rule_b["kecamatan"] == "Kabupaten Demak"

    # Switching set_authority_side="A" on same (indicator_key, tahun, kecamatan) reuses exact same rule_id
    auth_patch_a = client.patch(
        "/api/audit/findings/fnd_conflict_1",
        json={"status": "VERIFIED_REVISION", "set_authority_side": "A"},
        headers=ADMIN_HEADERS,
    )
    assert auth_patch_a.status_code == 200
    rule_a = auth_patch_a.json()["authority_rule"]
    assert rule_a["rule_id"] == rule_b["rule_id"]
    assert rule_a["preferred_doc_id"] == "doc_old"
    assert rule_a["preferred_table_id"] == "tbl_old"


def test_audit_authority_rules_list_and_delete(monkeypatch):
    list_calls = []

    def fake_list_rules(self, active_only=True):
        list_calls.append(active_only)
        return [
            {
                "rule_id": "rule_1",
                "indicator_key": "jumlah penduduk",
                "preferred_doc_id": "doc_b",
                "is_active": True,
            }
        ]

    monkeypatch.setattr(AuditStore, "list_authority_rules", fake_list_rules)
    monkeypatch.setattr(
        AuditStore,
        "deactivate_authority_rule",
        lambda self, rid: rid == "rule_1",
    )

    resp_default = client.get("/api/audit/authority-rules", headers=ADMIN_HEADERS)
    assert resp_default.status_code == 200
    assert resp_default.json()["total"] == 1
    assert resp_default.json()["items"][0]["rule_id"] == "rule_1"

    resp_all = client.get("/api/audit/authority-rules?active_only=false", headers=ADMIN_HEADERS)
    assert resp_all.status_code == 200
    assert list_calls == [True, False]

    del_ok = client.delete("/api/audit/authority-rules/rule_1", headers=ADMIN_HEADERS)
    assert del_ok.status_code == 200
    assert del_ok.json()["is_active"] is False

    del_missing = client.delete("/api/audit/authority-rules/rule_missing", headers=ADMIN_HEADERS)
    assert del_missing.status_code == 404


def test_cors_allows_patch_method():
    preflight = client.options(
        "/api/audit/findings/fnd_1",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
        },
    )
    assert preflight.status_code == 200
    allow_methods = preflight.headers.get("access-control-allow-methods", "")
    assert "PATCH" in allow_methods


def test_patch_finding_unknown_indicator_falls_back_to_row_or_table_title(monkeypatch):
    unknown_ind_finding = {
        "finding_id": "fnd_unk_1",
        "finding_type": "CROSS_PUBLICATION",
        "severity": "MEDIUM",
        "indicator_key": "unknown_indicator",
        "tahun": "2024",
        "kecamatan": "Kabupaten Demak",
        "doc_id_a": "doc_a",
        "doc_title_a": "Pub A",
        "table_id_a": "tbl_a",
        "table_title_a": "Tabel Cabai Rawit",
        "doc_id_b": "doc_b",
        "doc_title_b": "Pub B",
        "table_id_b": "tbl_b",
        "table_title_b": "Tabel Produksi Cabai Rawit 2024",
        "row_label": "Cabai Rawit",
        "status": "OPEN",
    }
    unknown_ind_no_row = {
        **unknown_ind_finding,
        "finding_id": "fnd_unk_2",
        "row_label": "   ",
    }

    captured = []

    def fake_get_finding(self, fid):
        if fid == "fnd_unk_1":
            return unknown_ind_finding
        if fid == "fnd_unk_2":
            return unknown_ind_no_row
        return None

    def fake_update_with_authority(
        self, finding_id, status, resolution_note, resolved_by, authority_rule=None
    ):
        captured.append(authority_rule)
        return {
            "finding": {**unknown_ind_finding, "finding_id": finding_id, "status": status},
            "authority_rule": dict(authority_rule) if authority_rule else None,
        }

    monkeypatch.setattr(AuditStore, "get_finding", fake_get_finding)
    monkeypatch.setattr(AuditStore, "update_finding_with_authority", fake_update_with_authority)

    resp1 = client.patch(
        "/api/audit/findings/fnd_unk_1",
        json={"status": "VERIFIED_REVISION", "set_authority_side": "B"},
        headers=ADMIN_HEADERS,
    )
    assert resp1.status_code == 200
    assert captured[0]["indicator_key"] == "Cabai Rawit"

    resp2 = client.patch(
        "/api/audit/findings/fnd_unk_2",
        json={"status": "VERIFIED_REVISION", "set_authority_side": "B"},
        headers=ADMIN_HEADERS,
    )
    assert resp2.status_code == 200
    assert captured[1]["indicator_key"] == "Tabel Produksi Cabai Rawit 2024"


def test_api_lifespan_ensures_audit_schema_and_survives_errors(monkeypatch):
    import asyncio
    import chatbot.api as chatbot_api_mod

    monkeypatch.setattr(chatbot_api_mod, "get_chatbot", lambda: None)

    async def _run_lifespan():
        async with chatbot_api_mod.lifespan(chatbot_api_mod.app):
            pass

    calls = []

    def fake_ensure_ok(self):
        calls.append("ok")

    monkeypatch.setattr(chatbot_api_mod.settings, "DB_CONNECTION", "pgsql", raising=False)
    monkeypatch.setattr(AuditStore, "ensure_audit_schema", fake_ensure_ok)
    asyncio.run(_run_lifespan())
    assert calls == ["ok"]

    # Startup must survive when PostgreSQL is offline / raises
    def fake_ensure_fail(self):
        calls.append("fail")
        raise RuntimeError("DB unreachable at startup")

    monkeypatch.setattr(AuditStore, "ensure_audit_schema", fake_ensure_fail)
    asyncio.run(_run_lifespan())
    assert calls == ["ok", "fail"]

    # Non-PostgreSQL DB_CONNECTION skips audit schema DDL
    monkeypatch.setattr(chatbot_api_mod.settings, "DB_CONNECTION", "sqlite", raising=False)
    asyncio.run(_run_lifespan())
    assert calls == ["ok", "fail"]
