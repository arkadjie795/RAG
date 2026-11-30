"""
Unit tests for human-readable Data & Table Explorer endpoints in api/routers/data_viewer.py.
Uses mocked database cursors so tests run deterministically without requiring live VPN/DB.
Compatible with both pytest and python -m unittest.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from chatbot.api import app
from api.routers.data_viewer import (
    clean_column_headers,
    format_indonesian_number,
    normalize_table_rows,
    strip_rag_narrative_prefix,
    resolve_safe_publication_pdf_path,
)

client = TestClient(app)


class TestDataViewerHumanReadable(unittest.TestCase):
    def test_clean_headers_preserves_length(self):
        raw = ["Kecamatan", "Penduduk__Laki_laki", "", None]
        cleaned = clean_column_headers(raw)
        self.assertEqual(len(cleaned), 4)
        self.assertEqual(cleaned, ["Kecamatan", "Penduduk Laki laki", "Kolom 3", "Kolom 4"])

    def test_format_indonesian_cell_preserves_zero_and_nil(self):
        self.assertEqual(format_indonesian_number(0), ("0", "ZERO"))
        self.assertEqual(format_indonesian_number(0.0), ("0", "ZERO"))
        self.assertEqual(format_indonesian_number(False), ("False", "TEXT"))
        self.assertEqual(format_indonesian_number(12345), ("12.345", "NORMAL"))
        self.assertEqual(format_indonesian_number(12345.67), ("12.345,67", "NORMAL"))
        self.assertEqual(format_indonesian_number("-"), ("-", "NIL"))
        self.assertEqual(format_indonesian_number(None), ("-", "NIL"))
        self.assertEqual(format_indonesian_number("..."), ("...", "NIL"))
        self.assertEqual(format_indonesian_number("Mranggen"), ("Mranggen", "TEXT"))

    def test_align_table_rows_dict_and_list(self):
        raw_headers = ["Kecamatan", "Laki_laki", "Perempuan"]
        dict_rows = [{"Perempuan": 1000, "Kecamatan": "Bonang", "Laki_laki": None}]
        aligned_dict = normalize_table_rows(raw_headers, dict_rows)
        self.assertEqual([c["display"] for c in aligned_dict[0]["cells"]], ["Bonang", "-", "1.000"])
        self.assertEqual([c["status"] for c in aligned_dict[0]["cells"]], ["TEXT", "NIL", "NORMAL"])

        list_rows = [["Demak", 0, 2500.5]]
        aligned_list = normalize_table_rows(raw_headers, list_rows)
        self.assertEqual([c["display"] for c in aligned_list[0]["cells"]], ["Demak", "0", "2.500,5"])
        self.assertEqual([c["status"] for c in aligned_list[0]["cells"]], ["TEXT", "ZERO", "NORMAL"])

    def test_export_table_csv_utf8_bom(self):
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (
            "pub1_t1",
            "pub1",
            "Tabel 1.1 Luas Wilayah",
            5,
            "2025",
            "Kabupaten Demak",
            1,
            3,
            ["Kecamatan", "Luas__km2", "Rumus"],
            [{"Luas__km2": 12.5, "Kecamatan": "Sayung", "Rumus": "=SUM(A1)"}],
            "km2",
            "BPS Demak",
            "",
            None,
        )
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/table/pub1_t1/export")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("text/csv", resp.headers["content-type"])
            self.assertTrue(resp.content.startswith(b"\xef\xbb\xbf"))
            text = resp.content.decode("utf-8-sig")
            self.assertIn("Kecamatan", text)
            self.assertIn("Sayung", text)
            self.assertIn("12,5", text)
            self.assertIn("'=SUM(A1)", text)

    def test_clean_narrative_text_strips_rag_prefix(self):
        raw = "[Kabupaten Demak Dalam Angka 2026 - Kabupaten Demak | BAB I - Umum (Hal. 5)]: Wilayah Kabupaten Demak terdiri atas 14 kecamatan."
        self.assertEqual(
            strip_rag_narrative_prefix(raw),
            "Wilayah Kabupaten Demak terdiri atas 14 kecamatan.",
        )

    def test_conversion_preview_handles_empty_sections(self):
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (
            "pub1", "Demak Dalam Angka 2026", "2026-02-28", "Statistik Umum", 0, 0
        )
        mock_cur.fetchall.side_effect = [[], []]
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/publication/pub1/conversion-preview")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["success"])
            self.assertEqual(data["publication"]["doc_id"], "pub1")
            self.assertEqual(data["narratives"], [])
            self.assertEqual(data["tables"], [])

    def test_tables_endpoint_includes_doc_title(self):
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (1,)
        mock_cur.fetchall.return_value = [
            (
                "pub1_t1",
                "pub1",
                "Demak Dalam Angka 2026",
                "t1",
                "Tabel 1.1 Luas Wilayah",
                10,
                "2025",
                "Umum",
                "Kabupaten Demak",
                14,
                3,
                "km2",
                "BPS",
                None,
            )
        ]
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/tables?limit=5")
            self.assertEqual(resp.status_code, 200)
            item = resp.json()["items"][0]
            self.assertEqual(item["doc_title"], "Demak Dalam Angka 2026")
            self.assertEqual(item["table_number"], "t1")

    def test_publication_pdf_missing_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            outside = base.parent / "secret.pdf"
            self.assertIsNone(resolve_safe_publication_pdf_path(str(outside), allowed_roots=[base]))
            self.assertIsNone(resolve_safe_publication_pdf_path(str(base / "nonexistent.pdf"), allowed_roots=[base]))

            mock_cur = MagicMock()
            mock_cur.fetchone.return_value = ("pub1", "Demak Dalam Angka", "", "")
            mock_ctx = MagicMock()
            mock_ctx.__enter__.return_value = mock_cur
            mock_ctx.__exit__.return_value = False
            with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
                resp = client.get("/api/data/publication/pub1/pdf")
                self.assertEqual(resp.status_code, 404)

    def test_publication_pdf_serves_valid_local_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_file = Path(tmpdir) / "demak_sample.pdf"
            pdf_file.write_bytes(b"%PDF-1.4\n%test\n")

            mock_cur = MagicMock()
            mock_cur.fetchone.return_value = ("pub1", "Demak Dalam Angka 2026", str(pdf_file), "https://demakkab.bps.go.id/sample.pdf")
            mock_ctx = MagicMock()
            mock_ctx.__enter__.return_value = mock_cur
            mock_ctx.__exit__.return_value = False

            with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx), \
                 patch("api.routers.data_viewer._get_allowed_pdf_roots", return_value=[Path(tmpdir)]):
                resp = client.get("/api/data/publication/pub1/pdf")
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.headers["content-type"], "application/pdf")
                self.assertIn("inline", resp.headers.get("content-disposition", ""))
                self.assertTrue(resp.content.startswith(b"%PDF-1.4"))


if __name__ == "__main__":
    unittest.main()
