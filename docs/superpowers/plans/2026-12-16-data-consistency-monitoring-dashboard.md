# Data Consistency & Blind Spot Monitoring Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an end-to-end **Audit & Konsistensi Data** subsystem for BPS Demak Command Center (`/admin/audit`) that detects cross-publication conflicts, PDF-vs-Web-API discrepancies, extraction anomalies, and chatbot blind spots (`"data tidak tersedia"`), lets admins resolve them or set authoritative sources for the public chatbot, and supports targeted 1-publication force re-sync & re-embedding without re-indexing the entire catalog.

**Architecture:** An Audit Snapshot Engine (`modules/audit/`) runs deterministically as a background job, normalizes statistical tables (`statistical_tables`) and chat fallback replies (`chat_messages`), and persists findings plus triage state into non-destructive PostgreSQL tables (`data_audit_runs`, `data_inconsistencies`, `data_authority_rules`). Admin decisions (`VERIFIED_REVISION` + authority rules) steer `RAGFeeder` context prioritization in `chatbot/rag_feeder.py`, while a targeted `resync_single_publication` flow in `main.py` and `api/routers/ingestion.py` replaces only one `publication_id`'s tables and vector chunks on demand.

**Tech Stack:** Python 3.10+, FastAPI, PostgreSQL 15 + `pgvector`, `pytest`, Vue 3 (`<script setup>`), Tailwind CSS 3.4 (Light Mode), Node `node:test`.

**Spec:** Aligned in conversation (Opsi 1: Audit Snapshot Engine + PostgreSQL Registry + 3 Detektor + Chatbot Authority Override + Targeted 1-Publication Force Re-sync).

## Global Constraints

- **Non-destructive database rules:** NEVER `DROP`, `TRUNCATE`, or delete unrelated database tables/data during migrations; use `CREATE TABLE IF NOT EXISTS` and `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`.
- **Targeted re-sync isolation:** Re-syncing a revised publication MUST only delete/replace `statistical_tables` and `vector_chunks` for that specific `publication_id` (`doc_id`), reusing `embedding_cache`.
- **Statistical cell integrity:** Preserve `-` as `NIL` (never coerce to `0`); parse Indonesian/English number formats (`1.234,56`, `4,75%`, `4.75`) accurately before comparing values.
- **Admin authentication:** All mutating endpoints under `/api/audit/*` and `/api/ingestion/resync/*` MUST be guarded with `check_ingestion_auth` (`Authorization: Bearer <token>`).
- **Frontend UI rules:** Vue 3 Composition API (`<script setup>`), Tailwind CSS Light Mode consistent with `AdminLayout.vue` and `DataExplorerView.vue`.
- **Completion workflow:** Update `README.md` Changelog, run tests + `npm run build`, and `git add . && git commit && git push`.

## Review Focus

- **Formatting-only false positives (`4,75` vs `4.75` vs `4,75%` vs `1.240.510`):** Numeric comparison MUST normalize Indonesian/English decimal separators and strip `%` so identical numbers in different notation do NOT trigger conflicts, while `-` (`NIL`) vs `0` DOES trigger a `NIL_VS_ZERO` conflict.
- **Unit/scale mismatches (`ribu jiwa` vs `jiwa`, `persen` vs `orang`):** Cross-table comparison MUST detect mismatched `satuan` and emit `UNIT_MISMATCH` (or skip naive delta math) rather than reporting bogus numeric differences.
- **Sub-period / regional conflation (`Februari` vs `Agustus` Sakernas TPT, or different `kecamatan`):** Tables scoped to different sub-periods or different `kecamatan` MUST NOT be bucketed into the same conflict group.
- **Concurrent audit runs & invalid `publication_id` re-sync:** Starting an audit while `RUNNING` MUST return `409 Conflict`; `POST /api/ingestion/resync/{publication_id}` for an unknown ID MUST return `404` without modifying any DB rows.
- **Graceful `RAGFeeder` degradation when DB/authority table is unavailable:** Public chat retrieval MUST never crash if `data_authority_rules` is missing or PostgreSQL is unreachable.

---

### Task 1: Non-Destructive Audit PostgreSQL Schema & Store

**Files:**
- Modify: `modules/storage/postgres_schema.sql:95-103`
- Create: `modules/audit/__init__.py`
- Create: `modules/audit/audit_store.py`
- Test: `tests/test_audit_store.py`

**Interfaces:**
- Consumes: `config.database.get_db_connection`, `config.database.get_db_cursor`
- Produces:
  - `AuditStore.ensure_audit_schema() -> None`
  - `AuditStore.create_run(trigger_type: str = "manual") -> str`
  - `AuditStore.finish_run(run_id: str, status: str, stats: Dict[str, int], error_message: Optional[str] = None) -> None`
  - `AuditStore.replace_run_findings(run_id: str, findings: List[Dict[str, Any]]) -> Dict[str, int]`
  - `AuditStore.get_summary() -> Dict[str, Any]`
  - `AuditStore.list_findings(finding_type: Optional[str] = None, status: Optional[str] = None, severity: Optional[str] = None, tahun: Optional[str] = None, search: Optional[str] = None, limit: int = 50, offset: int = 0) -> Dict[str, Any]`
  - `AuditStore.get_finding(finding_id: str) -> Optional[Dict[str, Any]]`
  - `AuditStore.update_finding_status(finding_id: str, status: str, resolution_note: str, resolved_by: str) -> Optional[Dict[str, Any]]`
  - `AuditStore.upsert_authority_rule(rule: Dict[str, Any]) -> Dict[str, Any]`
  - `AuditStore.list_authority_rules(active_only: bool = True) -> List[Dict[str, Any]]`
  - `AuditStore.deactivate_authority_rule(rule_id: str) -> bool`

- [ ] **Step 1: Write the failing tests for `AuditStore` schema and resolution carry-forward**

```python
# tests/test_audit_store.py
from modules.audit.audit_store import AuditStore, VALID_FINDING_STATUSES

def test_valid_finding_statuses_include_workflow_states():
    assert {"OPEN", "VERIFIED_REVISION", "NEEDS_REUPLOAD", "NEEDS_REEXTRACT", "RESOLVED"} <= VALID_FINDING_STATUSES

def test_replace_run_findings_preserves_resolved_status_by_fingerprint(monkeypatch):
    # Mock DB cursor returning prior resolved state for fingerprint "fp_tpt_2024"
    # Verify AuditStore.replace_run_findings keeps status="VERIFIED_REVISION" and resolution_note
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_audit_store.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.audit'`

- [ ] **Step 3: Add audit DDL to `modules/storage/postgres_schema.sql`**

Append `CREATE TABLE IF NOT EXISTS` statements for:
- `data_audit_runs` (`run_id TEXT PRIMARY KEY`, `started_at`, `finished_at`, `status`, `trigger_type`, `total_tables_scanned`, `total_messages_scanned`, `total_findings`, `open_findings`, `error_message`)
- `data_inconsistencies` (`finding_id TEXT PRIMARY KEY`, `run_id TEXT REFERENCES data_audit_runs(run_id) ON DELETE CASCADE`, `finding_fingerprint TEXT NOT NULL`, `finding_type TEXT NOT NULL`, `severity TEXT NOT NULL`, `indicator_key TEXT`, `tahun TEXT`, `kecamatan TEXT`, `doc_id_a TEXT`, `doc_title_a TEXT`, `halaman_a INTEGER`, `table_id_a TEXT`, `table_number_a TEXT`, `table_title_a TEXT`, `doc_id_b TEXT`, `doc_title_b TEXT`, `halaman_b INTEGER`, `table_id_b TEXT`, `table_number_b TEXT`, `table_title_b TEXT`, `row_label TEXT`, `col_label TEXT`, `value_a TEXT`, `value_b TEXT`, `diff_display TEXT`, `sample_question TEXT`, `occurrence_count INTEGER DEFAULT 1`, `candidate_doc_ids JSONB DEFAULT '[]'::jsonb`, `details JSONB DEFAULT '{}'::jsonb`, `status TEXT DEFAULT 'OPEN'`, `resolution_note TEXT DEFAULT ''`, `resolved_by TEXT`, `created_at TIMESTAMPTZ DEFAULT NOW()`, `updated_at TIMESTAMPTZ DEFAULT NOW()`)
- `data_authority_rules` (`rule_id TEXT PRIMARY KEY`, `indicator_key TEXT NOT NULL`, `tahun TEXT`, `kecamatan TEXT DEFAULT 'Kabupaten Demak'`, `preferred_doc_id TEXT NOT NULL`, `preferred_doc_title TEXT`, `preferred_table_id TEXT`, `reason TEXT DEFAULT ''`, `is_active BOOLEAN DEFAULT TRUE`, `created_by TEXT`, `created_at TIMESTAMPTZ DEFAULT NOW()`, `updated_at TIMESTAMPTZ DEFAULT NOW()`)
- Create indexes on `(status, finding_type)`, `(finding_fingerprint)`, `(indicator_key, tahun)`, and `(is_active, indicator_key)`.

- [ ] **Step 4: Implement `modules/audit/__init__.py` and `modules/audit/audit_store.py`**

Implement `AuditStore` using parameterized `psycopg2` queries (`get_db_connection` / `get_db_cursor`). In `replace_run_findings`, fetch existing non-`OPEN` statuses keyed by `finding_fingerprint` before deleting stale `OPEN`/previous snapshot rows for replaced fingerprints (never touching `data_authority_rules`), so previously triaged findings (`VERIFIED_REVISION`, `RESOLVED`, `NEEDS_REUPLOAD`) retain their `status`, `resolution_note`, and `resolved_by` when a new scan runs.

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_audit_store.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add modules/storage/postgres_schema.sql modules/audit/__init__.py modules/audit/audit_store.py tests/test_audit_store.py
git commit -m "feat(audit): add PostgreSQL audit schema and AuditStore registry"
```

---

### Task 2: Normalizer & 4 Deterministic Consistency/Blind-Spot Detectors

**Files:**
- Create: `modules/audit/normalizer.py`
- Create: `modules/audit/detectors.py`
- Test: `tests/test_audit_detectors.py`

**Interfaces:**
- Consumes: `api.routers.data_viewer.detect_merged_column_warning` (or equivalent shared helper)
- Produces:
  - `normalize_stat_value(raw: Any) -> Dict[str, Any]` (returns `{"kind": "number"|"nil"|"text", "num": Optional[float], "raw": str}`)
  - `normalize_unit(unit: Optional[str]) -> str`
  - `normalize_indicator_key(title: str, row_label: str = "") -> str`
  - `extract_subperiod_tag(text: str) -> str` (e.g. `"februari"`, `"agustus"`, `""`)
  - `build_finding_fingerprint(finding: Dict[str, Any]) -> str`
  - `detect_cross_publication_conflicts(tables: List[Dict[str, Any]]) -> List[Dict[str, Any]]`
  - `detect_pdf_vs_api_conflicts(tables: List[Dict[str, Any]]) -> List[Dict[str, Any]]`
  - `detect_extraction_anomalies(tables: List[Dict[str, Any]], publications: List[Dict[str, Any]]) -> List[Dict[str, Any]]`
  - `detect_chat_blind_spots(messages: List[Dict[str, Any]], publications: List[Dict[str, Any]], tables: List[Dict[str, Any]]) -> List[Dict[str, Any]]`

- [ ] **Step 1: Write failing unit tests covering all 4 detectors and all Review Focus edge cases**

```python
# tests/test_audit_detectors.py
from modules.audit.normalizer import normalize_stat_value, normalize_unit, extract_subperiod_tag
from modules.audit.detectors import (
    detect_cross_publication_conflicts,
    detect_pdf_vs_api_conflicts,
    detect_extraction_anomalies,
    detect_chat_blind_spots,
)

def test_normalizer_handles_indonesian_and_english_decimals_equally():
    assert normalize_stat_value("4,75%")["num"] == 4.75
    assert normalize_stat_value("4.75")["num"] == 4.75
    assert normalize_stat_value("1.240.510")["num"] == 1240510.0
    assert normalize_stat_value("-")["kind"] == "nil"
    assert normalize_stat_value("0")["kind"] == "number"

def test_cross_publication_detects_tpt_2024_conflict_with_exact_location():
    # Kesra 2024 p.58 has TPT 2024 = 5,03%; Kesra 2025 p.61 has TPT 2024 = 4,75%
    ...

def test_cross_publication_ignores_equivalent_formatting_and_flags_nil_vs_zero():
    # "4,75%" vs "4.75" -> 0 conflicts; "-" vs "0" -> 1 conflict (NIL_VS_ZERO)
    ...

def test_cross_publication_respects_unit_mismatch_and_subperiod_tags():
    # "ribu jiwa" vs "jiwa" -> UNIT_MISMATCH; "Februari 2024" vs "Agustus 2024" -> 0 conflicts
    ...

def test_pdf_vs_api_detects_value_mismatch():
    ...

def test_extraction_anomalies_detects_zero_tables_pub_and_merged_columns():
    ...

def test_chat_blind_spot_detects_false_missing_penduduk_2024():
    # User asks "Berapa jumlah penduduk Kabupaten Demak tahun 2024?"
    # Assistant replies "...tidak tersedia secara eksplisit..."
    # Candidate publication "Kabupaten Demak Dalam Angka 2024" is suggested
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_audit_detectors.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.audit.normalizer'`

- [ ] **Step 3: Implement `modules/audit/normalizer.py`**

Implement:
- `normalize_stat_value`: handles `"-"` / `"..."` / `"N/A"` / `None` -> `kind="nil"`; strips `%` and whitespace; distinguishes Indonesian thousands (`1.240.510` -> `1240510.0`) vs decimal (`4,75` or `4.75` -> `4.75`, `1.234,56` -> `1234.56`).
- `normalize_unit`: maps `"%"` / `"persen"` -> `"persen"`, `"jiwa"` / `"orang"` -> `"orang"`, `"ribu jiwa"` -> `"ribu_orang"`, etc.
- `normalize_indicator_key`: canonicalizes domain aliases (e.g. `tingkat pengangguran terbuka` / `tpt` -> `tpt`, `jumlah penduduk` -> `jumlah_penduduk`, `indeks pembangunan manusia` / `ipm` -> `ipm`, `persentase penduduk miskin` / `kemiskinan` -> `kemiskinan`, `pdrb` -> `pdrb`) plus normalized fallback slug.
- `extract_subperiod_tag`: detects `"februari"`, `"agustus"`, `"maret"`, `"september"`, `"triwulan i..iv"`, `"semester 1..2"`.
- `build_finding_fingerprint`: deterministic SHA-256 prefix over `(finding_type, indicator_key, tahun, kecamatan, sorted(doc_id_a, doc_id_b), row_label, col_label)` so re-runs match prior triage rows.

- [ ] **Step 4: Implement `modules/audit/detectors.py`**

Implement the 4 pure-function detectors (operating on in-memory dicts, zero DB I/O so they are fast and trivially testable):
1. `detect_cross_publication_conflicts(tables)`: groups `pdf_extraction` tables by `(indicator_key, kecamatan, subperiod_tag)`, aligns matching year columns (`2011`..`2029`) and matching row labels across different `doc_id`s, compares `normalize_stat_value`, checks `normalize_unit` (emitting `UNIT_MISMATCH` if units differ), and emits findings with exact `doc_id_a/b`, `doc_title_a/b`, `halaman_a/b`, `table_id_a/b`, `table_number_a/b`, `table_title_a/b`, `row_label`, `col_label`, `value_a`, `value_b`, `diff_display`.
2. `detect_pdf_vs_api_conflicts(tables)`: pairs `source_type IN ('api_statictable', 'api_dynamic')` tables against `pdf_extraction` tables using normalized indicator/title token overlap + entity-row matching + year column matching, flagging cell discrepancies with exact locations.
3. `detect_extraction_anomalies(tables, publications)`: flags publications with `extraction_status == 'PROCESSED'` and `total_tables_extracted == 0` (`EMPTY_EXTRACTION`), plus PDF tables triggering merged-column warnings or duplicate/shifted year sequences (`EXTRACTION_ANOMALY`).
4. `detect_chat_blind_spots(messages, publications, tables)`: groups user+assistant turns where the assistant message matches missing-data phrases (`"tidak tersedia"`, `"tidak ditemukan"`, `"belum tersedia"`, `"tidak tercantum"`), counts occurrences by normalized query topic + extracted year, and attaches matching `candidate_doc_ids` from `publications`/`statistical_tables` that mention the topic/year.

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_audit_detectors.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add modules/audit/normalizer.py modules/audit/detectors.py tests/test_audit_detectors.py
git commit -m "feat(audit): implement statistical normalizer and 4 consistency detectors"
```

---

### Task 3: Audit Runner Orchestrator & Snapshot Job State

**Files:**
- Create: `modules/audit/runner.py`
- Test: `tests/test_audit_runner.py`

**Interfaces:**
- Consumes: `modules.audit.audit_store.AuditStore`, `modules.audit.detectors.*`, `config.database.get_db_cursor`
- Produces:
  - `AuditJobState` (thread-safe status tracker: `IDLE | RUNNING | COMPLETED | FAILED`)
  - `audit_job_state: AuditJobState`
  - `AuditRunner.run_full_audit(trigger_type: str = "manual") -> Dict[str, Any]`

- [ ] **Step 1: Write failing tests for `AuditRunner` and concurrency guard**

```python
# tests/test_audit_runner.py
import pytest
from modules.audit.runner import AuditRunner, AuditAlreadyRunningError

def test_runner_persists_all_four_detector_outputs(monkeypatch):
    # Stub DB loader returning sample publications, statistical_tables, and chat_messages
    # Verify AuditRunner.run_full_audit aggregates findings and calls store.finish_run("COMPLETED", ...)
    ...

def test_runner_rejects_concurrent_audit_run():
    # Simulate audit_job_state.status == "RUNNING" -> raises AuditAlreadyRunningError
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_audit_runner.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.audit.runner'`

- [ ] **Step 3: Implement `modules/audit/runner.py`**

Load `publications`, valid `statistical_tables` (both PDF and Web API), and recent `chat_messages` (e.g. last 1000 turns ordered chronologically per `session_id` + `message_id`), invoke the 4 detectors, deduplicate by `finding_fingerprint`, write via `AuditStore.replace_run_findings`, and guarantee `audit_job_state` transitions to `FAILED` + `store.finish_run(..., "FAILED", ...)` on exception.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_audit_runner.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add modules/audit/runner.py tests/test_audit_runner.py
git commit -m "feat(audit): add AuditRunner orchestrator and concurrency-safe job state"
```

---

### Task 4: Targeted 1-Publication Force Re-sync & Re-embed

**Files:**
- Modify: `modules/ingestion/bps_api_client.py:143-221`
- Modify: `main.py:440-541` (add `resync_single_publication` method on `BPSPipelineOrchestrator`)
- Modify: `api/routers/ingestion.py:200-249`
- Test: `tests/test_targeted_resync.py`

**Interfaces:**
- Consumes: `BPSWebApiClient.download_publication_pdf(..., force: bool = False)`, `BPSPipelineOrchestrator.process_single_pdf`
- Produces:
  - `BPSWebApiClient.download_publication_pdf(self, pub_meta: Dict[str, Any], force: bool = False) -> Optional[Path]`
  - `BPSPipelineOrchestrator.resync_single_publication(self, publication_id: str, force_download: bool = True, progress_callback: Optional[Any] = None) -> Dict[str, Any]`
  - Endpoint `POST /api/ingestion/resync/{publication_id}` (auth-guarded via `check_ingestion_auth`)

- [ ] **Step 1: Write failing tests for forced 1-publication download & targeted re-sync**

```python
# tests/test_targeted_resync.py
from pathlib import Path
from fastapi.testclient import TestClient

def test_download_publication_pdf_force_overwrites_existing_atomically(tmp_path, monkeypatch):
    # Existing cached PDF with old content; force=True downloads new bytes via .tmp -> .pdf
    ...

def test_resync_endpoint_requires_auth_and_returns_404_for_unknown_pub(monkeypatch):
    # Unauthenticated -> 401; authenticated with unknown pub_id -> 404
    ...

def test_resync_single_publication_only_replaces_target_doc_id(monkeypatch):
    # Verifies process_single_pdf is called only for target publication_id (no full catalog scan)
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_targeted_resync.py -v`
Expected: FAIL (`TypeError: download_publication_pdf() got an unexpected keyword argument 'force'` / `404` route missing)

- [ ] **Step 3: Update `download_publication_pdf` in `modules/ingestion/bps_api_client.py`**

Add `force: bool = False` parameter. When `force=False`, keep existing skip-if-cached behavior. When `force=True`, bypass the disk/registry skip checks, stream into a `.tmp` sibling file, verify `%PDF` header + size > 1000 bytes, then atomically replace `target_file_path` via `tmp_path.replace(target_file_path)`.

- [ ] **Step 4: Add `resync_single_publication` in `main.py` and `POST /api/ingestion/resync/{publication_id}` in `api/routers/ingestion.py`**

In `main.py`: look up `publication_id` from PostgreSQL `publications` (or SQLite registry), return `{"status": "NOT_FOUND"}` if missing; when `force_download=True`, fetch fresh metadata via `BPSWebApiClient` (`view/model/publication` or `fetch_publication_page` fallback) and call `download_publication_pdf(pub_meta, force=True)` (falling back to existing `local_file_path` if `force_download=False`), then call `self.process_single_pdf(pdf_path, metadata=...)` (which deletes & replaces ONLY that `pub_id` in `_save_to_postgres` and reuses `embedding_cache`).
In `api/routers/ingestion.py`: expose `POST /api/ingestion/resync/{publication_id}` with `Depends(check_ingestion_auth)`, optional query/body `force_download: bool = True`, returning `404` if `publication_id` does not exist in `publications`, `409` if `ingestion_state.status == "RUNNING"`, or `200` with job details when started in `BackgroundTasks`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_targeted_resync.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add modules/ingestion/bps_api_client.py main.py api/routers/ingestion.py tests/test_targeted_resync.py
git commit -m "feat(ingestion): add targeted 1-publication force re-sync and re-embed"
```

---

### Task 5: Chatbot Authority Override Integration (`RAGFeeder` + `format_rag_context`)

**Files:**
- Modify: `chatbot/rag_feeder.py:286-498`
- Modify: `chatbot/prompt_templates.py:24-46`
- Test: `tests/test_rag_authority_override.py`

**Interfaces:**
- Consumes: `data_authority_rules` table (via `get_db_cursor` with graceful fallback when unavailable)
- Produces:
  - `RAGFeeder._lookup_authority_rules(self, query: str, tahun: Optional[str], daerah: Optional[str]) -> List[Dict[str, Any]]`
  - `RAGFeeder._inject_authoritative_blocks(...)` (prioritizes chunks/tables matching `preferred_doc_id` / `preferred_table_id` and marks `"is_authoritative": True`, `"authority_reason": ...`)
  - Updated `format_rag_context` in `chatbot/prompt_templates.py` rendering `[SUMBER RESMI PRIORITAS ADMIN BPS]` banner on authoritative blocks.

- [ ] **Step 1: Write failing tests for authority rule lookup, chunk pinning, and graceful DB failure**

```python
# tests/test_rag_authority_override.py
from chatbot.rag_feeder import RAGFeeder
from chatbot.prompt_templates import format_rag_context

def test_format_rag_context_marks_authoritative_block():
    text = format_rag_context([{
        "dokumen_sumber": "Indikator Kesejahteraan Rakyat Kabupaten Demak 2025",
        "tahun": "2025",
        "halaman": 61,
        "tipe_konten": "tabel_baris",
        "daerah": "Kabupaten Demak",
        "judul_tabel": "TPT Kabupaten Demak",
        "konten_lengkap": "2024: 4,75%",
        "is_authoritative": True,
        "authority_reason": "Revisi resmi edisi 2025",
    }])
    assert "[SUMBER RESMI PRIORITAS ADMIN BPS]" in text
    assert "Revisi resmi edisi 2025" in text

def test_rag_feeder_prioritizes_preferred_doc_and_survives_db_error(monkeypatch):
    # 1. With matching authority rule for ("tpt", "2024"), preferred_doc_id block is ranked first
    # 2. If authority lookup raises Exception, feed_context still returns normal retrieved blocks
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_rag_authority_override.py -v`
Expected: FAIL (`[SUMBER RESMI PRIORITAS ADMIN BPS]` missing)

- [ ] **Step 3: Update `chatbot/prompt_templates.py` and `chatbot/rag_feeder.py`**

In `chatbot/prompt_templates.py`: if `block.get("is_authoritative")` is truthy, prepend `[SUMBER RESMI PRIORITAS ADMIN BPS]` + `Catatan Otoritas: {authority_reason}` in the reference block header so the LLM prefers it over older conflicting editions.
In `chatbot/rag_feeder.py`: add `_lookup_authority_rules` (wrapped in `try/except`, no-op when `DB_CONNECTION` is not PostgreSQL or table doesn't exist yet), boost/pin matching chunks (and fetch the `preferred_table_id` directly from `statistical_tables` if hybrid search didn't return it in top-K), and preserve existing `timings` instrumentation.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_rag_authority_override.py tests/test_chat_latency.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add chatbot/rag_feeder.py chatbot/prompt_templates.py tests/test_rag_authority_override.py
git commit -m "feat(rag): honor admin data_authority_rules in RAGFeeder and prompt context"
```

---

### Task 6: Audit FastAPI Router & App Registration

**Files:**
- Create: `api/routers/audit.py`
- Modify: `chatbot/api.py:69-115`
- Test: `tests/test_audit_router.py`

**Interfaces:**
- Consumes: `modules.audit.audit_store.AuditStore`, `modules.audit.runner.AuditRunner`, `modules.audit.runner.audit_job_state`, `api.routers.ingestion.check_ingestion_auth`
- Produces HTTP endpoints:
  - `GET /api/audit/summary`
  - `GET /api/audit/findings`
  - `GET /api/audit/findings/{finding_id}`
  - `POST /api/audit/run` (auth-guarded)
  - `GET /api/audit/run-status`
  - `PATCH /api/audit/findings/{finding_id}` (auth-guarded; supports `status`, `resolution_note`, and optional `set_authority_side: "A" | "B"`)
  - `GET /api/audit/authority-rules`
  - `DELETE /api/audit/authority-rules/{rule_id}` (auth-guarded)

- [ ] **Step 1: Write failing router tests**

```python
# tests/test_audit_router.py
from fastapi.testclient import TestClient
from chatbot.api import app

client = TestClient(app)

def test_audit_summary_and_findings_endpoints(monkeypatch):
    # Mock AuditStore -> GET /api/audit/summary and GET /api/audit/findings return 200 with expected keys
    ...

def test_audit_mutating_endpoints_require_auth():
    assert client.post("/api/audit/run").status_code == 401
    assert client.patch("/api/audit/findings/f1", json={"status": "RESOLVED"}).status_code == 401
    assert client.delete("/api/audit/authority-rules/r1").status_code == 401

def test_audit_run_returns_409_when_already_running(monkeypatch):
    # With mock admin token and audit_job_state.status == "RUNNING" -> 409
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_audit_router.py -v`
Expected: FAIL (`404 Not Found` for `/api/audit/summary`)

- [ ] **Step 3: Implement `api/routers/audit.py` and mount in `chatbot/api.py`**

Implement Pydantic request models (`AuditPatchRequest`), validate `status` against `VALID_FINDING_STATUSES` (`400` on invalid value), allow `set_authority_side` (`"A"` or `"B"`) to atomically create/activate a `data_authority_rules` entry when admin marks `VERIFIED_REVISION`, and register `audit_router` in `chatbot/api.py`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_audit_router.py tests/test_backend_api_routers.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add api/routers/audit.py chatbot/api.py tests/test_audit_router.py
git commit -m "feat(api): add /api/audit router for consistency monitoring and triage"
```

---

### Task 7: Admin Command Center Monitoring UI (`/admin/audit`)

**Files:**
- Modify: `frontend/src/lib/api.js`
- Create: `frontend/src/components/admin/audit/AuditFindingDrawer.vue`
- Create: `frontend/src/views/admin/DataAuditView.vue`
- Modify: `frontend/src/router.js:50-80`
- Modify: `frontend/src/layouts/AdminLayout.vue:22-67`
- Test: `frontend/tests/auditApi.test.js`

**Interfaces:**
- Consumes: `/api/audit/*` and `/api/ingestion/resync/{publication_id}` endpoints; existing `PublicationPdfModal.vue` for opening PDF at exact `halaman`
- Produces:
  - `getAuditSummary()`, `getAuditFindings(params)`, `getAuditFindingDetail(findingId)`, `triggerAuditRun()`, `getAuditRunStatus()`, `updateAuditFinding(findingId, payload)`, `getAuthorityRules()`, `deleteAuthorityRule(ruleId)`, `resyncPublication(publicationId, forceDownload)` in `frontend/src/lib/api.js`
  - Admin route `/admin/audit` (`AdminDataAudit`) and sidebar navigation link in `AdminLayout.vue`

- [ ] **Step 1: Write failing JS unit tests for audit & resync API client helpers**

```javascript
// frontend/tests/auditApi.test.js
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  getAuditFindings,
  updateAuditFinding,
  resyncPublication,
} from '../src/lib/api.js';

test('getAuditFindings builds expected query string', async () => {
  // Mock globalThis.fetch, verify URL contains /api/audit/findings?finding_type=CROSS_PUBLICATION&status=OPEN
});

test('updateAuditFinding sends PATCH with Bearer token and JSON body', async () => {
  ...
});

test('resyncPublication posts to /api/ingestion/resync/{id}', async () => {
  ...
});
```

- [ ] **Step 2: Run JS test to verify it fails**

Run: `node --test frontend/tests/auditApi.test.js`
Expected: FAIL (`SyntaxError: The requested module '../src/lib/api.js' does not provide an export named 'getAuditFindings'`)

- [ ] **Step 3: Add audit & resync helpers to `frontend/src/lib/api.js`**

Follow existing `apiFetch` / auth header pattern in `frontend/src/lib/api.js`.

- [ ] **Step 4: Build `AuditFindingDrawer.vue`, `DataAuditView.vue`, and wire route + sidebar**

`DataAuditView.vue` includes:
- **KPI Summary Cards:** Total Konflik Aktif (`OPEN`), Antar-Publikasi PDF, PDF vs Web API, Anomali Ekstraksi, Blind Spot Chatbot, dan Total Terselesaikan (`RESOLVED` / `VERIFIED_REVISION`).
- **Action Header:** Tombol **"Jalankan Audit Sekarang"** (dengan status progress bar polling `getAuditRunStatus`) + tab **Daftar Temuan** & **Aturan Sumber Utama Chatbot (`data_authority_rules`)**.
- **Filter Bar:** Filter `finding_type`, `status`, `severity`, `tahun`, dan search indikator/judul publikasi.
- **Findings Table:** Menampilkan tipe, indikator & tahun, lokasi A (`doc_title_a` + `Hal. X` + `table_number_a`), lokasi B (atau kandidat publikasi untuk blind spot), bagian yang selisih (`row_label` / `col_label`: `value_a` vs `value_b` + `diff_display`), serta badge status.
- **`AuditFindingDrawer.vue`:** Panel detail *side-by-side* A vs B, tombol **"Buka PDF Hal. X"** (memakai `PublicationPdfModal.vue`), form triage (`status`, `resolution_note`), pilihan cepat **"Jadikan Publikasi A / B sebagai Sumber Utama Chatbot"**, serta tombol **"Force Re-sync & Re-embed Publikasi Ini"** (`resyncPublication(docId, true)`).

- [ ] **Step 5: Run JS tests, frontend production build, and full backend test suite**

Run:
- `node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js`
- `npm --prefix frontend run build`
- `pytest -q`

Expected: All JS tests PASS, Vite production build exits 0, and `pytest` exits 0 with zero regressions.

- [ ] **Step 6: Update `README.md` Changelog, commit, and push**

Add changelog entry dated `2026-12-16` in `README.md`, then:
```bash
git add .
git commit -m "feat(audit): add data consistency & blind-spot monitoring dashboard"
git push
```

---

## Self-Review Checklist (Verified)

- **Spec coverage:** Covers (1) inconsistency detection + exact publication/page/table/cell location, (2) KPI counts, (3) 4 detector categories including PDF vs Web API, extraction anomalies, and chatbot blind spots, (4) admin authority override affecting `RAGFeeder`, and (5) targeted 1-publication force re-sync & re-embed without full catalog re-indexing.
- **Type & signature consistency:** `AuditStore`, `AuditRunner`, `api/routers/audit.py`, `api/routers/ingestion.py`, `RAGFeeder`, and `frontend/src/lib/api.js` share matching field names (`finding_id`, `finding_fingerprint`, `finding_type`, `status`, `preferred_doc_id`, `preferred_table_id`, `publication_id`).
- **Scope:** Single cohesive feature module (`modules/audit/` + `/admin/audit`); no unrelated refactoring.
