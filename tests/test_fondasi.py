import tempfile
import unittest
from pathlib import Path


class TestFondasi(unittest.TestCase):
    def test_katalog_lengkap_62_tabel_dan_72_panel(self):
        from podes.katalog import muat_katalog
        kat = muat_katalog()
        self.assertEqual(len(kat.bab), 11)
        utama = [t for t in kat.tabel if t.id != "lampiran_1"]
        self.assertEqual(len(utama), 62)
        self.assertIn("lampiran_1", kat.tabel_per_id)
        total_panel = sum(len(t.panel) for t in kat.tabel)
        self.assertEqual(total_panel, 72)
        t23 = kat.tabel_per_id["2.3"]
        self.assertEqual(len(t23.panel), 2)
        self.assertTrue(t23.panel[1].lanjutan)
        self.assertEqual(len(t23.kolom), 12)
        self.assertEqual(kat.wilayah_bawaan["kode_kab"], "1902")
        self.assertEqual(len(kat.wilayah_bawaan["kecamatan"]), 5)
        # Ensure unique column keys per table and valid panel column references
        for t in kat.tabel:
            keys = [k.kunci for k in t.kolom]
            self.assertEqual(len(keys), len(set(keys)), f"Duplicate column keys in {t.id}")
            key_set = set(keys)
            covered = []
            for p in t.panel:
                for ck in p.kolom_kunci:
                    self.assertIn(ck, key_set, f"Unknown panel col {ck} in {t.id}")
                    covered.append(ck)
            self.assertEqual(covered, keys, f"Panel columns mismatch in {t.id}")

    def test_aset_template_terpasang_lengkap(self):
        from podes.lokasi import TEMPLATE_BAWAAN
        self.assertTrue((TEMPLATE_BAWAAN / "katalog_podes.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "skema_mentah.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "penjelasan_teknis.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "desain_bawaan.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "indesign" / "Publikasi Podes 2026 - Kabko.idml").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "aset_bawaan" / "kuesioner_2026.pdf").exists())
        fonts = list((TEMPLATE_BAWAAN / "fonts").glob("*.ttf"))
        self.assertGreaterEqual(len(fonts), 6)

    def test_warna_turunkan_dan_simpan(self):
        from podes.warna import PALET_BAWAAN, PERAN, SimpananWarna, turunkan
        palet = turunkan("#00687A")
        self.assertEqual(tuple(palet.keys()), PERAN)
        for v in palet.values():
            self.assertRegex(v, r"^#[0-9A-F]{6}$")
        with tempfile.TemporaryDirectory() as d:
            sw = SimpananWarna(Path(d))
            self.assertEqual(sw.baca(), PALET_BAWAAN)
            sw.simpan(palet)
            self.assertEqual(sw.baca()["aksen"], "#00687A")
            sw.kembalikan()
            self.assertEqual(sw.baca(), PALET_BAWAAN)


if __name__ == "__main__":
    unittest.main()
