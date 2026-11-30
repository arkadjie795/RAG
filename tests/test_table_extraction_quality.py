"""
Unit tests for TableCleaner word spacing, header boundary detection,
and watermark / invalid table rejection.
"""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, patch
import pandas as pd

try:
    from modules.extraction.table_cleaner import TableCleaner
except ModuleNotFoundError:
    _tc_path = Path(__file__).resolve().parent.parent / "modules" / "extraction" / "table_cleaner.py"
    _spec = importlib.util.spec_from_file_location("modules.extraction.table_cleaner", _tc_path)
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    TableCleaner = _mod.TableCleaner


def _load_extractor_and_ocr():
    """Import BPSTableExtractor and BPSOCRHandler, stubbing missing optional PDF/OCR deps."""
    stubs = {}
    for mod_name in ("pdfplumber", "fitz", "rapidocr_onnxruntime"):
        if mod_name not in sys.modules:
            try:
                __import__(mod_name)
            except ModuleNotFoundError:
                stub = types.ModuleType(mod_name)
                if mod_name == "pdfplumber":
                    stub.page = types.SimpleNamespace(Page=object)
                    stub.open = MagicMock()
                elif mod_name == "fitz":
                    stub.Page = object
                    stub.open = MagicMock()
                elif mod_name == "rapidocr_onnxruntime":
                    stub.RapidOCR = MagicMock()
                stubs[mod_name] = stub

    with patch.dict(sys.modules, stubs):
        from modules.extraction.table_extractor import BPSTableExtractor
        from modules.extraction.ocr_handler import BPSOCRHandler
        return BPSTableExtractor, BPSOCRHandler


BPSTableExtractor, BPSOCRHandler = _load_extractor_and_ocr()


class TestTableExtractionQuality(unittest.TestCase):

    def test_normalize_merged_words_preserves_acronyms(self):
        self.assertEqual(
            TableCleaner.normalize_merged_words("Tabel 2.1BatasMinimum danMaksimum Indikator IPG"),
            "Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG",
        )
        self.assertEqual(
            TableCleaner.normalize_merged_words("PDRB Kabupaten Demak (km2)"),
            "PDRB Kabupaten Demak (km2)",
        )
        self.assertEqual(
            TableCleaner.normalize_merged_words("Pengeluaranper Kapita"),
            "Pengeluaran per Kapita",
        )
        self.assertEqual(
            TableCleaner.normalize_merged_words("AngkaHarapanLamaSekolah"),
            "Angka Harapan Lama Sekolah",
        )
        self.assertEqual(
            TableCleaner.normalize_merged_words("Luas Wilayah BPS (m2)"),
            "Luas Wilayah BPS (m2)",
        )
        self.assertEqual(
            TableCleaner.clean_cell_text("Tabel 2.1BatasMinimum danMaksimum"),
            "Tabel 2.1 Batas Minimum dan Maksimum",
        )
        self.assertEqual(TableCleaner.clean_cell_text("km2"), "km2")
        self.assertEqual(TableCleaner.clean_cell_text("m2"), "m2")
        # Preserve statistical symbols intact
        self.assertEqual(TableCleaner.clean_cell_text("-"), "-")
        self.assertEqual(TableCleaner.clean_cell_text("..."), "...")

    def test_detect_header_rows_stops_at_numeric_or_merged_data_row(self):
        matrix_merged_nums = [
            ["Indikator", "Maksimum Laki-laki Perempuan"],
            ["Angka Harapan Hidup", "82,5 87,5 17,5 22,5"],
            ["Angka Harapan Lama Sekolah", "18 18 0 0"],
        ]
        self.assertEqual(TableCleaner.detect_header_rows(matrix_merged_nums), 1)

        matrix_col_indices = [
            ["Kecamatan", "Jumlah"],
            ["(1)", "(2)"],
            ["Bonang", "1200"],
        ]
        self.assertEqual(TableCleaner.detect_header_rows(matrix_col_indices), 2)

        matrix_years = [
            ["Kecamatan", "Penduduk", "Penduduk"],
            ["", "2024", "2025"],
            ["Bonang", "100", "110"],
        ]
        self.assertEqual(TableCleaner.detect_header_rows(matrix_years), 2)

        df_clean = TableCleaner.clean_table_dataframe(matrix_merged_nums)
        self.assertIsNotNone(df_clean)
        self.assertEqual(len(df_clean), 2)
        self.assertEqual(df_clean.iloc[0, 0], "Angka Harapan Hidup")

    def test_cleaner_rejects_watermark_fragment_matrix(self):
        df_wm = pd.DataFrame(
            [
                ["Kolom_1", "d i"],
                ["s p b", "o g"],
                [". b a", "o g"],
                ["k k", "o g"],
            ],
            columns=["Kolom_1", "Kolom_2"],
        )
        self.assertFalse(TableCleaner.is_valid_statistical_table(df_wm, "Tabel Statistik"))
        self.assertFalse(TableCleaner.is_valid_statistical_table(df_wm, "Tabel 1.1"))

    def test_cleaner_rejects_generic_title_and_insufficient_numeric_rows(self):
        df_valid_data = pd.DataFrame(
            [
                ["Bonang", 1200, 1300],
                ["Sayung", 1400, "-"],
            ],
            columns=["Kecamatan", "2024", "2025"],
        )
        # Generic title without table number must be rejected
        self.assertFalse(TableCleaner.is_valid_statistical_table(df_valid_data, "Tabel Statistik"))
        self.assertFalse(TableCleaner.is_valid_statistical_table(df_valid_data, "Table Statistics"))

        # Numbered table with >= 2 statistical rows is accepted
        self.assertTrue(
            TableCleaner.is_valid_statistical_table(
                df_valid_data, "Tabel 2.1 Jumlah Penduduk Kabupaten Demak"
            )
        )

        # Only 1 real numeric/statistical row (other rows pure text) -> rejected
        df_one_stat_row = pd.DataFrame(
            [
                ["Keterangan", "Catatan umum", "Sumber BPS"],
                ["Bonang", 1200, 1300],
                ["Catatan kaki", "Data sementara", "Lihat lampiran"],
            ],
            columns=["Kecamatan", "2024", "2025"],
        )
        self.assertFalse(
            TableCleaner.is_valid_statistical_table(
                df_one_stat_row, "Tabel 2.2 Penduduk"
            )
        )

    def test_has_merged_numeric_cells_detects_collapsed_columns(self):
        collapsed = [
            ["Indikator", "Vals"],
            ["HLS", "18 18 0 0"],
            ["RLS", "15 15 0 0"],
        ]
        separated = [
            ["Indikator", "Max", "Min"],
            ["HLS", "18", "0"],
            ["RLS", "15", "0"],
        ]
        self.assertTrue(BPSTableExtractor._has_merged_numeric_cells(collapsed))
        self.assertFalse(BPSTableExtractor._has_merged_numeric_cells(separated))

    def test_semi_bordered_table_splits_merged_numeric_columns(self):
        extractor = BPSTableExtractor()
        words = [
            # Header row
            {"text": "Indikator", "x0": 60.0, "x1": 108.0, "top": 100.0},
            {"text": "Maksimum_L", "x0": 260.0, "x1": 310.0, "top": 100.0},
            {"text": "Maksimum_P", "x0": 320.0, "x1": 370.0, "top": 100.0},
            {"text": "Minimum_L", "x0": 380.0, "x1": 430.0, "top": 100.0},
            {"text": "Minimum_P", "x0": 440.0, "x1": 490.0, "top": 100.0},
            # Row 1: Angka Harapan Hidup (tahun) 82,5 87,5 17,5 22,5
            {"text": "Angka", "x0": 60.0, "x1": 90.0, "top": 125.0},
            {"text": "Harapan", "x0": 93.0, "x1": 132.0, "top": 125.0},
            {"text": "Hidup", "x0": 135.0, "x1": 162.0, "top": 125.0},
            {"text": "(tahun)", "x0": 165.0, "x1": 200.0, "top": 125.0},
            {"text": "82,5", "x0": 260.0, "x1": 282.0, "top": 125.0},
            {"text": "87,5", "x0": 320.0, "x1": 342.0, "top": 125.0},
            {"text": "17,5", "x0": 380.0, "x1": 402.0, "top": 125.0},
            {"text": "22,5", "x0": 440.0, "x1": 462.0, "top": 125.0},
            # Row 2: Angka Harapan Lama Sekolah (tahun) 18 18 0 0
            {"text": "Angka", "x0": 60.0, "x1": 90.0, "top": 145.0},
            {"text": "Harapan", "x0": 93.0, "x1": 132.0, "top": 145.0},
            {"text": "Lama", "x0": 135.0, "x1": 160.0, "top": 145.0},
            {"text": "Sekolah", "x0": 163.0, "x1": 198.0, "top": 145.0},
            {"text": "(tahun)", "x0": 201.0, "x1": 236.0, "top": 145.0},
            {"text": "18", "x0": 260.0, "x1": 274.0, "top": 145.0},
            {"text": "18", "x0": 320.0, "x1": 334.0, "top": 145.0},
            {"text": "0", "x0": 380.0, "x1": 388.0, "top": 145.0},
            {"text": "0", "x0": 440.0, "x1": 448.0, "top": 145.0},
            # Row 3: Angka Rata-rata Lama Sekolah (tahun) 15 15 0 0
            {"text": "Angka", "x0": 60.0, "x1": 90.0, "top": 165.0},
            {"text": "Rata-rata", "x0": 93.0, "x1": 135.0, "top": 165.0},
            {"text": "Lama", "x0": 138.0, "x1": 163.0, "top": 165.0},
            {"text": "Sekolah", "x0": 166.0, "x1": 201.0, "top": 165.0},
            {"text": "(tahun)", "x0": 204.0, "x1": 239.0, "top": 165.0},
            {"text": "15", "x0": 260.0, "x1": 274.0, "top": 165.0},
            {"text": "15", "x0": 320.0, "x1": 334.0, "top": 165.0},
            {"text": "0", "x0": 380.0, "x1": 388.0, "top": 165.0},
            {"text": "0", "x0": 440.0, "x1": 448.0, "top": 165.0},
        ]
        mock_crop = MagicMock()
        mock_crop.extract_words.return_value = words
        mock_page = MagicMock()
        mock_page.crop.return_value = mock_crop

        bbox = (50.0, 90.0, 500.0, 190.0)
        split_matrix = extractor._split_merged_columns_from_words(mock_page, bbox)
        self.assertIsNotNone(split_matrix)
        self.assertEqual(len(split_matrix[0]), 5)
        self.assertEqual(split_matrix[0], ["Indikator", "Maksimum_L", "Maksimum_P", "Minimum_L", "Minimum_P"])
        self.assertEqual(split_matrix[1], ["Angka Harapan Hidup (tahun)", "82,5", "87,5", "17,5", "22,5"])
        self.assertEqual(split_matrix[2], ["Angka Harapan Lama Sekolah (tahun)", "18", "18", "0", "0"])
        self.assertEqual(split_matrix[3], ["Angka Rata-rata Lama Sekolah (tahun)", "15", "15", "0", "0"])

        df = TableCleaner.clean_table_dataframe(split_matrix)
        self.assertIsNotNone(df)
        self.assertEqual(list(df.columns), ["Indikator", "Maksimum_L", "Maksimum_P", "Minimum_L", "Minimum_P"])
        self.assertTrue(
            TableCleaner.is_valid_statistical_table(
                df, "Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG"
            )
        )

    def test_merge_line_words_keeps_statistical_nil_symbols_separate(self):
        # Label + '-' and '-' + '-' separated by 8.0 pts must NOT merge into 'Label -' or '- -'
        line_words = [
            {"text": "Bonang", "x0": 60.0, "x1": 100.0, "top": 120.0, "has_x1": True},
            {"text": "-", "x0": 108.0, "x1": 112.0, "top": 120.0, "has_x1": True},
            {"text": "-", "x0": 120.0, "x1": 124.0, "top": 120.0, "has_x1": True},
            {"text": "...", "x0": 132.0, "x1": 140.0, "top": 120.0, "has_x1": True},
        ]
        segs = BPSTableExtractor._merge_line_words_into_segments(line_words)
        self.assertEqual([s["text"] for s in segs], ["Bonang", "-", "-", "..."])

        # Verify through _split_merged_columns_from_words so NIL columns and headers stay distinct
        extractor = BPSTableExtractor()
        words = [
            {"text": "Kecamatan", "x0": 60.0, "x1": 105.0, "top": 100.0},
            {"text": "A", "x0": 108.0, "x1": 114.0, "top": 100.0},
            {"text": "B", "x0": 120.0, "x1": 126.0, "top": 100.0},
            {"text": "Bonang", "x0": 60.0, "x1": 100.0, "top": 120.0},
            {"text": "-", "x0": 108.0, "x1": 112.0, "top": 120.0},
            {"text": "-", "x0": 120.0, "x1": 124.0, "top": 120.0},
            {"text": "Sayung", "x0": 60.0, "x1": 98.0, "top": 140.0},
            {"text": "12", "x0": 106.0, "x1": 116.0, "top": 140.0},
            {"text": "0", "x0": 120.0, "x1": 126.0, "top": 140.0},
        ]
        mock_crop = MagicMock()
        mock_crop.extract_words.return_value = words
        mock_page = MagicMock()
        mock_page.crop.return_value = mock_crop

        split_matrix = extractor._split_merged_columns_from_words(mock_page, (50.0, 90.0, 200.0, 160.0))
        self.assertIsNotNone(split_matrix)
        self.assertEqual(split_matrix[0], ["Kecamatan", "A", "B"])
        self.assertEqual(split_matrix[1], ["Bonang", "-", "-"])
        self.assertEqual(split_matrix[2], ["Sayung", "12", "0"])
        df = TableCleaner.clean_table_dataframe(split_matrix)
        self.assertIsNotNone(df)
        self.assertEqual(list(df.columns), ["Kecamatan", "A", "B"])

    def test_ocr_filters_watermark_boxes_before_line_grouping(self):
        handler = BPSOCRHandler(dpi=150)
        watermark_boxes = [
            {"text": ch, "x0": 100.0 + idx * 30, "y0": 200.0, "x1": 115.0 + idx * 30, "y1": 220.0, "xc": 107.5 + idx * 30, "yc": 210.0, "score": 0.9}
            for idx, ch in enumerate(["d", "i", "o", "g", "s", "p", "b"])
        ]
        self.assertIsNone(handler.extract_table_from_page(watermark_boxes, page_num=5))

        # Even if watermark letters appear alongside a non-numbered "Table" line, no fallback title should pass
        mixed_no_number = watermark_boxes + [
            {"text": "Table", "x0": 50.0, "y0": 80.0, "x1": 100.0, "y1": 95.0, "xc": 75.0, "yc": 87.5, "score": 0.95},
            {"text": "Bonang", "x0": 50.0, "y0": 150.0, "x1": 100.0, "y1": 165.0, "xc": 75.0, "yc": 157.5, "score": 0.95},
            {"text": "1200", "x0": 200.0, "y0": 150.0, "x1": 240.0, "y1": 165.0, "xc": 220.0, "yc": 157.5, "score": 0.95},
            {"text": "Sayung", "x0": 50.0, "y0": 180.0, "x1": 100.0, "y1": 195.0, "xc": 75.0, "yc": 187.5, "score": 0.95},
            {"text": "1400", "x0": 200.0, "y0": 180.0, "x1": 240.0, "y1": 195.0, "xc": 220.0, "yc": 187.5, "score": 0.95},
        ]
        self.assertIsNone(handler.extract_table_from_page(mixed_no_number, page_num=5))

        # Valid numbered table with interleaved watermark letters: watermark boxes must be dropped before grouping
        valid_with_wm = [
            {"text": "Tabel 2.1 Jumlah Penduduk", "x0": 50.0, "y0": 60.0, "x1": 260.0, "y1": 75.0, "xc": 155.0, "yc": 67.5, "score": 0.98},
            {"text": "Kecamatan", "x0": 50.0, "y0": 100.0, "x1": 120.0, "y1": 115.0, "xc": 85.0, "yc": 107.5, "score": 0.98},
            {"text": "Jumlah", "x0": 220.0, "y0": 100.0, "x1": 265.0, "y1": 115.0, "xc": 242.5, "yc": 107.5, "score": 0.98},
            {"text": "Bonang", "x0": 50.0, "y0": 150.0, "x1": 100.0, "y1": 165.0, "xc": 75.0, "yc": 157.5, "score": 0.98},
            {"text": "d", "x0": 150.0, "y0": 150.0, "x1": 160.0, "y1": 165.0, "xc": 155.0, "yc": 157.5, "score": 0.8},
            {"text": "1200", "x0": 220.0, "y0": 150.0, "x1": 250.0, "y1": 165.0, "xc": 235.0, "yc": 157.5, "score": 0.98},
            {"text": "Sayung", "x0": 50.0, "y0": 180.0, "x1": 100.0, "y1": 195.0, "xc": 75.0, "yc": 187.5, "score": 0.98},
            {"text": "o", "x0": 150.0, "y0": 180.0, "x1": 160.0, "y1": 195.0, "xc": 155.0, "yc": 187.5, "score": 0.8},
            {"text": "1400", "x0": 220.0, "y0": 180.0, "x1": 250.0, "y1": 195.0, "xc": 235.0, "yc": 187.5, "score": 0.98},
        ]
        with patch.object(handler, "_group_into_lines", wraps=handler._group_into_lines) as spy_group:
            res = handler.extract_table_from_page(valid_with_wm, page_num=5)
            passed_boxes = spy_group.call_args[0][0]
            passed_texts = [b["text"] for b in passed_boxes]
            self.assertNotIn("d", passed_texts)
            self.assertNotIn("o", passed_texts)
        self.assertIsNotNone(res)
        self.assertEqual(len(res["kolom"]), 2)
        self.assertEqual(res["records"][0]["Kecamatan"], "Bonang")
        self.assertEqual(res["records"][0]["Jumlah"], 1200)

    def test_extract_table_context_normalizes_words_and_drops_untitled_fallback(self):
        extractor = BPSTableExtractor()
        mock_page = MagicMock()
        mock_page.height = 800.0
        mock_page.width = 600.0

        above_crop = MagicMock()
        above_crop.extract_text.return_value = "Tabel 2.1BatasMinimum danMaksimum Indikator IPG"
        below_crop = MagicMock()
        below_crop.extract_text.return_value = "Sumber: BPSDemak\nCatatan: DataSementara"
        mock_page.crop.side_effect = [above_crop, below_crop]
        mock_page.extract_text.return_value = ""

        ctx = extractor._extract_table_context(mock_page, (50.0, 200.0, 550.0, 400.0))
        self.assertEqual(ctx["judul_tabel"], "Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG")
        self.assertEqual(ctx["sumber"], "BPS Demak")
        self.assertEqual(ctx["catatan"], "Data Sementara")

        # Untitled border box -> empty judul_tabel (not 'Tabel Statistik')
        empty_crop = MagicMock()
        empty_crop.extract_text.return_value = ""
        mock_page.crop.side_effect = [empty_crop, empty_crop]
        mock_page.extract_text.return_value = ""
        ctx_empty = extractor._extract_table_context(mock_page, (50.0, 200.0, 550.0, 400.0))
        self.assertEqual(ctx_empty["judul_tabel"], "")

    def test_extract_tables_from_pdf_splits_collapsed_semi_bordered_table(self):
        extractor = BPSTableExtractor()

        collapsed_matrix = [
            ["Indikator", "Vals"],
            ["Angka Harapan Hidup (tahun)", "82,5 87,5 17,5 22,5"],
            ["Angka Harapan Lama Sekolah (tahun)", "18 18 0 0"],
            ["Angka Rata-rata Lama Sekolah (tahun)", "15 15 0 0"],
        ]
        split_words = [
            {"text": "Indikator", "x0": 60.0, "x1": 108.0, "top": 210.0},
            {"text": "Max_L", "x0": 260.0, "x1": 295.0, "top": 210.0},
            {"text": "Max_P", "x0": 320.0, "x1": 355.0, "top": 210.0},
            {"text": "Min_L", "x0": 380.0, "x1": 415.0, "top": 210.0},
            {"text": "Min_P", "x0": 440.0, "x1": 475.0, "top": 210.0},
            {"text": "Angka Harapan Hidup (tahun)", "x0": 60.0, "x1": 200.0, "top": 235.0},
            {"text": "82,5", "x0": 260.0, "x1": 282.0, "top": 235.0},
            {"text": "87,5", "x0": 320.0, "x1": 342.0, "top": 235.0},
            {"text": "17,5", "x0": 380.0, "x1": 402.0, "top": 235.0},
            {"text": "22,5", "x0": 440.0, "x1": 462.0, "top": 235.0},
            {"text": "Angka Harapan Lama Sekolah (tahun)", "x0": 60.0, "x1": 236.0, "top": 255.0},
            {"text": "18", "x0": 260.0, "x1": 274.0, "top": 255.0},
            {"text": "18", "x0": 320.0, "x1": 334.0, "top": 255.0},
            {"text": "0", "x0": 380.0, "x1": 388.0, "top": 255.0},
            {"text": "0", "x0": 440.0, "x1": 448.0, "top": 255.0},
            {"text": "Angka Rata-rata Lama Sekolah (tahun)", "x0": 60.0, "x1": 239.0, "top": 275.0},
            {"text": "15", "x0": 260.0, "x1": 274.0, "top": 275.0},
            {"text": "15", "x0": 320.0, "x1": 334.0, "top": 275.0},
            {"text": "0", "x0": 380.0, "x1": 388.0, "top": 275.0},
            {"text": "0", "x0": 440.0, "x1": 448.0, "top": 275.0},
        ]

        mock_tbl = MagicMock()
        mock_tbl.bbox = (50.0, 200.0, 500.0, 300.0)
        mock_tbl.extract.return_value = collapsed_matrix

        above_crop = MagicMock()
        above_crop.extract_text.return_value = "Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG"
        below_crop = MagicMock()
        below_crop.extract_text.return_value = "Sumber: BPS"
        split_crop = MagicMock()
        split_crop.extract_words.return_value = split_words

        def crop_dispatch(bbox):
            if bbox[1] < 200.0:
                return above_crop
            if bbox[1] >= 300.0:
                return below_crop
            return split_crop

        clean_page = MagicMock()
        clean_page.height = 800.0
        clean_page.width = 600.0
        clean_page.lines = [1, 2, 3, 4]
        clean_page.rects = []
        clean_page.extract_text.return_value = "Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG"
        clean_page.find_tables.return_value = [mock_tbl]
        clean_page.crop.side_effect = crop_dispatch

        raw_page = MagicMock()
        raw_page.filter.return_value = clean_page

        mock_pdf = MagicMock()
        mock_pdf.pages = [raw_page]
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = False

        with patch("modules.extraction.table_extractor.pdfplumber.open", return_value=mock_pdf):
            with patch.object(Path, "exists", return_value=True):
                tables = extractor.extract_tables_from_pdf(Path("dummy.pdf"), pages_to_extract=[1])

        self.assertEqual(len(tables), 1)
        self.assertEqual(len(tables[0]["kolom"]), 5)
        find_kwargs = clean_page.find_tables.call_args.kwargs["table_settings"]
        self.assertEqual(find_kwargs.get("text_x_tolerance"), 2)

    def test_split_merged_columns_gender_2025_wrapped_labels_and_spanning_values(self):
        extractor = BPSTableExtractor()
        # Exact coordinates from Statistik Gender 2025 p.24 Tabel 2.1
        words = [
            {"text": "Maksimum", "x0": 280.0, "x1": 333.2, "top": 97.8},
            {"text": "Minimum", "x0": 424.1, "x1": 468.7, "top": 97.8},
            {"text": "Indikator", "x0": 130.6, "x1": 172.9, "top": 108.9},
            {"text": "Laki-laki", "x0": 250.4, "x1": 290.8, "top": 119.9},
            {"text": "Perempuan", "x0": 311.9, "x1": 368.8, "top": 119.9},
            {"text": "Laki-laki", "x0": 392.2, "x1": 432.5, "top": 119.9},
            {"text": "Perempuan", "x0": 454.0, "x1": 510.9, "top": 119.9},
            {"text": "(1)", "x0": 145.0, "x1": 158.5, "top": 138.5},
            {"text": "(2)", "x0": 263.9, "x1": 277.4, "top": 138.5},
            {"text": "(3)", "x0": 333.6, "x1": 347.1, "top": 138.5},
            {"text": "(4)", "x0": 405.6, "x1": 419.1, "top": 138.5},
            {"text": "(5)", "x0": 475.7, "x1": 489.2, "top": 138.5},
            {"text": "Angka", "x0": 97.6, "x1": 128.9, "top": 153.5},
            {"text": "Harapan", "x0": 131.8, "x1": 174.0, "top": 153.5},
            {"text": "Hidup", "x0": 177.0, "x1": 205.7, "top": 153.5},
            {"text": "82,5", "x0": 259.9, "x1": 281.4, "top": 160.8},
            {"text": "87,5", "x0": 329.6, "x1": 351.1, "top": 160.8},
            {"text": "17,5", "x0": 401.6, "x1": 423.1, "top": 160.8},
            {"text": "22,5", "x0": 471.6, "x1": 493.1, "top": 160.8},
            {"text": "(tahun)", "x0": 134.3, "x1": 169.2, "top": 168.0},
            {"text": "Angka", "x0": 76.8, "x1": 108.1, "top": 183.1},
            {"text": "Harapan", "x0": 111.0, "x1": 153.3, "top": 183.1},
            {"text": "Lama", "x0": 156.2, "x1": 183.9, "top": 183.1},
            {"text": "Sekolah", "x0": 186.8, "x1": 226.6, "top": 183.1},
            {"text": "18", "x0": 264.5, "x1": 276.7, "top": 190.3},
            {"text": "18", "x0": 334.2, "x1": 346.5, "top": 190.3},
            {"text": "0", "x0": 409.3, "x1": 415.5, "top": 190.3},
            {"text": "0", "x0": 479.3, "x1": 485.4, "top": 190.3},
            {"text": "(tahun)", "x0": 134.3, "x1": 169.2, "top": 197.7},
            {"text": "Angka", "x0": 75.0, "x1": 106.2, "top": 212.8},
            {"text": "Rata-rata", "x0": 109.2, "x1": 155.1, "top": 212.8},
            {"text": "Lama", "x0": 158.0, "x1": 185.7, "top": 212.8},
            {"text": "Sekolah", "x0": 188.6, "x1": 228.4, "top": 212.8},
            {"text": "15", "x0": 264.5, "x1": 276.7, "top": 220.0},
            {"text": "15", "x0": 334.2, "x1": 346.5, "top": 220.0},
            {"text": "0", "x0": 409.3, "x1": 415.5, "top": 220.0},
            {"text": "0", "x0": 479.3, "x1": 485.4, "top": 220.0},
            {"text": "(tahun)", "x0": 134.3, "x1": 169.2, "top": 227.2},
            {"text": "Pengeluaran", "x0": 80.4, "x1": 142.8, "top": 242.3},
            {"text": "per", "x0": 145.8, "x1": 161.7, "top": 242.3},
            {"text": "Kapita", "x0": 164.8, "x1": 196.0, "top": 242.3},
            {"text": "yang", "x0": 199.1, "x1": 222.9, "top": 242.3},
            {"text": "26.572.352", "x0": 279.0, "x1": 334.1, "top": 249.5},
            {"text": "1.007.436", "x0": 421.9, "x1": 470.9, "top": 249.5},
            {"text": "Disesuaikan", "x0": 109.6, "x1": 169.6, "top": 256.8},
            {"text": "(Rp)", "x0": 172.4, "x1": 193.9, "top": 256.8},
        ]
        mock_crop = MagicMock()
        mock_crop.extract_words.return_value = words
        mock_page = MagicMock()
        mock_page.crop.return_value = mock_crop

        split_matrix = extractor._split_merged_columns_from_words(
            mock_page, (66.7, 91.3, 516.3, 268.7), raw_col_count=3
        )
        self.assertIsNotNone(split_matrix)
        self.assertEqual(len(split_matrix[0]), 5)

        df = TableCleaner.clean_table_dataframe(split_matrix)
        self.assertIsNotNone(df)
        self.assertEqual(
            list(df.columns),
            ["Indikator", "Maksimum_Laki_laki", "Maksimum_Perempuan", "Minimum_Laki_laki", "Minimum_Perempuan"],
        )
        self.assertEqual(len(df), 4)
        self.assertEqual(df.iloc[0, 0], "Angka Harapan Hidup (tahun)")
        self.assertEqual(df.iloc[1]["Maksimum_Laki_laki"], 18)
        self.assertEqual(df.iloc[1]["Minimum_Perempuan"], 0)
        self.assertTrue(
            TableCleaner.is_valid_statistical_table(df, "Tabel 2.1 Batas Minimum dan Maksimum Indikator IPG")
        )

    def test_split_merged_columns_does_not_short_circuit_when_cols_not_improved(self):
        extractor = BPSTableExtractor()
        # Heuristic produces only 3 columns (same as raw_col_count=3), so it must fall through to text-strategy
        words = [
            {"text": "Indikator", "x0": 60.0, "x1": 110.0, "top": 100.0},
            {"text": "Vals", "x0": 250.0, "x1": 350.0, "top": 100.0},
            {"text": "A", "x0": 60.0, "x1": 70.0, "top": 120.0},
            {"text": "10", "x0": 250.0, "x1": 265.0, "top": 120.0},
            {"text": "20", "x0": 280.0, "x1": 295.0, "top": 120.0},
            {"text": "B", "x0": 60.0, "x1": 70.0, "top": 140.0},
            {"text": "15", "x0": 250.0, "x1": 265.0, "top": 140.0},
            {"text": "25", "x0": 280.0, "x1": 295.0, "top": 140.0},
            # Spanning token bridging x=260..290 causes heuristic to yield <= 2-3 cols
            {"text": "9999999", "x0": 255.0, "x1": 292.0, "top": 160.0},
        ]
        fallback_tbl = MagicMock()
        fallback_tbl.extract.return_value = [
            ["Indikator", "C1", "C2", "C3"],
            ["A", "10", "20", "30"],
            ["B", "15", "25", "35"],
        ]
        mock_crop = MagicMock()
        mock_crop.extract_words.return_value = words
        mock_crop.find_tables.return_value = [fallback_tbl]
        mock_page = MagicMock()
        mock_page.crop.return_value = mock_crop

        split_matrix = extractor._split_merged_columns_from_words(
            mock_page, (50.0, 90.0, 400.0, 180.0), raw_col_count=3
        )
        self.assertIsNotNone(split_matrix)
        self.assertEqual(len(split_matrix[0]), 4)
        mock_crop.find_tables.assert_called_once()

    def test_extract_multiline_two_column_bps_caption(self):
        extractor = BPSTableExtractor()
        mock_page = MagicMock()
        mock_page.height = 800.0
        mock_page.width = 600.0
        above_crop = MagicMock()
        above_crop.extract_text.return_value = (
            "Kecamatan Dempet Dalam Angka 2026\n"
            "Tabel Jumlah Tenaga Kesehatan Menurut Unit Kerja di\n"
            "4.2.2\n"
            "Kecamatan Dempet, 2025\n"
            "Table\n"
            "Number of Health Workers by Work Unit Dempet District,\n"
            "2025"
        )
        below_crop = MagicMock()
        below_crop.extract_text.return_value = ""
        mock_page.crop.side_effect = [above_crop, below_crop]
        mock_page.extract_text.return_value = above_crop.extract_text.return_value

        ctx = extractor._extract_table_context(mock_page, (42.5, 136.6, 377.1, 413.7))
        self.assertEqual(
            ctx["judul_tabel"],
            "Tabel 4.2.2 Jumlah Tenaga Kesehatan Menurut Unit Kerja di Kecamatan Dempet, 2025",
        )

        # Also ensure gatekeeper has_table_title accepts split-line captions even with 0 lines/rects
        self.assertTrue(BPSTableExtractor._has_table_caption(above_crop.extract_text.return_value))

    def test_ocr_preserves_uppercase_single_letter_headers_L_and_P(self):
        handler = BPSOCRHandler(dpi=150)
        boxes = [
            {"text": "Tabel 3.1 Jumlah Penduduk", "x0": 50.0, "y0": 60.0, "x1": 260.0, "y1": 75.0, "xc": 155.0, "yc": 67.5, "score": 0.98},
            {"text": "Kecamatan", "x0": 50.0, "y0": 100.0, "x1": 120.0, "y1": 115.0, "xc": 85.0, "yc": 107.5, "score": 0.98},
            {"text": "L", "x0": 180.0, "y0": 100.0, "x1": 192.0, "y1": 115.0, "xc": 186.0, "yc": 107.5, "score": 0.98},
            {"text": "P", "x0": 260.0, "y0": 100.0, "x1": 272.0, "y1": 115.0, "xc": 266.0, "yc": 107.5, "score": 0.98},
            # Lowercase watermark fragments that must still be dropped
            {"text": "p", "x0": 140.0, "y0": 148.0, "x1": 150.0, "y1": 163.0, "xc": 145.0, "yc": 155.5, "score": 0.8},
            {"text": "d", "x0": 140.0, "y0": 178.0, "x1": 150.0, "y1": 193.0, "xc": 145.0, "yc": 185.5, "score": 0.8},
            # Data rows
            {"text": "Bonang", "x0": 50.0, "y0": 150.0, "x1": 100.0, "y1": 165.0, "xc": 75.0, "yc": 157.5, "score": 0.98},
            {"text": "1200", "x0": 175.0, "y0": 150.0, "x1": 205.0, "y1": 165.0, "xc": 190.0, "yc": 157.5, "score": 0.98},
            {"text": "1150", "x0": 255.0, "y0": 150.0, "x1": 285.0, "y1": 165.0, "xc": 270.0, "yc": 157.5, "score": 0.98},
            {"text": "Sayung", "x0": 50.0, "y0": 180.0, "x1": 100.0, "y1": 195.0, "xc": 75.0, "yc": 187.5, "score": 0.98},
            {"text": "1400", "x0": 175.0, "y0": 180.0, "x1": 205.0, "y1": 195.0, "xc": 190.0, "yc": 187.5, "score": 0.98},
            {"text": "1350", "x0": 255.0, "y0": 180.0, "x1": 285.0, "y1": 195.0, "xc": 270.0, "yc": 187.5, "score": 0.98},
        ]
        res = handler.extract_table_from_page(boxes, page_num=3)
        self.assertIsNotNone(res)
        self.assertEqual(res["kolom"], ["Kecamatan", "L", "P"])
        self.assertEqual(res["records"][0]["L"], 1200)
        self.assertEqual(res["records"][0]["P"], 1150)

    def test_verify_sample_extraction_nan_guard_unmatched_log_and_api_key_redaction(self):
        import scripts.verify_sample_extraction as vse

        # 1. NaN / Inf sanitization with allow_nan=False and unmatched rowcount logging
        mock_cur = MagicMock()
        mock_cur.rowcount = 0
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_cur
        mock_ctx.__exit__.return_value = False

        tables = [{
            "halaman": 24,
            "tabel_id": "p24_t1",
            "judul_tabel": "Tabel 2.1 Test",
            "kolom": ["Indikator", "Nilai"],
            "records": [{"Indikator": "X", "Nilai": float("nan")}, {"Indikator": "Y", "Nilai": float("inf")}],
        }]
        with patch.object(vse, "get_db_cursor", return_value=mock_ctx), \
             patch.object(vse.logger, "warning") as mock_warn:
            updated = vse._apply_extracted_updates("doc_123", tables)
            self.assertEqual(updated, 0)
            mock_warn.assert_called_once()
            self.assertIn("doc_123_p24_t1", mock_warn.call_args[0][0])
            # Verify serialized JSON passed to SQL has no NaN/Infinity
            sql_params = mock_cur.execute.call_args[0][1]
            self.assertNotIn("NaN", sql_params[5])
            self.assertNotIn("Infinity", sql_params[5])

        # 2. API key redaction in _lookup_bps_api_pdf_url exception logs
        secret_key = "SUPER_SECRET_BPS_KEY_999"
        mock_client = MagicMock()
        mock_client.get.side_effect = RuntimeError(
            f"HTTP error for https://webapi.bps.go.id/v1/api/list/key/{secret_key}/"
        )
        mock_client_ctx = MagicMock()
        mock_client_ctx.__enter__.return_value = mock_client
        mock_client_ctx.__exit__.return_value = False

        with patch.object(vse.settings, "BPS_API_KEY", secret_key), \
             patch("scripts.verify_sample_extraction.httpx.Client", return_value=mock_client_ctx), \
             patch.object(vse.logger, "debug") as mock_debug:
            res = vse._lookup_bps_api_pdf_url("Publikasi Uji", "https://demakkab.bps.go.id/publication/0123456789abcdef01234567/test.html")
            self.assertIsNone(res)
            self.assertTrue(mock_debug.called)
            for call in mock_debug.call_args_list:
                self.assertNotIn(secret_key, str(call[0][0]))

    def test_clean_cell_text_strips_multiline_watermark_keeps_text(self):
        self.assertEqual(
            TableCleaner.clean_cell_text("/\n/\n:\nInformasi pelayanan tersedia"),
            "Informasi pelayanan tersedia",
        )
        self.assertEqual(
            TableCleaner.clean_cell_text("s\np\nKemudahan persyaratan pelayanan"),
            "Kemudahan persyaratan pelayanan",
        )
        self.assertEqual(
            TableCleaner.clean_cell_text("d i . Informasi pelayanan tersedia"),
            "Informasi pelayanan tersedia",
        )
        # Preserve single uppercase column headers, statistical symbols, and real Indonesian tokens
        self.assertEqual(TableCleaner.clean_cell_text("L"), "L")
        self.assertEqual(TableCleaner.clean_cell_text("P"), "P")
        self.assertEqual(TableCleaner.clean_cell_text("-"), "-")
        self.assertEqual(TableCleaner.clean_cell_text("..."), "...")
        self.assertEqual(TableCleaner.clean_cell_text("di Kabupaten Demak"), "di Kabupaten Demak")
        self.assertEqual(TableCleaner.clean_cell_text("s/d Januari"), "s/d Januari")

    def test_strip_embedded_title_row_extracts_clean_headers(self):
        raw_skd_p52 = [
            [
                "Tabel",
                "3.2 Tingkat Kepentingan, Tingkat Kepuas\nAtribut Pelayanan di PST BPS Kabupa",
                "an, dan Gap\nten Demak",
                "Pelayanan M",
                "enurut",
            ],
            ["No.", "Atribut Pelayanan", "Kepentingan", "Kepuasan", "Gap"],
            ["1.", "/\n/\n:\nInformasi pelayanan tersedia", "9,25", "9,30", "0,05"],
            ["2.", "s\np\nKemudahan persyaratan pelayanan", "9,45", "9,35", "-0,10"],
            ["3.", "d i . Kesesuaian produk pelayanan", "9,42", "9,35", "-0,07"],
        ]
        df = TableCleaner.clean_table_dataframe(raw_skd_p52)
        self.assertIsNotNone(df)
        self.assertEqual(
            list(df.columns),
            ["No", "Atribut_Pelayanan", "Kepentingan", "Kepuasan", "Gap"],
        )
        self.assertEqual(len(df), 3)
        self.assertEqual(df.iloc[0]["Atribut_Pelayanan"], "Informasi pelayanan tersedia")
        self.assertEqual(df.iloc[1]["Atribut_Pelayanan"], "Kemudahan persyaratan pelayanan")
        self.assertEqual(df.iloc[2]["Atribut_Pelayanan"], "Kesesuaian produk pelayanan")
        self.assertEqual(df.iloc[0]["Kepentingan"], 9.25)
        self.assertEqual(df.iloc[1]["Gap"], -0.1)

    def test_extract_caption_supports_standalone_tabel_num_line(self):
        cap = BPSTableExtractor._extract_caption_from_text(
            "Tabel 2.9\nPersentase Penduduk Bekerja menurut Lapangan Pekerjaan\n(1) (2)"
        )
        self.assertEqual(
            cap,
            "Tabel 2.9 Persentase Penduduk Bekerja menurut Lapangan Pekerjaan",
        )
        cap_1_1 = BPSTableExtractor._extract_caption_from_text(
            "Tabel 1.1\nPenduduk Usia Kerja\nKabupaten Demak, 2025"
        )
        self.assertEqual(
            cap_1_1,
            "Tabel 1.1 Penduduk Usia Kerja Kabupaten Demak, 2025",
        )
        self.assertTrue(
            BPSTableExtractor._has_table_caption("Tabel 2.9\nPersentase Penduduk Bekerja")
        )

    def test_rect_ruled_indesign_table_excludes_narrative_below(self):
        extractor = BPSTableExtractor()
        # Profil Ketenagakerjaan 2025 p.33 style horizontal InDesign rects (with 2.6pt gaps)
        rects = [
            {"x0": 84.8, "x1": 189.2, "top": 108.9, "bottom": 110.3, "width": 104.4, "height": 1.4},
            {"x0": 191.8, "x1": 333.2, "top": 108.9, "bottom": 110.3, "width": 141.4, "height": 1.4},
            {"x0": 335.8, "x1": 405.2, "top": 108.9, "bottom": 110.3, "width": 69.4, "height": 1.4},
            {"x0": 84.8, "x1": 189.2, "top": 110.9, "bottom": 111.5, "width": 104.4, "height": 0.6},
            {"x0": 191.8, "x1": 333.2, "top": 110.9, "bottom": 111.5, "width": 141.4, "height": 0.6},
            {"x0": 335.8, "x1": 405.2, "top": 110.9, "bottom": 111.5, "width": 69.4, "height": 0.6},
            {"x0": 189.2, "x1": 261.2, "top": 126.9, "bottom": 127.3, "width": 72.0, "height": 0.4},
            {"x0": 261.6, "x1": 333.2, "top": 126.9, "bottom": 127.3, "width": 71.6, "height": 0.4},
            {"x0": 84.8, "x1": 189.2, "top": 144.9, "bottom": 145.3, "width": 104.4, "height": 0.4},
            {"x0": 189.6, "x1": 261.2, "top": 144.9, "bottom": 145.3, "width": 71.6, "height": 0.4},
            {"x0": 261.6, "x1": 333.2, "top": 144.9, "bottom": 145.3, "width": 71.6, "height": 0.4},
            {"x0": 333.6, "x1": 405.2, "top": 144.9, "bottom": 145.3, "width": 71.6, "height": 0.4},
            {"x0": 84.8, "x1": 189.2, "top": 155.7, "bottom": 156.1, "width": 104.4, "height": 0.4},
            {"x0": 189.6, "x1": 261.2, "top": 155.7, "bottom": 156.1, "width": 71.6, "height": 0.4},
            {"x0": 261.6, "x1": 333.2, "top": 155.7, "bottom": 156.1, "width": 71.6, "height": 0.4},
            {"x0": 333.6, "x1": 405.2, "top": 155.7, "bottom": 156.1, "width": 71.6, "height": 0.4},
            {"x0": 84.8, "x1": 189.2, "top": 212.9, "bottom": 213.3, "width": 104.4, "height": 0.4},
            {"x0": 189.6, "x1": 405.2, "top": 212.9, "bottom": 213.3, "width": 215.6, "height": 0.4},
            {"x0": 84.2, "x1": 189.2, "top": 231.3, "bottom": 231.9, "width": 105.0, "height": 0.6},
            {"x0": 191.2, "x1": 261.2, "top": 231.3, "bottom": 231.9, "width": 70.0, "height": 0.6},
            {"x0": 263.2, "x1": 333.2, "top": 231.3, "bottom": 231.9, "width": 70.0, "height": 0.6},
            {"x0": 335.2, "x1": 405.2, "top": 231.3, "bottom": 231.9, "width": 70.0, "height": 0.6},
            {"x0": 84.2, "x1": 189.2, "top": 232.5, "bottom": 233.9, "width": 105.0, "height": 1.4},
            {"x0": 191.2, "x1": 261.2, "top": 232.5, "bottom": 233.9, "width": 70.0, "height": 1.4},
            {"x0": 263.2, "x1": 333.2, "top": 232.5, "bottom": 233.9, "width": 70.0, "height": 1.4},
            {"x0": 335.2, "x1": 405.2, "top": 232.5, "bottom": 233.9, "width": 70.0, "height": 1.4},
        ]
        all_words = [
            # Caption above table
            {"text": "Tabel", "x0": 227.5, "x1": 248.9, "top": 70.0},
            {"text": "2.9", "x0": 251.0, "x1": 262.4, "top": 70.0},
            {"text": "Persentase", "x0": 127.8, "x1": 171.7, "top": 81.4},
            {"text": "Penduduk", "x0": 173.9, "x1": 213.5, "top": 81.4},
            # Table headers
            {"text": "Jenis", "x0": 236.7, "x1": 255.5, "top": 115.6},
            {"text": "Kelamin", "x0": 257.6, "x1": 286.3, "top": 115.6},
            {"text": "Sektor", "x0": 107.4, "x1": 130.5, "top": 124.6},
            {"text": "pekerjaan", "x0": 132.4, "x1": 166.9, "top": 124.6},
            {"text": "Jumlah", "x0": 356.5, "x1": 382.3, "top": 124.6},
            {"text": "Laki-laki", "x0": 212.4, "x1": 242.1, "top": 132.4},
            {"text": "Perempuan", "x0": 277.2, "x1": 317.5, "top": 132.4},
            {"text": "(1)", "x0": 132.6, "x1": 141.7, "top": 146.8},
            {"text": "(2)", "x0": 222.6, "x1": 231.7, "top": 146.8},
            {"text": "(3)", "x0": 292.9, "x1": 301.9, "top": 146.8},
            {"text": "(4)", "x0": 364.9, "x1": 373.9, "top": 146.8},
            # Table rows
            {"text": "Pertanian", "x0": 120.0, "x1": 151.7, "top": 162.0},
            {"text": "23,23", "x0": 218.6, "x1": 237.2, "top": 162.0},
            {"text": "19,16", "x0": 290.7, "x1": 309.2, "top": 162.0},
            {"text": "21,56", "x0": 362.7, "x1": 381.2, "top": 162.0},
            {"text": "Manufaktur", "x0": 118.6, "x1": 155.6, "top": 180.8},
            {"text": "43,91", "x0": 218.6, "x1": 237.2, "top": 180.8},
            {"text": "32,59", "x0": 290.7, "x1": 309.2, "top": 180.8},
            {"text": "39,27", "x0": 362.7, "x1": 381.2, "top": 180.8},
            {"text": "Jasa", "x0": 120.0, "x1": 135.5, "top": 199.8},
            {"text": "32,87", "x0": 218.6, "x1": 237.2, "top": 199.8},
            {"text": "48,25", "x0": 290.7, "x1": 309.2, "top": 199.8},
            {"text": "39,18", "x0": 362.7, "x1": 381.2, "top": 199.8},
            {"text": "Jumlah", "x0": 124.2, "x1": 150.1, "top": 218.4},
            {"text": "100,00", "x0": 213.2, "x1": 235.9, "top": 218.4},
            {"text": "100,00", "x0": 285.2, "x1": 307.9, "top": 218.4},
            {"text": "100,00", "x0": 357.3, "x1": 380.0, "top": 218.4},
            # Narrative section below table (must be excluded)
            {"text": "2.4.5.", "x0": 56.8, "x1": 81.3, "top": 249.3},
            {"text": "Status", "x0": 92.8, "x1": 122.7, "top": 249.3},
            {"text": "Pekerjaan", "x0": 125.0, "x1": 168.0, "top": 249.3},
        ]

        def crop_fn(bb):
            crop_mock = MagicMock()
            crop_mock.extract_words.return_value = [
                w for w in all_words
                if w["x0"] >= bb[0] and w["x1"] <= bb[2] and w["top"] >= bb[1] and w["top"] <= bb[3]
            ]
            return crop_mock

        mock_page = MagicMock()
        mock_page.width = 498.9
        mock_page.height = 708.7
        mock_page.lines = []
        mock_page.rects = rects
        mock_page.extract_words.return_value = all_words
        mock_page.crop.side_effect = crop_fn

        bbox = extractor._find_rect_ruled_table_bbox(mock_page)
        self.assertIsNotNone(bbox)
        self.assertGreaterEqual(bbox[1], 100.0)
        self.assertLess(bbox[3], 249.3)

        rect_res = extractor._extract_rect_ruled_table(mock_page, bbox=bbox)
        self.assertIsNotNone(rect_res)
        raw_mat, h_depth = rect_res
        df = TableCleaner.clean_table_dataframe(raw_mat, header_depth=h_depth)
        self.assertIsNotNone(df)
        self.assertEqual(
            list(df.columns),
            ["Sektor_pekerjaan", "Jenis_Kelamin_Laki_laki", "Jenis_Kelamin_Perempuan", "Jumlah"],
        )
        self.assertEqual(df["Sektor_pekerjaan"].tolist(), ["Pertanian", "Manufaktur", "Jasa", "Jumlah"])
        self.assertEqual(df.iloc[0]["Jenis_Kelamin_Laki_laki"], 23.23)
        # Narrative below must not appear anywhere in extracted dataframe
        joined_text = " ".join(str(v) for row in df.values for v in row)
        self.assertNotIn("2.4.5", joined_text)
        self.assertNotIn("Status", joined_text)

    def test_extract_tables_from_pdf_splits_collapsed_data_cols_with_full_header_row(self):
        extractor = BPSTableExtractor()
        # Gender 2025 p.33 Tabel 3.1: 4 header boxes, but data rows collapsed into col 1 with None in cols 2..3
        collapsed_matrix = [
            ["Tahun", "IPM Laki-laki", "IPM Perempuan", "IPG"],
            ["(1)", "(2) (3) (4)", None, None],
            ["2021", "77,05 70,23 91,15", None, None],
            ["2022", "77,87 71,07 91,27", None, None],
            ["2023", "78,63 71,68 91,16", None, None],
        ]
        split_words = [
            {"text": "Tahun", "x0": 80.0, "x1": 115.0, "top": 530.0},
            {"text": "IPM", "x0": 170.0, "x1": 190.0, "top": 530.0},
            {"text": "Laki-laki", "x0": 193.0, "x1": 240.0, "top": 530.0},
            {"text": "IPM", "x0": 290.0, "x1": 310.0, "top": 530.0},
            {"text": "Perempuan", "x0": 313.0, "x1": 370.0, "top": 530.0},
            {"text": "IPG", "x0": 430.0, "x1": 455.0, "top": 530.0},
            {"text": "(1)", "x0": 90.0, "x1": 105.0, "top": 548.0},
            {"text": "(2)", "x0": 195.0, "x1": 210.0, "top": 548.0},
            {"text": "(3)", "x0": 320.0, "x1": 335.0, "top": 548.0},
            {"text": "(4)", "x0": 435.0, "x1": 450.0, "top": 548.0},
            {"text": "2021", "x0": 85.0, "x1": 110.0, "top": 568.0},
            {"text": "77,05", "x0": 190.0, "x1": 220.0, "top": 568.0},
            {"text": "70,23", "x0": 315.0, "x1": 345.0, "top": 568.0},
            {"text": "91,15", "x0": 430.0, "x1": 460.0, "top": 568.0},
            {"text": "2022", "x0": 85.0, "x1": 110.0, "top": 588.0},
            {"text": "77,87", "x0": 190.0, "x1": 220.0, "top": 588.0},
            {"text": "71,07", "x0": 315.0, "x1": 345.0, "top": 588.0},
            {"text": "91,27", "x0": 430.0, "x1": 460.0, "top": 588.0},
            {"text": "2023", "x0": 85.0, "x1": 110.0, "top": 608.0},
            {"text": "78,63", "x0": 190.0, "x1": 220.0, "top": 608.0},
            {"text": "71,68", "x0": 315.0, "x1": 345.0, "top": 608.0},
            {"text": "91,16", "x0": 430.0, "x1": 460.0, "top": 608.0},
        ]

        mock_tbl = MagicMock()
        mock_tbl.bbox = (66.7, 524.2, 517.4, 671.5)
        mock_tbl.extract.return_value = collapsed_matrix

        above_crop = MagicMock()
        above_crop.extract_text.return_value = "Tabel 3.1 Indeks Pembangunan Gender"
        below_crop = MagicMock()
        below_crop.extract_text.return_value = "Sumber: BPS"
        split_crop = MagicMock()
        split_crop.extract_words.return_value = split_words

        def crop_dispatch(bbox):
            if bbox[1] < 524.2:
                return above_crop
            if bbox[1] >= 671.5:
                return below_crop
            return split_crop

        clean_page = MagicMock()
        clean_page.height = 800.0
        clean_page.width = 600.0
        clean_page.lines = [1, 2, 3, 4]
        clean_page.rects = []
        clean_page.extract_text.return_value = "Tabel 3.1 Indeks Pembangunan Gender"
        clean_page.find_tables.return_value = [mock_tbl]
        clean_page.crop.side_effect = crop_dispatch

        raw_page = MagicMock()
        raw_page.filter.return_value = clean_page

        mock_pdf = MagicMock()
        mock_pdf.pages = [raw_page]
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = False

        with patch("modules.extraction.table_extractor.pdfplumber.open", return_value=mock_pdf):
            with patch.object(Path, "exists", return_value=True):
                tables = extractor.extract_tables_from_pdf(Path("dummy.pdf"), pages_to_extract=[1])

        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0]["kolom"], ["Tahun", "IPM_Laki_laki", "IPM_Perempuan", "IPG"])
        self.assertEqual(tables[0]["records"][0]["IPM_Laki_laki"], 77.05)
        self.assertEqual(tables[0]["records"][0]["IPG"], 91.15)


if __name__ == "__main__":
    unittest.main()
