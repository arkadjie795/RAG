"""
Official BPS Web API Client Module for BPS Demak (Domain 3321).
Directly interfaces with webapi.bps.go.id for authoritative publications and statistical tables,
eliminating HTML scraping and avoiding WAF/bot challenge blocking.
"""
import re
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

import httpx
from loguru import logger

from config.settings import settings
from modules.ingestion.registry import PublicationRegistry


class BPSWebApiClient:
    """Official Web API Client for BPS Kabupaten Demak (Domain 3321)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        domain_id: Optional[str] = None,
        registry: Optional[PublicationRegistry] = None,
        target_dir: Optional[Path] = None
    ):
        self.api_key = api_key or getattr(settings, "BPS_API_KEY", "b73ea5437eb23fb8309858b840029da2")
        self.base_url = (base_url or getattr(settings, "BPS_API_BASE_URL", "https://webapi.bps.go.id/v1/api/")).rstrip("/")
        self.domain_id = domain_id or getattr(settings, "BPS_DOMAIN_ID", "3321")
        self.registry = registry or PublicationRegistry()
        self.target_dir = target_dir or settings.DEMAK_DATA_DIR

        self.client = httpx.Client(
            headers={
                "User-Agent": "BPS-Demak-Command-Center/2.0 (Official API Client)",
                "Accept": "application/json"
            },
            timeout=45.0,
            follow_redirects=True
        )

    def _slugify(self, text: str) -> str:
        """Converts arbitrary strings into safe filenames."""
        text = text.lower()
        text = re.sub(r"[^\w\s-]", "", text)
        text = re.sub(r"[\s_-]+", "_", text)
        return text.strip("_")[:80]

    def test_connection(self) -> bool:
        """Checks if BPS Web API is reachable and API key is valid."""
        try:
            url = f"{self.base_url}/list/model/publication/domain/{self.domain_id}/key/{self.api_key}/"
            resp = self.client.get(url, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                return data.get("status") == "OK"
            return False
        except Exception as e:
            logger.warning(f"[BPSWebApiClient] Connection test failed: {e}")
            return False

    def fetch_publication_page(self, page: int = 1, year: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetches one page of publications from BPS Web API.
        Example: /list/model/publication/domain/3321/page/1/key/...
        """
        if year:
            url = f"{self.base_url}/list/model/publication/domain/{self.domain_id}/page/{page}/year/{year}/key/{self.api_key}/"
        else:
            url = f"{self.base_url}/list/model/publication/domain/{self.domain_id}/page/{page}/key/{self.api_key}/"

        try:
            resp = self.client.get(url)
            if resp.status_code != 200:
                logger.error(f"[BPSWebApiClient] HTTP {resp.status_code} fetching page {page}")
                return {"items": [], "total": 0, "page": page, "pages": 0}

            data = resp.json()
            if data.get("status") != "OK" or not data.get("data"):
                return {"items": [], "total": 0, "page": page, "pages": 0}

            meta = data["data"][0] if len(data["data"]) > 0 else {}
            raw_pubs = data["data"][1] if len(data["data"]) > 1 else []

            cleaned_items = []
            for pub in raw_pubs:
                release_date = pub.get("rl_date") or pub.get("sch_date") or datetime.utcnow().strftime("%Y-%m-%d")
                pub_id = pub.get("pub_id")
                title = pub.get("title", "Publikasi BPS Demak")
                cleaned_items.append({
                    "publication_id": pub_id,
                    "title": title,
                    "release_date": release_date,
                    "category": pub.get("subj") or "Statistik Daerah",
                    "pdf_url": pub.get("pdf"),
                    "cover_url": pub.get("cover"),
                    "abstract": pub.get("abstract"),
                    "file_size": pub.get("size"),
                    "detail_url": f"https://demakkab.bps.go.id/id/publication/{pub_id}"
                })

            return {
                "items": cleaned_items,
                "total": meta.get("total", len(cleaned_items)),
                "page": meta.get("page", page),
                "pages": meta.get("pages", 1),
                "count": meta.get("count", len(cleaned_items))
            }
        except Exception as e:
            logger.error(f"[BPSWebApiClient] Error fetching publication page {page}: {e}")
            return {"items": [], "total": 0, "page": page, "pages": 0}

    def fetch_all_publications(
        self,
        max_pages: int = 5,
        year: Optional[str] = None,
        progress_callback: Optional[Any] = None
    ) -> List[Dict[str, Any]]:
        """Iterates through publication pages up to max_pages."""
        all_items = []
        for p in range(1, max_pages + 1):
            logger.info(f"[BPSWebApiClient] Fetching official publications page {p}/{max_pages}...")
            if progress_callback:
                try:
                    progress_callback(log_msg=f"[Web API] Menghubungi server BPS: membaca katalog halaman {p}/{max_pages}...")
                except Exception:
                    pass
            res = self.fetch_publication_page(page=p, year=year)
            items = res.get("items", [])
            if not items:
                break
            all_items.extend(items)
            if p >= res.get("pages", 1):
                break
            time.sleep(0.3)  # Respect API rate limits gracefully

        logger.info(f"[BPSWebApiClient] Discovered {len(all_items)} publications from BPS Web API.")
        return all_items

    @staticmethod
    def _extract_bps_hex_id(publication_id: str, pdf_url: Optional[str] = None) -> Optional[str]:
        """Extracts a 24-char hex BPS publication ID from publication_id or pdf_url when present."""
        for candidate in (publication_id or "", pdf_url or ""):
            match = re.search(r"(?:^|[/_-])([0-9a-f]{24})(?:$|[/_-])", str(candidate), re.IGNORECASE)
            if match:
                return match.group(1)
            match_word = re.search(r"\b([0-9a-f]{24})\b", str(candidate), re.IGNORECASE)
            if match_word:
                return match_word.group(1)
        return None

    def fetch_publication_detail(
        self,
        publication_id: str,
        title: Optional[str] = None,
        pdf_url: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Fetches fresh metadata (including direct PDF URL) for a single publication via
        `view/model/publication` (when 24-hex ID is available) or title keyword search.
        """
        bps_hex_id = self._extract_bps_hex_id(publication_id, pdf_url)
        if bps_hex_id:
            payload = self._get_api_json(f"view/model/publication/domain/{self.domain_id}/id/{bps_hex_id}")
            data = payload.get("data") if isinstance(payload, dict) else None
            if payload.get("status") == "OK" and isinstance(data, dict):
                resolved_pdf = data.get("pdf") or pdf_url
                return {
                    "publication_id": publication_id,
                    "title": data.get("title") or title or publication_id,
                    "release_date": data.get("rl_date") or data.get("sch_date"),
                    "category": data.get("subj") or "Statistik Daerah",
                    "pdf_url": resolved_pdf,
                    "cover_url": data.get("cover"),
                    "abstract": data.get("abstract"),
                    "file_size": data.get("size"),
                    "detail_url": f"https://demakkab.bps.go.id/id/publication/{bps_hex_id}",
                }

        if title:
            from urllib.parse import quote
            payload = self._get_api_json(
                f"list/model/publication/domain/{self.domain_id}/keyword/{quote(str(title).strip())}"
            )
            parsed = self._extract_list_page(payload)
            items = parsed.get("items") or []
            pub_id_norm = str(publication_id or "").strip()
            title_norm = " ".join(str(title).split()).lower()
            matched = next(
                (
                    it for it in items
                    if it.get("pdf") and (
                        (pub_id_norm and str(it.get("pub_id") or it.get("publication_id") or "").strip() == pub_id_norm)
                        or " ".join(str(it.get("title", "")).split()).lower() == title_norm
                    )
                ),
                None,
            )
            if matched:
                return {
                    "publication_id": publication_id,
                    "title": matched.get("title") or title,
                    "release_date": matched.get("rl_date") or matched.get("sch_date"),
                    "category": matched.get("subj") or "Statistik Daerah",
                    "pdf_url": matched.get("pdf"),
                    "cover_url": matched.get("cover"),
                    "abstract": matched.get("abstract"),
                    "file_size": matched.get("size"),
                }

        return None

    def download_publication_pdf(self, pub_meta: Dict[str, Any], force: bool = False) -> Optional[Path]:
        """
        Directly downloads official PDF stream from BPS Web API.
        Saves locally via atomic .tmp -> .pdf swap and registers in SQLite registry.
        When force=True, bypasses local disk and registry caches and overwrites atomically.
        """
        pub_id = pub_meta["publication_id"]
        title = pub_meta.get("title") or pub_id
        pdf_url = pub_meta.get("pdf_url")
        release_date = pub_meta.get("release_date") or "2026-01-01"

        if not pdf_url:
            logger.warning(f"[BPSWebApiClient] No direct PDF URL for publication [{pub_id}] {title}")
            return None

        # Determine year/month subfolder
        try:
            parts = str(release_date)[:10].split("-")
            year, month = parts[0], parts[1]
            if not (year.isdigit() and month.isdigit()):
                raise ValueError("invalid date")
        except Exception:
            year, month = "2026", "01"

        target_folder = self.target_dir / year / month
        target_folder.mkdir(parents=True, exist_ok=True)

        slug = self._slugify(title)[:60]
        filename = f"{pub_id}_{slug}.pdf" if slug else f"{pub_id}.pdf"
        target_file_path = target_folder / filename
        tmp_file_path = target_file_path.with_suffix(".pdf.tmp")

        if not force:
            # 1. Check existing disk file
            if target_file_path.exists() and target_file_path.stat().st_size > 1000:
                file_size = target_file_path.stat().st_size
                self.registry.register_or_update_metadata(pub_meta)
                self.registry.mark_download_success(pub_id, str(target_file_path), file_size)
                logger.info(f"[BPSWebApiClient] Using cached PDF on disk: {target_file_path.name}")
                return target_file_path

            # 2. Check if already in registry
            if self.registry.is_already_downloaded(pub_id):
                logger.info(f"[BPSWebApiClient] Skipping download (Already downloaded in registry): [{pub_id}] {title}")
                return None

        logger.info(
            f"[BPSWebApiClient] {'Force-downloading' if force else 'Downloading'} official PDF: "
            f"[{pub_id}] '{title}' ({pub_meta.get('file_size', '')})..."
        )
        try:
            with self.client.stream("GET", pdf_url, timeout=90.0) as resp:
                if resp.status_code != 200:
                    logger.warning(f"[BPSWebApiClient] HTTP {resp.status_code} downloading PDF for {pub_id}")
                    self.registry.mark_download_failed(pub_id)
                    return None

                with open(tmp_file_path, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=32768):
                        f.write(chunk)

            # Validate PDF integrity on .tmp before atomic replacement
            if tmp_file_path.exists():
                file_size = tmp_file_path.stat().st_size
                with open(tmp_file_path, "rb") as f:
                    header = f.read(10)
                if b"%PDF" in header and file_size > 1000:
                    tmp_file_path.replace(target_file_path)
                    logger.success(
                        f"[BPSWebApiClient] Successfully downloaded {target_file_path.name} ({file_size:,} bytes)."
                    )
                    self.registry.register_or_update_metadata(pub_meta)
                    self.registry.mark_download_success(
                        publication_id=pub_id,
                        file_path=str(target_file_path),
                        file_size=file_size
                    )
                    return target_file_path
                else:
                    logger.warning(f"[BPSWebApiClient] Downloaded file for {pub_id} is invalid. Removing temp file.")
                    tmp_file_path.unlink(missing_ok=True)

            self.registry.mark_download_failed(pub_id)
            return None
        except Exception as ex:
            logger.error(f"[BPSWebApiClient] Download exception for [{pub_id}]: {self._redact_key(ex)}")
            tmp_file_path.unlink(missing_ok=True)
            self.registry.mark_download_failed(pub_id)
            return None

    def run_api_ingestion(
        self,
        max_pages: int = 2,
        year: Optional[str] = None,
        progress_callback: Optional[Any] = None
    ) -> List[Path]:
        """Runs complete ingestion cycle: discovers from API, downloads new PDFs, returns list of Paths."""
        publications = self.fetch_all_publications(max_pages=max_pages, year=year, progress_callback=progress_callback)
        downloaded_paths = []
        total_pubs = len(publications)

        if progress_callback:
            try:
                progress_callback(
                    phase=f"Web API BPS: Menemukan {total_pubs} publikasi",
                    progress=35,
                    processed=0,
                    total=total_pubs,
                    log_msg=f"[Web API] Menemukan {total_pubs} publikasi resmi di Domain 3321. Memeriksa file unduhan..."
                )
            except Exception:
                pass

        for idx, pub in enumerate(publications, 1):
            title = pub.get("title", "")
            if progress_callback:
                try:
                    progress_callback(
                        phase=f"Mengunduh [{idx}/{total_pubs}]: {title[:30]}...",
                        progress=35 + int((idx / max(1, total_pubs)) * 10),
                        processed=idx,
                        total=total_pubs,
                        log_msg=f"[Unduh {idx}/{total_pubs}] Memeriksa/mengunduh: {title}"
                    )
                except Exception:
                    pass

            path = self.download_publication_pdf(pub)
            if path:
                downloaded_paths.append(path)

        return downloaded_paths

    # ------------------------------------------------------------------
    # Official BPS Statistical Tables API (Taxonomy, Static & Dynamic)
    # ------------------------------------------------------------------

    def _redact_key(self, text: Any) -> str:
        """Scrubs secret BPS API key from any log or exception text."""
        msg = str(text or "")
        if self.api_key:
            msg = msg.replace(self.api_key, "***")
        return msg

    def _get_api_json(self, path: str, timeout: float = 30.0, max_retries: int = 4) -> Dict[str, Any]:
        """Executes a GET request against webapi.bps.go.id with key redaction and 429 backoff."""
        url = f"{self.base_url}/{path.strip('/')}/key/{self.api_key}/"
        for attempt in range(max_retries + 1):
            try:
                if attempt > 0:
                    time.sleep(0.35)
                resp = self.client.get(url, timeout=timeout)
                if resp.status_code in (429, 502, 503, 504):
                    if attempt < max_retries:
                        retry_after = None
                        try:
                            hdrs = getattr(resp, "headers", None) or {}
                            ra_raw = hdrs.get("Retry-After") or hdrs.get("retry-after")
                            if ra_raw:
                                retry_after = float(ra_raw)
                        except (TypeError, ValueError):
                            retry_after = None
                        backoff = min(60.0, 5.0 * (2 ** attempt))
                        delay = max(retry_after, backoff) if retry_after is not None else backoff
                        logger.warning(
                            f"[BPSWebApiClient] HTTP {resp.status_code} rate-limit on {self._redact_key(url)}; "
                            f"retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})"
                        )
                        time.sleep(delay)
                        continue
                    logger.warning(f"[BPSWebApiClient] HTTP {resp.status_code} persisted on {self._redact_key(url)}")
                    return {}
                if resp.status_code != 200:
                    logger.warning(f"[BPSWebApiClient] HTTP {resp.status_code} on {self._redact_key(url)}")
                    return {}
                payload = resp.json()
                if not isinstance(payload, dict):
                    return {}
                if payload.get("status") != "OK":
                    err_msg = payload.get("message") or payload.get("error") or payload.get("status")
                    logger.warning(f"[BPSWebApiClient] API non-OK on {path}: {self._redact_key(err_msg)}")
                    return payload
                return payload
            except Exception as exc:
                if attempt < max_retries and isinstance(exc, httpx.TimeoutException):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                logger.error(f"[BPSWebApiClient] Request error on {path}: {self._redact_key(exc)}")
                return {}
        return {}

    def _extract_list_page(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Extracts pagination metadata and items from standard BPS [meta, items] response."""
        data = payload.get("data")
        if payload.get("status") != "OK" or not isinstance(data, list) or len(data) < 2:
            return {"items": [], "page": 1, "pages": 0, "total": 0}
        meta = data[0] if isinstance(data[0], dict) else {}
        items = data[1] if isinstance(data[1], list) else []
        return {
            "items": items,
            "page": int(meta.get("page", 1) or 1),
            "pages": int(meta.get("pages", 1) or 1),
            "total": int(meta.get("total", len(items)) or len(items)),
        }

    def fetch_subcategories(self) -> List[Dict[str, Any]]:
        """Fetches top-level BPS menu categories (subcat) for the configured domain."""
        payload = self._get_api_json(f"list/model/subcat/lang/ind/domain/{self.domain_id}")
        return self._extract_list_page(payload)["items"]

    def fetch_all_subjects(self, max_pages: int = 20) -> List[Dict[str, Any]]:
        """Fetches all BPS submenu subjects with parent subcat mappings across pages."""
        all_subjects: List[Dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            payload = self._get_api_json(f"list/model/subject/lang/ind/domain/{self.domain_id}/page/{page}")
            parsed = self._extract_list_page(payload)
            items = parsed["items"]
            if not items:
                break
            all_subjects.extend(items)
            if page >= parsed["pages"]:
                break
            time.sleep(0.15)
        return all_subjects

    def fetch_statictable_list(self, page: int = 1, keyword: Optional[str] = None) -> Dict[str, Any]:
        """Fetches one page of static tables (list/model/statictable)."""
        path = f"list/model/statictable/lang/ind/domain/{self.domain_id}/page/{page}"
        if keyword:
            from urllib.parse import quote
            path += f"/keyword/{quote(str(keyword).strip())}"
        payload = self._get_api_json(path)
        return self._extract_list_page(payload)

    def fetch_statictable_detail(self, table_id: Any) -> Dict[str, Any]:
        """Fetches detail payload (HTML table, excel link, sub_id, subcsa) for a static table."""
        time.sleep(0.35)
        payload = self._get_api_json(f"view/model/statictable/lang/ind/domain/{self.domain_id}/id/{table_id}")
        if payload.get("status") != "OK" or payload.get("data-availability") == "list-not-available":
            return {}
        data = payload.get("data")
        return data if isinstance(data, dict) else {}

    def fetch_dynamic_variables(self, page: int = 1, subject_id: Optional[Any] = None) -> Dict[str, Any]:
        """Fetches one page of dynamic statistical variables (list/model/var)."""
        path = f"list/model/var/lang/ind/domain/{self.domain_id}/page/{page}"
        if subject_id is not None:
            path += f"/subject/{subject_id}"
        payload = self._get_api_json(path)
        return self._extract_list_page(payload)

    def fetch_dynamic_years(self, var_id: Any) -> List[Dict[str, Any]]:
        """Fetches available period/year IDs (list/model/th) required by model/data."""
        all_years: List[Dict[str, Any]] = []
        for page in range(1, 10):
            payload = self._get_api_json(f"list/model/th/domain/{self.domain_id}/var/{var_id}/page/{page}")
            parsed = self._extract_list_page(payload)
            items = parsed["items"]
            if not items:
                break
            all_years.extend(items)
            if page >= parsed["pages"]:
                break
        return all_years

    def fetch_dynamic_data(self, var_id: Any, th_param: str) -> Dict[str, Any]:
        """Fetches dynamic table datacontent for a specific th_id batch (max 3 years allowed by BPS API)."""
        time.sleep(0.35)
        payload = self._get_api_json(f"list/model/data/domain/{self.domain_id}/var/{var_id}/th/{th_param}")
        if payload.get("status") != "OK" or payload.get("data-availability") == "list-not-available":
            return {}
        return payload

    def fetch_dynamic_data_all_years(self, var_id: Any, max_years_per_request: int = 3) -> Dict[str, Any]:
        """
        Fetches all available years for a dynamic variable by chunking th_ids
        into batches of at most 3 (enforced by webapi.bps.go.id) and merging datacontent.
        """
        year_items = self.fetch_dynamic_years(var_id)
        if not year_items:
            return {}

        th_ids = [str(item["th_id"]) for item in year_items if item.get("th_id") is not None]
        if not th_ids:
            return {}

        batch_size = max(1, min(3, int(max_years_per_request)))
        merged: Dict[str, Any] = {}
        merged_datacontent: Dict[str, Any] = {}
        seen_tahun: Dict[str, Dict[str, Any]] = {}

        for idx in range(0, len(th_ids), batch_size):
            batch = th_ids[idx:idx + batch_size]
            batch_payload = self.fetch_dynamic_data(var_id, ";".join(batch))
            if not batch_payload or batch_payload.get("status") != "OK":
                continue
            if not merged:
                merged = dict(batch_payload)
            for yr in batch_payload.get("tahun") or []:
                yr_val = str(yr.get("val"))
                seen_tahun[yr_val] = yr
            dc = batch_payload.get("datacontent") or {}
            if isinstance(dc, dict):
                merged_datacontent.update(dc)
            if idx + batch_size < len(th_ids):
                time.sleep(0.15)

        if not merged:
            return {}

        merged["tahun"] = sorted(
            seen_tahun.values(),
            key=lambda x: str(x.get("label") or x.get("th") or x.get("val")),
        )
        merged["datacontent"] = merged_datacontent
        return merged
