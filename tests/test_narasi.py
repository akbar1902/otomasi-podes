import os
import tempfile
import unittest
from pathlib import Path

SPSS_2026_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx"
)
RAW_2026_XL = Path(os.environ.get(
    "PODES_RAW_2026_DIR",
    r"c:\Users\muhak\Documents\BRS\Otomasi KDA\Podes\Fwd Perbaikan Data Mikro Podes 2026\1902",
)) / "podes2026_desa_1902.xlsx"


class TestNarasi(unittest.TestCase):
    def test_ringkasan_eksekutif_otomatis_tanpa_indonesia_dan_bisa_disunting(self):
        from podes.data import GudangData
        from podes.excel_spss import baca_excel_spss
        from podes.ringkasan import SimpananRingkasan

        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            sr = SimpananRingkasan(Path(d), g)
            r = sr.ambil(2026)
            self.assertIn("49 wilayah administrasi", r["id"])
            self.assertIn("42 desa", r["id"])
            self.assertIn("7 kelurahan", r["id"])
            self.assertIn("Kabupaten Belitung", r["id"])
            self.assertIn("Belitung Regency", r["en"])
            self.assertNotIn("Indonesia", r["id"])
            self.assertNotIn("Indonesia", r["en"])
            self.assertNotIn(" X ", r["id"])
            # Cek angka infrastruktur pendidikan 2026 (120 SD, 3 MI)
            self.assertIn("120 SD", r["id"])
            self.assertIn("3 MI", r["id"])
            # Suntingan manual & kembalikan
            sr.simpan(2026, "Suntingan ID", "Edited EN")
            self.assertTrue(sr.ambil(2026)["disunting"])
            self.assertEqual(sr.ambil(2026)["id"], "Suntingan ID")
            sr.kembalikan(2026)
            self.assertFalse(sr.ambil(2026)["disunting"])

    def test_infografis_dari_tabel_vs_mentah(self):
        from podes.data import GudangData
        from podes.excel_spss import baca_excel_spss
        from podes.infografis import SimpananInfografis
        from podes.mentah import olah_mentah

        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            si = SimpananInfografis(Path(d), g)
            inf = si.ambil(2026)
            self.assertEqual(inf["sumber"], "tabel")
            self.assertEqual(len(inf["bab"]), 11)
            # Bab 1 tepi laut: 30/49 = 61,22%
            self.assertIn("61,22%", inf["bab"][0]["teks_salin"])
            # Bab 2 pencemaran gabungan & Bab 11 total pasar gabungan (sesuai sintaks infografis 2026)
            self.assertIn("Desa terjadi pencemaran (gabungan)", inf["bab"][1]["teks_salin"])
            self.assertIn("Jumlah Total Pasar (Permanen+Semi+Tanpa Bangunan)", inf["bab"][10]["teks_salin"])
            raw_flags = [it for b in inf["bab"] for it in b["item"] if it.get("butuh_mentah")]
            self.assertGreater(len(raw_flags), 0)

            if RAW_2026_XL.exists():
                res_raw = olah_mentah([RAW_2026_XL], kode_kab="1902")
                g.simpan_banyak(2026, res_raw["tabel"], sumber="mentah")
                si.simpan_dari_mentah(2026, res_raw["infografis_mentah"])
                inf_raw = si.ambil(2026)
                self.assertEqual(inf_raw["sumber"], "mentah")
                raw_flags_after = [it for b in inf_raw["bab"] for it in b["item"] if it.get("butuh_mentah")]
                self.assertEqual(len(raw_flags_after), 0)


if __name__ == "__main__":
    unittest.main()
