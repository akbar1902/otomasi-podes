import importlib
import os
import tempfile
import unittest
from pathlib import Path

SPSS_2026_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx"
)
RAW_2026_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi KDA\Podes\Fwd Perbaikan Data Mikro Podes 2026\1902\podes2026_desa_1902.xlsx"
)


class TestApi(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_data = os.environ.get("PODES_DATA")
        self._old_hasil = os.environ.get("PODES_HASIL")
        os.environ["PODES_DATA"] = str(Path(self._tmp.name) / "data")
        os.environ["PODES_HASIL"] = str(Path(self._tmp.name) / "hasil")

        import podes.lokasi as lok

        importlib.reload(lok)
        import podes

        importlib.reload(podes)
        import app_podes

        importlib.reload(app_podes)
        self.app_mod = app_podes
        self.client = app_podes.app.test_client()

    def tearDown(self):
        if self._old_data is None:
            os.environ.pop("PODES_DATA", None)
        else:
            os.environ["PODES_DATA"] = self._old_data
        if self._old_hasil is None:
            os.environ.pop("PODES_HASIL", None)
        else:
            os.environ["PODES_HASIL"] = self._old_hasil
        self._tmp.cleanup()

    def test_alur_unggah_spss_susun_keduanya_dan_csrf(self):
        # Tolak Origin asing pada POST /api/
        r_bad = self.client.post(
            "/podes/api/edisi",
            json={"edisi": 2026},
            headers={"Origin": "https://evil.example"},
        )
        self.assertEqual(r_bad.status_code, 403)

        # Halaman SPA & aset statis harus HTTP 200
        r_home = self.client.get("/podes/")
        self.assertEqual(r_home.status_code, 200)
        self.assertIn(b"Otomasi Podes", r_home.data)
        self.assertEqual(self.client.get("/podes/api/versi").status_code, 200)

        # Unggah Excel olahan SPSS 2026
        with open(SPSS_2026_XL, "rb") as f:
            r_up = self.client.post(
                "/podes/api/unggah-data",
                data={"file": (f, SPSS_2026_XL.name)},
                content_type="multipart/form-data",
            )
        self.assertEqual(r_up.status_code, 200)
        body = r_up.get_json()
        self.assertEqual(body["jenis"], "spss")
        self.assertEqual(body["ringkasan_impor"]["tabel_terbaca"], 62)

        # Cek endpoint Infografis (kontrak kunci JSON & kesesuaian SPA), Ringkasan, Desain, Warna, Periksa, Ekspor Excel
        r_info = self.client.get("/podes/api/infografis")
        self.assertEqual(r_info.status_code, 200)
        info_json = r_info.get_json()
        self.assertEqual(len(info_json["bab"]), 11)
        bab1_inf = info_json["bab"][0]
        for k in ("nomor", "judul", "item", "teks_salin"):
            self.assertIn(k, bab1_inf)
        self.assertGreater(len(bab1_inf["item"]), 0)
        for ik in ("label", "nilai_teks", "persen", "butuh_mentah"):
            self.assertIn(ik, bab1_inf["item"][0])

        # Cek keamanan path traversal / wildcard deletion pada endpoint slot desain (Critical #2)
        r_del_bad = self.client.delete("/podes/api/desain/slot/..%5C*")
        self.assertEqual(r_del_bad.status_code, 400)
        r_prev_bad = self.client.get("/podes/api/desain/pratinjau/..%5Cisian")
        self.assertEqual(r_prev_bad.status_code, 400)
        r_lebar_bad = self.client.get("/podes/api/desain/pratinjau/sampul_depan?lebar=abc")
        self.assertEqual(r_lebar_bad.status_code, 400)
        # Pastikan data isian.json masih utuh setelah percobaan hapus wildcard
        self.assertEqual(self.client.get("/podes/api/tabel/1.1").get_json()["total"]["jumlah"], 49)

        r_ring = self.client.get("/podes/api/ringkasan")
        self.assertEqual(r_ring.status_code, 200)
        self.assertIn("49 wilayah", r_ring.get_json()["id"])

        r_xl = self.client.get("/podes/api/ekspor-excel")
        self.assertEqual(r_xl.status_code, 200)
        self.assertGreater(len(r_xl.data), 5000)

        r_cek = self.client.get("/podes/api/periksa")
        self.assertEqual(r_cek.status_code, 200)

        # Susun keduanya (PDF + IDML)
        r_build = self.client.post("/podes/api/susun", json={"mode": "keduanya"})
        self.assertEqual(r_build.status_code, 200)
        b_json = r_build.get_json()
        self.assertTrue(b_json["pdf"]["ada"])
        self.assertTrue(b_json["idml"]["ada"])

        # Pratinjau PNG halaman 1 & unduh PDF + ZIP IDML
        r_png = self.client.get("/podes/api/pratinjau-pdf/1")
        self.assertEqual(r_png.status_code, 200)
        self.assertTrue(r_png.data.startswith(b"\x89PNG"))
        self.assertEqual(self.client.get("/podes/api/unduh/pdf").status_code, 200)
        self.assertEqual(self.client.get("/podes/api/unduh/idml_zip").status_code, 200)

    def test_api_unggah_data_mentah_dan_infografis_penuh(self):
        if not RAW_2026_XL.exists():
            self.skipTest("Berkas data mikro 2026 tidak ada di mesin ini.")
        with open(RAW_2026_XL, "rb") as f:
            r_up = self.client.post(
                "/podes/api/unggah-data",
                data={"file": (f, RAW_2026_XL.name)},
                content_type="multipart/form-data",
            )
        self.assertEqual(r_up.status_code, 200)
        body = r_up.get_json()
        self.assertEqual(body["jenis"], "mentah")
        self.assertEqual(body["ringkasan_impor"]["tabel_terbaca"], 62)
        self.assertEqual(body["progres"]["per_tabel"]["lampiran_1"]["lengkap"], True)
        inf = self.client.get("/podes/api/infografis").get_json()
        self.assertEqual(inf["sumber"], "mentah")

    def test_api_latihan_isolation(self):
        """Review Focus #5: Practice mode mutations via API never touch production data."""
        r1 = self.client.post(
            "/podes/api/tabel/1.1",
            json={"baris": {"010": {"desa": 12, "kelurahan": 0, "upt_spt": 0}}},
        )
        self.assertEqual(r1.status_code, 200)

        self.client.post("/podes/api/latihan", json={"aktif": True})
        self.client.post(
            "/podes/api/tabel/1.1",
            json={"baris": {"010": {"desa": 77, "kelurahan": 0, "upt_spt": 0}}},
        )
        self.assertEqual(
            self.client.get("/podes/api/tabel/1.1").get_json()["nilai"]["010"]["desa"],
            77,
        )

        self.client.post("/podes/api/latihan", json={"aktif": False})
        self.assertEqual(
            self.client.get("/podes/api/tabel/1.1").get_json()["nilai"]["010"]["desa"],
            12,
        )

    def test_api_tema_dekorasi_dan_pratinjau_warna_langsung(self):
        r_d = self.client.get("/podes/api/desain")
        self.assertEqual(r_d.status_code, 200)
        d_json = r_d.get_json()
        self.assertEqual(d_json["tema_dekorasi"], "bps_2026")
        self.assertGreaterEqual(len(d_json["daftar_tema_dekor"]), 12)

        r_set = self.client.post("/podes/api/desain/tema-dekorasi", json={"tema": "pesisir_belitung"})
        self.assertEqual(r_set.status_code, 200)
        self.assertEqual(r_set.get_json()["tema_dekorasi"], "pesisir_belitung")

        r_bad = self.client.post("/podes/api/desain/tema-dekorasi", json={"tema": "tidak_valid"})
        self.assertEqual(r_bad.status_code, 400)

        r_prev_o = self.client.get("/podes/api/desain/pratinjau-tema/pesisir_belitung?lebar=220&aksen=%23F89039")
        r_prev_b = self.client.get("/podes/api/desain/pratinjau-tema/pesisir_belitung?lebar=220&aksen=%230066A4")
        self.assertEqual(r_prev_o.status_code, 200)
        self.assertEqual(r_prev_b.status_code, 200)
        self.assertTrue(r_prev_o.data.startswith(b"\x89PNG"))
        self.assertNotEqual(r_prev_o.data, r_prev_b.data)

        for jns in ("katalog", "tim", "pengantar"):
            rj = self.client.get(f"/podes/api/desain/pratinjau-tema/pesisir_belitung?lebar=220&jenis={jns}&kustom=1")
            self.assertEqual(rj.status_code, 200)
            self.assertTrue(rj.data.startswith(b"\x89PNG"))
            self.assertNotEqual(rj.data, r_prev_o.data)


if __name__ == "__main__":
    unittest.main()
