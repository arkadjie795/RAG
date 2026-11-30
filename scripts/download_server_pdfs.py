"""
Idempotent BPS Demak PDF Archive Downloader for Server & Local Synchronization.

Reads publications from PostgreSQL (`publications`), checks free disk space before
each download (>= 5 GB default guard), skips publications whose PDF already exists
on disk, resolves official direct PDF URLs via `BPSWebApiClient` / BPS Web API
`view/model/publication`, downloads atomically (`.tmp` -> `.pdf`), computes SHA-256,
and updates only `local_file_path`, `file_size_bytes`, `checksum_sha256`, and
`download_status='DOWNLOADED'` in PostgreSQL.
"""
import argparse
import hashlib
import importlib.util
import re
import shutil
import sys
import types
from pathlib import Path
from typing import Any, List, Optional, Tuple
from urllib.parse import quote

import httpx
from loguru import logger

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.database import get_db_cursor
from config.settings import settings

DEFAULT_MIN_FREE_GB = 5.0
MIN_VALID_PDF_BYTES = 1024


def _load_bps_api_client_cls() -> Any:
    """
    Imports `BPSWebApiClient`, bypassing `modules.ingestion.__init__` eager import
    of `bps_scraper` (`bs4`) when BeautifulSoup is not installed in the runtime.
    """
    try:
        from modules.ingestion.bps_api_client import BPSWebApiClient
        return BPSWebApiClient
    except ModuleNotFoundError as exc:
        if exc.name != "bs4":
            raise

    pkg_name = "modules.ingestion"
    if pkg_name not in sys.modules:
        import modules  # noqa: F401
        pkg = types.ModuleType(pkg_name)
        pkg.__path__ = [str(PROJECT_ROOT / "modules" / "ingestion")]
        sys.modules[pkg_name] = pkg

    def _load_submod(sub_name: str, file_path: Path) -> Any:
        if sub_name in sys.modules:
            return sys.modules[sub_name]
        spec = importlib.util.spec_from_file_location(sub_name, file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load {sub_name} from {file_path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[sub_name] = mod
        spec.loader.exec_module(mod)
        return mod

    _load_submod("modules.ingestion.registry", PROJECT_ROOT / "modules" / "ingestion" / "registry.py")
    api_mod = _load_submod("modules.ingestion.bps_api_client", PROJECT_ROOT / "modules" / "ingestion" / "bps_api_client.py")
    return api_mod.BPSWebApiClient


def _redact_api_key(msg: Any, api_key: str) -> str:
    """Scrubs secret BPS API key from logged error messages."""
    text = str(msg)
    if api_key:
        text = text.replace(api_key, "***")
    return text


def _is_valid_pdf_file(path: Path) -> bool:
    """Checks that a file exists, exceeds 1 KB, and contains a %PDF header."""
    if not path.is_file():
        return False
    try:
        if path.stat().st_size <= MIN_VALID_PDF_BYTES:
            return False
        with open(path, "rb") as f:
            return b"%PDF" in f.read(16)
    except OSError:
        return False


def _parse_year_month(release_date: Optional[str], pub_id: str) -> Tuple[str, str]:
    """Extracts (year, month) directory segments from release_date or pub_id."""
    for raw in (release_date or "", pub_id or ""):
        m = re.search(r"(\d{4})-(\d{2})", str(raw))
        if m:
            return m.group(1), m.group(2)
    for raw in (release_date or "", pub_id or ""):
        m = re.search(r"(\d{4})", str(raw))
        if m:
            return m.group(1), "01"
    return "unknown", "01"


def _safe_pub_filename(pub_id: str) -> str:
    """Sanitizes publication_id for safe filename usage without path traversal."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", str(pub_id).strip()).strip("._")
    return cleaned or "publication"


def _build_target_pdf_path(target_root: Path, pub_id: str, release_date: Optional[str]) -> Path:
    """Builds `data_publikasi/demak/<year>/<month>/<pub_id>.pdf`."""
    year, month = _parse_year_month(release_date, pub_id)
    return target_root / year / month / f"{_safe_pub_filename(pub_id)}.pdf"


def _existing_pdf_path(
    local_file_path: Optional[str],
    target_path: Path,
) -> Optional[Path]:
    """Returns existing valid PDF path if either DB `local_file_path` or `target_path` is valid."""
    if local_file_path:
        raw_path = Path(str(local_file_path).strip())
        for candidate in (raw_path, PROJECT_ROOT / raw_path):
            if _is_valid_pdf_file(candidate):
                return candidate
    if _is_valid_pdf_file(target_path):
        return target_path
    return None


def _get_free_disk_bytes(path: Path) -> int:
    """Returns free disk space in bytes for `path` (or its closest existing ancestor)."""
    probe = path
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    return shutil.disk_usage(probe).free


def _compute_sha256(path: Path) -> str:
    """Computes lowercase hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _format_db_local_path(path: Path) -> str:
    """Returns POSIX path relative to PROJECT_ROOT when inside repo for Docker/host portability."""
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def _extract_bps_hex_id(pub_id: str, pdf_url: Optional[str]) -> Optional[str]:
    """Extracts 24-hex BPS publication hash from URL or publication_id when present."""
    for candidate in (pdf_url or "", pub_id or ""):
        match = re.search(r"\b([0-9a-f]{24})\b", candidate, re.IGNORECASE)
        if match:
            return match.group(1)
        match_slash = re.search(r"/([0-9a-f]{24})/", candidate, re.IGNORECASE)
        if match_slash:
            return match_slash.group(1)
    return None


def resolve_direct_pdf_url(
    api_client: Any,
    pub_id: str,
    title: str,
    pdf_url: Optional[str],
) -> Optional[str]:
    """
    Resolves a direct PDF download URL via `BPSWebApiClient` / BPS Web API `view/model/publication`,
    falling back to direct non-HTML `pdf_url` or keyword search via `list/model/publication`.
    """
    api_key = api_client.api_key or ""
    base = api_client.base_url.rstrip("/")
    domain = api_client.domain_id

    # 1. Official BPS Web API view/model/publication lookup when 24-hex ID is available
    bps_hex_id = _extract_bps_hex_id(pub_id, pdf_url)
    if bps_hex_id and api_key:
        view_url = f"{base}/view/model/publication/domain/{domain}/id/{bps_hex_id}/key/{api_key}/"
        try:
            resp = api_client.client.get(view_url)
            if resp.status_code == 200:
                payload = resp.json()
                resolved = (payload.get("data") or {}).get("pdf")
                if resolved:
                    return resolved
        except Exception as exc:
            logger.debug(
                f"[{pub_id}] BPS Web API view/model/publication lookup failed: {_redact_api_key(exc, api_key)}"
            )

    # 2. Direct pdf_url if it is not an HTML landing page
    if pdf_url and not str(pdf_url).strip().lower().endswith(".html"):
        return str(pdf_url).strip()

    # 3. Fallback: search publication catalog by title keyword via BPS Web API
    if title and api_key:
        search_url = (
            f"{base}/list/model/publication/domain/{domain}"
            f"/keyword/{quote(title)}/key/{api_key}/"
        )
        try:
            resp = api_client.client.get(search_url)
            if resp.status_code == 200:
                payload = resp.json()
                data = payload.get("data") or []
                items = data[1] if len(data) > 1 and isinstance(data[1], list) else []
                title_norm = title.strip().lower()
                for item in items:
                    if str(item.get("title", "")).strip().lower() == title_norm and item.get("pdf"):
                        return item["pdf"]
                if items and items[0].get("pdf"):
                    return items[0]["pdf"]
        except Exception as exc:
            logger.debug(
                f"[{pub_id}] BPS Web API keyword search failed: {_redact_api_key(exc, api_key)}"
            )

    return None


def _download_pdf_atomically(url: str, dest: Path, api_key: str = "") -> Optional[Tuple[int, str]]:
    """
    Streams `url` into `<dest>.tmp`, validates %PDF header (> 1 KB), computes SHA-256,
    and atomically renames `.tmp` -> `.pdf`. Returns (file_size_bytes, sha256) or None.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(".pdf.tmp")
    headers = {
        "User-Agent": getattr(settings, "USER_AGENT", "BPS-Demak-Archive-Sync/1.0"),
        "Accept": "application/pdf,*/*",
    }
    try:
        with httpx.Client(headers=headers, timeout=90.0, follow_redirects=True) as client:
            with client.stream("GET", url) as resp:
                if resp.status_code != 200:
                    logger.warning(f"HTTP {resp.status_code} downloading {dest.name}")
                    return None
                with open(tmp_path, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=32768):
                        f.write(chunk)

        if not _is_valid_pdf_file(tmp_path):
            logger.warning(f"Downloaded payload for {dest.name} is not a valid %PDF > 1 KB; discarding.")
            tmp_path.unlink(missing_ok=True)
            return None

        file_size = tmp_path.stat().st_size
        sha256_hex = _compute_sha256(tmp_path)
        tmp_path.replace(dest)
        return file_size, sha256_hex
    except Exception as exc:
        logger.warning(f"Download error for {dest.name}: {_redact_api_key(exc, api_key)}")
        tmp_path.unlink(missing_ok=True)
        return None


def _update_publication_download_record(
    pub_id: str,
    local_file_path: str,
    file_size_bytes: int,
    checksum_sha256: str,
) -> int:
    """Updates ONLY download metadata columns on `publications`."""
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            """
            UPDATE publications
            SET local_file_path = %s,
                file_size_bytes = %s,
                checksum_sha256 = %s,
                download_status = 'DOWNLOADED'
            WHERE publication_id = %s
            """,
            (local_file_path, file_size_bytes, checksum_sha256, pub_id),
        )
        return cur.rowcount


def run_sync(
    limit: Optional[int] = None,
    dry_run: bool = False,
    min_free_gb: float = DEFAULT_MIN_FREE_GB,
    target_root: Optional[Path] = None,
) -> int:
    """Runs idempotent publication PDF archive sync from PostgreSQL."""
    if limit is not None and limit < 0:
        raise ValueError(f"--limit must be >= 0, got {limit}")
    if min_free_gb < 0:
        raise ValueError(f"--min-free-gb must be >= 0, got {min_free_gb}")

    dest_root = target_root or settings.DEMAK_DATA_DIR
    min_free_bytes = int(min_free_gb * (1024 ** 3))

    with get_db_cursor(commit=False) as cur:
        cur.execute(
            """
            SELECT publication_id, title, release_date, pdf_url, local_file_path
            FROM publications
            ORDER BY release_date DESC
            """
        )
        rows = cur.fetchall()

    print(f"Publications in PostgreSQL: {len(rows)}")
    print(f"Target directory: {dest_root}")
    print(f"Mode: {'DRY-RUN (READ-ONLY)' if dry_run else 'LIVE DOWNLOAD'}")
    print(f"Disk safety floor: {min_free_gb:.2f} GB free")

    bps_client_cls = _load_bps_api_client_cls()
    api_client = bps_client_cls(target_dir=dest_root)
    skipped = 0
    downloaded = 0
    failed = 0
    planned = 0
    aborted_low_disk = False

    for pub_id, title, release_date, pdf_url, local_file_path in rows:
        target_path = _build_target_pdf_path(dest_root, pub_id, release_date)
        existing = _existing_pdf_path(local_file_path, target_path)
        if existing is not None:
            skipped += 1
            continue

        if limit is not None and (planned if dry_run else downloaded) >= limit:
            break

        free_bytes = _get_free_disk_bytes(dest_root)
        free_gb = free_bytes / (1024 ** 3)
        if free_bytes < min_free_bytes:
            print(
                f"[ABORT] Free disk space on '{dest_root}' is {free_gb:.2f} GB "
                f"(< {min_free_gb:.2f} GB required). Stopping safely."
            )
            aborted_low_disk = True
            break

        if dry_run:
            planned += 1
            print(f"[DRY-RUN] Would resolve & download [{pub_id}] '{title}' -> {target_path}")
            continue

        direct_url = resolve_direct_pdf_url(
            api_client=api_client,
            pub_id=pub_id,
            title=title or "",
            pdf_url=pdf_url,
        )
        if not direct_url:
            logger.warning(f"[{pub_id}] Could not resolve direct PDF URL; skipping.")
            failed += 1
            continue

        res = _download_pdf_atomically(direct_url, target_path, api_key=api_client.api_key or "")
        if not res:
            failed += 1
            continue

        file_size, sha256_hex = res
        db_path = _format_db_local_path(target_path)
        _update_publication_download_record(
            pub_id=pub_id,
            local_file_path=db_path,
            file_size_bytes=file_size,
            checksum_sha256=sha256_hex,
        )
        downloaded += 1
        print(
            f"[DOWNLOADED] [{pub_id}] -> {db_path} "
            f"({file_size:,} bytes, sha256={sha256_hex[:12]}...)"
        )

    print("-" * 72)
    if dry_run:
        print(f"Summary (dry-run): skipped={skipped}, would_download={planned}, total_rows={len(rows)}")
    else:
        print(
            f"Summary: skipped={skipped}, downloaded={downloaded}, failed={failed}, "
            f"aborted_low_disk={aborted_low_disk}, total_rows={len(rows)}"
        )

    return 1 if (aborted_low_disk and not dry_run) else 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Idempotent BPS Demak PDF archive downloader with free disk-space guard."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of missing PDFs to download (or preview in --dry-run) in this run.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Check existing files and disk space without downloading files or updating PostgreSQL.",
    )
    parser.add_argument(
        "--min-free-gb",
        type=float,
        default=DEFAULT_MIN_FREE_GB,
        help="Minimum free disk space in GB required before each download (default: 5.0).",
    )
    args = parser.parse_args(argv)

    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    try:
        return run_sync(
            limit=args.limit,
            dry_run=args.dry_run,
            min_free_gb=args.min_free_gb,
        )
    except ValueError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
