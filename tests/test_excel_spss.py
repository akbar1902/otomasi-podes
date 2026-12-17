import os
import tempfile
import unittest
from pathlib import Path

SPSS_2026_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx"
)
SPSS_2025_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Publikasi Podes 2025\Publikasi Podes 2025\Tabel Hasil Olahan Podes 2025_1902.xlsx"
)
RAW_2026_XL = Path(os.environ.get(
    "PODES_RAW_2026_DIR",
    r"c:\Users\muhak\Documents\BRS\Otomasi KDA\Podes\Fwd Perbaikan Data Mikro Podes 2026\1902",
)) / "podes2026_desa_1902.xlsx"


class TestExcelSpss(unittest.TestCase):
    def test_spss_2026_multisheet_dan_single_sheet_identik_dengan_raw(self):
        from podes.excel_spss import baca_excel_spss
        from podes.mentah import olah_mentah

        res_multi = baca_excel_spss(SPSS_2026_XL)
        res_single = baca_excel_spss(SPSS_2026_XL, hanya_sheet_spss=True)
        self.assertEqual(res_multi["ringkasan_impor"]["tabel_terbaca"], 62)
        self.assertEqual(res_single["ringkasan_impor"]["tabel_terbaca"], 62)
        self.assertEqual(res_multi["tabel"], res_single["tabel"])
        self.assertEqual(sum(r["sd_negeri"] for r in res_multi["tabel"]["9.1"].values()), 114)
        # Cross-verify 100% cell-for-cell equality with Raw 2026 processor across all 62 tables!
        if RAW_2026_XL.exists():
            raw26 = olah_mentah([RAW_2026_XL], kode_kab="1902")["tabel"]
            for tid, rows in res_multi["tabel"].items():
                self.assertEqual(rows, raw26[tid], f"Selisih SPSS vs Raw pada Tabel {tid}")

    def test_spss_missing_zero_columns_and_repeated_subheaders(self):
        """Review Focus #1: Tabel 2.3 (2 of 12 cols) & Tabel 2.6 (repeated subheaders across 3 groups)."""
        from podes.excel_spss import baca_excel_spss

        res = baca_excel_spss(SPSS_2026_XL)
        t23 = res["tabel"]["2.3"]
        self.assertEqual(t23["010"]["elpiji_3kg"], 12)
        self.assertEqual(t23["010"]["listrik"], 0)
        self.assertEqual(t23["010"]["kayu_bakar"], 0)
        t26 = res["tabel"]["2.6"]
        self.assertEqual(t26["010"]["air_pabrik"], 3)
        self.assertEqual(t26["010"]["air_rt"], 0)
        self.assertEqual(t26["060"]["tanah_pabrik"], 1)
        self.assertEqual(t26["060"]["udara_pabrik"], 1)
        self.assertEqual(t26["060"]["udara_lainnya"], 1)
        self.assertGreaterEqual(len(res["ringkasan_impor"]["kolom_nol_otomatis"]), 7)

    def test_spss_2025_dan_ekspor_bolak_balik(self):
        from podes.data import GudangData
        from podes.excel_spss import baca_excel_spss, ekspor_excel_olahan

        res25 = baca_excel_spss(SPSS_2025_XL)
        self.assertEqual(res25["ringkasan_impor"]["tabel_terbaca"], 62)
        self.assertEqual(res25["tabel"]["1.4"]["010"]["pertanian"], 12)
        # Important #4: tabel 8.7 (2025) berisi kolom '.00' ("Count of 0s") — wajib bernilai 0, bukan 49!
        self.assertEqual(sum(v for row in res25["tabel"]["8.7"].values() for v in row.values()), 0)
        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            g.simpan_banyak(2026, res25["tabel"], sumber="spss")
            out = ekspor_excel_olahan(g, 2026, Path(d) / "ekspor.xlsx")
            self.assertTrue(out.exists())
            res_rt = baca_excel_spss(out)
            self.assertEqual(res_rt["tabel"], res25["tabel"])


if __name__ == "__main__":
    unittest.main()
