"""
Data Consistency & Blind-Spot Audit Router for BPS Demak Command Center.
Exposes audit summaries, findings triage, background audit execution, and
chatbot authority-source rule management.
"""
import json
import threading
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from loguru import logger
from pydantic import BaseModel

from api.routers.ingestion import check_ingestion_auth
from config.database import get_db_cursor
from modules.audit.audit_store import AuditStore, VALID_FINDING_STATUSES
from modules.audit.runner import AuditAlreadyRunningError, AuditRunner, audit_job_state

router = APIRouter(prefix="/api/audit", tags=["Data Consistency & Audit"])

_run_dispatch_lock = threading.Lock()
_run_pending = False


class AuditPatchRequest(BaseModel):
    status: str
    resolution_note: Optional[str] = ""
    set_authority_side: Optional[Literal["A", "B"]] = None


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


def _format_table_context(row: tuple, row_label: Optional[str]) -> Dict[str, Any]:
    kolom = _parse_json_list(row[11])
    records = _parse_json_list(row[12])
    needle = (row_label or "").strip().lower()

    matched_rows: List[Any] = []
    if needle:
        for rec in records:
            if needle in json.dumps(rec, ensure_ascii=False).lower():
                matched_rows.append(rec)
                if len(matched_rows) >= 10:
                    break

    return {
        "table_id": row[0],
        "doc_id": row[1],
        "doc_title": row[2],
        "table_number": row[3] or "",
        "table_title": row[4],
        "halaman": row[5],
        "tahun": row[6],
        "kecamatan": row[7],
        "satuan": row[8],
        "sumber": row[9],
        "source_type": row[10],
        "kolom": kolom,
        "total_rows": len(records),
        "matched_rows": matched_rows,
        "preview_rows": records[:20],
    }


def _load_table_contexts(finding: Dict[str, Any]) -> Dict[str, Optional[Dict[str, Any]]]:
    """Loads optional side-by-side statistical table context, degrading gracefully if DB fails."""
    table_id_a = (finding.get("table_id_a") or "").strip()
    table_id_b = (finding.get("table_id_b") or "").strip()
    table_ids = [tid for tid in (table_id_a, table_id_b) if tid]
    if not table_ids:
        return {"side_a": None, "side_b": None}

    try:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT table_id, doc_id, doc_title, table_number, table_title,
                       halaman, tahun, kecamatan, satuan, sumber,
                       COALESCE(source_type, 'pdf_extraction') AS source_type,
                       kolom, records
                FROM statistical_tables
                WHERE table_id = ANY(%s);
                """,
                (table_ids,),
            )
            rows_by_id = {
                row[0]: _format_table_context(row, finding.get("row_label"))
                for row in cur.fetchall()
            }
        return {
            "side_a": rows_by_id.get(table_id_a) if table_id_a else None,
            "side_b": rows_by_id.get(table_id_b) if table_id_b else None,
        }
    except Exception as exc:
        logger.debug(f"[AuditRouter] Skipping table_context enrichment due to DB error: {exc}")
        return {"side_a": None, "side_b": None}


def _run_audit_background() -> None:
    global _run_pending
    try:
        runner = AuditRunner()
        runner.run_full_audit(trigger_type="manual")
    except AuditAlreadyRunningError as exc:
        logger.warning(f"[AuditRouter] Skipping duplicate background audit run: {exc}")
    except Exception as exc:
        logger.error(f"[AuditRouter] Background audit run failed: {exc}")
    finally:
        with _run_dispatch_lock:
            _run_pending = False


@router.get("/summary")
def get_audit_summary() -> Dict[str, Any]:
    """Returns aggregated KPI counts, breakdowns by type/status, and latest audit run info."""
    return AuditStore().get_summary()


@router.get("/findings")
def list_audit_findings(
    finding_type: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    tahun: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Dict[str, Any]:
    """Lists paginated audit findings filtered by type, status, severity, year, or search text."""
    return AuditStore().list_findings(
        finding_type=(finding_type or "").strip() or None,
        status=(status or "").strip() or None,
        severity=(severity or "").strip() or None,
        tahun=(tahun or "").strip() or None,
        search=(search or "").strip() or None,
        limit=limit,
        offset=offset,
    )


@router.get("/findings/{finding_id}")
def get_audit_finding_detail(finding_id: str) -> Dict[str, Any]:
    """Returns full details of a single audit finding plus optional side-by-side table context."""
    finding = AuditStore().get_finding(finding_id)
    if not finding:
        raise HTTPException(
            status_code=404,
            detail=f"Temuan audit '{finding_id}' tidak ditemukan.",
        )

    table_context = _load_table_contexts(finding)
    return {
        **finding,
        "table_context": table_context,
    }


@router.post("/run")
def trigger_audit_run(
    background_tasks: BackgroundTasks,
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """Triggers a full data consistency & blind-spot audit in the background. Requires Admin Auth."""
    global _run_pending
    with _run_dispatch_lock:
        with audit_job_state.lock:
            if audit_job_state.status == "RUNNING" or _run_pending:
                raise HTTPException(
                    status_code=409,
                    detail="Audit konsistensi data sedang berjalan. Tunggu hingga proses selesai.",
                )
            _run_pending = True

    try:
        background_tasks.add_task(_run_audit_background)
    except Exception:
        with _run_dispatch_lock:
            _run_pending = False
        raise

    return {
        "status": "RUNNING",
        "message": "Audit konsistensi data dijadwalkan di latar belakang.",
        "job": audit_job_state.to_dict(),
    }


@router.get("/run-status")
def get_audit_run_status() -> Dict[str, Any]:
    """Returns real-time status and progress telemetry of the active/last audit run."""
    return audit_job_state.to_dict()


@router.patch("/findings/{finding_id}")
def patch_audit_finding(
    finding_id: str,
    req: AuditPatchRequest,
    user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """Updates finding triage status/note and optionally activates a chatbot authority rule."""
    target_status = (req.status or "").strip()
    if target_status not in VALID_FINDING_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Status temuan '{req.status}' tidak valid. "
                f"Pilihan yang diizinkan: {sorted(VALID_FINDING_STATUSES)}"
            ),
        )

    store = AuditStore()
    existing = store.get_finding(finding_id)
    if not existing:
        raise HTTPException(
            status_code=404,
            detail=f"Temuan audit '{finding_id}' tidak ditemukan.",
        )

    resolved_by = str(user.get("username") or user.get("name") or "admin")
    note = (req.resolution_note or "").strip()

    rule_payload: Optional[Dict[str, Any]] = None
    if req.set_authority_side is not None:
        side = req.set_authority_side
        suffix = "a" if side == "A" else "b"
        preferred_doc_id = str(existing.get(f"doc_id_{suffix}") or "").strip()
        if not preferred_doc_id:
            raise HTTPException(
                status_code=400,
                detail=f"Sisi {side} pada temuan '{finding_id}' tidak memiliki doc_id untuk dijadikan sumber otoritatif.",
            )

        indicator_key = str(
            existing.get("indicator_key")
            or existing.get("row_label")
            or existing.get(f"table_title_{suffix}")
            or finding_id
        ).strip()

        rule_payload = {
            "indicator_key": indicator_key,
            "tahun": existing.get("tahun"),
            "kecamatan": existing.get("kecamatan") or "Kabupaten Demak",
            "preferred_doc_id": preferred_doc_id,
            "preferred_doc_title": existing.get(f"doc_title_{suffix}"),
            "preferred_table_id": existing.get(f"table_id_{suffix}"),
            "reason": note or f"Ditetapkan dari temuan {finding_id} (Sisi {side})",
            "is_active": True,
            "created_by": resolved_by,
        }

    updated_finding = store.update_finding_status(
        finding_id=finding_id,
        status=target_status,
        resolution_note=note,
        resolved_by=resolved_by,
    )
    if not updated_finding:
        raise HTTPException(
            status_code=404,
            detail=f"Temuan audit '{finding_id}' tidak ditemukan.",
        )

    authority_rule: Optional[Dict[str, Any]] = None
    if rule_payload is not None:
        authority_rule = store.upsert_authority_rule(rule_payload)

    return {
        "status": "success",
        "finding": updated_finding,
        "authority_rule": authority_rule,
    }


@router.get("/authority-rules")
def list_authority_rules(
    active_only: bool = Query(default=True),
) -> Dict[str, Any]:
    """Lists admin-configured chatbot authority rules."""
    items = AuditStore().list_authority_rules(active_only=active_only)
    return {
        "items": items,
        "total": len(items),
    }


@router.delete("/authority-rules/{rule_id}")
def delete_authority_rule(
    rule_id: str,
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """Soft-deactivates an authority rule. Requires Admin Auth."""
    deactivated = AuditStore().deactivate_authority_rule(rule_id)
    if not deactivated:
        raise HTTPException(
            status_code=404,
            detail=f"Aturan otoritas '{rule_id}' tidak ditemukan atau sudah nonaktif.",
        )

    return {
        "status": "success",
        "rule_id": rule_id,
        "is_active": False,
    }
