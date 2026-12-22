"""Generator & penyimpanan Ringkasan Eksekutif (ID & EN) berbasis angka 62 tabel."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .data import GudangData


def _n(val: int | float | None) -> int:
    return int(round(val)) if val is not None else 0


def _fmt(val: int | float | None) -> str:
    return f"{_n(val):,}".replace(",", ".")


def _vs_en(val: int) -> str:
    return f"{_fmt(val)} {'village/subdistrict' if val == 1 else 'villages/subdistricts'}"


def _rangkai_daftar_id(bagian: list[str]) -> str:
    if not bagian:
        return ""
    if len(bagian) == 1:
        return bagian[0]
    if len(bagian) == 2:
        return f"{bagian[0]} dan {bagian[1]}"
    return ", ".join(bagian[:-1]) + f", dan {bagian[-1]}"


def _rangkai_daftar_en(bagian: list[str]) -> str:
    if not bagian:
        return ""
    if len(bagian) == 1:
        return bagian[0]
    if len(bagian) == 2:
        return f"{bagian[0]} and {bagian[1]}"
    return ", ".join(bagian[:-1]) + f", and {bagian[-1]}"


class SimpananRingkasan:
    def __init__(self, dir_data: Path, gudang: GudangData):
        self.dir_data = Path(dir_data)
        self.gudang = gudang
        self.berkas = self.dir_data / "ringkasan.json"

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

    def susun_otomatis(
        self,
        edisi: int,
        periode_id: str | None = None,
        periode_en: str | None = None,
    ) -> dict[str, str]:
        wil = self.gudang.wilayah(edisi)
        kab_id = wil.get("nama_kab_lengkap", "Kabupaten Belitung")
        kab_en = wil.get("nama_kab_en", "Belitung Regency")
        per_id = (periode_id or f"tanggal 15 April – 14 Mei {edisi}").strip()
        per_en = (periode_en or f"from April 15 to May 14, {edisi}").strip()

        def tot(tid: str) -> dict:
            return self.gudang.ambil_tabel(edisi, tid)["total"]

        t11, t14 = tot("1.1"), tot("1.4")
        t25 = tot("2.5")
        t46, t47 = tot("4.6"), tot("4.7")
        t55, t57 = tot("5.5"), tot("5.7")
        t82 = tot("8.2")
        t91, t92, t93, t94, t95 = tot("9.1"), tot("9.2"), tot("9.3"), tot("9.4"), tot("9.5")
        t101, t102 = tot("10.1"), tot("10.2")

        # Paragraf 1: Cakupan desa/kelurahan/UPT
        jml_wil = _n(t11.get("jumlah"))
        jml_desa, jml_kel, jml_upt = _n(t11.get("desa")), _n(t11.get("kelurahan")), _n(t11.get("upt_spt"))
        komp_id = [f"{_fmt(jml_desa)} desa"]
        komp_en = [f"{_fmt(jml_desa)} {'village' if jml_desa == 1 else 'villages'}"]
        if jml_kel > 0:
            komp_id.append(f"{_fmt(jml_kel)} kelurahan")
            komp_en.append(f"{_fmt(jml_kel)} {'subdistrict' if jml_kel == 1 else 'subdistricts'}")
        if jml_upt > 0:
            komp_id.append(f"{_fmt(jml_upt)} UPT/SPT")
            komp_en.append(f"{_fmt(jml_upt)} transmigration settlement {'unit' if jml_upt == 1 else 'units'} (UPT/SPT)")

        p1_id = (
            f"Badan Pusat Statistik {kab_id} telah melaksanakan Pemutakhiran Data Perkembangan Desa {edisi} "
            f"(Potensi Desa {edisi}) pada {per_id} secara sensus terhadap seluruh wilayah administrasi "
            f"pemerintah terendah setingkat desa. Hasil Podes {edisi} mencatat bahwa {_fmt(jml_wil)} wilayah "
            f"administrasi pemerintah setingkat desa di {kab_id} terdiri dari {_rangkai_daftar_id(komp_id)}."
        )
        p1_en = (
            f"BPS-Statistics of {kab_en} has carried out data collection on Village Development Data Update {edisi} "
            f"(Village Potential {edisi}) {per_en} in a census of all lowest government administrative areas at the "
            f"village level. The results of Podes {edisi} recorded {_fmt(jml_wil)} village-level government "
            f"administrative areas in {kab_en}, consisting of {_rangkai_daftar_en(komp_en)}."
        )

        # Paragraf 2: Ruang lingkup informasi
        p2_id = (
            f"Podes {edisi} mengumpulkan beragam informasi, baik yang bersifat potensi yang dimiliki "
            f"desa/kelurahan maupun informasi terkait kerawanan atau tantangan yang dihadapi desa/kelurahan "
            f"serta infrastruktur dasar di desa/kelurahan. Informasi terkait potensi desa/kelurahan meliputi "
            f"kependudukan, perumahan dan lingkungan hidup, bencana alam dan mitigasi bencana alam, pendidikan "
            f"dan kesehatan, angkutan, komunikasi dan informasi, ekonomi, keamanan, keuangan dan aset desa, serta "
            f"keterangan pemerintahan desa/kelurahan."
        )
        p2_en = (
            f"Podes {edisi} collects a variety of information covering the potential of villages/subdistricts, "
            f"vulnerabilities and challenges faced, as well as basic infrastructure available at the village level. "
            f"Information on village/subdistrict potential includes demography, settlement and environment, "
            f"natural disasters and mitigation, education and health, transportation, communication and information, "
            f"economy, security, village finance and assets, and village/subdistrict government information."
        )

        # Paragraf 3: Sumber penghasilan utama
        pert, ind, jasa = _n(t14.get("pertanian")), _n(t14.get("industri")), _n(t14.get("jasa"))
        p3_id = (
            f"Hasil Podes {edisi} menunjukkan sebagian besar desa/kelurahan di {kab_id} masyarakatnya bekerja "
            f"di bidang pertanian, yaitu {_fmt(pert)} desa/kelurahan. Selain itu, terdapat {_fmt(jasa)} "
            f"desa/kelurahan yang sebagian besar masyarakatnya bekerja di bidang jasa, dan {_fmt(ind)} "
            f"desa/kelurahan yang sebagian besar masyarakatnya bekerja di bidang industri."
        )
        p3_en = (
            f"The results of Podes {edisi} show that the majority of residents in {_vs_en(pert)} "
            f"in {kab_en} work in agriculture. In addition, there are {_vs_en(jasa)} where most "
            f"residents work in services, and {_vs_en(ind)} in manufacturing."
        )

        # Paragraf 4: Produk unggulan, perkreditan, telekomunikasi
        unggul = _n(t57.get("ada"))
        kur, kube, kuk = _n(t55.get("kur")), _n(t55.get("kube")), _n(t55.get("kuk"))
        ada_sinyal = jml_wil - _n(t46.get("tidak_ada"))
        sinyal_lemah = _n(t46.get("lemah"))
        sinyal_4g = _n(t47.get("sinyal_5g_4g"))

        if jml_wil > 0 and ada_sinyal == jml_wil and sinyal_4g == jml_wil:
            tel_id = f"Seluruh desa/kelurahan di {kab_id} telah terjangkau sinyal telepon seluler dan seluruhnya memiliki sinyal internet 5G/4G/LTE."
            tel_en = f"All villages/subdistricts in {kab_en} have cellular phone signal coverage and all have 5G/4G/LTE mobile internet signals."
        else:
            tel_id = (
                f"Terdapat {_fmt(ada_sinyal)} desa/kelurahan yang memiliki sinyal telepon seluler "
                f"({_fmt(sinyal_lemah)} di antaranya bersinyal lemah), dan {_fmt(sinyal_4g)} desa/kelurahan "
                f"telah terjangkau sinyal internet 5G/4G/LTE."
            )
            tel_en = (
                f"There are {_vs_en(ada_sinyal)} with cellular phone signals "
                f"({_fmt(sinyal_lemah)} with weak signals), and {_vs_en(sinyal_4g)} "
                f"have 5G/4G/LTE mobile internet signals."
            )

        p4_id = (
            f"Terkait potensi ekonomi, terdapat {_fmt(unggul)} desa/kelurahan di {kab_id} yang memiliki produk "
            f"barang unggulan. Dalam mendukung bergeraknya perekonomian, dukungan fasilitas perkreditan dan "
            f"jaringan telekomunikasi juga menjadi faktor penting. Hasil Podes {edisi} mencatat terdapat "
            f"{_fmt(kur)} desa/kelurahan yang warganya menerima Kredit Usaha Rakyat (KUR), {_fmt(kube)} "
            f"desa/kelurahan menerima Kelompok Usaha Bersama (KUBE), dan {_fmt(kuk)} desa/kelurahan menerima "
            f"Kredit Usaha Kecil (KUK). {tel_id}"
        )
        p4_en = (
            f"Regarding economic potential, {_vs_en(unggul)} in {kab_en} have leading goods "
            f"products. Economic growth is also supported by credit facilities and telecommunication networks. "
            f"Podes {edisi} shows that residents in {_vs_en(kur)} received People's Business "
            f"Credit (KUR), {_vs_en(kube)} received Joint Business Group Credit (KUBE), and "
            f"{_vs_en(kuk)} received Small Business Credit (KUK). {tel_en}"
        )

        # Paragraf 5: Pencemaran & bencana alam
        p_air, p_tnh, p_udr = _n(t25.get("air")), _n(t25.get("tanah")), _n(t25.get("udara"))
        ada_penc_id, nol_penc_id = [], []
        ada_penc_en, nol_penc_en = [], []
        for cnt, nid, nen in ((p_air, "pencemaran air", "water pollution"), (p_tnh, "pencemaran tanah", "soil pollution"), (p_udr, "pencemaran udara", "air pollution")):
            if cnt > 0:
                ada_penc_id.append(f"{_fmt(cnt)} desa/kelurahan terjadi {nid}")
                ada_penc_en.append(f"{_vs_en(cnt)} experienced {nen}")
            else:
                nol_penc_id.append(nid)
                nol_penc_en.append(nen)
        if ada_penc_id and nol_penc_id:
            penc_id = f"Podes {edisi} mencatat terdapat {_rangkai_daftar_id(ada_penc_id)} di wilayahnya, sementara tidak terdapat {_rangkai_daftar_id(nol_penc_id)} di {kab_id}."
            penc_en = f"Podes {edisi} recorded {_rangkai_daftar_en(ada_penc_en)}, while no {_rangkai_daftar_en(nol_penc_en)} occurred in {kab_en}."
        elif ada_penc_id:
            penc_id = f"Podes {edisi} mencatat terdapat {_rangkai_daftar_id(ada_penc_id)} di wilayah {kab_id}."
            penc_en = f"Podes {edisi} recorded {_rangkai_daftar_en(ada_penc_en)} in {kab_en}."
        else:
            penc_id = f"Podes {edisi} mencatat tidak terdapat kejadian pencemaran air, pencemaran tanah, maupun pencemaran udara di desa/kelurahan {kab_id}."
            penc_en = f"Podes {edisi} recorded no incidents of water, soil, or air pollution in villages/subdistricts of {kab_en}."

        bencana_map = [
            ("banjir", "bencana banjir", "floods"),
            ("angin_puyuh", "bencana angin puyuh/puting beliung", "whirlwinds/cyclones"),
            ("karhutla", "kebakaran hutan dan lahan", "forest and land fires"),
            ("tanah_longsor", "tanah longsor", "landslides"),
            ("abrasi", "abrasi", "coastal abrasion"),
            ("gelombang_pasang", "gelombang pasang laut", "tidal waves"),
            ("kekeringan", "kekeringan", "droughts"),
            ("gempa_bumi", "gempa bumi", "earthquakes"),
            ("banjir_bandang", "banjir bandang", "flash floods"),
        ]
        benc_aktif = sorted([( _n(t82.get(k)), nid, nen) for k, nid, nen in bencana_map if _n(t82.get(k)) > 0], key=lambda x: -x[0])
        if benc_aktif:
            b_id = _rangkai_daftar_id([f"{_fmt(c)} desa/kelurahan mengalami {nid}" for c, nid, _ in benc_aktif[:4]])
            b_en = _rangkai_daftar_en([f"{_vs_en(c)} experienced {nen}" for c, _, nen in benc_aktif[:4]])
            benc_kal_id = f"Selain pencemaran, selama periode Januari {edisi - 1} hingga Mei {edisi} tercatat {b_id}."
            benc_kal_en = f"In addition to pollution, during January {edisi - 1} to May {edisi}, {b_en}."
        else:
            benc_kal_id = f"Selain pencemaran, selama periode Januari {edisi - 1} hingga Mei {edisi} tidak tercatat kejadian bencana alam di desa/kelurahan {kab_id}."
            benc_kal_en = f"In addition to pollution, no natural disasters were recorded in villages/subdistricts of {kab_en} during January {edisi - 1} to May {edisi}."

        p5_id = f"{penc_id} {benc_kal_id}"
        p5_en = f"{penc_en} {benc_kal_en}"

        # Paragraf 6: Infrastruktur pendidikan & kesehatan
        sd_tot, mi_tot = _n(t91.get("sd_jml")), _n(t91.get("mi_jml"))
        smp_tot, mts_tot = _n(t92.get("smp_jml")), _n(t92.get("mts_jml"))
        sma_tot, ma_tot = _n(t93.get("sma_jml")), _n(t93.get("ma_jml"))
        smk_tot = _n(t94.get("jumlah"))
        pt_neg, pt_swa = _n(t95.get("pt_negeri")), _n(t95.get("pt_swasta"))
        rs = _n(t101.get("rs"))
        pk_inap, pk_non = _n(t102.get("rawat_inap")), _n(t102.get("tanpa_rawat_inap"))

        p6_id = (
            f"Podes {edisi} juga menyajikan informasi ketersediaan infrastruktur berbagai bidang di {kab_id}. "
            f"Pada bidang pendidikan, di jenjang sekolah dasar terdapat {_fmt(sd_tot)} SD Negeri dan Swasta serta "
            f"{_fmt(mi_tot)} MI Negeri dan Swasta. Pada jenjang sekolah menengah pertama terdapat {_fmt(smp_tot)} "
            f"SMP Negeri dan Swasta serta {_fmt(mts_tot)} MTs Negeri dan Swasta. Pada jenjang sekolah menengah atas "
            f"terdapat {_fmt(sma_tot)} SMA Negeri dan Swasta, {_fmt(ma_tot)} MA Negeri dan Swasta, dan {_fmt(smk_tot)} "
            f"SMK Negeri dan Swasta. Pada jenjang akademi/perguruan tinggi terdapat {_fmt(pt_neg)} akademi/perguruan "
            f"tinggi negeri dan {_fmt(pt_swa)} swasta. Pada bidang kesehatan, terdapat {_fmt(rs)} rumah sakit serta "
            f"fasilitas puskesmas sebanyak {_fmt(pk_inap)} puskesmas dengan rawat inap dan {_fmt(pk_non)} puskesmas "
            f"tanpa rawat inap."
        )
        p6_en = (
            f"Podes {edisi} also provides information on infrastructure availability across sectors in {kab_en}. "
            f"In education, at the elementary level there are {_fmt(sd_tot)} public and private elementary schools (SD) "
            f"and {_fmt(mi_tot)} madrasah ibtidaiyah (MI). At the junior high level there are {_fmt(smp_tot)} junior "
            f"high schools (SMP) and {_fmt(mts_tot)} madrasah tsanawiyah (MTs). At the senior high level there are "
            f"{_fmt(sma_tot)} senior high schools (SMA), {_fmt(ma_tot)} madrasah aliyah (MA), and {_fmt(smk_tot)} "
            f"vocational schools (SMK). At the tertiary level there are {_fmt(pt_neg)} public and {_fmt(pt_swa)} "
            f"private academies/universities. In the health sector, there are {_fmt(rs)} hospitals as well as "
            f"{_fmt(pk_inap)} inpatient community health centers (Puskesmas) and {_fmt(pk_non)} non-inpatient "
            f"community health centers."
        )

        # Paragraf 7: Penutup
        p7_id = (
            "Pemerintah memprioritaskan pembangunan yang dimulai dari desa dengan tujuan pemerataan ekonomi dan "
            "percepatan pengentasan kemiskinan. Hasil Pendataan Podes dapat digunakan sebagai bahan analisis "
            "kewilayahan terkait potensi ekonomi, sosial, dan sarana/prasarana wilayah, serta bahan evaluasi "
            "program dan penyusunan kebijakan berbasis kewilayahan."
        )
        p7_en = (
            "The government prioritizes development starting from villages to achieve economic equity and accelerate "
            "poverty alleviation. The results of Podes serve as a reference for regional analysis of economic, social, "
            "and infrastructure potential, as well as program evaluation and region-based policymaking."
        )

        return {
            "id": "\n\n".join([p1_id, p2_id, p3_id, p4_id, p5_id, p6_id, p7_id]),
            "en": "\n\n".join([p1_en, p2_en, p3_en, p4_en, p5_en, p6_en, p7_en]),
        }

    def ambil(self, edisi: int) -> dict:
        simpanan = self._baca().get(str(edisi), {})
        per_id = simpanan.get("periode_id") or f"tanggal 15 April – 14 Mei {edisi}"
        per_en = simpanan.get("periode_en") or f"from April 15 to May 14, {edisi}"
        auto = self.susun_otomatis(edisi, per_id, per_en)
        disunting = bool(simpanan.get("disunting"))
        return {
            "edisi": edisi,
            "id": simpanan.get("id") if disunting else auto["id"],
            "en": simpanan.get("en") if disunting else auto["en"],
            "otomatis_id": auto["id"],
            "otomatis_en": auto["en"],
            "disunting": disunting,
            "periode_id": per_id,
            "periode_en": per_en,
        }

    def simpan(
        self,
        edisi: int,
        teks_id: str,
        teks_en: str,
        periode_id: str | None = None,
        periode_en: str | None = None,
    ) -> dict:
        semua = self._baca()
        lama = semua.get(str(edisi), {})
        semua[str(edisi)] = {
            "id": teks_id.strip(),
            "en": teks_en.strip(),
            "disunting": True,
            "periode_id": (periode_id if periode_id is not None else lama.get("periode_id")) or f"tanggal 15 April – 14 Mei {edisi}",
            "periode_en": (periode_en if periode_en is not None else lama.get("periode_en")) or f"from April 15 to May 14, {edisi}",
        }
        self._simpan(semua)
        return self.ambil(edisi)

    def kembalikan(self, edisi: int) -> dict:
        semua = self._baca()
        if str(edisi) in semua:
            del semua[str(edisi)]
            self._simpan(semua)
        return self.ambil(edisi)
