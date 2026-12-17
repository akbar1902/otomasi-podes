import os
import unittest
from pathlib import Path

import openpyxl

RAW_2026_DIR = Path(os.environ.get(
    "PODES_RAW_2026_DIR",
    r"c:\Users\muhak\Documents\BRS\Otomasi KDA\Podes\Fwd Perbaikan Data Mikro Podes 2026\1902",
))
SPSS_2026_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx"
)
RAW_2025_XL = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Publikasi Podes 2025\Publikasi Podes 2025\1902 (2)\Data Gabungan Podes Excel.xlsx"
)
RAW_2025_DBF_DIR = Path(
    r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Publikasi Podes 2025\Publikasi Podes 2025\1902 (2)\res_podes_rev\1902"
)

KEC_MAP = {
    "MEMBALONG": "010",
    "TANJUNGPANDAN": "060",
    "BADAU": "061",
    "SIJUK": "062",
    "SELAT NASIK": "063",
}


def _baca_nilai_sheet_spss(ws) -> dict[str, list[int]]:
    """Ambil deret angka sesuai kolom Count/Sum per kode kecamatan dari satu lembar SPSS 2026."""
    rows = list(ws.iter_rows(values_only=True))
    # Cari indeks kolom data dari baris 'Count'/'Sum'
    col_idxs: list[int] = []
    for r in rows:
        idxs = [i for i, v in enumerate(r) if str(v or "").strip().lower() in ("count", "sum")]
        if idxs:
            col_idxs = idxs
            break
    hasil: dict[str, list[int]] = {}
    for row in rows:
        kode = None
        for v in row:
            if v is None:
                continue
            up = str(v).strip().upper()
            for nama, k in KEC_MAP.items():
                if nama in up:
                    kode = k
                    break
            if kode:
                break
        if kode is None:
            continue
        hasil[kode] = [
            int(round(float(row[i]))) if (i < len(row) and isinstance(row[i], (int, float))) else 0
            for i in col_idxs
        ]
    return hasil


class TestMentah(unittest.TestCase):
    def test_raw_2026_excel_dan_dbf_paritas_penuh_62_tabel(self):
        from podes.data import _hitung_baris
        from podes.katalog import muat_katalog
        from podes.mentah import deteksi_mentah, olah_mentah

        if not RAW_2026_DIR.exists():
            self.skipTest("Data mikro 2026 tidak tersedia di komputer ini")
        xl = RAW_2026_DIR / "podes2026_desa_1902.xlsx"
        dbfs = [
            RAW_2026_DIR / "1902_podes2026-desa[part-1].dbf",
            RAW_2026_DIR / "1902_podes2026-desa[part-2].dbf",
        ]
        self.assertTrue(deteksi_mentah([xl]))
        self.assertTrue(deteksi_mentah(dbfs))
        self.assertFalse(deteksi_mentah([SPSS_2026_XL]))

        res_xl = olah_mentah([xl], kode_kab="1902")
        res_dbf = olah_mentah(dbfs, kode_kab="1902")
        self.assertEqual(res_xl["skema"], "2026")
        self.assertEqual(res_xl["ringkasan_impor"]["jumlah_desa"], 49)
        self.assertEqual(res_xl["tabel"], res_dbf["tabel"])
        self.assertEqual(res_xl["infografis_mentah"], res_dbf["infografis_mentah"])

        # Verifikasi paritas penuh terhadap seluruh 62 lembar SPSS 2026
        kat = muat_katalog()
        wb = openpyxl.load_workbook(SPSS_2026_XL, read_only=True, data_only=True)
        mismatches = []
        for t in kat.tabel_utama():
            ws = wb[t.id]
            spss_rows = _baca_nilai_sheet_spss(ws)
            for kc in ("010", "060", "061", "062", "063"):
                lengkap = _hitung_baris(t, res_xl["tabel"][t.id][kc])
                vals_all = [int(lengkap[k.kunci]) for k in t.kolom]
                vals_spss = spss_rows.get(kc, [])
                if len(vals_spss) == len(vals_all):
                    if vals_spss != vals_all:
                        mismatches.append(f"Tabel {t.id} kec {kc}: raw={vals_all} vs spss={vals_spss}")
                else:
                    # Ketika SPSS menghilangkan kolom bernilai 0, semua nilai non-nol dari raw wajib persis sama urutannya!
                    nz_raw = [v for v in vals_all if v != 0]
                    nz_spss = [v for v in vals_spss if v != 0]
                    if nz_raw != nz_spss:
                        mismatches.append(f"Tabel {t.id} kec {kc} (sparse): raw_nz={nz_raw} vs spss_nz={nz_spss}")
        wb.close()
        self.assertEqual(mismatches, [], "\n".join(mismatches[:20]))
        self.assertEqual(sum(r["berhasil"] for r in res_xl["tabel"]["lampiran_1"].values()), 49)

    def test_raw_2025_excel_dan_dbf(self):
        from podes.mentah import olah_mentah

        if not RAW_2025_XL.exists():
            self.skipTest("Data mikro 2025 tidak tersedia")
        res_xl = olah_mentah([RAW_2025_XL], kode_kab="1902")
        self.assertEqual(res_xl["skema"], "2025")
        self.assertEqual(res_xl["ringkasan_impor"]["jumlah_desa"], 49)
        self.assertEqual(sum(r["pertanian"] for r in res_xl["tabel"]["1.4"].values()), 28)
        self.assertEqual(sum(r["air"] for r in res_xl["tabel"]["2.5"].values()), 6)
        self.assertEqual(sum(r["sd_negeri"] + r["sd_swasta"] for r in res_xl["tabel"]["9.1"].values()), 120)
        if RAW_2025_DBF_DIR.exists():
            dbfs25 = [
                RAW_2025_DBF_DIR / "1902_19_podes2025-desa_part1_rev.dbf",
                RAW_2025_DBF_DIR / "1902_19_podes2025-desa_part2_rev.dbf",
            ]
            res_dbf = olah_mentah(dbfs25, kode_kab="1902")
            self.assertEqual(res_xl["tabel"], res_dbf["tabel"])
            # Important #3: mengunggah hanya part-1 tanpa part-2 wajib ditolak dengan pesan jelas
            from podes.mentah import GalatMentah
            with self.assertRaises(GalatMentah):
                olah_mentah([dbfs25[0]], kode_kab="1902")

        # Important #3 & #4: paritas penuh 100% seluruh 62 tabel 2025 (Raw vs SPSS 2025, termasuk 3.3, 6.4, 8.7)
        spss_2025 = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Publikasi Podes 2025\Publikasi Podes 2025\Tabel Hasil Olahan Podes 2025_1902.xlsx")
        if spss_2025.exists():
            from podes.excel_spss import baca_excel_spss
            s25 = baca_excel_spss(spss_2025)["tabel"]
            diffs = [
                f"{tid}: raw={res_xl['tabel'][tid]} vs spss={s25[tid]}"
                for tid in s25
                if res_xl["tabel"].get(tid) != s25[tid]
            ]
            self.assertEqual(diffs, [], "\n".join(diffs[:10]))

    def test_raw_multi_kabupaten_filter_and_code_normalization(self):
        """Review Focus #2: filter 1902 from provincial file with int/str codes & blank rows."""
        from podes.mentah import olah_mentah_baris

        baris = [
            {"iddesa": 1902010001, "r101": 19, "r102": 2, "r103": 10, "nama_kec": "MEMBALONG", "r301": 1,
             "r1401ak2": 1, "r1008a": 1, "r704ak2": 0, "r901a": 1},
            {"iddesa": "1906010001", "r101": "19", "r102": "06", "r103": "010", "nama_kec": "DENDANG", "r301": 1,
             "r1401ak2": 1, "r1008a": 1, "r704ak2": 0, "r901a": 1},
            {"iddesa": "", "r101": None, "r102": None, "r103": None, "nama_kec": None, "r301": None},
        ]
        res = olah_mentah_baris(baris, kode_kab="1902")
        self.assertEqual(res["ringkasan_impor"]["jumlah_desa"], 1)
        self.assertEqual([k["kode"] for k in res["wilayah"]["kecamatan"]], ["010"])
        self.assertEqual(res["wilayah"]["kecamatan"][0]["nama"], "Membalong")
        # Important #3: kode kab non-1902 (1906) tidak boleh tertimpa nama kecamatan Belitung ('Membalong')
        res_1906 = olah_mentah_baris(baris, kode_kab="1906")
        self.assertEqual(res_1906["wilayah"]["kecamatan"][0]["nama"], "Dendang")

    def test_raw_bab6_desa_only_and_bab8_multicode(self):
        """Review Focus #3: Bab 6 ignores kelurahan blanks; Bab 8 r1102 parses multi-letter strings."""
        from podes.mentah import olah_mentah_baris

        baris = [
            {"iddesa": "1902060001", "r103": "060", "nama_kec": "TANJUNGPANDAN", "r301": 1,
             "r1401ak2": 1, "r1008a": 1, "r704ak2": 0, "r901a": 1, "r1201a": 1, "r1102": "AC"},
            {"iddesa": "1902060002", "r103": "060", "nama_kec": "TANJUNGPANDAN", "r301": 2,
             "r1401ak2": 1, "r1008a": 3, "r704ak2": 0, "r901a": 1, "r1201a": None, "r1102": "BD"},
        ]
        res = olah_mentah_baris(baris, kode_kab="1902")
        self.assertEqual(res["tabel"]["6.1"]["060"]["ada_diperbaharui"], 1)
        self.assertEqual(res["tabel"]["6.1"]["060"]["tidak_ada"], 0)
        t87 = res["tabel"]["8.7"]["060"]
        self.assertEqual(
            (t87["aparat_keamanan"], t87["aparat_pemerintah"], t87["tokoh_masyarakat"], t87["tokoh_agama"]),
            (1, 1, 1, 1),
        )


if __name__ == "__main__":
    unittest.main()
