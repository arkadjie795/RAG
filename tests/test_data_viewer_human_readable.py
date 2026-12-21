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
    is_valid_statistical_table,
    is_watermark_garbage_table,
    detect_merged_column_warning,
    _valid_table_sql,
)

client = TestClient(app)
ADMIN_HEADERS = {"Authorization": "Bearer dev_token_bps_3321"}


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

    def test_year_column_does_not_add_thousand_separator(self):
        rows = normalize_table_rows(
            ["Tahun", "Jumlah_Penduduk"],
            [[2021, 2021], [2025, 105432]],
        )
        self.assertEqual([c["display"] for c in rows[0]["cells"]], ["2021", "2.021"])
        self.assertEqual([c["status"] for c in rows[0]["cells"]], ["NORMAL", "NORMAL"])
        self.assertEqual([c["display"] for c in rows[1]["cells"]], ["2025", "105.432"])
        self.assertEqual([c["status"] for c in rows[1]["cells"]], ["NORMAL", "NORMAL"])

        # Whole-float year in dict row and other year header variants
        dict_rows = normalize_table_rows(
            ["Periode_Data", "Tahun_Survei", "Nilai"],
            [{"Periode_Data": 2024.0, "Tahun_Survei": 2023, "Nilai": 2023}],
        )
        self.assertEqual([c["display"] for c in dict_rows[0]["cells"]], ["2024", "2023", "2.023"])

    def test_export_table_csv_utf8_bom(self):
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (
            "pub1_t1",
            "pub1",
            "Tabel 1.1 Luas Wilayah",
            5,
            "2025",
            "Kabupaten Demak",
            2,
            4,
            ["Kecamatan", "Luas__km2", "Rumus", "MinusFormula"],
            [
                {"Luas__km2": 12.5, "Kecamatan": "Sayung", "Rumus": "=SUM(A1)", "MinusFormula": "-1+SUM(A1)"},
                {"Luas__km2": -1234.5, "Kecamatan": "Bonang", "Rumus": "+1+2", "MinusFormula": "-5"},
            ],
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
            assert "text/csv" in resp.headers["content-type"]
            self.assertTrue(resp.content.startswith(b"\xef\xbb\xbf"))
            text = resp.content.decode("utf-8-sig")
            self.assertIn("Kecamatan", text)
            self.assertIn("Sayung", text)
            self.assertIn("12,5", text)
            self.assertIn("'=SUM(A1)", text)
            self.assertIn("'-1+SUM(A1)", text)
            self.assertIn("'+1+2", text)
            self.assertIn("-1.234,5", text)
            self.assertIn("-5", text)

    def test_get_table_detail_aligned_and_not_found(self):
        mock_cur = MagicMock()
        mock_cur.fetchone.side_effect = [
            (
                "pub1_t1",
                "pub1",
                "Tabel 1.1 Penduduk",
                12,
                "2025",
                "Umum",
                "Kabupaten Demak",
                1,
                3,
                ["Kecamatan", "Laki_laki", "Perempuan"],
                [{"Perempuan": 1500, "Kecamatan": "Mranggen", "Laki_laki": 0}],
                "Jiwa",
                "BPS Demak",
                "Catatan uji",
                None,
                "https://demakkab.bps.go.id/pub1.pdf",
            ),
            ("Representasi teks AI untuk tabel ini",),
        ]
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/table/pub1_t1", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            payload = resp.json()["data"]
            self.assertEqual(payload["headers"], ["Kecamatan", "Laki laki", "Perempuan"])
            self.assertEqual(payload["rows"], [["Mranggen", 0, 1500]])
            self.assertEqual(
                [c["display"] for c in payload["structured_rows"][0]["cells"]],
                ["Mranggen", "0", "1.500"],
            )
            self.assertEqual(payload["pdf_url"], "https://demakkab.bps.go.id/pub1.pdf")
            self.assertIn("1 baris dan 3 kolom", payload["summary_text_human"])

        # 404 test
        mock_cur_404 = MagicMock()
        mock_cur_404.fetchone.return_value = None
        mock_ctx_404 = MagicMock()
        mock_ctx_404.__enter__.return_value = mock_cur_404
        mock_ctx_404.__exit__.return_value = False
        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx_404):
            resp_404 = client.get("/api/data/table/missing_id", headers=ADMIN_HEADERS)
            self.assertEqual(resp_404.status_code, 404)

    def test_clean_narrative_text_strips_rag_prefix(self):
        raw = "[Kabupaten Demak Dalam Angka 2026 - Kabupaten Demak | BAB I - Umum (Hal. 5)]: Wilayah Kabupaten Demak terdiri atas 14 kecamatan."
        self.assertEqual(
            strip_rag_narrative_prefix(raw),
            "Wilayah Kabupaten Demak terdiri atas 14 kecamatan.",
        )

    def test_conversion_preview_handles_empty_and_populated_sections(self):
        # Empty case + 404
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (
            "pub1", "Demak Dalam Angka 2026", "2026-02-28", "Statistik Umum", 0, 0, "https://demakkab.bps.go.id/pub1.pdf"
        )
        mock_cur.fetchall.side_effect = [[], []]
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/publication/pub1/conversion-preview", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["success"])
            self.assertEqual(data["publication"]["doc_id"], "pub1")
            self.assertEqual(data["publication"]["pdf_url"], "https://demakkab.bps.go.id/pub1.pdf")
            self.assertEqual(data["narratives"], [])
            self.assertEqual(data["tables"], [])

        # Populated case: 1 narrative, 1 valid table (6 rows -> truncated to 5), 1 invalid narrative-fragment table
        mock_cur_pop = MagicMock()
        mock_cur_pop.fetchone.return_value = (
            "pub2", "Demak Dalam Angka 2026", "2026-02-28", "Statistik Umum", 2, 10, "https://demakkab.bps.go.id/pub2.pdf"
        )
        six_rows = [{"Kecamatan": f"Kec {i}", "Total": i * 1000} for i in range(1, 7)]
        mock_cur_pop.fetchall.side_effect = [
            [("txt_1", 3, "[Demak - Kab | BAB I - Umum (Hal. 3)]: Deskripsi wilayah Demak.", {"bab": "BAB I", "sub_bab": "Geografi"})],
            [
                ("pub2_t1", "Tabel 1.1 Jumlah Penduduk", 10, "2025", "Kabupaten Demak", 6, 2, "Jiwa", "BPS", ["Kecamatan", "Total"], six_rows),
                ("pub2_t2", "Penduduk adalah semua orang yang berdomisili...", 2, "2025", "Kabupaten Demak", 1, 1, "", "BPS", ["Teks"], [["abc"]]),
            ],
        ]
        mock_ctx_pop = MagicMock()
        mock_ctx_pop.__enter__.return_value = mock_cur_pop
        mock_ctx_pop.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx_pop):
            resp = client.get("/api/data/publication/pub2/conversion-preview", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(len(data["narratives"]), 1)
            self.assertEqual(data["narratives"][0]["teks_bersih"], "Deskripsi wilayah Demak.")
            self.assertEqual(data["narratives"][0]["bab"], "BAB I")
            self.assertEqual(len(data["tables"]), 1)
            self.assertEqual(len(data["tables"][0]["preview_rows"]), 5)
            self.assertEqual(data["tables"][0]["preview_rows"][0]["cells"][1]["display"], "1.000")

    def test_tables_endpoint_includes_doc_title_and_doc_id_filter(self):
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
            resp = client.get("/api/data/tables?limit=5&doc_id=pub1", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            item = resp.json()["items"][0]
            self.assertEqual(item["doc_title"], "Demak Dalam Angka 2026")
            self.assertEqual(item["table_number"], "t1")
            # Verify doc_id filter was passed in SQL parameters
            executed_params = mock_cur.execute.call_args_list[0][0][1]
            self.assertIn("pub1", executed_params)

    def test_publication_pdf_missing_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            outside = base.parent / "secret.pdf"
            outside.write_bytes(b"%PDF-1.4\nsecret")
            txt_inside = base / "notes.txt"
            txt_inside.write_text("not a pdf", encoding="utf-8")

            self.assertIsNone(resolve_safe_publication_pdf_path(str(outside), allowed_roots=[base]))
            self.assertIsNone(resolve_safe_publication_pdf_path("../secret.pdf", allowed_roots=[base]))
            self.assertIsNone(resolve_safe_publication_pdf_path(str(txt_inside), allowed_roots=[base]))
            self.assertIsNone(resolve_safe_publication_pdf_path(str(base / "nonexistent.pdf"), allowed_roots=[base]))

            mock_cur = MagicMock()
            mock_cur.fetchone.return_value = ("pub1", "Demak Dalam Angka", str(outside), "")
            mock_ctx = MagicMock()
            mock_ctx.__enter__.return_value = mock_cur
            mock_ctx.__exit__.return_value = False
            with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx), \
                 patch("api.routers.data_viewer._get_allowed_pdf_roots", return_value=[base]):
                resp = client.get("/api/data/publication/pub1/pdf")
                self.assertEqual(resp.status_code, 404)
            outside.unlink(missing_ok=True)

    def test_publication_pdf_serves_valid_local_file_and_head(self):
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
                head_resp = client.head("/api/data/publication/pub1/pdf")
                self.assertEqual(head_resp.status_code, 200)
                self.assertEqual(head_resp.headers["content-type"], "application/pdf")
                self.assertEqual(head_resp.content, b"")

                resp = client.get("/api/data/publication/pub1/pdf")
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.headers["content-type"], "application/pdf")
                self.assertIn("inline", resp.headers.get("content-disposition", ""))
                self.assertTrue(resp.content.startswith(b"%PDF-1.4"))

    def test_publication_pdf_remaps_cross_machine_data_publikasi_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data_publikasi"
            nested = data_dir / "demak" / "2026" / "09"
            nested.mkdir(parents=True)
            pdf_file = nested / "sample_demak.pdf"
            pdf_file.write_bytes(b"%PDF-1.4\n%cross-machine\n")

            foreign_windows_path = (
                r"C:\Users\arkadjie\Documents\RAG\data_publikasi\demak\2026\09\sample_demak.pdf"
            )
            foreign_linux_path = "/app/data_publikasi/demak/2026/09/sample_demak.pdf"
            traversal_path = r"C:\Users\arkadjie\data_publikasi\..\..\secret.pdf"

            self.assertEqual(
                resolve_safe_publication_pdf_path(foreign_windows_path, allowed_roots=[data_dir]),
                pdf_file.resolve(),
            )
            self.assertEqual(
                resolve_safe_publication_pdf_path(foreign_linux_path, allowed_roots=[data_dir]),
                pdf_file.resolve(),
            )
            self.assertIsNone(
                resolve_safe_publication_pdf_path(traversal_path, allowed_roots=[data_dir]),
            )

    def test_rejects_generic_tabel_statistik_and_watermark_cells(self):
        self.assertFalse(
            is_valid_statistical_table(
                "Tabel Statistik",
                cols=["Kolom 1", "d i"],
                records=[{"Kolom 1": "s p b", "d i": "o g"}],
            )
        )
        # Generic title alone without digit after Tabel must also be rejected
        self.assertFalse(is_valid_statistical_table("Tabel Statistik"))
        # Watermark garbage cells must be rejected even if title has a number
        self.assertFalse(
            is_valid_statistical_table(
                "Tabel 1.1 Sampah Watermark",
                cols=["Kolom 1", ". b a"],
                records=[{"Kolom 1": "k k", ". b a": "a m e"}],
            )
        )
        # High density (>=60%) 1-2 char non-numeric tokens and zero real numbers
        self.assertTrue(
            is_watermark_garbage_table(
                cols=["Kolom 1", "Kolom 2"],
                records=[{"Kolom 1": "x y", "Kolom 2": "z q"}],
            )
        )

    def test_keeps_legit_short_code_tables_with_numbers(self):
        self.assertTrue(
            is_valid_statistical_table(
                "Tabel 4.1 Jumlah Siswa Menurut Jenjang",
                cols=["Jenjang", "L", "P"],
                records=[{"Jenjang": "SD", "L": 1240, "P": 1190}],
            )
        )
        # Legitimate table with NIL ('-') dashes must not be mistaken for watermark tokens
        self.assertFalse(
            is_watermark_garbage_table(
                cols=["Kecamatan", "Banjir", "Longsor"],
                records=[{"Kecamatan": "Sayung", "Banjir": "-", "Longsor": "-"}],
            )
        )

    def test_detect_merged_column_warning(self):
        warning = detect_merged_column_warning(
            [{"Kecamatan": "Demak", "Nilai": "18 18 0 0"}]
        )
        self.assertIsNotNone(warning)
        self.assertTrue(len(warning.strip()) > 0)

        # Multi-separator Indonesian numbers (millions) must also trigger warning
        million_warning = detect_merged_column_warning(
            [{"Indikator": "Pengeluaran", "Nilai": "26.572.352 1.007.436"}]
        )
        self.assertIsNotNone(million_warning)

        million_triple = detect_merged_column_warning(
            [{"Indikator": "Pengeluaran", "Nilai": "26.572.352 1.007.436 500.000"}]
        )
        self.assertIsNotNone(million_triple)

        clean_warning = detect_merged_column_warning(
            [{"Kecamatan": "Demak", "Nilai": 18}, {"Kecamatan": "Sayung", "Nilai": "18"}]
        )
        self.assertIsNone(clean_warning)

    def test_quality_warning_surfaced_in_table_detail_and_conversion_preview(self):
        # /api/data/table/{table_id} with merged numeric cells
        mock_cur = MagicMock()
        mock_cur.fetchone.side_effect = [
            (
                "pub1_t9",
                "pub1",
                "Tabel 2.1 Jumlah Sekolah",
                15,
                "2024",
                "Umum",
                "Kabupaten Demak",
                1,
                2,
                ["Kecamatan", "Gabungan"],
                [{"Kecamatan": "Mranggen", "Gabungan": "18 18 0 0"}],
                "Unit",
                "BPS Demak",
                "",
                None,
                "",
            ),
            ("Representasi teks",),
        ]
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/table/pub1_t9", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            payload = resp.json()["data"]
            self.assertIsNotNone(payload["quality_warning"])
            self.assertIn("tergabung", payload["quality_warning"].lower())

        # /api/data/publication/{doc_id}/conversion-preview surfaces quality_warning
        mock_cur_prev = MagicMock()
        mock_cur_prev.fetchone.return_value = (
            "pub1", "Demak Dalam Angka 2024", "2024-02-28", "Statistik Umum", 1, 5, ""
        )
        mock_cur_prev.fetchall.side_effect = [
            [],
            [
                ("pub1_t9", "Tabel 2.1 Jumlah Sekolah", 15, "2024", "Kabupaten Demak", 1, 2, "Unit", "BPS", ["Kecamatan", "Gabungan"], [{"Kecamatan": "Mranggen", "Gabungan": "18 18 0 0"}]),
            ],
        ]
        mock_ctx_prev = MagicMock()
        mock_ctx_prev.__enter__.return_value = mock_cur_prev
        mock_ctx_prev.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx_prev):
            resp = client.get("/api/data/publication/pub1/conversion-preview", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            tables = resp.json()["tables"]
            self.assertEqual(len(tables), 1)
            self.assertIsNotNone(tables[0]["quality_warning"])

    def test_valid_table_sql_consistent_across_endpoints(self):
        sql_no_alias = _valid_table_sql()
        sql_st_alias = _valid_table_sql("st")
        self.assertIn("table_title", sql_no_alias)
        self.assertIn("st.table_title", sql_st_alias)
        self.assertIn(r"^(tabel|table)\s+\d", sql_no_alias)
        self.assertIn("tabel\\s+statistik", sql_no_alias)

        # Verify /publications, /verify, and /tables embed the unified predicate
        mock_cur_pubs = MagicMock()
        mock_cur_pubs.fetchone.side_effect = [(0,), (0,)]
        mock_cur_pubs.fetchall.return_value = []
        mock_ctx_pubs = MagicMock()
        mock_ctx_pubs.__enter__.return_value = mock_cur_pubs
        mock_ctx_pubs.__exit__.return_value = False
        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx_pubs):
            client.get("/api/data/publications", headers=ADMIN_HEADERS)
            pubs_sql = " ".join(c[0][0] for c in mock_cur_pubs.execute.call_args_list)
            self.assertIn(sql_no_alias.strip(), pubs_sql)

        mock_cur_ver = MagicMock()
        mock_cur_ver.fetchone.return_value = ("pub1", "Demak Dalam Angka", "2025", "Umum", "", 0, "", "completed", "completed", "", 0, 0, None)
        mock_ctx_ver = MagicMock()
        mock_ctx_ver.__enter__.return_value = mock_cur_ver
        mock_ctx_ver.__exit__.return_value = False
        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx_ver):
            client.get("/api/data/publication/pub1/verify", headers=ADMIN_HEADERS)
            ver_sql = mock_cur_ver.execute.call_args_list[0][0][0]
            self.assertIn(sql_no_alias.strip(), ver_sql)

        mock_cur_tbl = MagicMock()
        mock_cur_tbl.fetchone.return_value = (0,)
        mock_cur_tbl.fetchall.return_value = []
        mock_ctx_tbl = MagicMock()
        mock_ctx_tbl.__enter__.return_value = mock_cur_tbl
        mock_ctx_tbl.__exit__.return_value = False
        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx_tbl):
            client.get("/api/data/tables", headers=ADMIN_HEADERS)
            tbl_sql = mock_cur_tbl.execute.call_args_list[0][0][0]
            self.assertIn(sql_st_alias.strip(), tbl_sql)
            self.assertIn("pdf_extraction", tbl_sql)

    def test_bps_tables_endpoint_returns_taxonomy_and_facets(self):
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (1,)
        mock_cur.fetchall.side_effect = [
            [
                (
                    "bps_dyn_296",
                    "bps_api_dynamic_3321",
                    "Katalog Tabel Dinamis Web API BPS Kabupaten Demak (3321)",
                    "API-D-296",
                    "Jumlah Menara Telekomunikasi Menurut Kecamatan",
                    "2023",
                    "Kabupaten Demak",
                    15,
                    2,
                    "Unit",
                    "BPS Demak",
                    "bps_api_dynamic",
                    "Ekonomi dan Perdagangan",
                    "Komunikasi",
                    "Ilmu Pengetahuan, Teknologi, dan Inovasi",
                    {"subcat_id": 2, "sub_id": 2, "subcsa_id": 538},
                    None,
                )
            ],
            [("Ekonomi dan Perdagangan", "Komunikasi", "Ilmu Pengetahuan, Teknologi, dan Inovasi", "bps_api_dynamic", 1)],
        ]
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/bps-tables?menu_name=Ekonomi%20dan%20Perdagangan", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertTrue(body["success"])
            self.assertEqual(body["total"], 1)
            item = body["items"][0]
            self.assertEqual(item["menu_name"], "Ekonomi dan Perdagangan")
            self.assertEqual(item["submenu_name"], "Komunikasi")
            self.assertEqual(item["subsubmenu_name"], "Ilmu Pengetahuan, Teknologi, dan Inovasi")
            self.assertEqual(item["source_type"], "bps_api_dynamic")
            self.assertIn("Ekonomi dan Perdagangan", body["facets"]["menus"])
            self.assertIn("Komunikasi", body["facets"]["submenus"])

    def test_bps_table_cross_check_matches_pdf_tables(self):
        mock_cur = MagicMock()
        # 1) API table detail query
        # 2) Candidate PDF tables search query
        # 3) Selected PDF table full detail query
        mock_cur.fetchone.side_effect = [
            (
                "bps_dyn_296",
                "bps_api_dynamic_3321",
                "Katalog Tabel Dinamis Web API BPS Kabupaten Demak",
                "Jumlah Menara Telekomunikasi Menurut Kecamatan",
                "2023",
                "Kabupaten Demak",
                ["Kecamatan", "2023"],
                [{"Kecamatan": "Mranggen", "2023": 57}, {"Kecamatan": "Bonang", "2023": 14}],
                "Unit",
                "Diskominfo Demak",
                "",
                "bps_api_dynamic",
                "Ekonomi dan Perdagangan",
                "Komunikasi",
                "Ilmu Pengetahuan, Teknologi, dan Inovasi",
                {"var_id": "296"},
            ),
            (
                "pub_pdf_1_p45_t1",
                "pub_pdf_1",
                "Kabupaten Demak Dalam Angka 2024",
                "Tabel 8.1.1 Banyaknya Menara Telekomunikasi Menurut Kecamatan",
                45,
                "2023",
                "Kabupaten Demak",
                ["Kecamatan", "Jumlah Menara"],
                [{"Kecamatan": "Mranggen", "Jumlah Menara": 57}, {"Kecamatan": "Bonang", "Jumlah Menara": 15}],
                "Unit",
                "BPS Demak",
                "",
            ),
        ]
        mock_cur.fetchall.return_value = [
            (
                "pub_pdf_1_p45_t1",
                "pub_pdf_1",
                "Kabupaten Demak Dalam Angka 2024",
                "Tabel 8.1.1 Banyaknya Menara Telekomunikasi Menurut Kecamatan",
                45,
                "2023",
                "Kabupaten Demak",
                2,
                2,
                "Unit",
                "BPS Demak",
                [],
            )
        ]
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
            resp = client.get("/api/data/bps-tables/bps_dyn_296/cross-check", headers=ADMIN_HEADERS)
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertTrue(body["success"])
            self.assertEqual(body["api_table"]["menu_name"], "Ekonomi dan Perdagangan")
            self.assertEqual(len(body["candidates"]), 1)
            self.assertEqual(body["candidates"][0]["table_id"], "pub_pdf_1_p45_t1")
            self.assertIsNotNone(body["selected_pdf_table"])
            self.assertGreaterEqual(len(body["row_comparison"]), 2)
            self.assertEqual(body["row_comparison"][0]["entity"], "Mranggen")


if __name__ == "__main__":
    unittest.main()
