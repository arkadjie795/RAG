"""
Unit tests for TableCleaner word spacing, header boundary detection,
and watermark / invalid table rejection.
"""
import importlib.util
from pathlib import Path
import unittest
import pandas as pd

try:
    from modules.extraction.table_cleaner import TableCleaner
except ModuleNotFoundError:
    _tc_path = Path(__file__).resolve().parent.parent / "modules" / "extraction" / "table_cleaner.py"
    _spec = importlib.util.spec_from_file_location("modules.extraction.table_cleaner", _tc_path)
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    TableCleaner = _mod.TableCleaner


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


if __name__ == "__main__":
    unittest.main()
