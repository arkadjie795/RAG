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
        self.assertEqual(split_matrix[1], ["Angka Harapan Hidup (tahun)", "82,5", "87,5", "17,5", "22,5"])
        self.assertEqual(split_matrix[2], ["Angka Harapan Lama Sekolah (tahun)", "18", "18", "0", "0"])
        self.assertEqual(split_matrix[3], ["Angka Rata-rata Lama Sekolah (tahun)", "15", "15", "0", "0"])

        df = TableCleaner.clean_table_dataframe(split_matrix)
        self.assertIsNotNone(df)
        self.assertEqual(len(df.columns), 5)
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

        # Verify through _split_merged_columns_from_words so NIL columns stay distinct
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
        self.assertEqual(len(split_matrix[0]), 3)
        self.assertEqual(split_matrix[1], ["Bonang", "-", "-"])
        self.assertEqual(split_matrix[2], ["Sayung", "12", "0"])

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


if __name__ == "__main__":
    unittest.main()
