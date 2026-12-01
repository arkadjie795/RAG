"""
Ingestion module for BPS publications.
"""
from modules.ingestion.registry import PublicationRegistry

try:
    from modules.ingestion.bps_scraper import BPSPublicationScraper
except ImportError:
    BPSPublicationScraper = None  # Legacy Playwright/BS4 scraper optional when using official Web API

__all__ = ["PublicationRegistry", "BPSPublicationScraper"]
