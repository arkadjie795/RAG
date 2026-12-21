"""
Ingestion & Scraper Job Controller Router for BPS Demak Data Pipeline.
Executes crawler tasks non-blockingly and exposes real-time state telemetry.
"""
import threading
import time
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Header, Depends, Query, Body
from pydantic import BaseModel
from loguru import logger

router = APIRouter(prefix="/api/ingestion", tags=["Data Ingestion & Scraper Hub"])


def check_ingestion_auth(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Guards ingestion endpoints requiring authenticated Admin session or token."""
    from api.routers.auth import verify_token, is_dev_auth_enabled
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Akses ditolak: Operasi ini memerlukan header 'Authorization: Bearer <token>' Admin BPS."
        )
    token = authorization.replace("Bearer ", "").strip()
    user = verify_token(authorization)
    if user:
        role = (user.get("role") or "admin").strip().lower()
        if role not in ("admin", "staff", "editor", "pegawai"):
            raise HTTPException(
                status_code=403,
                detail="Akses ditolak: Role pengguna tidak memiliki izin Admin BPS."
            )
        return user
    if is_dev_auth_enabled() and token == "dev_token_bps_3321":
        return {"username": "dev_admin", "role": "admin", "source": "dev_token"}
    raise HTTPException(
        status_code=403,
        detail="Akses ditolak: Token autentikasi Admin tidak valid atau telah kedaluwarsa."
    )


class ScraperRunRequest(BaseModel):
    mode: str = "statis"  # statis, all, or pdf
    max_pages: Optional[int] = 2
    pdf_path: Optional[str] = None


class ResyncPublicationRequest(BaseModel):
    force_download: Optional[bool] = None


class IngestionJobState:
    """Thread-safe singleton tracking crawler background execution."""

    def __init__(self):
        self.lock = threading.RLock()
        self.status: str = "IDLE"  # IDLE, RUNNING, COMPLETED, FAILED, STOPPED
        self.mode: str = "statis"
        self.job_id: Optional[str] = None
        self.progress_pct: int = 0
        self.current_phase: str = "Siap dijalankan"
        self.processed_items: int = 0
        self.total_items: int = 0
        self.error_message: Optional[str] = None
        self.started_at: Optional[float] = None
        self.finished_at: Optional[float] = None
        self.cancel_requested: bool = False
        self.recent_logs: list = []

    def _append_log(self, message: str):
        timestamp = time.strftime("%H:%M:%S")
        self.recent_logs.append(f"[{timestamp}] {message}")
        if len(self.recent_logs) > 50:
            self.recent_logs.pop(0)

    def log(self, message: str):
        with self.lock:
            self._append_log(message)

    def reset(self, job_id: str, mode: str):
        with self.lock:
            self.status = "RUNNING"
            self.mode = mode
            self.job_id = job_id
            self.progress_pct = 5
            self.current_phase = "Menginisialisasi pipeline BPS Demak..."
            self.processed_items = 0
            self.total_items = 0
            self.error_message = None
            self.started_at = time.time()
            self.finished_at = None
            self.cancel_requested = False
            self.recent_logs = []
            self._append_log(f"Job '{job_id}' dimulai dengan mode: {mode}")

    def update(self, phase: str, progress: int, processed: int = 0, total: int = 0):
        with self.lock:
            self.current_phase = phase
            self.progress_pct = min(100, max(0, progress))
            if processed:
                self.processed_items = processed
            if total:
                self.total_items = total
            self._append_log(f"{phase} ({self.progress_pct}%)")

    def finish(self, success: bool = True, err: Optional[str] = None):
        with self.lock:
            self.status = "COMPLETED" if success else "FAILED"
            self.finished_at = time.time()
            self.progress_pct = 100 if success else self.progress_pct
            self.current_phase = "Selesai" if success else f"Gagal: {err}"
            self.error_message = err
            self._append_log("Job selesai dengan sukses." if success else f"Job gagal: {err}")

    def to_dict(self) -> Dict[str, Any]:
        with self.lock:
            elapsed = round(time.time() - self.started_at, 1) if self.started_at and not self.finished_at else (
                round(self.finished_at - self.started_at, 1) if self.started_at and self.finished_at else 0
            )
            return {
                "status": self.status,
                "job_id": self.job_id,
                "mode": self.mode,
                "progress_pct": self.progress_pct,
                "current_phase": self.current_phase,
                "processed_items": self.processed_items,
                "total_items": self.total_items,
                "elapsed_seconds": elapsed,
                "error_message": self.error_message,
                "logs": list(self.recent_logs)
            }


# Global job tracker instance
job_manager = IngestionJobState()


def _make_progress_callback():
    def _on_progress(
        phase: Optional[str] = None,
        progress: Optional[int] = None,
        processed: int = 0,
        total: int = 0,
        log_msg: Optional[str] = None
    ):
        if job_manager.cancel_requested:
            raise InterruptedError("Dibatalkan oleh pengguna")
        if phase is not None and progress is not None:
            job_manager.update(phase, progress, processed=processed, total=total)
        if log_msg:
            job_manager.log(log_msg)

    return _on_progress


def _publication_exists(publication_id: str) -> bool:
    """Checks whether publication_id exists in PostgreSQL `publications` or SQLite registry fallback."""
    pub_id = (publication_id or "").strip()
    if not pub_id:
        return False

    from config.settings import settings
    if getattr(settings, "DB_CONNECTION", "").lower() in ("pgsql", "postgres", "postgresql"):
        try:
            from config.database import get_db_cursor
            with get_db_cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM publications WHERE publication_id = %s LIMIT 1;",
                    (pub_id,),
                )
                if cur.fetchone() is not None:
                    return True
        except Exception as exc:
            logger.warning(f"[IngestionRouter] PostgreSQL lookup failed for [{pub_id}]: {exc}")

    try:
        from modules.ingestion.registry import PublicationRegistry
        return PublicationRegistry().get_record_by_id(pub_id) is not None
    except Exception as exc:
        logger.warning(f"[IngestionRouter] SQLite registry lookup failed for [{pub_id}]: {exc}")
        return False


def _run_resync_task(publication_id: str, force_download: bool):
    """Background task executing targeted 1-publication re-sync and re-embed."""
    try:
        job_manager.update(
            f"1. Memulai targeted re-sync untuk '{publication_id}'...",
            10,
            processed=0,
            total=1,
        )
        from main import BPSPipelineOrchestrator

        if job_manager.cancel_requested:
            job_manager.finish(success=False, err="Dibatalkan oleh admin")
            return

        orchestrator = BPSPipelineOrchestrator()
        on_progress = _make_progress_callback()
        result = orchestrator.resync_single_publication(
            publication_id=publication_id,
            force_download=force_download,
            progress_callback=on_progress,
        )

        status = (result or {}).get("status")
        if status == "SUCCESS":
            job_manager.update("4. Memfinalisasi indeks vektor dan tabel PostgreSQL...", 95, processed=1, total=1)
            job_manager.finish(success=True)
        else:
            err = (result or {}).get("error") or f"Targeted re-sync gagal (status: {status or 'UNKNOWN'})."
            job_manager.finish(success=False, err=err)
    except InterruptedError:
        logger.info("[IngestionRouter] Targeted re-sync dihentikan oleh pengguna.")
        job_manager.finish(success=False, err="Job dihentikan oleh pengguna.")
    except Exception as ex:
        logger.error(f"[IngestionRouter] Error executing targeted re-sync for [{publication_id}]: {ex}")
        job_manager.finish(success=False, err=str(ex))


def _run_crawler_task(mode: str, max_pages: int, pdf_path: Optional[str]):
    """Background task invoking master orchestrator pipeline safely."""
    try:
        job_manager.update("1. Memeriksa Web API BPS & status registri...", 10)
        from pathlib import Path
        from main import BPSPipelineOrchestrator

        orchestrator = BPSPipelineOrchestrator()
        job_manager.update(f"2. Menginisialisasi pipeline (Mode: {mode.upper()})...", 25)

        if job_manager.cancel_requested:
            job_manager.finish(success=False, err="Dibatalkan oleh admin")
            return

        _on_progress = _make_progress_callback()

        if mode == "statis":
            batch_count = (max_pages or 2) * 10
            job_manager.update(f"3. Menghubungi Web API BPS Demak (Batch {batch_count} publikasi)...", 35)
            job_manager.log(f"[Info] Menelusuri {batch_count} publikasi terbaru. Setiap dokumen PDF yang diproses akan diekstrak 100% seluruh halamannya.")
            orchestrator.run_mode_statis(max_pages=max_pages, progress_callback=_on_progress)
        elif mode == "all":
            batch_count = (max_pages or 10) * 10
            job_manager.update(f"3. Menjalankan deep ingest Web API BPS ({batch_count} arsip publikasi)...", 35)
            job_manager.log(f"[Info] Menelusuri arsip historis hingga {batch_count} publikasi. Seluruh halaman dokumen PDF akan diekstrak penuh.")
            orchestrator.run_mode_all(max_pages=max_pages, progress_callback=_on_progress)
        elif mode == "api_statictable":
            job_manager.update("3. Menarik Tabel Statis Resmi Web API BPS (Domain 3321)...", 30)
            job_manager.log("[API Tabel Statis] Memuat Menu (subcat) -> Submenu (subject) -> Subsubmenu (subcsa) & tabel HTML resmi BPS.")
            orchestrator.run_mode_api_statictables(max_pages=max_pages, progress_callback=_on_progress)
        elif mode == "api_dynamic":
            job_manager.update("3. Menarik Tabel Dinamis Resmi Web API BPS (Domain 3321)...", 30)
            job_manager.log("[API Tabel Dinamis] Memuat variabel statistik, batch tahun maks. 3 th/request, & hierarki menu BPS.")
            orchestrator.run_mode_api_dynamic_tables(max_pages=max_pages, progress_callback=_on_progress)
        elif mode == "api_all":
            job_manager.update("3a. Menarik Tabel Statis Resmi Web API BPS...", 25)
            orchestrator.run_mode_api_statictables(max_pages=max_pages, progress_callback=_on_progress)
            job_manager.update("3b. Menarik Tabel Dinamis Resmi Web API BPS...", 60)
            orchestrator.run_mode_api_dynamic_tables(max_pages=max_pages, progress_callback=_on_progress)
        elif mode == "pdf" and pdf_path:
            target_path = Path(pdf_path)
            if not target_path.exists():
                job_manager.finish(success=False, err=f"File PDF tidak ditemukan: {pdf_path}")
                return
            job_manager.update(f"3. Mengekstrak dan mengindeks {target_path.name}...", 40)
            orchestrator.process_single_pdf(target_path, progress_callback=_on_progress)
        elif mode in ("test", "single"):
            job_manager.update("3. Menjalankan uji ekstraksi dan indexing single dokumen...", 40)
            orchestrator.run_mode_test(progress_callback=_on_progress)
        else:
            job_manager.update("3. Menjalankan proses pipeline standar...", 35)
            orchestrator.run_mode_statis(max_pages=max_pages, progress_callback=_on_progress)

        job_manager.update("4. Memfinalisasi indeks vektor dan tabel PostgreSQL...", 95)
        job_manager.finish(success=True)
    except InterruptedError:
        logger.info("[IngestionRouter] Job dihentikan oleh pengguna.")
        job_manager.finish(success=False, err="Job dihentikan oleh pengguna.")
    except Exception as ex:
        logger.error(f"[IngestionRouter] Error executing crawl task: {ex}")
        job_manager.finish(success=False, err=str(ex))


@router.get("/status")
def get_ingestion_status(_user: Dict[str, Any] = Depends(check_ingestion_auth)) -> Dict[str, Any]:
    """Returns real-time status, progress percentage, and logs of crawler job."""
    return job_manager.to_dict()


@router.post("/run")
def run_ingestion(
    req: ScraperRunRequest,
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None)
) -> Dict[str, Any]:
    """Triggers crawler execution asynchronously in background thread. Requires Admin Auth."""
    check_ingestion_auth(authorization)
    if job_manager.status == "RUNNING":
        return {
            "status": "ALREADY_RUNNING",
            "message": "Scraper sedang berjalan, tunggu hingga proses selesai.",
            "data": job_manager.to_dict()
        }

    job_id = f"job_{req.mode}_{int(time.time())}"
    job_manager.reset(job_id=job_id, mode=req.mode)

    # Launch in background thread
    threading.Thread(
        target=_run_crawler_task,
        args=(req.mode, req.max_pages or 2, req.pdf_path),
        daemon=True
    ).start()

    return {
        "status": "RUNNING",
        "job_id": job_id,
        "mode": req.mode,
        "message": f"Job scraping '{job_id}' berhasil dipicu di latar belakang."
    }


@router.post("/stop")
def stop_ingestion(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Requests running scraper job to halt. Requires Admin Auth."""
    check_ingestion_auth(authorization)
    if job_manager.status != "RUNNING":
        return {"status": "NOT_RUNNING", "message": "Tidak ada job yang sedang berjalan."}

    job_manager.cancel_requested = True
    job_manager.status = "STOPPED"
    job_manager.log("Admin meminta penghentian scraper.")
    return {"status": "STOPPING", "message": "Permintaan pembatalan job berhasil dikirim."}


@router.post("/resync/{publication_id}")
def resync_publication(
    publication_id: str,
    background_tasks: BackgroundTasks,
    force_download: bool = Query(default=True),
    req: Optional[ResyncPublicationRequest] = Body(default=None),
    _user: Dict[str, Any] = Depends(check_ingestion_auth),
) -> Dict[str, Any]:
    """Triggers targeted re-sync & re-embed for a single publication. Requires Admin Auth."""
    publication_id = publication_id.strip()
    effective_force = req.force_download if (req is not None and req.force_download is not None) else force_download

    with job_manager.lock:
        if job_manager.status == "RUNNING":
            raise HTTPException(
                status_code=409,
                detail="Job ingestion sedang berjalan. Tunggu hingga selesai sebelum memulai targeted re-sync.",
            )

    if not _publication_exists(publication_id):
        raise HTTPException(
            status_code=404,
            detail=f"Publikasi '{publication_id}' tidak ditemukan di database atau registri.",
        )

    with job_manager.lock:
        if job_manager.status == "RUNNING":
            raise HTTPException(
                status_code=409,
                detail="Job ingestion sedang berjalan. Tunggu hingga selesai sebelum memulai targeted re-sync.",
            )
        job_id = f"resync_{publication_id}_{int(time.time())}"
        job_manager.reset(job_id=job_id, mode="resync")

    background_tasks.add_task(_run_resync_task, publication_id, effective_force)

    return {
        "status": "RUNNING",
        "job_id": job_id,
        "mode": "resync",
        "publication_id": publication_id,
        "force_download": effective_force,
        "message": f"Targeted re-sync '{job_id}' untuk publikasi '{publication_id}' dijadwalkan di latar belakang.",
    }
