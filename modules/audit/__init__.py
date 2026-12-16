"""Data consistency and blind-spot audit package for BPS RAG3321."""

from modules.audit.audit_store import AuditStore, VALID_FINDING_STATUSES
from modules.audit.normalizer import (
    normalize_stat_value,
    normalize_unit,
    normalize_indicator_key,
    extract_subperiod_tag,
    build_finding_fingerprint,
)
from modules.audit.detectors import (
    detect_cross_publication_conflicts,
    detect_pdf_vs_api_conflicts,
    detect_extraction_anomalies,
    detect_chat_blind_spots,
)
from modules.audit.runner import (
    AuditRunner,
    AuditJobState,
    AuditAlreadyRunningError,
    audit_job_state,
)

__all__ = [
    "AuditStore",
    "VALID_FINDING_STATUSES",
    "normalize_stat_value",
    "normalize_unit",
    "normalize_indicator_key",
    "extract_subperiod_tag",
    "build_finding_fingerprint",
    "detect_cross_publication_conflicts",
    "detect_pdf_vs_api_conflicts",
    "detect_extraction_anomalies",
    "detect_chat_blind_spots",
    "AuditRunner",
    "AuditJobState",
    "AuditAlreadyRunningError",
    "audit_job_state",
]
