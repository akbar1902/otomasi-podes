import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pymupdf as fitz

SPSS_2026_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx"
)


class TestIdml(unittest.TestCase):
    def test_susun_idml_2026_trim_baris_isi_72_tabel_dan_links(self):
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.excel_spss import baca_excel_spss
        from podes.idml import susun_idml
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna

        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            sd = SimpananDesain(dp)
            sr = SimpananRingkasan(dp, g)
            sw = SimpananWarna(dp)
            sw.simpan(
                {
                    "aksen": "#00687A",
                    "header": "#008B9A",
                    "sub_total": "#66C2CC",
                    "belang1": "#D9F0F2",
                    "belang2": "#F2FAFB",
                }
            )
            res = susun_idml(g, sd, sr, sw, 2026, dp / "paket")
            self.assertEqual(res["tabel_terisi"], 72)
            self.assertTrue(res["idml"].exists())
            self.assertTrue(res["zip"].exists())
            self.assertTrue((res["links"] / "Cover 1 Podes 2026.png").exists())
            self.assertTrue((res["links"] / "HEADER PODES 2026.png").exists())
            self.assertTrue((res["fonts"] / "Montserrat-Bold.ttf").exists())
            with zipfile.ZipFile(res["zip"]) as zpkg:
                self.assertIn("Document fonts/Montserrat-Bold.ttf", zpkg.namelist())

            with zipfile.ZipFile(res["idml"]) as zf:
                fonts_xml = zf.read("Resources/Fonts.xml").decode("utf-8")
                self.assertIn('PostScriptName="Montserrat-Bold"', fonts_xml)
                self.assertNotIn('PostScriptName="MontserratRoman-Bold"', fonts_xml)
                # Syarat Adobe IDML: mimetype harus entri pertama & tidak dikompresi
                infos = zf.infolist()
                self.assertEqual(infos[0].filename, "mimetype")
                self.assertEqual(infos[0].compress_type, zipfile.ZIP_STORED)

                # Semua 72 <Table> harus XML valid, dipangkas 43->9/10 baris, Row/@Name & Cell/@Name berurutan
                tbl_checked = 0
                for name in zf.namelist():
                    if name.startswith("Stories/") and name.endswith(".xml"):
                        root = ET.fromstring(zf.read(name))
                        for tbl in root.findall(".//Table"):
                            tbl_checked += 1
                            rows = tbl.findall("Row")
                            self.assertLessEqual(len(rows), 10)  # <= 2 hdr + 1 num + 1 spacer + 5 kec + 1 total
                            self.assertEqual(int(tbl.attrib["BodyRowCount"]), len(rows))
                            row_names = [int(r.attrib["Name"]) for r in rows]
                            self.assertEqual(row_names, list(range(len(rows))))
                            texts = " ".join(e.text for e in tbl.iter("Content") if e.text)
                            self.assertIn("Membalong", texts)
                            self.assertIn("Belitung", texts)
                self.assertEqual(tbl_checked, 72)

                # Verifikasi swatch warna diperbarui di Resources/Graphic.xml
                gfx = zf.read("Resources/Graphic.xml").decode("utf-8")
                self.assertIn("0 104 122", gfx)

                # Verifikasi placeholder 'Statistik Potensi Desa X 2026' sudah diganti Kabupaten Belitung
                katalog_xml = zf.read("Stories/Story_uec57.xml").decode("utf-8")
                self.assertIn("Kabupaten Belitung", katalog_xml)
                self.assertNotIn("Desa X 2026", katalog_xml)

                # Verifikasi SELURUH Stories/*.xml bersih dari sisa nama BPS RI, kalimat nasional 64 desa, & typo Daftar Isi 2025
                for sn in zf.namelist():
                    if sn.startswith("Stories/") and sn.endswith(".xml"):
                        stxt = zf.read(sn).decode("utf-8", "ignore")
                        for terlarang in ("Amalia", "Nashrul", "Budi Santoso", "Eko Hadi", "Hamada", "chatgpt", "64 desa", "64 villages", "Desa X", "of X"):
                            self.assertNotIn(terlarang, stxt, f"Sisa '{terlarang}' ditemukan di {sn}")
                daftar_isi_xml = zf.read("Stories/Story_u19a38.xml").decode("utf-8")
                self.assertIn("Potensi Desa 2026", daftar_isi_xml)
                self.assertNotIn("Desa 2025", daftar_isi_xml)

    def test_idml_kuesioner_exceeds_template_slots_warns(self):
        """Review Focus #4: >11-page Kuesioner warns cleanly without crashing IDML."""
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.idml import susun_idml
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna

        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            sd = SimpananDesain(dp)
            sr = SimpananRingkasan(dp, g)
            sw = SimpananWarna(dp)
            kdoc = fitz.open()
            for _ in range(14):
                kdoc.new_page()
            sd.simpan_slot("kuesioner", "k14.pdf", kdoc.tobytes())
            kdoc.close()
            res = susun_idml(g, sd, sr, sw, 2026, dp / "paket")
            self.assertTrue(res["idml"].exists())
            self.assertTrue(any("14" in w and "11" in w for w in res["peringatan"]))

    def test_idml_8_page_kuesioner_no_duplicate_and_2027_clean(self):
        """Critical #3 & Important #1: 8-page Kuesioner removes excess frames cleanly; 2027 replaces BPS RI & 2026."""
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.idml import _urutan_spread_designmap, susun_idml
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna

        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            sd = SimpananDesain(dp)
            sr = SimpananRingkasan(dp, g)
            sw = SimpananWarna(dp)

            k8 = fitz.open()
            for _ in range(8):
                k8.new_page()
            sd.simpan_slot("kuesioner", "k8.pdf", k8.tobytes())
            k8.close()

            res = susun_idml(g, sd, sr, sw, 2027, dp / "paket27")
            self.assertTrue(res["idml"].exists())
            self.assertTrue(any("8" in w and "11" in w for w in res["peringatan"]))

            with zipfile.ZipFile(res["idml"]) as zf:
                # Verifikasi bingkai <PDF> Kuesioner berurutan persis 1..8 tanpa duplikasi halaman 8
                urutan_sp = _urutan_spread_designmap(zf)
                halaman_pdf = []
                for sp in urutan_sp:
                    if sp in zf.namelist():
                        sr_el = ET.fromstring(zf.read(sp))
                        for pdf_el in sr_el.findall(".//PDF"):
                            attr = pdf_el.find("PDFAttribute")
                            halaman_pdf.append(attr.attrib.get("PageNumber") if attr is not None else "")
                self.assertEqual(halaman_pdf, ["1", "2", "3", "4", "5", "6", "7", "8"])

                # Verifikasi tidak ada sisa nama Kepala BPS RI / Jakarta / penyusun pusat / tahun 2026 pada front-matter
                for sn in ("Stories/Story_u1d01d.xml", "Stories/Story_u1d03f.xml", "Stories/Story_uec57.xml", "Stories/Story_uec94.xml"):
                    txt = zf.read(sn).decode("utf-8")
                    self.assertNotIn("Amalia Adininggar", txt)
                    self.assertNotIn("Jakarta", txt)
                    self.assertNotIn("Eko Hadi Nurcahyo", txt)
                    self.assertNotIn("Direktorat Statistik Ketahanan Sosial", txt)
                    self.assertNotIn("Desa X", txt)
                    self.assertIn("2027", txt)
                    self.assertNotIn("2026", txt)


if __name__ == "__main__":
    unittest.main()
