"""
Unit tests for statistical normalizer and 4 deterministic consistency/blind-spot detectors.
"""
import ast
from pathlib import Path

from modules.audit.normalizer import (
    normalize_stat_value,
    normalize_unit,
    normalize_indicator_key,
    extract_subperiod_tag,
    extract_kecamatan,
    build_finding_fingerprint,
)
from modules.audit.detectors import (
    detect_cross_publication_conflicts,
    detect_pdf_vs_api_conflicts,
    detect_extraction_anomalies,
    detect_chat_blind_spots,
)


def test_normalizer_handles_indonesian_and_english_decimals_equally():
    assert normalize_stat_value("4,75%") == {"kind": "number", "num": 4.75, "raw": "4,75%"}
    assert normalize_stat_value("4.75") == {"kind": "number", "num": 4.75, "raw": "4.75"}
    assert normalize_stat_value("4,75") == {"kind": "number", "num": 4.75, "raw": "4,75"}
    assert normalize_stat_value("1.240.510")["num"] == 1240510.0
    assert normalize_stat_value("1240510")["num"] == 1240510.0
    assert normalize_stat_value("1.234,56")["num"] == 1234.56
    assert normalize_stat_value("1,234.56")["num"] == 1234.56

    for nil_val in ("-", "–", "...", "…", "N/A", "na", None, ""):
        res = normalize_stat_value(nil_val)
        assert res["kind"] == "nil"
        assert res["num"] is None

    for zero_val in ("0", 0, "0,00"):
        res = normalize_stat_value(zero_val)
        assert res["kind"] == "number"
        assert res["num"] == 0.0

    txt = normalize_stat_value("Kabupaten Demak")
    assert txt["kind"] == "text"
    assert txt["num"] is None


def test_normalize_unit_indicator_and_subperiod_and_fingerprint():
    assert normalize_unit("%") == "persen"
    assert normalize_unit("Persen") == "persen"
    assert normalize_unit("jiwa") == "orang"
    assert normalize_unit("Orang") == "orang"
    assert normalize_unit("Ribu Jiwa") == "ribu_orang"
    assert normalize_unit("N/A") == ""
    assert normalize_unit(None) == ""

    assert normalize_indicator_key("Tabel 4.1 Tingkat Pengangguran Terbuka (TPT) Menurut Kabupaten, 2024") == "tpt"
    assert normalize_indicator_key("Tabel 2.3 TPT Kabupaten Demak 2022-2024") == "tpt"
    assert normalize_indicator_key("Jumlah Penduduk Menurut Kecamatan di Kabupaten Demak 2024") == "jumlah_penduduk"
    assert normalize_indicator_key("Indeks Pembangunan Manusia (IPM) Kabupaten Demak") == "ipm"
    assert normalize_indicator_key("Persentase Penduduk Miskin Kabupaten Demak") == "kemiskinan"

    assert extract_subperiod_tag("TPT Februari 2024") == "februari"
    assert extract_subperiod_tag("TPT Agustus 2024") == "agustus"
    assert extract_subperiod_tag("Pertumbuhan Ekonomi Triwulan II 2024") == "triwulan_2"
    assert extract_subperiod_tag("Indikator Semester 1 2024") == "semester_1"
    assert extract_subperiod_tag("Jumlah Penduduk 2024") == ""

    fp1 = build_finding_fingerprint({
        "finding_type": "CROSS_PUBLICATION",
        "indicator_key": "tpt",
        "tahun": "2024",
        "kecamatan": "Kabupaten Demak",
        "doc_id_a": "doc_b",
        "doc_id_b": "doc_a",
        "row_label": "Kabupaten Demak",
        "col_label": "2024",
    })
    fp2 = build_finding_fingerprint({
        "finding_type": "CROSS_PUBLICATION",
        "indicator_key": "tpt",
        "tahun": "2024",
        "kecamatan": "Kabupaten Demak",
        "doc_id_a": "doc_a",
        "doc_id_b": "doc_b",
        "row_label": "Kabupaten Demak",
        "col_label": "2024",
    })
    assert fp1 == fp2
    assert len(fp1) >= 16


def test_cross_publication_detects_tpt_2024_conflict_with_exact_location():
    tables = [
        {
            "table_id": "tbl_kesra_24_58",
            "doc_id": "doc_kesra_2024",
            "doc_title": "Statistik Kesejahteraan Rakyat Kabupaten Demak 2024",
            "table_number": "4.1",
            "table_title": "Tabel 4.1 Tingkat Pengangguran Terbuka (TPT) Kabupaten Demak",
            "halaman": 58,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Persen",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2023", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2023": "5,20%", "2024": "5,03%"}],
        },
        {
            "table_id": "tbl_kesra_25_61",
            "doc_id": "doc_kesra_2025",
            "doc_title": "Statistik Kesejahteraan Rakyat Kabupaten Demak 2025",
            "table_number": "4.2",
            "table_title": "Tabel 4.2 Tingkat Pengangguran Terbuka (TPT) Kabupaten Demak",
            "halaman": 61,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2025",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024", "2025"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "4,75%", "2025": "4,60%"}],
        },
    ]

    findings = detect_cross_publication_conflicts(tables)
    assert len(findings) == 1
    f = findings[0]
    assert f["finding_type"] == "CROSS_PUBLICATION"
    assert f["indicator_key"] == "tpt"
    assert f["tahun"] == "2024"
    assert f["kecamatan"] == "Kabupaten Demak"
    assert f["row_label"] == "Kabupaten Demak"
    assert f["col_label"] == "2024"
    assert {f["doc_id_a"], f["doc_id_b"]} == {"doc_kesra_2024", "doc_kesra_2025"}
    assert {f["halaman_a"], f["halaman_b"]} == {58, 61}
    assert {f["table_number_a"], f["table_number_b"]} == {"4.1", "4.2"}
    assert {f["value_a"], f["value_b"]} == {"5,03%", "4,75%"}
    assert "0.28" in f["diff_display"]
    assert f["finding_fingerprint"]


def test_cross_publication_ignores_equivalent_formatting_and_flags_nil_vs_zero():
    tables = [
        {
            "table_id": "t_a",
            "doc_id": "doc_a",
            "doc_title": "Pub A 2024",
            "table_number": "1.1",
            "table_title": "Tingkat Pengangguran Terbuka (TPT)",
            "halaman": 10,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Kecamatan", "2024"],
            "records": [
                {"Kecamatan": "Sayung", "2024": "4,75%"},
                {"Kecamatan": "Bonang", "2024": "-"},
            ],
        },
        {
            "table_id": "t_b",
            "doc_id": "doc_b",
            "doc_title": "Pub B 2024",
            "table_number": "2.1",
            "table_title": "Tingkat Pengangguran Terbuka",
            "halaman": 15,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Persen",
            "source_type": "pdf_extraction",
            "kolom": ["Kecamatan", "2024"],
            "records": [
                {"Kecamatan": "Sayung", "2024": "4.75"},
                {"Kecamatan": "Bonang", "2024": "0"},
            ],
        },
    ]

    findings = detect_cross_publication_conflicts(tables)
    assert len(findings) == 1
    f = findings[0]
    assert f["row_label"] == "Bonang"
    assert f["details"]["conflict_kind"] == "NIL_VS_ZERO"


def test_cross_publication_respects_thousands_equivalence_unit_mismatch_and_subperiods():
    tables = [
        # Equivalent thousands formatting -> NO conflict
        {
            "table_id": "t_pop_1",
            "doc_id": "doc_dda_2024",
            "doc_title": "Demak Dalam Angka 2024",
            "table_number": "3.1",
            "table_title": "Jumlah Penduduk Menurut Kecamatan",
            "halaman": 40,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Jiwa",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "1.240.510"}],
        },
        {
            "table_id": "t_pop_2",
            "doc_id": "doc_indikator_2024",
            "doc_title": "Indikator Kesejahteraan 2024",
            "table_number": "1.2",
            "table_title": "Jumlah Penduduk Kabupaten Demak",
            "halaman": 12,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Orang",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "1240510"}],
        },
        # Unit mismatch: ribu jiwa vs jiwa -> UNIT_MISMATCH
        {
            "table_id": "t_unit_a",
            "doc_id": "doc_u1",
            "doc_title": "Pub Unit 1",
            "table_number": "2.1",
            "table_title": "Jumlah Angkatan Kerja",
            "halaman": 5,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Ribu Jiwa",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "620,5"}],
        },
        {
            "table_id": "t_unit_b",
            "doc_id": "doc_u2",
            "doc_title": "Pub Unit 2",
            "table_number": "2.2",
            "table_title": "Jumlah Angkatan Kerja",
            "halaman": 8,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Jiwa",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "620500"}],
        },
        # Subperiod isolation: Februari vs Agustus -> NO conflict
        {
            "table_id": "t_feb",
            "doc_id": "doc_sakernas_feb",
            "doc_title": "Sakernas Februari 2024",
            "table_number": "1.1",
            "table_title": "TPT Februari 2024",
            "halaman": 3,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Persen",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "5,10%"}],
        },
        {
            "table_id": "t_agu",
            "doc_id": "doc_sakernas_agu",
            "doc_title": "Sakernas Agustus 2024",
            "table_number": "1.1",
            "table_title": "TPT Agustus 2024",
            "halaman": 4,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Persen",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "4,75%"}],
        },
        # Kecamatan isolation: Sayung vs Bonang -> NO conflict
        {
            "table_id": "t_sayung",
            "doc_id": "doc_kec_sayung",
            "doc_title": "Kecamatan Sayung Dalam Angka 2024",
            "table_number": "5.1",
            "table_title": "Jumlah Sekolah Dasar",
            "halaman": 20,
            "kecamatan": "Sayung",
            "tahun": "2024",
            "satuan": "Unit",
            "source_type": "pdf_extraction",
            "kolom": ["Jenis", "2024"],
            "records": [{"Jenis": "Jumlah", "2024": "45"}],
        },
        {
            "table_id": "t_bonang",
            "doc_id": "doc_kec_bonang",
            "doc_title": "Kecamatan Bonang Dalam Angka 2024",
            "table_number": "5.1",
            "table_title": "Jumlah Sekolah Dasar",
            "halaman": 22,
            "kecamatan": "Bonang",
            "tahun": "2024",
            "satuan": "Unit",
            "source_type": "pdf_extraction",
            "kolom": ["Jenis", "2024"],
            "records": [{"Jenis": "Jumlah", "2024": "38"}],
        },
    ]

    findings = detect_cross_publication_conflicts(tables)
    assert len(findings) == 1
    f = findings[0]
    assert f["details"]["conflict_kind"] == "UNIT_MISMATCH"
    assert {f["doc_id_a"], f["doc_id_b"]} == {"doc_u1", "doc_u2"}


def test_pdf_vs_api_detects_value_mismatch_and_isolates_distinct_indicators():
    tables = [
        {
            "table_id": "pdf_ipm_1",
            "doc_id": "doc_dda_2024",
            "doc_title": "Demak Dalam Angka 2024",
            "table_number": "4.5",
            "table_title": "Indeks Pembangunan Manusia (IPM) Kabupaten Demak",
            "halaman": 112,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Indeks",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2023", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2023": "73,80", "2024": "74,10"}],
        },
        {
            "table_id": "api_ipm_1",
            "doc_id": "bps_api_statictable_101",
            "doc_title": "BPS Web API - IPM Demak",
            "table_number": "API-101",
            "table_title": "Indeks Pembangunan Manusia Kabupaten Demak 2020-2024",
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Indeks",
            "source_type": "bps_api_statictable",
            "submenu_name": "Indeks Pembangunan Manusia",
            "kolom": ["Wilayah", "2023", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2023": "73.80", "2024": "74.55"}],
        },
        # Distinct canonical indicator (TPT) should not match IPM
        {
            "table_id": "api_tpt_1",
            "doc_id": "bps_api_dynamic_202",
            "doc_title": "BPS Web API - TPT Demak",
            "table_number": "API-202",
            "table_title": "Tingkat Pengangguran Terbuka Kabupaten Demak",
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Persen",
            "source_type": "api_dynamic",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "4.75"}],
        },
    ]

    findings = detect_pdf_vs_api_conflicts(tables)
    assert len(findings) == 1
    f = findings[0]
    assert f["finding_type"] == "PDF_VS_API"
    assert f["indicator_key"] == "ipm"
    assert f["tahun"] == "2024"
    assert f["col_label"] == "2024"
    assert {f["value_a"], f["value_b"]} == {"74,10", "74.55"}
    assert "0.45" in f["diff_display"]


def test_extraction_anomalies_detects_zero_tables_pub_merged_columns_and_bad_years():
    publications = [
        {
            "publication_id": "pub_empty_1",
            "title": "Statistik Daerah Demak 2024",
            "release_date": "2024-09-15",
            "category": "Statistik Daerah",
            "extraction_status": "PROCESSED",
            "total_tables_extracted": 0,
        },
        {
            "publication_id": "pub_ok",
            "title": "Demak Dalam Angka 2024",
            "release_date": "2024-02-28",
            "category": "DDA",
            "extraction_status": "PROCESSED",
            "total_tables_extracted": 50,
        },
    ]
    tables = [
        {
            "table_id": "tbl_merged",
            "doc_id": "pub_ok",
            "doc_title": "Demak Dalam Angka 2024",
            "table_number": "3.4",
            "table_title": "Jumlah Penduduk Menurut Kelompok Umur",
            "halaman": 55,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "source_type": "pdf_extraction",
            "kolom": ["Kelompok", "Nilai"],
            "records": [{"Kelompok": "0-4", "Nilai": "26.572.352 1.007.436"}],
        },
        {
            "table_id": "tbl_bad_years",
            "doc_id": "pub_ok",
            "doc_title": "Demak Dalam Angka 2024",
            "table_number": "3.5",
            "table_title": "Jumlah Penduduk Miskin",
            "halaman": 59,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2023", "2023", "2024"],
            "records": [{"Wilayah": "Demak", "2023": "10"}],
        },
    ]

    findings = detect_extraction_anomalies(tables, publications)
    assert len(findings) == 3
    assert all(f["finding_type"] == "EXTRACTION_ANOMALY" for f in findings)
    kinds = {f["details"]["anomaly_type"] for f in findings}
    assert kinds == {"EMPTY_EXTRACTION", "MERGED_COLUMNS", "YEAR_SEQUENCE_ANOMALY"}

    # Ensure modules/audit/detectors.py remains decoupled from api/
    detectors_src = (Path(__file__).resolve().parent.parent / "modules" / "audit" / "detectors.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(detectors_src)
    imported_modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.append(node.module)
    assert not any(mod.startswith("api") for mod in imported_modules)


def test_chat_blind_spot_detects_false_missing_penduduk_2024():
    messages = [
        {"session_id": "s1", "role": "user", "content": "Berapa jumlah penduduk Kabupaten Demak tahun 2024?"},
        {
            "session_id": "s1",
            "role": "assistant",
            "content": "Maaf, data jumlah penduduk Kabupaten Demak tahun 2024 tidak tersedia secara eksplisit pada konteks yang ditemukan.",
        },
        {"session_id": "s2", "role": "user", "content": "Berapa jumlah penduduk Demak tahun 2024?"},
        {
            "session_id": "s2",
            "role": "assistant",
            "content": "Informasi jumlah penduduk tahun 2024 tidak ditemukan dalam dokumen.",
        },
        {"session_id": "s3", "role": "user", "content": "Berapa IPM Demak 2024?"},
        {"session_id": "s3", "role": "assistant", "content": "IPM Kabupaten Demak tahun 2024 adalah 74,10."},
    ]
    publications = [
        {
            "publication_id": "doc_dda_2024",
            "title": "Kabupaten Demak Dalam Angka 2024",
            "release_date": "2024-02-28",
            "extraction_status": "PROCESSED",
            "total_tables_extracted": 120,
        },
        {
            "publication_id": "doc_pertanian_2021",
            "title": "Statistik Pertanian Kabupaten Demak 2021",
            "release_date": "2021-11-01",
            "extraction_status": "PROCESSED",
            "total_tables_extracted": 30,
        },
    ]
    tables = [
        {
            "table_id": "tbl_pdd_2024",
            "doc_id": "doc_dda_2024",
            "doc_title": "Kabupaten Demak Dalam Angka 2024",
            "table_title": "Jumlah Penduduk Menurut Kecamatan di Kabupaten Demak, 2024",
            "tahun": "2024",
            "kecamatan": "Kabupaten Demak",
        }
    ]

    findings = detect_chat_blind_spots(messages, publications, tables)
    assert len(findings) == 1
    f = findings[0]
    assert f["finding_type"] == "CHAT_BLIND_SPOT"
    assert f["indicator_key"] == "jumlah_penduduk"
    assert f["tahun"] == "2024"
    assert f["occurrence_count"] == 2
    assert "penduduk" in f["sample_question"].lower()
    assert "doc_dda_2024" in f["candidate_doc_ids"]
    assert "doc_pertanian_2021" not in f["candidate_doc_ids"]
    assert f["severity"] == "HIGH"


def test_finding_schema_completeness_and_edge_cases():
    expected_keys = {
        "finding_id", "finding_fingerprint", "finding_type", "severity",
        "indicator_key", "tahun", "kecamatan",
        "doc_id_a", "doc_title_a", "halaman_a", "table_id_a", "table_number_a", "table_title_a",
        "doc_id_b", "doc_title_b", "halaman_b", "table_id_b", "table_number_b", "table_title_b",
        "row_label", "col_label", "value_a", "value_b", "diff_display",
        "sample_question", "occurrence_count", "candidate_doc_ids", "details",
    }

    # List-row + JSON-string kolom/records, NIL vs NIL ignored, Feb vs Agu abbreviated subperiod isolated
    tables = [
        {
            "table_id": "t_json_1",
            "doc_id": "doc_1",
            "doc_title": "Pub 1",
            "table_number": "1",
            "table_title": "Jumlah Penduduk Kabupaten Demak",
            "halaman": 5,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Jiwa",
            "source_type": "pdf_extraction",
            "kolom": '["No", "Kecamatan", "2024"]',
            "records": '[["1", "Sayung", "-"], ["2", "Bonang", "105000"]]',
        },
        {
            "table_id": "t_json_2",
            "doc_id": "doc_2",
            "doc_title": "Pub 2",
            "table_number": "2",
            "table_title": "Jumlah Penduduk Kabupaten Demak",
            "halaman": 9,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Orang",
            "source_type": "pdf_extraction",
            "kolom": ["Kecamatan", "2024"],
            "records": [{"Kecamatan": "Kecamatan Sayung", "2024": "..."}, {"Kecamatan": "Bonang", "2024": "106.000"}],
        },
        # Abbreviated subperiod isolation inside same indicator
        {
            "table_id": "t_sub_feb",
            "doc_id": "doc_3",
            "doc_title": "Sakernas Feb 2024",
            "table_number": "1",
            "table_title": "TPT Feb 2024",
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Demak", "2024": "5,10%"}],
        },
        {
            "table_id": "t_sub_agu",
            "doc_id": "doc_4",
            "doc_title": "Sakernas Agu 2024",
            "table_number": "1",
            "table_title": "TPT Agu 2024",
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Demak", "2024": "4,75%"}],
        },
        # Canonical indicator guard in PDF vs API: jumlah_penduduk vs pertumbuhan_penduduk
        {
            "table_id": "t_api_growth",
            "doc_id": "bps_api_303",
            "doc_title": "Laju Pertumbuhan Penduduk Kabupaten Demak",
            "table_number": "API-303",
            "table_title": "Laju Pertumbuhan Penduduk Kabupaten Demak",
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "bps_api_statictable",
            "kolom": ["Kecamatan", "2024"],
            "records": [{"Kecamatan": "Bonang", "2024": "1.20"}],
        },
    ]

    cross_findings = detect_cross_publication_conflicts(tables)
    assert len(cross_findings) == 1
    assert cross_findings[0]["row_label"] == "Bonang"
    assert expected_keys <= set(cross_findings[0].keys())
    assert cross_findings[0]["finding_id"].startswith("fnd_")

    api_findings = detect_pdf_vs_api_conflicts(tables)
    assert api_findings == []


def test_review_fixes_penduduk_alias_kecamatan_precedence_subperiod_fp_and_year_order():
    # 1. Over-broad 'penduduk' alias should NOT map thematic penduduk tables to 'jumlah_penduduk'
    assert normalize_indicator_key("Penduduk Menurut Agama") != "jumlah_penduduk"
    assert normalize_indicator_key("Penduduk Berumur 15 Tahun Ke Atas yang Bekerja") != "jumlah_penduduk"
    assert normalize_indicator_key("Total Penduduk Kabupaten Demak 2024") == "jumlah_penduduk"
    assert normalize_indicator_key("Banyaknya Penduduk Menurut Kecamatan") == "jumlah_penduduk"

    agama_vs_jumlah = [
        {
            "table_id": "t_agama",
            "doc_id": "doc_1",
            "doc_title": "DDA 2024",
            "table_number": "4.1",
            "table_title": "Penduduk Menurut Agama",
            "halaman": 50,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Jiwa",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "1200000"}],
        },
        {
            "table_id": "t_jp",
            "doc_id": "doc_2",
            "doc_title": "Kesra 2024",
            "table_number": "1.1",
            "table_title": "Jumlah Penduduk Kabupaten Demak",
            "halaman": 10,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Jiwa",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "1240510"}],
        },
    ]
    assert detect_cross_publication_conflicts(agama_vs_jumlah) == []

    # 2. extract_kecamatan precedence & title fallback when kecamatan is DB default 'Kabupaten Demak' or empty
    assert extract_kecamatan("Jumlah Penduduk Kecamatan Sayung, Kabupaten Demak 2024") == "Sayung"
    assert extract_kecamatan("Jumlah Penduduk Kecamatan Demak, Kabupaten Demak 2024") == "Kecamatan Demak"
    assert extract_kecamatan("Jumlah Penduduk Menurut Kecamatan di Kabupaten Demak 2024") == "Kabupaten Demak"

    kec_fallback_tables = [
        {
            "table_id": "t_sd_sayung",
            "doc_id": "doc_sayung",
            "doc_title": "Statistik Kecamatan 2024",
            "table_number": "2.1",
            "table_title": "Jumlah SD Kecamatan Sayung",
            "halaman": 12,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "Unit",
            "source_type": "pdf_extraction",
            "kolom": ["Status", "2024"],
            "records": [{"Status": "Negeri", "2024": "45"}],
        },
        {
            "table_id": "t_sd_bonang",
            "doc_id": "doc_bonang",
            "doc_title": "Statistik Kecamatan 2024",
            "table_number": "2.1",
            "table_title": "Jumlah SD Kecamatan Bonang",
            "halaman": 14,
            "kecamatan": "",
            "tahun": "2024",
            "satuan": "Unit",
            "source_type": "pdf_extraction",
            "kolom": ["Status", "2024"],
            "records": [{"Status": "Negeri", "2024": "38"}],
        },
    ]
    assert detect_cross_publication_conflicts(kec_fallback_tables) == []

    # 3. Multiple subperiods between the SAME two docs produce distinct fingerprints (no collision)
    subperiod_tables = [
        {
            "table_id": "t_a_feb",
            "doc_id": "doc_sakernas_a",
            "doc_title": "Sakernas A 2024",
            "table_number": "1.1",
            "table_title": "TPT Februari 2024",
            "halaman": 5,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "5,10%"}],
        },
        {
            "table_id": "t_b_feb",
            "doc_id": "doc_sakernas_b",
            "doc_title": "Sakernas B 2024",
            "table_number": "1.1",
            "table_title": "TPT Februari 2024",
            "halaman": 7,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "5,30%"}],
        },
        {
            "table_id": "t_a_agu",
            "doc_id": "doc_sakernas_a",
            "doc_title": "Sakernas A 2024",
            "table_number": "1.2",
            "table_title": "TPT Agustus 2024",
            "halaman": 9,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "4,75%"}],
        },
        {
            "table_id": "t_b_agu",
            "doc_id": "doc_sakernas_b",
            "doc_title": "Sakernas B 2024",
            "table_number": "1.2",
            "table_title": "TPT Agustus 2024",
            "halaman": 11,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "satuan": "%",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024"],
            "records": [{"Wilayah": "Kabupaten Demak", "2024": "4,90%"}],
        },
    ]
    sub_findings = detect_cross_publication_conflicts(subperiod_tables)
    assert len(sub_findings) == 2
    assert len({f["finding_fingerprint"] for f in sub_findings}) == 2
    assert {f["details"]["subperiod"] for f in sub_findings} == {"februari", "agustus"}

    # 4a. Year sequence: descending (2024, 2023, 2022) is valid; mixed-direction (2022, 2024, 2023) is flagged
    year_seq_tables = [
        {
            "table_id": "t_desc_ok",
            "doc_id": "doc_y",
            "doc_title": "Pub Y",
            "table_number": "1.1",
            "table_title": "IPM 2022-2024",
            "halaman": 1,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2024", "2023", "2022"],
            "records": [{"Wilayah": "Demak", "2024": "74,1", "2023": "73,8", "2022": "73,2"}],
        },
        {
            "table_id": "t_mixed_bad",
            "doc_id": "doc_y",
            "doc_title": "Pub Y",
            "table_number": "1.2",
            "table_title": "TPT 2022-2024",
            "halaman": 2,
            "kecamatan": "Kabupaten Demak",
            "tahun": "2024",
            "source_type": "pdf_extraction",
            "kolom": ["Wilayah", "2022", "2024", "2023"],
            "records": [{"Wilayah": "Demak", "2022": "5,1", "2024": "4,7", "2023": "5,0"}],
        },
    ]
    yr_anomalies = detect_extraction_anomalies(year_seq_tables, [])
    assert len(yr_anomalies) == 1
    assert yr_anomalies[0]["table_id_a"] == "t_mixed_bad"
    assert yr_anomalies[0]["details"]["anomaly_type"] == "YEAR_SEQUENCE_ANOMALY"

    # 4b. Chat blind spots: 'unknown_indicator' fallback should NOT match unrelated 'unknown_indicator' publication
    unknown_msgs = [
        {"question": "???", "answer": "Maaf, data tersebut tidak tersedia."}
    ]
    unrelated_pubs = [
        {"publication_id": "doc_misc", "title": "---", "release_date": "2024-01-01"}
    ]
    blind_spots = detect_chat_blind_spots(unknown_msgs, unrelated_pubs, [])
    assert len(blind_spots) == 1
    assert blind_spots[0]["indicator_key"] == "unknown_indicator"
    assert blind_spots[0]["candidate_doc_ids"] == []


