import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz

SPSS_2026_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx"
)


class TestPdfBuku(unittest.TestCase):
    def test_susun_pdf_2026_lengkap_dan_toc_akurat(self):
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.excel_spss import baca_excel_spss
        from podes.pdf_buku import LEBAR_B5, TINGGI_B5, render_halaman_png, susun_pdf
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna

        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            sd = SimpananDesain(dp)
            sr = SimpananRingkasan(dp, g)
            sw = SimpananWarna(dp)
            out = dp / "podes_2026.pdf"
            info = susun_pdf(g, sd, sr, sw, 2026, out)

            self.assertTrue(out.exists())
            self.assertEqual(info["sel_kosong"], 0)
            doc = fitz.open(out)
            try:
                self.assertAlmostEqual(doc[0].rect.width, LEBAR_B5, delta=1.0)
                self.assertAlmostEqual(doc[0].rect.height, TINGGI_B5, delta=1.0)
                # Cover Belakang harus jatuh di halaman genap (buku bolak-balik)
                self.assertEqual(len(doc) % 2, 0)
                self.assertEqual(info["jumlah_halaman"], len(doc))

                # Halaman Katalog (hal. 4, index 3) memuat jumlah halaman dinamis romawi+arab
                p4_txt = doc[3].get_text("text")
                self.assertIn(f"{info['romawi_akhir']}+{info['arab_akhir']}", p4_txt)
                self.assertIn("2026", p4_txt)

                # Semua 62 tabel tampil tanpa artefak float
                full_txt = "\n".join(p.get_text("text") for p in doc)
                for tid in ("1.1", "2.3", "2.6", "6.1", "8.2", "9.1", "11.5"):
                    self.assertIn(tid, full_txt)
                self.assertIn("Membalong", full_txt)
                self.assertIn("Tanjungpandan", full_txt)
                self.assertNotIn("2.999999", full_txt)
            finally:
                doc.close()

            png = render_halaman_png(out, 4, dpi=96)
            self.assertTrue(png.startswith(b"\x89PNG"))

    def test_pdf_variable_kuesioner_and_facing_parity(self):
        """Review Focus #4: 8-page vs 14-page Kuesioner PDF dynamically paginates & updates Katalog."""
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.pdf_buku import susun_pdf
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna

        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            sd = SimpananDesain(dp)
            sr = SimpananRingkasan(dp, g)
            sw = SimpananWarna(dp)

            # Buat Kuesioner 8 halaman dan 14 halaman
            k8 = fitz.open()
            for i in range(8):
                p = k8.new_page(width=595, height=842)
                p.insert_text((72, 100), f"Kuesioner8 Hal {i + 1}")
            sd.simpan_slot("kuesioner", "k8.pdf", k8.tobytes())
            k8.close()
            info8 = susun_pdf(g, sd, sr, sw, 2026, dp / "p8.pdf")

            k14 = fitz.open()
            for i in range(14):
                p = k14.new_page(width=595, height=842)
                p.insert_text((72, 100), f"Kuesioner Halaman {i + 1}")
            sd.simpan_slot("kuesioner", "k14.pdf", k14.tobytes())
            k14.close()
            info14 = susun_pdf(g, sd, sr, sw, 2027, dp / "p14.pdf", latihan=True, tandai_kosong=True)

            self.assertGreaterEqual(info14["arab_akhir"], info8["arab_akhir"] + 6)
            doc14 = fitz.open(dp / "p14.pdf")
            try:
                self.assertEqual(len(doc14) % 2, 0)
                self.assertIn("LATIHAN", doc14[10].get_text("text"))
                tail_txt = "\n".join(p.get_text("text") for p in doc14[-18:])
                self.assertIn("Kuesioner Halaman 14", tail_txt)
                # Halaman Katalog tetap cocok dengan hitungan 14-halaman kuesioner
                self.assertIn(f"{info14['romawi_akhir']}+{info14['arab_akhir']}", doc14[3].get_text("text"))
                # Important #2: bebas teks nasional '64 desa/kelurahan' dan bebas 'May 2026'/'Mei 2026' pada edisi 2027
                all_txt_27 = "\n".join(p.get_text("text") for p in doc14)
                self.assertNotIn("64 desa/kelurahan", all_txt_27)
                self.assertNotIn("May 2026", all_txt_27)
                self.assertNotIn("Mei 2026", all_txt_27)
            finally:
                doc14.close()


if __name__ == "__main__":
    unittest.main()
