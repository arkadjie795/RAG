"""
Unit tests for BPS Web API Static & Dynamic Statistical Tables client, parser,
and Menu -> Submenu -> Subsubmenu taxonomy preservation.
Uses mocked httpx responses and in-memory payloads (no network/DB required).
"""
import html
import unittest
from unittest.mock import MagicMock

import httpx

from modules.ingestion.bps_api_client import BPSWebApiClient


def _make_response(payload: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    resp.text = str(payload)
    return resp


class TestBPSWebApiTableClient(unittest.TestCase):
    def test_fetch_subcategories_and_subjects_paginated(self):
        client = BPSWebApiClient(api_key="secret_key_123", domain_id="3321")
        mock_http = MagicMock()
        mock_http.get.side_effect = [
            _make_response({
                "status": "OK",
                "data-availability": "available",
                "data": [
                    {"page": 1, "pages": 1, "total": 2},
                    [
                        {"subcat_id": 1, "title": "Sosial dan Kependudukan"},
                        {"subcat_id": 2, "title": "Ekonomi dan Perdagangan"},
                    ],
                ],
            }),
            _make_response({
                "status": "OK",
                "data-availability": "available",
                "data": [
                    {"page": 1, "pages": 2, "total": 2},
                    [{"sub_id": 6, "title": "Tenaga Kerja", "subcat_id": 1, "subcat": "Sosial dan Kependudukan"}],
                ],
            }),
            _make_response({
                "status": "OK",
                "data-availability": "available",
                "data": [
                    {"page": 2, "pages": 2, "total": 2},
                    [{"sub_id": 2, "title": "Komunikasi", "subcat_id": 2, "subcat": "Ekonomi dan Perdagangan"}],
                ],
            }),
        ]
        client.client = mock_http

        subcats = client.fetch_subcategories()
        subjects = client.fetch_all_subjects()

        self.assertEqual(len(subcats), 2)
        self.assertEqual(subcats[0]["title"], "Sosial dan Kependudukan")
        self.assertEqual(len(subjects), 2)
        self.assertEqual({s["sub_id"] for s in subjects}, {2, 6})

    def test_fetch_dynamic_data_chunks_years_by_3_and_merges(self):
        client = BPSWebApiClient(api_key="secret_key_999", domain_id="3321")
        mock_http = MagicMock()
        # 1) /list/model/th returns 5 years -> must be queried in batches of max 3 (e.g. 3 + 2)
        mock_http.get.side_effect = [
            _make_response({
                "status": "OK",
                "data-availability": "available",
                "data": [
                    {"page": 1, "pages": 1, "total": 5},
                    [
                        {"th_id": 124, "th": "2024"},
                        {"th_id": 123, "th": "2023"},
                        {"th_id": 122, "th": "2022"},
                        {"th_id": 121, "th": "2021"},
                        {"th_id": 120, "th": "2020"},
                    ],
                ],
            }),
            _make_response({
                "status": "OK",
                "data-availability": "available",
                "var": [{"val": 212, "label": "Rata-rata Pengeluaran", "unit": "Rupiah"}],
                "turvar": [{"val": "0", "label": "Tidak ada"}],
                "labelvervar": "Kelompok",
                "vervar": [{"val": 1, "label": "Makanan"}],
                "tahun": [{"val": 124, "label": "2024"}, {"val": 123, "label": "2023"}, {"val": 122, "label": "2022"}],
                "turtahun": [{"val": 0, "label": "Tahun"}],
                "datacontent": {"121201240": 500, "121201230": 480, "121201220": 450},
            }),
            _make_response({
                "status": "OK",
                "data-availability": "available",
                "var": [{"val": 212, "label": "Rata-rata Pengeluaran", "unit": "Rupiah"}],
                "turvar": [{"val": "0", "label": "Tidak ada"}],
                "labelvervar": "Kelompok",
                "vervar": [{"val": 1, "label": "Makanan"}],
                "tahun": [{"val": 121, "label": "2021"}, {"val": 120, "label": "2020"}],
                "turtahun": [{"val": 0, "label": "Tahun"}],
                "datacontent": {"121201210": 420, "121201200": 400},
            }),
        ]
        client.client = mock_http

        merged = client.fetch_dynamic_data_all_years("212", max_years_per_request=3)

        self.assertEqual(merged["status"], "OK")
        self.assertEqual([t["th"] if "th" in t else t["label"] for t in merged["tahun"]], ["2020", "2021", "2022", "2023", "2024"])
        self.assertEqual(len(merged["datacontent"]), 5)
        self.assertEqual(merged["datacontent"]["121201200"], 400)
        self.assertEqual(merged["datacontent"]["121201240"], 500)
        # Verify the chunked URLs actually respected max 3 years per call
        called_urls = [c[0][0] for c in mock_http.get.call_args_list]
        self.assertIn("/th/124;123;122/", called_urls[1])
        self.assertIn("/th/121;120/", called_urls[2])

    def test_fetch_dynamic_data_handles_unavailable_gracefully_and_redacts_key(self):
        client = BPSWebApiClient(api_key="TOPSECRETKEY42", domain_id="3321")
        mock_http = MagicMock()
        mock_http.get.side_effect = httpx.TimeoutException("Request timed out for key/TOPSECRETKEY42/")
        client.client = mock_http

        # Must not raise and must redact secret key
        with unittest.mock.patch("modules.ingestion.bps_api_client.logger") as mock_log, \
             unittest.mock.patch("modules.ingestion.bps_api_client.time.sleep"):
            res = client.fetch_dynamic_years("999")
            self.assertEqual(res, [])
            logged_msgs = " ".join(str(c) for c in mock_log.method_calls)
            self.assertNotIn("TOPSECRETKEY42", logged_msgs)

        # Also test list-not-available response
        mock_http2 = MagicMock()
        mock_http2.get.return_value = _make_response({"status": "OK", "data-availability": "list-not-available", "data": ""})
        client.client = mock_http2
        detail = client.fetch_statictable_detail("9999")
        self.assertEqual(detail, {})

    def test_get_api_json_retries_on_429_rate_limit(self):
        client = BPSWebApiClient(api_key="KEY123", domain_id="3321")
        mock_http = MagicMock()
        r429 = _make_response({}, status_code=429)
        r429.headers = {"Retry-After": "0.1"}
        r200 = _make_response({"status": "OK", "data": {"table_id": 247, "title": "TPAK"}})
        mock_http.get.side_effect = [r429, r200]
        client.client = mock_http

        with unittest.mock.patch("modules.ingestion.bps_api_client.time.sleep"):
            detail = client.fetch_statictable_detail("247")
        self.assertEqual(detail.get("table_id"), 247)
        self.assertEqual(mock_http.get.call_count, 2)


class TestBPSTableApiParser(unittest.TestCase):
    def test_resolve_menu_submenu_subsubmenu_hierarchy(self):
        from modules.ingestion.bps_table_parser import BPSTableApiParser

        parser = BPSTableApiParser()
        lookup = parser.build_taxonomy_lookup(
            subcategories=[
                {"subcat_id": 1, "title": "Sosial dan Kependudukan"},
                {"subcat_id": 2, "title": "Ekonomi dan Perdagangan"},
            ],
            subjects=[
                {"sub_id": 6, "title": "Tenaga Kerja", "subcat_id": 1, "subcat": "Sosial dan Kependudukan"},
                {"sub_id": 2, "title": "Komunikasi", "subcat_id": 2, "subcat": "Ekonomi dan Perdagangan"},
            ],
        )

        # Dynamic var with distinct Menu -> Submenu -> Subsubmenu (subcsa) + turvar
        hier_dyn = parser.resolve_hierarchy(
            sub_id=2,
            subcsa_id=538,
            subcsa_name="Ilmu Pengetahuan, Teknologi, dan Inovasi",
            turvar_labels=["Laki-laki", "Perempuan"],
            taxonomy_lookup=lookup,
        )
        self.assertEqual(hier_dyn["menu_name"], "Ekonomi dan Perdagangan")
        self.assertEqual(hier_dyn["submenu_name"], "Komunikasi")
        self.assertEqual(hier_dyn["subsubmenu_name"], "Ilmu Pengetahuan, Teknologi, dan Inovasi")
        self.assertEqual(hier_dyn["api_hierarchy"]["turvar_labels"], ["Laki-laki", "Perempuan"])

        # Statictable where list.subj was actually subcsa (520 Tenaga Kerja), view provides sub_id=6
        hier_stat = parser.resolve_hierarchy(
            sub_id=6,
            subcsa_id=520,
            subcsa_name="Tenaga Kerja",
            taxonomy_lookup=lookup,
        )
        self.assertEqual(hier_stat["menu_name"], "Sosial dan Kependudukan")
        self.assertEqual(hier_stat["submenu_name"], "Tenaga Kerja")
        self.assertEqual(hier_stat["subsubmenu_name"], "Tenaga Kerja")

    def test_parse_statictable_html_colspan_rowspan_and_trailing_empty_cols(self):
        from modules.ingestion.bps_table_parser import BPSTableApiParser

        parser = BPSTableApiParser()
        lookup = parser.build_taxonomy_lookup(
            [{"subcat_id": 1, "title": "Sosial dan Kependudukan"}],
            [{"sub_id": 6, "title": "Tenaga Kerja", "subcat_id": 1, "subcat": "Sosial dan Kependudukan"}],
        )

        raw_html = html.escape(
            """
            <table class="excel"><tbody>
                <tr><td colspan="4">TPAK dan TPT Kabupaten Demak, 2023</td><td>&nbsp;</td></tr>
                <tr><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td></tr>
                <tr>
                    <th rowspan="2">Jenis Kelamin</th>
                    <th colspan="2">Tingkat (%)</th>
                    <th rowspan="2">Tahun</th>
                    <td>&nbsp;</td>
                </tr>
                <tr>
                    <th>TPAK</th>
                    <th>TPT</th>
                    <td>&nbsp;</td>
                </tr>
                <tr><td>Laki-laki</td><td>83.43</td><td>0</td><td>2023</td><td>&nbsp;</td></tr>
                <tr><td>Perempuan</td><td>-</td><td>6.59</td><td>2023</td><td>&nbsp;</td></tr>
                <tr><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td></tr>
                <tr><td>Sumber: BPS Kabupaten Demak (Sakernas)</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td></tr>
            </tbody></table>
            """
        )

        meta = {"table_id": 247, "title": "TPAK dan TPT Kabupaten Demak, 2023", "updt_date": "2024-11-19"}
        view_payload = {
            "table_id": 247,
            "sub_id": 6,
            "subcsa_id": 520,
            "subcsa": "Tenaga Kerja",
            "title": "TPAK dan TPT Kabupaten Demak, 2023",
            "table": raw_html,
            "excel": "https://demakkab.bps.go.id/statictable/247.xls",
        }

        parsed = parser.parse_statictable_payload(meta, view_payload, lookup)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["source_type"], "bps_api_statictable")
        self.assertEqual(parsed["menu_name"], "Sosial dan Kependudukan")
        self.assertEqual(parsed["submenu_name"], "Tenaga Kerja")
        self.assertEqual(parsed["subsubmenu_name"], "Tenaga Kerja")
        self.assertEqual(len(parsed["kolom"]), 4)
        self.assertEqual(parsed["kolom"], ["Jenis Kelamin", "Tingkat (%) - TPAK", "Tingkat (%) - TPT", "Tahun"])
        self.assertEqual(len(parsed["records"]), 2)
        self.assertEqual(parsed["records"][0]["Tingkat (%) - TPT"], 0)
        self.assertEqual(parsed["records"][1]["Tingkat (%) - TPAK"], "-")
        self.assertIn("Sakernas", parsed["sumber"])

    def test_parse_dynamic_data_composite_keys_with_zero_and_multi_turvar(self):
        from modules.ingestion.bps_table_parser import BPSTableApiParser

        parser = BPSTableApiParser()
        lookup = parser.build_taxonomy_lookup(
            [{"subcat_id": 2, "title": "Ekonomi dan Perdagangan"}],
            [{"sub_id": 2, "title": "Komunikasi", "subcat_id": 2, "subcat": "Ekonomi dan Perdagangan"}],
        )

        var_meta = {
            "var_id": 296,
            "title": "Jumlah Menara Telekomunikasi Menurut Kecamatan di Kabupaten Demak",
            "sub_id": 2,
            "sub_name": "Komunikasi",
            "subcsa_id": 538,
            "subcsa_name": "Ilmu Pengetahuan, Teknologi, dan Inovasi",
            "unit": "Unit",
            "notes": "Sumber: Diskominfo Demak",
        }
        data_payload = {
            "status": "OK",
            "data-availability": "available",
            "last_update": "2024-05-01",
            "var": [{"val": 296, "label": "Jumlah Menara Telekomunikasi Menurut Kecamatan di Kabupaten Demak", "unit": "Unit", "note": "Sumber: Diskominfo Demak"}],
            "turvar": [{"val": "0", "label": "Tidak ada"}],
            "labelvervar": "Kecamatan",
            "vervar": [{"val": 1, "label": "Mranggen"}, {"val": 2, "label": "Karangawen"}],
            "tahun": [{"val": 123, "label": "2023"}, {"val": 124, "label": "2024"}],
            "turtahun": [{"val": 0, "label": "Tahun"}],
            "datacontent": {
                "129601230": 57,
                "129601240": 0,
                "229601230": 29,
                # "229601240" intentionally omitted -> must map to '-' (NIL), NOT 0
            },
        }

        parsed = parser.parse_dynamic_data_payload(var_meta, data_payload, lookup)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["source_type"], "bps_api_dynamic")
        self.assertEqual(parsed["menu_name"], "Ekonomi dan Perdagangan")
        self.assertEqual(parsed["submenu_name"], "Komunikasi")
        self.assertEqual(parsed["subsubmenu_name"], "Ilmu Pengetahuan, Teknologi, dan Inovasi")
        self.assertEqual(parsed["kolom"], ["Kecamatan", "2023", "2024"])
        self.assertEqual(parsed["records"][0], {"Kecamatan": "Mranggen", "2023": 57, "2024": 0})
        self.assertEqual(parsed["records"][1], {"Kecamatan": "Karangawen", "2023": 29, "2024": "-"})
        self.assertEqual(parsed["satuan"], "Unit")


class TestBPSTablePersistenceAndChunks(unittest.TestCase):
    def test_json_builder_embeds_menu_submenu_subsubmenu_breadcrumb(self):
        from modules.structuring.json_builder import JSONStructureBuilder

        builder = JSONStructureBuilder()
        tbl_obj = {
            "tabel_id": "bps_dyn_296",
            "judul_tabel": "Jumlah Menara Telekomunikasi",
            "source_type": "bps_api_dynamic",
            "menu_name": "Ekonomi dan Perdagangan",
            "submenu_name": "Komunikasi",
            "subsubmenu_name": "Ilmu Pengetahuan, Teknologi, dan Inovasi",
            "satuan": "Unit",
            "sumber": "BPS Demak",
            "halaman": 1,
            "records": [{"Kecamatan": "Mranggen", "2023": 57}],
        }
        doc_meta = {
            "dokumen_id": "bps_api_dynamic_3321",
            "dokumen_sumber": "Web API BPS Kabupaten Demak (Tabel Dinamis)",
            "daerah": "Kabupaten Demak",
            "kategori": "Komunikasi",
            "tanggal_publikasi": "2026-12-01",
            "tahun": "2023",
        }
        chunks = builder.structure_table_chunks(tbl_obj, doc_meta)
        self.assertEqual(len(chunks), 1)
        ch = chunks[0]
        self.assertEqual(ch["source_type"], "bps_api_dynamic")
        self.assertEqual(ch["menu_name"], "Ekonomi dan Perdagangan")
        self.assertEqual(ch["submenu_name"], "Komunikasi")
        self.assertEqual(ch["subsubmenu_name"], "Ilmu Pengetahuan, Teknologi, dan Inovasi")
        self.assertIn("Ekonomi dan Perdagangan > Komunikasi", ch["representasi_teks"])

    def test_save_api_tables_ensures_parent_publication_fk_and_taxonomy_columns(self):
        from modules.storage.postgres_store import PostgresVectorStore

        mock_cur = MagicMock()
        mock_conn = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cur
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_conn
        mock_ctx.__exit__.return_value = False

        sample_table = {
            "table_id": "bps_static_247",
            "tabel_id": "bps_static_247",
            "table_number": "API-S-247",
            "table_title": "TPAK, TPT, TKK 2023",
            "judul_tabel": "TPAK, TPT, TKK 2023",
            "source_type": "bps_api_statictable",
            "menu_name": "Sosial dan Kependudukan",
            "submenu_name": "Tenaga Kerja",
            "subsubmenu_name": "Tenaga Kerja",
            "api_hierarchy": {"subcat_id": 1, "sub_id": 6, "subcsa_id": 520},
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2023",
            "satuan": "Persen",
            "sumber": "Sakernas",
            "catatan": "",
            "kolom": ["Jenis Kelamin", "TPAK"],
            "records": [{"Jenis Kelamin": "Laki-laki", "TPAK": 83.43}],
        }

        store = PostgresVectorStore()
        with unittest.mock.patch("modules.storage.postgres_store.get_db_connection", return_value=mock_ctx):
            saved = store.upsert_api_statistical_tables(
                parent_pub_id="bps_api_statictable_3321",
                parent_title="Katalog Tabel Statis Web API BPS Kabupaten Demak",
                tables=[sample_table],
            )
        self.assertEqual(saved, 1)
        sql_calls = " ".join(str(c[0][0]) for c in mock_cur.execute.call_args_list)
        self.assertIn("INSERT INTO publications", sql_calls)
        self.assertIn("INSERT INTO statistical_tables", sql_calls)
        self.assertIn("menu_name", sql_calls)
        self.assertIn("submenu_name", sql_calls)
        self.assertIn("subsubmenu_name", sql_calls)


if __name__ == "__main__":
    unittest.main()
