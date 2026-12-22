import importlib
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pymupdf as fitz


class TestNaskahFleksibel(unittest.TestCase):
    def test_typo_penjelasan_bawaan_sudah_diperbaiki(self):
        raw = Path("template/penjelasan_teknis.json").read_text(encoding="utf-8")
        self.assertNotIn("“Master File Desa’", raw)
        self.assertNotIn("through and are presented in real time on the dashboard web", raw)
        self.assertNotIn("Peraturan Daerah provinsi Sumatera Barat", raw)
        self.assertIn("“Master File Desa”", raw)
        self.assertIn("Pemerintah Daerah).", raw)
        self.assertIn("Lingkungan Hidup).", raw)
        self.assertIn("dan sebagainya.", raw)

    def test_override_naskah_pdf_idml_dan_cari_ganti_global(self):
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.idml import susun_idml
        from podes.naskah import SimpananNaskah
        from podes.pdf_buku import susun_pdf
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna

        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            sd = SimpananDesain(dp)
            sr = SimpananRingkasan(dp, g)
            sw = SimpananWarna(dp)
            sn = SimpananNaskah(dp, g.katalog)

            # 1. Penjelasan teknis umum & bab1
            sn.simpan_penjelasan(
                "umum",
                [{"level": "item", "teks": "Kalimat uji Penjelasan Umum ZZZ-ALPHA {tahun} {kabupaten}."}],
                [{"level": "item", "teks": "Test sentence General Notes ZZZ-EN {tahun}."}],
            )
            sn.simpan_penjelasan(
                "bab1",
                [
                    {"level": "item", "teks": "Poin utama Bab 1 khusus ZZZ-BAB1."},
                    {"level": "sub", "teks": "a. Sub-poin khusus ZZZ-SUB1."},
                ],
                [{"level": "item", "teks": "Custom Chapter 1 note ZZZ-CH1."}],
            )

            # 2. Daftar pustaka multi-entri
            sn.simpan_daftar_pustaka([
                "BPS Kabupaten Belitung. 2026. Buku Uji Pustaka Pertama ZZZ-DP1.",
                "BPS RI. 2026. Buku Uji Pustaka Kedua ZZZ-DP2.",
            ])

            # 3. Judul bab, judul tabel, catatan kaki & label kolom (katalog asli tidak boleh berubah!)
            asli_judul_11 = g.katalog.tabel_per_id["1.1"].judul_id
            sn.simpan_bab(1, judul_id="Keterangan Umum Desa Kustom", judul_en="Custom Village Info")
            sn.simpan_tabel_teks(
                "1.1",
                {
                    "judul_id": "Banyaknya Desa & Kelurahan Kustom, {tahun}",
                    "judul_en": "Custom Villages Count, {tahun}",
                    "catatan_id": "Sumber uji lapangan ZZZ-CAT1.",
                    "catatan_en": "Custom field source ZZZ-NOTE1.",
                    "kolom": {"desa": {"label_id": "Desa Adat", "label_en": "Custom Village"}},
                },
            )
            self.assertEqual(g.katalog.tabel_per_id["1.1"].judul_id, asli_judul_11)
            self.assertEqual(sn.katalog_efektif().tabel_per_id["1.1"].judul_id, "Banyaknya Desa & Kelurahan Kustom, {tahun}")

            # 4. Label baku publikasi
            sn.simpan_label({
                "larangan_id": "Dilarang menggandakan tanpa izin ZZZ-LAR-ID {kabupaten}.",
                "larangan_en": "Reproduction forbidden ZZZ-LAR-EN {kabupaten_en}.",
                "lampiran_2_id": "Kuesioner Khusus Uji ZZZ-LAMP2 {tahun}",
                "lampiran_2_en": "Custom Test Questionnaire ZZZ-Q2 {tahun}",
                "catatan_id": "Sumber:",
                "catatan_en": "Source:",
                "header_id": "HEADER KUSTOM ZZZ-HDR {tahun}",
                "footer_en": "CUSTOM FOOTER ZZZ-FTR {tahun}",
            })

            # 5. Katalog peran terpisah + ISBN + tanggal terbit
            sd.simpan_teks(
                "katalog",
                {
                    "isbn": "978-602-0000-01-2",
                    "tanggal_terbit_id": "Desember 2026",
                    "tanggal_terbit_en": "December 2026",
                    "penyusun_naskah_id": "Tim Penyusun Naskah ZZZ",
                    "penyusun_naskah_en": "Drafter Team ZZZ",
                    "penyunting_id": "Tim Penyunting ZZZ",
                    "penyunting_en": "Editorial Team ZZZ",
                    "pembuat_kover_id": "Desainer Kover ZZZ",
                    "pembuat_kover_en": "Cover Artist ZZZ",
                    "penerbit_id": "Penerbit Kustom ZZZ",
                    "penerbit_en": "Custom Publisher ZZZ",
                },
                edisi=2026,
            )

            # 6. Tim penyusun dinamis (6 peran termasuk peran baru)
            sd.simpan_teks(
                "tim",
                {
                    "peran_kustom": [
                        {"judul_id": "Pengarah", "judul_en": "Director", "nama": "Kepala Uji"},
                        {"judul_id": "Kontributor Khusus", "judul_en": "Special Contributor", "nama": "Andi ZZZ; Budi ZZZ"},
                    ]
                },
                edisi=2026,
            )

            # 7. Cari & Ganti Global (selektif + urungkan)
            cari_res = sn.cari_global("ZZZ-BAB1", sd, sr, 2026)
            self.assertEqual(cari_res["total"], 1)
            ganti_res = sn.ganti_global("ZZZ-BAB1", "ZZZ-BAB1-REVISI", sd, sr, 2026, pilih_id=[cari_res["hasil"][0]["id"]])
            self.assertEqual(ganti_res["diganti"], 1)
            self.assertIn("ZZZ-BAB1-REVISI", sn.ambil_penjelasan("bab1")["id"][0]["teks"])
            sn.urungkan_ganti_terakhir(sd, sr)
            self.assertIn("ZZZ-BAB1", sn.ambil_penjelasan("bab1")["id"][0]["teks"])
            self.assertNotIn("ZZZ-BAB1-REVISI", sn.ambil_penjelasan("bab1")["id"][0]["teks"])

            # 8. Verifikasi PDF B5 memuat semua suntingan
            pdf_out = dp / "uji.pdf"
            susun_pdf(g, sd, sr, sw, 2026, pdf_out, naskah=sn)
            doc = fitz.open(pdf_out)
            try:
                all_txt = "\n".join(p.get_text("text") for p in doc).replace("\u2010", "-")
            finally:
                doc.close()
            for marker in (
                "ZZZ-ALPHA",
                "ZZZ-EN",
                "ZZZ-BAB1",
                "ZZZ-SUB1",
                "ZZZ-DP1",
                "ZZZ-DP2",
                "Keterangan Umum Desa Kustom",
                "Banyaknya Desa & Kelurahan Kustom, 2026",
                "Desa Adat",
                "Sumber:",
                "ZZZ-CAT1",
                "ZZZ-NOTE1",
                "ZZZ-LAR-ID",
                "ZZZ-LAR-EN",
                "ZZZ-LAMP2",
                "ZZZ-Q2",
                "HEADER KUSTOM ZZZ-HDR 2026",
                "978-602-0000-01-2",
                "Tim Penyusun Naskah ZZZ",
                "Tim Penyunting ZZZ",
                "Desainer Kover ZZZ",
                "Penerbit Kustom ZZZ",
                "Kontributor Khusus",
                "Andi ZZZ • Budi ZZZ",
            ):
                self.assertIn(marker, all_txt, f"Teks suntingan '{marker}' tidak muncul di PDF.")

            # 9. Verifikasi paket IDML memuat suntingan & seluruh XML tetap valid
            res_idml = susun_idml(g, sd, sr, sw, 2026, dp / "paket", naskah=sn)
            with zipfile.ZipFile(res_idml["idml"]) as zf:
                gabungan_xml = []
                for name in zf.namelist():
                    if name.startswith("Stories/") and name.endswith(".xml"):
                        raw = zf.read(name)
                        # Pastikan XML tetap valid (tidak rusak akibat karakter '&' dll.)
                        ET.fromstring(raw)
                        gabungan_xml.append(raw.decode("utf-8", "ignore"))
                full_idml = "\n".join(gabungan_xml)
            for marker in (
                "ZZZ-ALPHA",
                "ZZZ-BAB1",
                "ZZZ-DP1",
                "ZZZ-DP2",
                "ZZZ-LAR-ID",
                "ZZZ-LAMP2",
                "978-602-0000-01-2",
                "Tim Penyusun Naskah ZZZ",
                "Tim Penyunting ZZZ",
                "Desainer Kover ZZZ",
                "Penerbit Kustom ZZZ",
                "Kontributor Khusus",
                "Andi ZZZ • Budi ZZZ",
                "Keterangan Umum Desa Kustom",
                "Banyaknya Desa &amp; Kelurahan Kustom, 2026",
                "Desa Adat",
            ):
                self.assertIn(marker, full_idml, f"Teks suntingan '{marker}' tidak muncul di IDML.")

            # 10. Reset per bagian mengembalikan ke bawaan
            sn.kembalikan_penjelasan("umum")
            self.assertFalse(sn.ambil_penjelasan("umum")["disunting"])
            sn.kembalikan_daftar_pustaka()
            self.assertFalse(sn.daftar_pustaka()["disunting"])
            sn.kembalikan_label()
            self.assertFalse(sn.label_baku()["disunting"])
            sn.kembalikan_tabel_teks("1.1")
            self.assertEqual(sn.katalog_efektif().tabel_per_id["1.1"].judul_id, asli_judul_11)
            sn.kembalikan_bab(1)
            self.assertFalse(sn.ambil_bab_info(1)["disunting"])

    def test_api_naskah_dan_isolasi_latihan(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_d, old_h = os.environ.get("PODES_DATA"), os.environ.get("PODES_HASIL")
            os.environ["PODES_DATA"] = str(Path(tmp) / "data")
            os.environ["PODES_HASIL"] = str(Path(tmp) / "hasil")
            try:
                import podes.lokasi as lok

                importlib.reload(lok)
                import podes

                importlib.reload(podes)
                import app_podes

                importlib.reload(app_podes)
                client = app_podes.app.test_client()

                # Static JS baru tersedia HTTP 200
                self.assertEqual(client.get("/podes/static/js/naskah.js").status_code, 200)
                self.assertEqual(client.get("/podes/api/naskah").status_code, 200)
                self.assertEqual(client.get("/podes/api/naskah/penjelasan/tidak_ada").status_code, 400)

                # Simpan teks tabel & verifikasi muncul di /api/katalog dan /api/tabel/1.1
                r_sv = client.post("/podes/api/naskah/tabel/1.1", json={"judul_id": "Judul API Produksi"})
                self.assertEqual(r_sv.status_code, 200)
                self.assertEqual(client.get("/podes/api/tabel/1.1").get_json()["meta"]["judul_id"], "Judul API Produksi")

                # Masuk latihan -> harus terpisah dari produksi
                client.post("/podes/api/latihan", json={"aktif": True})
                self.assertNotEqual(client.get("/podes/api/tabel/1.1").get_json()["meta"]["judul_id"], "Judul API Produksi")
                client.post("/podes/api/naskah/tabel/1.1", json={"judul_id": "Judul API Latihan"})
                self.assertEqual(client.get("/podes/api/tabel/1.1").get_json()["meta"]["judul_id"], "Judul API Latihan")

                client.post("/podes/api/latihan", json={"aktif": False})
                self.assertEqual(client.get("/podes/api/tabel/1.1").get_json()["meta"]["judul_id"], "Judul API Produksi")

                # Reset desain pengantar, tim, katalog
                for bag in ("pengantar", "tim", "katalog"):
                    self.assertEqual(client.post(f"/podes/api/desain/teks/{bag}/kembalikan", json={}).status_code, 200)

                # Cari & ganti global lewat API + urungkan
                r_cg = client.post("/podes/api/naskah/ganti", json={"cari": "Judul API Produksi", "ganti": "Judul API Baru"})
                self.assertEqual(r_cg.status_code, 200)
                self.assertEqual(r_cg.get_json()["diganti"], 1)
                self.assertEqual(client.get("/podes/api/tabel/1.1").get_json()["meta"]["judul_id"], "Judul API Baru")
                self.assertEqual(client.post("/podes/api/naskah/ganti/urungkan").status_code, 200)
                self.assertEqual(client.get("/podes/api/tabel/1.1").get_json()["meta"]["judul_id"], "Judul API Produksi")

                # Pratinjau langsung B5 untuk seluruh bagian naskah (termasuk draf belum tersimpan)
                for payload in (
                    {"bagian": "penjelasan", "sub": "bab1", "halaman": 1, "draf": {"id": [{"level": "item", "teks": "Draf langsung Bab 1."}], "en": []}},
                    {"bagian": "pustaka", "halaman": 1, "draf": {"entri": ["BPS. 2026. Rujukan Draf."]}},
                    {"bagian": "tabel", "sub": "1.1", "halaman": 1},
                    {"bagian": "katalog", "halaman": 1},
                    {"bagian": "tim", "halaman": 1},
                    {"bagian": "pengantar", "halaman": 1},
                    {"bagian": "ringkasan", "halaman": 1},
                    {"bagian": "lampiran_2", "halaman": 1},
                ):
                    rp = client.post("/podes/api/desain/pratinjau-naskah", json=payload)
                    self.assertEqual(rp.status_code, 200, f"Gagal pratinjau {payload}")
                    self.assertTrue(rp.data.startswith(b"\x89PNG"))
                    self.assertGreaterEqual(int(rp.headers.get("X-Total-Halaman", "0")), 1)
            finally:
                if old_d is None:
                    os.environ.pop("PODES_DATA", None)
                else:
                    os.environ["PODES_DATA"] = old_d
                if old_h is None:
                    os.environ.pop("PODES_HASIL", None)
                else:
                    os.environ["PODES_HASIL"] = old_h


if __name__ == "__main__":
    unittest.main()
