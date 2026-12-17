"""Kalkulator & penyimpan angka Infografis Bab 1–11 (bahan salin ke Canva BPS Pusat)."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .data import GudangData, format_bps


def _pct(pembilang: int | None, penyebut: int | None) -> str:
    if pembilang is None or not penyebut:
        return "–"
    val = (pembilang / penyebut) * 100.0
    return f"{val:,.2f}%".replace(",", "_").replace(".", ",").replace("_", ".")


def _fmt_int(v: int | None) -> str:
    if v is None:
        return "–"
    return f"{int(v):,}".replace(",", ".")


class SimpananInfografis:
    def __init__(self, dir_data: Path, gudang: GudangData):
        self.dir_data = Path(dir_data)
        self.gudang = gudang
        self.berkas = self.dir_data / "infografis.json"

    def _baca(self) -> dict:
        if not self.berkas.exists():
            return {}
        try:
            return json.loads(self.berkas.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _simpan(self, data: dict) -> None:
        self.dir_data.mkdir(parents=True, exist_ok=True)
        tmp = self.berkas.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.berkas)

    def simpan_dari_mentah(self, edisi: int, infografis_mentah: dict) -> dict:
        semua = self._baca()
        semua[str(edisi)] = dict(infografis_mentah)
        self._simpan(semua)
        return self.ambil(edisi)

    def hapus_mentah(self, edisi: int) -> None:
        semua = self._baca()
        if str(edisi) in semua:
            del semua[str(edisi)]
            self._simpan(semua)

    def ambil(self, edisi: int) -> dict:
        mentah_ed = self._baca().get(str(edisi))
        ada_mentah = bool(mentah_ed)

        def tot(tid: str) -> dict:
            return self.gudang.ambil_tabel(edisi, tid)["total"]

        t11, t12, t13, t14, t15 = tot("1.1"), tot("1.2"), tot("1.3"), tot("1.4"), tot("1.5")
        t22, t23, t24, t25, t27, t28 = tot("2.2"), tot("2.3"), tot("2.4"), tot("2.5"), tot("2.7"), tot("2.8")
        t31, t32, t33 = tot("3.1"), tot("3.2"), tot("3.3")
        t42, t44, t45, t47, t48 = tot("4.2"), tot("4.4"), tot("4.5"), tot("4.7"), tot("4.8")
        t51, t52, t53, t54, t56 = tot("5.1"), tot("5.2"), tot("5.3"), tot("5.4"), tot("5.6")
        t61, t63 = tot("6.1"), tot("6.3")
        t72, t73, t75 = tot("7.2"), tot("7.3"), tot("7.5")
        t82 = tot("8.2")
        t91, t92, t93, t94, t95 = tot("9.1"), tot("9.2"), tot("9.3"), tot("9.4"), tot("9.5")
        t101, t102, t103 = tot("10.1"), tot("10.2"), tot("10.3")
        t111, t112, t113, t114, t115 = tot("11.1"), tot("11.2"), tot("11.3"), tot("11.4"), tot("11.5")

        n_desa = t11.get("jumlah") or (mentah_ed.get("total_desa") if ada_mentah else None) or 0
        n_desa_only = t11.get("desa") or 0

        def it(label: str, nilai: int | None, penyebut: int | None = None, butuh_mentah: bool = False) -> dict:
            return {
                "label": label,
                "nilai": None if butuh_mentah else nilai,
                "nilai_teks": "Perlu data mentah" if butuh_mentah else _fmt_int(nilai),
                "persen": "" if butuh_mentah or penyebut is None else _pct(nilai, penyebut),
                "butuh_mentah": butuh_mentah,
            }

        def it_m(label: str, kunci_m: str, penyebut: int | None = None) -> dict:
            if not ada_mentah:
                return it(label, None, penyebut, butuh_mentah=True)
            return it(label, mentah_ed.get(kunci_m, 0), penyebut, butuh_mentah=False)

        bab_items = [
            (1, [
                it("Total desa/kelurahan", t11.get("jumlah")),
                it("Desa", t11.get("desa"), n_desa),
                it("Kelurahan", t11.get("kelurahan"), n_desa),
                it("Desa tepi laut", t13.get("tepi_laut"), n_desa),
                it("Bukan desa tepi laut", t13.get("bukan_tepi_laut"), n_desa),
                it("Desa di dalam hutan", t12.get("dalam_hutan"), n_desa),
                it("Desa di tepi/sekitar hutan", t12.get("tepi_hutan"), n_desa),
                it("Desa di luar hutan", t12.get("luar_hutan"), n_desa),
                it("Penghasilan utama: Pertanian", t14.get("pertanian"), n_desa),
                it("Penghasilan utama: Industri", t14.get("industri"), n_desa),
                it("Penghasilan utama: Jasa", t14.get("jasa"), n_desa),
                it("Subsektor Perkebunan", t15.get("tanaman_perkebunan")),
                it("Subsektor Perikanan", t15.get("perikanan")),
                it("Subsektor Hortikultura", t15.get("tanaman_hortikultura")),
                it_m("Pemanfaatan laut: Perikanan tangkap", "laut_perikanan_tangkap"),
                it_m("Pemanfaatan laut: Wisata bahari", "laut_wisata"),
                it_m("Status hutan: Lindung", "hutan_lindung"),
                it_m("Status hutan: Produksi", "hutan_produksi"),
            ]),
            (2, [
                it_m("Desa 100% pengguna listrik", "berlistrik_100", n_desa),
                it_m("Desa sebagian pengguna listrik", "berlistrik_sebagian", n_desa),
                it("Penerangan jalan listrik pemerintah", t22.get("listrik_pemerintah"), n_desa),
                it("Bahan bakar utama Elpiji 3 kg", t23.get("elpiji_3kg"), n_desa),
                it("Ada agen/penjual LPG", t24.get("lpg"), n_desa),
                it("Ada agen/penjual minyak tanah", t24.get("minyak_tanah"), n_desa),
                it("Desa terjadi pencemaran (gabungan)", (n_desa - (t25.get("tidak_ada") or 0)) if t25.get("tidak_ada") is not None else None, n_desa),
                it("Desa terjadi pencemaran air", t25.get("air"), n_desa),
                it("Desa terjadi pencemaran tanah", t25.get("tanah"), n_desa),
                it("Desa terjadi pencemaran udara", t25.get("udara"), n_desa),
                it("Desa tidak ada pencemaran", t25.get("tidak_ada"), n_desa),
                it("Penanaman/pemeliharaan pohon & mangrove", t27.get("pohon_ada"), n_desa),
                it("Pengolahan/daur ulang sampah", t27.get("sampah_ada"), n_desa),
                it("Penggunaan pupuk organik", t27.get("pupuk_ada"), n_desa),
                it("Penampungan/pemanenan air hujan", t28.get("hujan_ada"), n_desa),
            ]),
            (3, [
                it("Desa ada SD/MI", t31.get("sd_mi"), n_desa),
                it("Desa ada SMP/MTs", t31.get("smp_mts"), n_desa),
                it("Desa ada SMA/MA", t31.get("sma_ma"), n_desa),
                it("Desa ada SMK", t31.get("smk"), n_desa),
                it_m("Desa ada SMA/MA/SMK (gabungan)", "smamasmk_ada", n_desa),
                it("Desa ada Rumah Sakit", t32.get("rs"), n_desa),
                it("Desa ada Puskesmas", t32.get("puskesmas"), n_desa),
                it("Desa ada Praktik Dokter", t32.get("praktik_dokter"), n_desa),
                it("Desa ada Apotek", t32.get("apotek"), n_desa),
                it("Desa ada Posyandu sebulan sekali", t33.get("posyandu_1bln"), n_desa),
                it("Desa ada Posbindu", t33.get("posbindu"), n_desa),
            ]),
            (4, [
                it("Desa ada angkutan umum", (n_desa - (t42.get("tidak_ada") or 0)) if t42.get("tidak_ada") is not None else None, n_desa),
                it("Desa tidak ada angkutan umum", t42.get("tidak_ada"), n_desa),
                it("Jalan utama aspal/beton", t44.get("aspal_beton"), n_desa),
                it("Desa ada menara BTS", t45.get("ada"), n_desa),
                it("Desa sinyal internet 5G/4G/LTE", t47.get("sinyal_5g_4g"), n_desa),
                it("Desa ada Kantor Pos/Pembantu", t48.get("kantor_pos"), n_desa),
                it("Desa ada Pos Keliling", t48.get("pos_keliling"), n_desa),
                it("Desa ada Jasa Ekspedisi Swasta", t48.get("jasa_ekspedisi"), n_desa),
            ]),
            (5, [
                it("Desa ada Minimarket/Swalayan", t51.get("minimarket"), n_desa),
                it("Desa ada Restoran/Rumah Makan", t51.get("restoran"), n_desa),
                it("Desa ada Hotel", t51.get("hotel"), n_desa),
                it("Desa ada Penginapan", t51.get("penginapan"), n_desa),
                it("Desa ada Kelompok Pertokoan", t52.get("kelompok_toko"), n_desa),
                it("Desa ada Pasar Permanen", t52.get("pasar_permanen"), n_desa),
                it("Desa ada Pasar Semi Permanen", t52.get("pasar_semi"), n_desa),
                it("Desa ada Pasar Tanpa Bangunan", t52.get("pasar_tanpa_bangunan"), n_desa),
                it("Desa ada Industri Mikro & Kecil", t56.get("imk"), n_desa),
            ]),
            (6, [
                it("Desa punya SID (diperbaharui)", t61.get("ada_diperbaharui"), n_desa_only),
                it("Desa punya SID (tidak diperbaharui)", t61.get("ada_tidak_diperbaharui"), n_desa_only),
                it("Desa punya BUMDes", t63.get("bumdes"), n_desa_only),
                it("Desa punya Tanah Kas Desa", t63.get("tanah_kas"), n_desa_only),
                it("Desa punya Bangunan Milik Desa", t63.get("bangunan_desa"), n_desa_only),
                it("Desa punya Tempat Wisata/Pemandian", t63.get("tempat_wisata"), n_desa_only),
                it("Desa punya Tambatan Perahu", t63.get("tambatan_perahu"), n_desa_only),
                it("Desa punya Pasar Desa", t63.get("pasar_desa"), n_desa_only),
            ]),
            (7, [
                it("Kades/Lurah Laki-laki", t72.get("kades_l"), t72.get("kades_jml")),
                it("Kades/Lurah Perempuan", t72.get("kades_p"), t72.get("kades_jml")),
                it("Kades/Lurah tamatan SD/SMP", ((t75.get("sd") or 0) + (t75.get("smp") or 0)) if t75.get("sd") is not None else None, t75.get("jumlah")),
                it("Kades/Lurah tamatan SMA/Sederajat", t75.get("sma"), t75.get("jumlah")),
                it("Kades/Lurah tamatan Perguruan Tinggi (D3–S3)", sum(t75.get(k) or 0 for k in ("d3", "s1", "s2", "s3")) if t75.get("s1") is not None else None, t75.get("jumlah")),
                it("Kades/Lurah usia 25–34 tahun", t73.get("u_25_34"), t73.get("jumlah")),
                it("Kades/Lurah usia 35–44 tahun", t73.get("u_35_44"), t73.get("jumlah")),
                it("Kades/Lurah usia 45–54 tahun", t73.get("u_45_54"), t73.get("jumlah")),
                it("Kades/Lurah usia 55+ tahun", t73.get("u_55p"), t73.get("jumlah")),
            ]),
            (8, [
                it_m("Desa mengalami bencana alam", "bencana_ada", n_desa)
                if not ada_mentah and t82.get("tidak_ada") is None
                else it("Desa mengalami bencana alam", (n_desa - (t82.get("tidak_ada") or 0)) if t82.get("tidak_ada") is not None else None, n_desa),
                it("Desa tidak mengalami bencana alam", t82.get("tidak_ada"), n_desa),
                it("Kejadian Tanah Longsor", t82.get("tanah_longsor")),
                it("Kejadian Banjir", t82.get("banjir")),
                it("Kejadian Gempa Bumi", t82.get("gempa_bumi")),
                it("Kejadian Angin Puyuh/Puting Beliung", t82.get("angin_puyuh")),
                it("Kejadian Kebakaran Hutan & Lahan", t82.get("karhutla")),
            ]),
            (9, [
                it("Jumlah SD/MI Negeri", t91.get("sdmi_negeri")),
                it("Jumlah SD/MI Swasta", t91.get("sdmi_swasta")),
                it("Jumlah SMP/MTs Negeri", t92.get("smpmts_negeri")),
                it("Jumlah SMP/MTs Swasta", t92.get("smpmts_swasta")),
                it("Jumlah SMA/MA Negeri", t93.get("smama_negeri")),
                it("Jumlah SMA/MA Swasta", t93.get("smama_swasta")),
                it("Jumlah SMK Negeri", t94.get("smk_negeri")),
                it("Jumlah SMK Swasta", t94.get("smk_swasta")),
                it("Jumlah Akademi/PT Negeri", t95.get("pt_negeri")),
                it("Jumlah Akademi/PT Swasta", t95.get("pt_swasta")),
            ]),
            (10, [
                it("Jumlah Rumah Sakit", t101.get("rs")),
                it("Jumlah Klinik Utama", t101.get("klinik_utama")),
                it("Jumlah Puskesmas Rawat Inap", t102.get("rawat_inap")),
                it("Jumlah Puskesmas Tanpa Rawat Inap", t102.get("tanpa_rawat_inap")),
                it("Jumlah Klinik Pratama", t103.get("klinik_pratama")),
                it("Jumlah Praktik Mandiri Dokter", t103.get("praktik_dokter")),
                it("Jumlah Praktik Mandiri Bidan", t103.get("praktik_bidan")),
                it("Jumlah Apotek", t103.get("apotek")),
            ]),
            (11, [
                it("Jumlah Kelompok Pertokoan", t111.get("kelompok_toko")),
                it("Jumlah Total Pasar (Permanen+Semi+Tanpa Bangunan)", sum(t111.get(k) or 0 for k in ("pasar_permanen", "pasar_semi", "pasar_tanpa_bangunan")) if t111.get("pasar_permanen") is not None else None),
                it("Jumlah Pasar Bangunan Permanen", t111.get("pasar_permanen")),
                it("Jumlah Pasar Semi Permanen", t111.get("pasar_semi")),
                it("Jumlah Pasar Tanpa Bangunan", t111.get("pasar_tanpa_bangunan")),
                it("Jumlah Minimarket/Swalayan", t112.get("minimarket")),
                it("Jumlah Restoran/Rumah Makan", t112.get("restoran")),
                it("Jumlah Hotel", t113.get("hotel")),
                it("Jumlah Penginapan", t113.get("penginapan")),
                it("Jumlah Bank Umum Pemerintah", t114.get("bank_pemerintah")),
                it("Jumlah Bank Umum Swasta", t114.get("bank_swasta")),
                it("Jumlah BPR", t114.get("bpr")),
                it("Jumlah Koperasi (KUD+Kopinkra+Kospin+Lainnya)", sum(t115.get(k) or 0 for k in ("kud", "kopinkra", "kospin", "koperasi_lainnya")) if t115.get("kud") is not None else None),
            ]),
        ]

        bab_out = []
        for no_bab, items in bab_items:
            b = self.gudang.katalog.bab_per_nomor[no_bab]
            baris_salin = [f"BAB {no_bab} — {b.judul_id} ({edisi})"]
            for x in items:
                p_str = f" ({x['persen']})" if x["persen"] else ""
                baris_salin.append(f"- {x['label']}: {x['nilai_teks']}{p_str}")
            bab_out.append({
                "nomor": no_bab,
                "judul": b.judul_id,
                "judul_en": b.judul_en,
                "item": items,
                "teks_salin": "\n".join(baris_salin),
            })

        return {
            "edisi": edisi,
            "sumber": "mentah" if ada_mentah else "tabel",
            "bab": bab_out,
        }
