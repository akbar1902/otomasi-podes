import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image


class TestDesain(unittest.TestCase):
    def test_bawaan_kuesioner_dan_katalog_auto_maju(self):
        from podes.desain import SLOT_HALAMAN, SimpananDesain

        self.assertEqual(len(SLOT_HALAMAN), 15)
        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            d26 = sd.baca(2026)
            self.assertEqual(d26["kuesioner"]["jumlah_halaman"], 11)
            self.assertEqual(d26["katalog"]["volume"], 3)
            self.assertIn(".26", d26["katalog"]["nomor_publikasi"])
            d27 = sd.baca(2027)
            self.assertEqual(d27["katalog"]["volume"], 4)
            self.assertIn(".27", d27["katalog"]["nomor_publikasi"])

    def test_unggah_tukar_dan_kembalikan_slot(self):
        from podes.desain import SimpananDesain

        buf1, buf2 = io.BytesIO(), io.BytesIO()
        Image.new("RGB", (100, 140), (200, 100, 50)).save(buf1, "PNG")
        Image.new("RGB", (100, 140), (50, 100, 200)).save(buf2, "PNG")
        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            sd.simpan_slot("bab1", "b1.png", buf1.getvalue())
            sd.simpan_slot("bab2", "b2.png", buf2.getvalue())
            p1 = sd.path_aset("bab1").read_bytes()
            sd.tukar_slot("bab1", "bab2")
            self.assertEqual(sd.path_aset("bab2").read_bytes(), p1)
            sd.hapus_slot("bab1")
            self.assertEqual(sd.baca(2026)["halaman"]["bab1"]["kustom"], False)

    def test_tukar_kustom_dengan_bawaan_dan_pratinjau(self):
        from podes.desain import SimpananDesain

        buf = io.BytesIO()
        Image.new("RGB", (100, 140), (120, 60, 180)).save(buf, "PNG")
        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            sd.simpan_slot("bab6", "custom6.png", buf.getvalue())
            asli_bab1 = sd.path_aset("bab1").read_bytes()
            sd.tukar_slot("bab6", "bab1")
            self.assertEqual(sd.path_aset("bab1").read_bytes(), buf.getvalue())
            self.assertEqual(sd.path_aset("bab6").read_bytes(), asli_bab1)
            self.assertIsNotNone(sd.render_pratinjau_slot("bab1", 260))
            self.assertIsNotNone(sd.render_pratinjau_slot("bab6", 260))

    def test_unggah_kuesioner_pdf_dan_pratinjau_halaman(self):
        import pymupdf as fitz
        from podes.desain import SimpananDesain

        doc = fitz.open()
        for i in range(3):
            p = doc.new_page(width=400, height=560)
            p.insert_text((40, 80), f"Kuesioner Hal {i + 1}", fontsize=18)
        raw_pdf = doc.tobytes()
        doc.close()

        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            sd.simpan_slot("kuesioner", "Kuesioner_Podes_2026_Revisi.pdf", raw_pdf)
            info = sd.baca(2026)["kuesioner"]
            self.assertTrue(info["kustom"])
            self.assertEqual(info["nama"], "Kuesioner_Podes_2026_Revisi.pdf")
            self.assertEqual(info["jumlah_halaman"], 3)
            p1 = sd.render_pratinjau_slot("kuesioner", 220, halaman=1)
            p3 = sd.render_pratinjau_slot("kuesioner", 220, halaman=3)
            self.assertIsNotNone(p1)
            self.assertIsNotNone(p3)
            self.assertNotEqual(p1, p3)
            sd.hapus_slot("kuesioner")
            self.assertFalse(sd.baca(2026)["kuesioner"]["kustom"])


if __name__ == "__main__":
    unittest.main()
