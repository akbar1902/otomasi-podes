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

    def test_dekorasi_pinggir_bawaan_unggah_dan_reset(self):
        from podes.desain import SLOT_DEKOR, SimpananDesain

        self.assertEqual(len(SLOT_DEKOR), 5)
        buf = io.BytesIO()
        Image.new("RGBA", (240, 48), (15, 110, 180, 220)).save(buf, "PNG")
        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            info_awal = sd.baca(2026)
            self.assertEqual(len(info_awal["daftar_dekor"]), 5)
            for kode, _, _ in SLOT_DEKOR:
                self.assertTrue(info_awal["dekorasi"][kode]["ada"], f"Bawaan {kode} harus tersedia")
                self.assertFalse(info_awal["dekorasi"][kode]["kustom"])
                self.assertIsNotNone(sd.render_pratinjau_slot(kode, 260))

            sd.simpan_slot("dekor_header", "pita_biru.png", buf.getvalue())
            self.assertTrue(sd.baca(2026)["dekorasi"]["dekor_header"]["kustom"])
            self.assertEqual(sd.path_aset("dekor_header").read_bytes(), buf.getvalue())
            self.assertIsNotNone(sd.render_pratinjau_slot("dekor_header", 260))

            sd.hapus_slot("dekor_header")
            self.assertFalse(sd.baca(2026)["dekorasi"]["dekor_header"]["kustom"])
            self.assertNotEqual(sd.path_aset("dekor_header").read_bytes(), buf.getvalue())

    def test_galeri_12_tema_dekorasi_dan_adaptasi_warna(self):
        from podes.dekorasi import TEMA_DEKORASI, render_dekor_tema, render_pratinjau_halaman_tema
        from podes.desain import GalatDesain, SimpananDesain
        from podes.warna import PALET_BAWAAN, turunkan

        self.assertGreaterEqual(len(TEMA_DEKORASI), 12)
        pal_biru = turunkan("#0066A4")
        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            self.assertEqual(sd.tema_dekorasi(), "bps_2026")
            with self.assertRaises(GalatDesain):
                sd.simpan_tema_dekorasi("tema_tidak_ada")

            sd.simpan_tema_dekorasi("topografi_kontur")
            info = sd.baca(2026)
            self.assertEqual(info["tema_dekorasi"], "topografi_kontur")
            self.assertEqual(len(info["daftar_tema_dekor"]), len(TEMA_DEKORASI))

            prev_oranye = sd.render_pratinjau_slot("dekor_header", 280, palet_hex=PALET_BAWAAN)
            prev_biru = sd.render_pratinjau_slot("dekor_header", 280, palet_hex=pal_biru)
            self.assertIsNotNone(prev_oranye)
            self.assertIsNotNone(prev_biru)
            self.assertNotEqual(prev_oranye, prev_biru)

            for tm in TEMA_DEKORASI:
                mini = render_pratinjau_halaman_tema(tm["id"], pal_biru, lebar=200)
                self.assertTrue(mini.startswith(b"\x89PNG"))
                hdr = render_dekor_tema(tm["id"], "dekor_header", pal_biru, skala=1.2)
                self.assertIsNotNone(hdr)


if __name__ == "__main__":
    unittest.main()
