import tempfile
import unittest
from pathlib import Path


class TestData(unittest.TestCase):
    def test_format_bps_dan_parse(self):
        from podes.data import NIHIL, format_bps, parse_angka
        self.assertEqual(format_bps(0), NIHIL)
        self.assertEqual(format_bps(12345), "12.345")
        self.assertEqual(format_bps(100, "persen"), "100")
        self.assertEqual(format_bps(61.224, "persen"), "61,22")
        self.assertEqual(format_bps(None), "")
        self.assertEqual(parse_angka("2.9999999999999996", "int", bulatkan_float=True), 3)
        self.assertEqual(parse_angka("–", "int"), 0)
        self.assertEqual(parse_angka("-", "int"), 0)
        self.assertEqual(parse_angka("1.250", "int"), 1250)
        with self.assertRaises(ValueError):
            parse_angka("12.5", "int", bulatkan_float=False)

    def test_multi_edisi_acuan_dan_hitung_otomatis(self):
        from podes.data import GudangData
        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            t11_26 = g.ambil_tabel(2026, "1.1")
            self.assertEqual(t11_26["acuan"]["total"]["jumlah"], 49)
            g.simpan_tabel(2026, "1.1", {
                "010": {"desa": 12, "kelurahan": 0, "upt_spt": 0},
                "060": {"desa": 9, "kelurahan": 7, "upt_spt": 0},
                "061": {"desa": 7, "kelurahan": 0, "upt_spt": 0},
                "062": {"desa": 10, "kelurahan": 0, "upt_spt": 0},
                "063": {"desa": 4, "kelurahan": 0, "upt_spt": 0},
            })
            t11 = g.ambil_tabel(2026, "1.1")
            self.assertEqual(t11["nilai"]["060"]["jumlah"], 16)
            self.assertEqual(t11["total"]["jumlah"], 49)
            self.assertEqual(t11["terformat"]["total"]["upt_spt"], "–")
            # Edition 2027 automatically resolves acuan from 2026
            t11_27 = g.ambil_tabel(2027, "1.1")
            self.assertEqual(t11_27["acuan"]["total"]["jumlah"], 49)
            # Lampiran 1 percentages auto-calculated
            g.simpan_tabel(2026, "lampiran_1", {"010": {"berhasil": 12, "tidak_berhasil": 0}})
            l1 = g.ambil_tabel(2026, "lampiran_1")
            self.assertEqual(l1["nilai"]["010"]["jumlah"], 12)
            self.assertEqual(l1["nilai"]["010"]["persen_berhasil"], 100.0)
            self.assertEqual(l1["terformat"]["010"]["persen_tidak"], "–")
            # Tabel 9.1 multi-group auto sums
            g.simpan_tabel(2026, "9.1", {"010": {"sd_negeri": 30, "sd_swasta": 0, "mi_negeri": 2, "mi_swasta": 0}})
            t91 = g.ambil_tabel(2026, "9.1")
            self.assertEqual(t91["nilai"]["010"]["sd_jml"], 30)
            self.assertEqual(t91["nilai"]["010"]["mi_jml"], 2)
            self.assertEqual(t91["nilai"]["010"]["sdmi_negeri"], 32)
            self.assertEqual(t91["nilai"]["010"]["sdmi_jml"], 32)

    def test_latihan_isolation(self):
        from podes.data import GudangData
        with tempfile.TemporaryDirectory() as d:
            prod = GudangData(Path(d))
            lat = GudangData(Path(d) / "latihan")
            prod.simpan_tabel(2026, "1.1", {"010": {"desa": 12, "kelurahan": 0, "upt_spt": 0}})
            lat.simpan_tabel(2026, "1.1", {"010": {"desa": 99, "kelurahan": 0, "upt_spt": 0}})
            self.assertEqual(prod.ambil_tabel(2026, "1.1")["nilai"]["010"]["desa"], 12)
            self.assertEqual(lat.ambil_tabel(2026, "1.1")["nilai"]["010"]["desa"], 99)


if __name__ == "__main__":
    unittest.main()
