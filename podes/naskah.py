"""Penyimpanan kustomisasi naskah publikasi Podes (Penjelasan Teknis, Daftar Pustaka, Judul/Catatan Tabel & Bab, Label Baku) serta Cari & Ganti Global."""
from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from .katalog import Bab, Katalog, Kolom, Tabel
from .lokasi import TEMPLATE_BAWAAN

if TYPE_CHECKING:
    from .desain import SimpananDesain
    from .ringkasan import SimpananRingkasan

DAFTAR_BAGIAN_PENJELASAN: tuple[tuple[str, str], ...] = (
    ("umum", "Penjelasan Teknis Umum"),
    *((f"bab{i}", f"Penjelasan Teknis Bab {i}") for i in range(1, 12)),
)
BAGIAN_PENJELASAN_KUNCI = {k for k, _ in DAFTAR_BAGIAN_PENJELASAN}

LABEL_BAWAAN: dict[str, str] = {
    "larangan_id": (
        "Dilarang mereproduksi dan/atau menggandakan sebagian atau seluruh isi buku ini "
        "untuk tujuan komersial tanpa izin tertulis dari Badan Pusat Statistik {kabupaten}."
    ),
    "larangan_en": (
        "It is prohibited to reproduce and/or duplicate part or all of this book "
        "for commercial purposes without written permission from BPS-Statistics of {kabupaten_en}."
    ),
    "lampiran_2_id": "Kuesioner Pemutakhiran Data Perkembangan Desa {tahun} (Potensi Desa {tahun})",
    "lampiran_2_en": "Questionnaire of Village Development Data Update {tahun} (Village Potential {tahun})",
    "catatan_id": "Catatan:",
    "catatan_en": "Note:",
    "header_id": "",
    "footer_en": "",
}

LABEL_META: tuple[dict[str, str], ...] = (
    {
        "kunci": "larangan_id",
        "judul": "Kalimat Larangan Reproduksi Katalog (ID)",
        "ket": "Token yang didukung: {kabupaten}, {tahun}",
        "baris": "3",
    },
    {
        "kunci": "larangan_en",
        "judul": "Reproduction Notice on Catalogue Page (EN)",
        "ket": "Supported tokens: {kabupaten_en}, {tahun}",
        "baris": "3",
    },
    {
        "kunci": "lampiran_2_id",
        "judul": "Judul Lampiran 2 — Kuesioner (ID)",
        "ket": "Tampil di Daftar Lampiran dan halaman pertama kuesioner. Token: {tahun}",
        "baris": "2",
    },
    {
        "kunci": "lampiran_2_en",
        "judul": "Appendix 2 Title — Questionnaire (EN)",
        "ket": "Displayed in List of Appendices and first questionnaire page. Token: {tahun}",
        "baris": "2",
    },
    {
        "kunci": "catatan_id",
        "judul": "Awalan Catatan Kaki Tabel (ID)",
        "ket": "Contoh bawaan: Catatan:",
        "baris": "1",
    },
    {
        "kunci": "catatan_en",
        "judul": "Table Footnote Prefix (EN)",
        "ket": "Default: Note:",
        "baris": "1",
    },
    {
        "kunci": "header_id",
        "judul": "Header Berjalan Halaman Genap (ID, opsional)",
        "ket": "Kosongkan untuk otomatis: STATISTIK POTENSI DESA {KABUPATEN} {TAHUN}",
        "baris": "1",
    },
    {
        "kunci": "footer_en",
        "judul": "Footer Berjalan Halaman Genap (EN, opsional)",
        "ket": "Kosongkan untuk otomatis: VILLAGE POTENTIAL STATISTICS OF {KABUPATEN_EN} {TAHUN}",
        "baris": "1",
    },
)

BAGIAN_CARI_SEMUA: tuple[tuple[str, str], ...] = (
    ("semua", "Semua bagian naskah"),
    ("ringkasan", "Ringkasan Eksekutif"),
    ("pengantar", "Kata Pengantar & Preface"),
    ("tim", "Tim Penyusun"),
    ("katalog", "Halaman Katalog"),
    ("penjelasan", "Penjelasan Teknis (Umum & Bab 1–11)"),
    ("daftar_pustaka", "Daftar Pustaka"),
    ("tabel", "Judul, Catatan & Header Tabel"),
    ("bab", "Judul Bab 1–11"),
    ("label", "Label & Kalimat Baku"),
)

_BIDANG_TABEL = ("judul_id", "judul_en", "catatan_id", "catatan_en")
_BIDANG_KOLOM = ("label_id", "label_en", "grup_id", "grup_en")
_BIDANG_KATALOG_TEKS = (
    "nomor_publikasi",
    "kode_katalog",
    "issn",
    "isbn",
    "ukuran_buku",
    "tanggal_terbit_id",
    "tanggal_terbit_en",
    "sumber_ilustrasi",
    "penyusun_id",
    "penyusun_en",
    "penyusun_naskah_id",
    "penyusun_naskah_en",
    "penyunting_id",
    "penyunting_en",
    "pembuat_kover_id",
    "pembuat_kover_en",
    "penerbit_id",
    "penerbit_en",
)
_BIDANG_PENGANTAR_TEKS = (
    "nama_kepala",
    "tempat",
    "bulan_id",
    "bulan_en",
    "jabatan_id",
    "jabatan_en",
    "teks_id",
    "teks_en",
)


class GalatNaskah(Exception):
    """Kesalahan validasi atau penyimpanan kustomisasi naskah."""


def _tulis_json_atomik(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _norm_items(items: object) -> list[dict[str, str]]:
    if not isinstance(items, list):
        raise GalatNaskah("Daftar butir penjelasan harus berupa array.")
    hasil: list[dict[str, str]] = []
    for ent in items:
        if isinstance(ent, str):
            t = ent.strip()
            if t:
                lvl = "sub" if re.match(r"^[a-z]\.\s+", t) else "item"
                hasil.append({"level": lvl, "teks": t})
        elif isinstance(ent, dict):
            t = str(ent.get("teks", "")).strip()
            if not t:
                continue
            lvl = "sub" if str(ent.get("level", "item")).lower() == "sub" else "item"
            hasil.append({"level": lvl, "teks": t})
    return hasil


def _pecah_pustaka_bawaan(raw_list: list[str]) -> list[str]:
    entri: list[str] = []
    for raw in raw_list:
        t = str(raw or "").strip()
        if not t:
            continue
        bagian = re.split(r"(?<=\.)\s+(?=Direktorat Statistik)", t)
        entri.extend(b.strip() for b in bagian if b.strip())
    return entri


def _hitung_dan_cuplikan(
    teks: str,
    pola: re.Pattern[str],
    lebar_konteks: int = 44,
) -> tuple[int, str]:
    hits = list(pola.finditer(teks))
    if not hits:
        return 0, ""
    h0 = hits[0]
    a = max(0, h0.start() - lebar_konteks)
    b = min(len(teks), h0.end() + lebar_konteks)
    pref = "…" if a > 0 else ""
    suf = "…" if b < len(teks) else ""
    cuplikan = (pref + teks[a:b] + suf).replace("\n", " ")
    return len(hits), cuplikan


class SimpananNaskah:
    """Pengelola suntingan naskah fleksibel yang terpisah aman dari folder template/."""

    def __init__(self, dir_data: Path, katalog: Katalog):
        self.dir_data = Path(dir_data)
        self.katalog = katalog
        self.berkas = self.dir_data / "naskah.json"
        self.berkas_cadangan = self.dir_data / "naskah_cadangan_ganti.json"
        self._bawaan_pt: dict | None = None

    def _muat_bawaan_pt(self) -> dict:
        if self._bawaan_pt is None:
            p = TEMPLATE_BAWAAN / "penjelasan_teknis.json"
            self._bawaan_pt = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        return self._bawaan_pt

    def _baca(self) -> dict:
        if not self.berkas.exists():
            return {}
        try:
            data = json.loads(self.berkas.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _simpan(self, data: dict) -> None:
        _tulis_json_atomik(self.berkas, data)

    # ------------------------------------------------------------------ PENJELASAN TEKNIS
    def ambil_penjelasan(self, bagian: str) -> dict:
        if bagian not in BAGIAN_PENJELASAN_KUNCI:
            raise GalatNaskah(f"Bagian penjelasan teknis tidak dikenal: {bagian}")
        bawaan = self._muat_bawaan_pt().get(bagian, {"id": [], "en": []})
        ovr = self._baca().get("penjelasan", {}).get(bagian)
        aktif = ovr if isinstance(ovr, dict) else bawaan
        label_bagian = dict(DAFTAR_BAGIAN_PENJELASAN).get(bagian, bagian)
        if bagian.startswith("bab"):
            no = int(bagian[3:])
            bab_obj = self.katalog.bab_per_nomor.get(no)
            if bab_obj:
                b_ef = self.bab_efektif(bab_obj)
                label_bagian = f"Bab {no} — {b_ef.judul_id}"
        return {
            "bagian": bagian,
            "judul": label_bagian,
            "id": copy.deepcopy(aktif.get("id", [])),
            "en": copy.deepcopy(aktif.get("en", [])),
            "bawaan_id": copy.deepcopy(bawaan.get("id", [])),
            "bawaan_en": copy.deepcopy(bawaan.get("en", [])),
            "disunting": isinstance(ovr, dict),
        }

    def simpan_penjelasan(self, bagian: str, items_id: object, items_en: object) -> dict:
        if bagian not in BAGIAN_PENJELASAN_KUNCI:
            raise GalatNaskah(f"Bagian penjelasan teknis tidak dikenal: {bagian}")
        bersih_id = _norm_items(items_id)
        bersih_en = _norm_items(items_en)
        m = self._baca()
        m.setdefault("penjelasan", {})[bagian] = {"id": bersih_id, "en": bersih_en}
        self._simpan(m)
        return self.ambil_penjelasan(bagian)

    def kembalikan_penjelasan(self, bagian: str = "semua") -> dict:
        m = self._baca()
        if bagian == "semua":
            m.pop("penjelasan", None)
            self._simpan(m)
            return {"ok": True, "bagian": "semua"}
        if bagian not in BAGIAN_PENJELASAN_KUNCI:
            raise GalatNaskah(f"Bagian penjelasan teknis tidak dikenal: {bagian}")
        pen = m.get("penjelasan", {})
        if isinstance(pen, dict) and bagian in pen:
            del pen[bagian]
            if not pen:
                m.pop("penjelasan", None)
            self._simpan(m)
        return self.ambil_penjelasan(bagian)

    def penjelasan_efektif(self) -> dict:
        """Gabungan template penjelasan teknis + suntingan pengguna untuk PDF & IDML."""
        hasil = copy.deepcopy(self._muat_bawaan_pt())
        m = self._baca()
        for bag, blok in (m.get("penjelasan") or {}).items():
            if bag in BAGIAN_PENJELASAN_KUNCI and isinstance(blok, dict):
                hasil[bag] = {
                    "id": copy.deepcopy(blok.get("id", [])),
                    "en": copy.deepcopy(blok.get("en", [])),
                }
        dp_ovr = m.get("daftar_pustaka")
        if isinstance(dp_ovr, list):
            hasil["daftar_pustaka"] = {
                "id": [str(x).strip() for x in dp_ovr if str(x).strip()],
                "en": [str(x).strip() for x in dp_ovr if str(x).strip()],
            }
        return hasil

    # ------------------------------------------------------------------ DAFTAR PUSTAKA
    def daftar_pustaka(self) -> dict:
        bawaan_raw = self._muat_bawaan_pt().get("daftar_pustaka", {}).get("id", [])
        bawaan = _pecah_pustaka_bawaan(bawaan_raw)
        ovr = self._baca().get("daftar_pustaka")
        disunting = isinstance(ovr, list)
        entri = [str(x).strip() for x in ovr if str(x).strip()] if disunting else list(bawaan)
        return {"entri": entri, "bawaan": bawaan, "disunting": disunting}

    def simpan_daftar_pustaka(self, entri: object) -> dict:
        if not isinstance(entri, list):
            raise GalatNaskah("Daftar pustaka harus berupa daftar entri.")
        bersih = [str(x).strip() for x in entri if str(x).strip()]
        m = self._baca()
        m["daftar_pustaka"] = bersih
        self._simpan(m)
        return self.daftar_pustaka()

    def kembalikan_daftar_pustaka(self) -> dict:
        m = self._baca()
        if "daftar_pustaka" in m:
            m.pop("daftar_pustaka", None)
            self._simpan(m)
        return self.daftar_pustaka()

    # ------------------------------------------------------------------ LABEL & KALIMAT BAKU
    def label_baku(self) -> dict:
        ovr = self._baca().get("label", {})
        if not isinstance(ovr, dict):
            ovr = {}
        nilai = dict(LABEL_BAWAAN)
        disunting_per_kunci: dict[str, bool] = {}
        for k in LABEL_BAWAAN:
            if k in ovr and ovr[k] is not None:
                nilai[k] = str(ovr[k])
                disunting_per_kunci[k] = nilai[k] != LABEL_BAWAAN[k]
            else:
                disunting_per_kunci[k] = False
        return {
            "nilai": nilai,
            "bawaan": dict(LABEL_BAWAAN),
            "meta": list(LABEL_META),
            "disunting_per_kunci": disunting_per_kunci,
            "disunting": any(disunting_per_kunci.values()),
        }

    def simpan_label(self, data: dict) -> dict:
        if not isinstance(data, dict):
            raise GalatNaskah("Data label harus berupa objek JSON.")
        m = self._baca()
        lbl = m.setdefault("label", {})
        for k in LABEL_BAWAAN:
            if k in data:
                val = str(data[k] if data[k] is not None else "")
                if val == LABEL_BAWAAN[k]:
                    lbl.pop(k, None)
                else:
                    lbl[k] = val
        if not lbl:
            m.pop("label", None)
        self._simpan(m)
        return self.label_baku()

    def kembalikan_label(self) -> dict:
        m = self._baca()
        if "label" in m:
            m.pop("label", None)
            self._simpan(m)
        return self.label_baku()

    # ------------------------------------------------------------------ JUDUL BAB
    def bab_efektif(self, bab: Bab) -> Bab:
        ovr = self._baca().get("bab", {}).get(str(bab.nomor))
        if not isinstance(ovr, dict):
            return bab
        return replace(
            bab,
            judul_id=str(ovr["judul_id"]) if "judul_id" in ovr else bab.judul_id,
            judul_en=str(ovr["judul_en"]) if "judul_en" in ovr else bab.judul_en,
        )

    def ambil_bab_info(self, nomor: int) -> dict:
        if nomor not in self.katalog.bab_per_nomor:
            raise GalatNaskah(f"Bab tidak dikenal: {nomor}")
        dasar = self.katalog.bab_per_nomor[nomor]
        ovr = self._baca().get("bab", {}).get(str(nomor), {})
        ef = self.bab_efektif(dasar)
        return {
            "nomor": nomor,
            "judul_id": ef.judul_id,
            "judul_en": ef.judul_en,
            "bawaan_id": dasar.judul_id,
            "bawaan_en": dasar.judul_en,
            "disunting": bool(isinstance(ovr, dict) and ovr),
        }

    def simpan_bab(self, nomor: int, judul_id: str | None = None, judul_en: str | None = None) -> dict:
        if nomor not in self.katalog.bab_per_nomor:
            raise GalatNaskah(f"Bab tidak dikenal: {nomor}")
        dasar = self.katalog.bab_per_nomor[nomor]
        m = self._baca()
        bab_map = m.setdefault("bab", {})
        ent = dict(bab_map.get(str(nomor), {}))
        if judul_id is not None:
            v = str(judul_id).strip()
            if not v or v == dasar.judul_id:
                ent.pop("judul_id", None)
            else:
                ent["judul_id"] = v
        if judul_en is not None:
            v = str(judul_en).strip()
            if not v or v == dasar.judul_en:
                ent.pop("judul_en", None)
            else:
                ent["judul_en"] = v
        if ent:
            bab_map[str(nomor)] = ent
        else:
            bab_map.pop(str(nomor), None)
        if not bab_map:
            m.pop("bab", None)
        self._simpan(m)
        return self.ambil_bab_info(nomor)

    def kembalikan_bab(self, nomor: int) -> dict:
        if nomor not in self.katalog.bab_per_nomor:
            raise GalatNaskah(f"Bab tidak dikenal: {nomor}")
        m = self._baca()
        bab_map = m.get("bab", {})
        if isinstance(bab_map, dict) and str(nomor) in bab_map:
            del bab_map[str(nomor)]
            if not bab_map:
                m.pop("bab", None)
            self._simpan(m)
        return self.ambil_bab_info(nomor)

    # ------------------------------------------------------------------ JUDUL, CATATAN & LABEL KOLOM TABEL
    def tabel_efektif(self, tabel: Tabel) -> Tabel:
        ovr = self._baca().get("tabel", {}).get(tabel.id)
        if not isinstance(ovr, dict) or not ovr:
            return tabel
        kol_ovr = ovr.get("kolom", {}) if isinstance(ovr.get("kolom"), dict) else {}
        kol_baru: list[Kolom] = []
        for k in tabel.kolom:
            ko = kol_ovr.get(k.kunci)
            if isinstance(ko, dict) and ko:
                kol_baru.append(
                    replace(
                        k,
                        label_id=str(ko["label_id"]) if "label_id" in ko else k.label_id,
                        label_en=str(ko["label_en"]) if "label_en" in ko else k.label_en,
                        grup_id=str(ko["grup_id"]) if "grup_id" in ko else k.grup_id,
                        grup_en=str(ko["grup_en"]) if "grup_en" in ko else k.grup_en,
                    )
                )
            else:
                kol_baru.append(k)
        return replace(
            tabel,
            judul_id=str(ovr["judul_id"]) if "judul_id" in ovr else tabel.judul_id,
            judul_en=str(ovr["judul_en"]) if "judul_en" in ovr else tabel.judul_en,
            catatan_id=str(ovr["catatan_id"]) if "catatan_id" in ovr else tabel.catatan_id,
            catatan_en=str(ovr["catatan_en"]) if "catatan_en" in ovr else tabel.catatan_en,
            kolom=tuple(kol_baru),
        )

    def ambil_tabel_teks(self, tabel_id: str) -> dict:
        if tabel_id not in self.katalog.tabel_per_id:
            raise GalatNaskah(f"Tabel '{tabel_id}' tidak ditemukan.")
        dasar = self.katalog.tabel_per_id[tabel_id]
        ef = self.tabel_efektif(dasar)
        ovr = self._baca().get("tabel", {}).get(tabel_id, {})
        kol_bawaan = {k.kunci: k for k in dasar.kolom}
        return {
            "id": tabel_id,
            "bab": dasar.bab,
            "judul_id": ef.judul_id,
            "judul_en": ef.judul_en,
            "catatan_id": ef.catatan_id,
            "catatan_en": ef.catatan_en,
            "bawaan": {
                "judul_id": dasar.judul_id,
                "judul_en": dasar.judul_en,
                "catatan_id": dasar.catatan_id,
                "catatan_en": dasar.catatan_en,
            },
            "kolom": [
                {
                    "kunci": k.kunci,
                    "nomor": k.nomor,
                    "label_id": k.label_id,
                    "label_en": k.label_en,
                    "grup_id": k.grup_id,
                    "grup_en": k.grup_en,
                    "bawaan_label_id": kol_bawaan[k.kunci].label_id,
                    "bawaan_label_en": kol_bawaan[k.kunci].label_en,
                    "bawaan_grup_id": kol_bawaan[k.kunci].grup_id,
                    "bawaan_grup_en": kol_bawaan[k.kunci].grup_en,
                }
                for k in ef.kolom
            ],
            "disunting": bool(isinstance(ovr, dict) and ovr),
        }

    def simpan_tabel_teks(self, tabel_id: str, data: dict) -> dict:
        if tabel_id not in self.katalog.tabel_per_id:
            raise GalatNaskah(f"Tabel '{tabel_id}' tidak ditemukan.")
        dasar = self.katalog.tabel_per_id[tabel_id]
        m = self._baca()
        t_map = m.setdefault("tabel", {})
        ent = copy.deepcopy(t_map.get(tabel_id, {}))

        for b in _BIDANG_TABEL:
            if b in data:
                val = str(data[b] if data[b] is not None else "").strip()
                asli = getattr(dasar, b)
                if val == asli:
                    ent.pop(b, None)
                else:
                    ent[b] = val

        kol_input = data.get("kolom")
        if isinstance(kol_input, dict) or isinstance(kol_input, list):
            peta_input: dict[str, dict] = {}
            if isinstance(kol_input, dict):
                peta_input = {str(kk): kv for kk, kv in kol_input.items() if isinstance(kv, dict)}
            else:
                for item in kol_input:
                    if isinstance(item, dict) and item.get("kunci"):
                        peta_input[str(item["kunci"])] = item
            kol_asli = {k.kunci: k for k in dasar.kolom}
            kol_ent = ent.setdefault("kolom", {})
            for kk, kv in peta_input.items():
                if kk not in kol_asli:
                    continue
                ka = kol_asli[kk]
                ko = dict(kol_ent.get(kk, {}))
                for bk in _BIDANG_KOLOM:
                    if bk in kv:
                        val = str(kv[bk] if kv[bk] is not None else "").strip()
                        if val == getattr(ka, bk):
                            ko.pop(bk, None)
                        else:
                            ko[bk] = val
                if ko:
                    kol_ent[kk] = ko
                else:
                    kol_ent.pop(kk, None)
            if not kol_ent:
                ent.pop("kolom", None)

        if ent:
            t_map[tabel_id] = ent
        else:
            t_map.pop(tabel_id, None)
        if not t_map:
            m.pop("tabel", None)
        self._simpan(m)
        return self.ambil_tabel_teks(tabel_id)

    def kembalikan_tabel_teks(self, tabel_id: str) -> dict:
        if tabel_id not in self.katalog.tabel_per_id:
            raise GalatNaskah(f"Tabel '{tabel_id}' tidak ditemukan.")
        m = self._baca()
        t_map = m.get("tabel", {})
        if isinstance(t_map, dict) and tabel_id in t_map:
            del t_map[tabel_id]
            if not t_map:
                m.pop("tabel", None)
            self._simpan(m)
        return self.ambil_tabel_teks(tabel_id)

    def katalog_efektif(self) -> Katalog:
        """Kembalikan salinan Katalog dengan seluruh override judul Bab & Tabel diterapkan."""
        bab_baru = tuple(self.bab_efektif(b) for b in self.katalog.bab)
        tabel_baru = tuple(self.tabel_efektif(t) for t in self.katalog.tabel)
        return Katalog(
            wilayah_bawaan=self.katalog.wilayah_bawaan,
            bab=bab_baru,
            tabel=tabel_baru,
            tabel_per_id={t.id: t for t in tabel_baru},
            bab_per_nomor={b.nomor: b for b in bab_baru},
        )

    def daftar_override_tabel_id(self) -> set[str]:
        t_map = self._baca().get("tabel", {})
        return {k for k, v in t_map.items() if isinstance(v, dict) and v} if isinstance(t_map, dict) else set()

    def daftar_override_penjelasan(self) -> list[str]:
        p_map = self._baca().get("penjelasan", {})
        return sorted(k for k, v in p_map.items() if isinstance(v, dict)) if isinstance(p_map, dict) else []

    def ada_cadangan_ganti(self) -> bool:
        return self.berkas_cadangan.exists()

    def ringkasan_naskah(self) -> dict:
        m = self._baca()
        daftar_penj = []
        pen_ovr = m.get("penjelasan", {}) if isinstance(m.get("penjelasan"), dict) else {}
        for kode, judul_bawaan in DAFTAR_BAGIAN_PENJELASAN:
            judul = judul_bawaan
            if kode.startswith("bab"):
                no = int(kode[3:])
                b = self.katalog.bab_per_nomor.get(no)
                if b:
                    judul = f"Bab {no} — {self.bab_efektif(b).judul_id}"
            aktif_blok = pen_ovr.get(kode) if isinstance(pen_ovr.get(kode), dict) else self._muat_bawaan_pt().get(kode, {})
            daftar_penj.append(
                {
                    "bagian": kode,
                    "judul": judul,
                    "disunting": isinstance(pen_ovr.get(kode), dict),
                    "jumlah_id": len(aktif_blok.get("id", [])),
                    "jumlah_en": len(aktif_blok.get("en", [])),
                }
            )
        bab_list = [self.ambil_bab_info(b.nomor) for b in self.katalog.bab]
        t_ovr = self.daftar_override_tabel_id()
        return {
            "penjelasan": daftar_penj,
            "daftar_pustaka": self.daftar_pustaka(),
            "label": self.label_baku(),
            "bab": bab_list,
            "tabel_disunting": sorted(t_ovr),
            "bagian_cari": [{"kode": k, "label": lbl} for k, lbl in BAGIAN_CARI_SEMUA],
            "bisa_urung_ganti": self.ada_cadangan_ganti(),
        }

    # ------------------------------------------------------------------ CARI & GANTI GLOBAL
    def _kumpul_entri_cari(
        self,
        desain: SimpananDesain,
        ringkasan: SimpananRingkasan,
        edisi: int,
        bagian: str = "semua",
    ) -> list[dict]:
        """Kumpulkan seluruh field teks yang dapat dicari & diganti dalam format seragam."""
        entri: list[dict] = []
        terima = lambda b: bagian in ("", "semua") or bagian == b

        if terima("ringkasan"):
            rg = ringkasan.ambil(edisi)
            entri.append({"id": "ringkasan|id", "bagian": "ringkasan", "lokasi": f"Ringkasan Eksekutif {edisi}", "bahasa": "ID", "teks": rg.get("id", "")})
            entri.append({"id": "ringkasan|en", "bagian": "ringkasan", "lokasi": f"Executive Summary {edisi}", "bahasa": "EN", "teks": rg.get("en", "")})
            entri.append({"id": "ringkasan|periode_id", "bagian": "ringkasan", "lokasi": "Periode Pencacahan Ringkasan", "bahasa": "ID", "teks": rg.get("periode_id", "")})
            entri.append({"id": "ringkasan|periode_en", "bagian": "ringkasan", "lokasi": "Enumeration Period Summary", "bahasa": "EN", "teks": rg.get("periode_en", "")})

        if terima("pengantar"):
            pg = desain.baca(edisi)["pengantar"]
            lbl_pg = {
                "nama_kepala": ("Nama Kepala BPS", "—"),
                "tempat": ("Tempat Kata Pengantar", "—"),
                "bulan_id": ("Bulan Kata Pengantar", "ID"),
                "bulan_en": ("Month Preface", "EN"),
                "jabatan_id": ("Jabatan Kata Pengantar", "ID"),
                "jabatan_en": ("Position Preface", "EN"),
                "teks_id": ("Teks Kata Pengantar", "ID"),
                "teks_en": ("Preface Text", "EN"),
            }
            for k in _BIDANG_PENGANTAR_TEKS:
                lok, bhs = lbl_pg[k]
                entri.append({"id": f"pengantar|{k}", "bagian": "pengantar", "lokasi": lok, "bahasa": bhs, "teks": str(pg.get(k, ""))})

        if terima("tim"):
            info_tim = desain.baca(edisi)["tim"]
            peran_list = info_tim.get("peran_aktif", [])
            for idx, pr in enumerate(peran_list):
                entri.append({"id": f"tim|{idx}|judul_id", "bagian": "tim", "lokasi": f"Tim — Peran #{idx + 1} (ID)", "bahasa": "ID", "teks": str(pr.get("judul_id", ""))})
                entri.append({"id": f"tim|{idx}|judul_en", "bagian": "tim", "lokasi": f"Tim — Peran #{idx + 1} (EN)", "bahasa": "EN", "teks": str(pr.get("judul_en", ""))})
                entri.append({"id": f"tim|{idx}|nama", "bagian": "tim", "lokasi": f"Tim — {pr.get('judul_id', f'Peran #{idx + 1}')}", "bahasa": "—", "teks": str(pr.get("nama", ""))})

        if terima("katalog"):
            kt = desain.baca(edisi)["katalog"]
            for k in _BIDANG_KATALOG_TEKS:
                bhs = "EN" if k.endswith("_en") else ("ID" if k.endswith("_id") else "—")
                entri.append({"id": f"katalog|{k}", "bagian": "katalog", "lokasi": f"Katalog {edisi} — {k.replace('_', ' ')}", "bahasa": bhs, "teks": str(kt.get(k, ""))})

        if terima("penjelasan"):
            for kode, _ in DAFTAR_BAGIAN_PENJELASAN:
                pj = self.ambil_penjelasan(kode)
                for lang in ("id", "en"):
                    for i, item in enumerate(pj[lang]):
                        entri.append({
                            "id": f"penjelasan|{kode}|{lang}|{i}",
                            "bagian": "penjelasan",
                            "lokasi": f"{pj['judul']} (butir {i + 1})",
                            "bahasa": lang.upper(),
                            "teks": str(item.get("teks", "")),
                        })

        if terima("daftar_pustaka"):
            dp = self.daftar_pustaka()
            for i, teks in enumerate(dp["entri"]):
                entri.append({
                    "id": f"daftar_pustaka|{i}",
                    "bagian": "daftar_pustaka",
                    "lokasi": f"Daftar Pustaka (entri {i + 1})",
                    "bahasa": "—",
                    "teks": teks,
                })

        if terima("bab"):
            for b in self.katalog.bab:
                bi = self.ambil_bab_info(b.nomor)
                entri.append({"id": f"bab|{b.nomor}|judul_id", "bagian": "bab", "lokasi": f"Judul Bab {b.nomor}", "bahasa": "ID", "teks": bi["judul_id"]})
                entri.append({"id": f"bab|{b.nomor}|judul_en", "bagian": "bab", "lokasi": f"Chapter {b.nomor} Title", "bahasa": "EN", "teks": bi["judul_en"]})

        if terima("tabel"):
            for t in self.katalog.tabel:
                te = self.tabel_efektif(t)
                lbl_t = "Lampiran 1" if t.id == "lampiran_1" else f"Tabel {t.id}"
                entri.append({"id": f"tabel|{t.id}|judul_id", "bagian": "tabel", "lokasi": f"{lbl_t} — Judul", "bahasa": "ID", "teks": te.judul_id})
                entri.append({"id": f"tabel|{t.id}|judul_en", "bagian": "tabel", "lokasi": f"{lbl_t} — Title", "bahasa": "EN", "teks": te.judul_en})
                if te.catatan_id:
                    entri.append({"id": f"tabel|{t.id}|catatan_id", "bagian": "tabel", "lokasi": f"{lbl_t} — Catatan kaki", "bahasa": "ID", "teks": te.catatan_id})
                if te.catatan_en:
                    entri.append({"id": f"tabel|{t.id}|catatan_en", "bagian": "tabel", "lokasi": f"{lbl_t} — Footnote", "bahasa": "EN", "teks": te.catatan_en})
                for k in te.kolom:
                    entri.append({"id": f"kolom|{t.id}|{k.kunci}|label_id", "bagian": "tabel", "lokasi": f"{lbl_t} — Kolom ({k.nomor})", "bahasa": "ID", "teks": k.label_id})
                    if k.label_en:
                        entri.append({"id": f"kolom|{t.id}|{k.kunci}|label_en", "bagian": "tabel", "lokasi": f"{lbl_t} — Col ({k.nomor})", "bahasa": "EN", "teks": k.label_en})
                    if k.grup_id:
                        entri.append({"id": f"kolom|{t.id}|{k.kunci}|grup_id", "bagian": "tabel", "lokasi": f"{lbl_t} — Grup ({k.nomor})", "bahasa": "ID", "teks": k.grup_id})
                    if k.grup_en:
                        entri.append({"id": f"kolom|{t.id}|{k.kunci}|grup_en", "bagian": "tabel", "lokasi": f"{lbl_t} — Group ({k.nomor})", "bahasa": "EN", "teks": k.grup_en})

        if terima("label"):
            lb = self.label_baku()["nilai"]
            meta_map = {m["kunci"]: m["judul"] for m in LABEL_META}
            for k in LABEL_BAWAAN:
                bhs = "EN" if k.endswith("_en") else "ID"
                entri.append({"id": f"label|{k}", "bagian": "label", "lokasi": meta_map.get(k, k), "bahasa": bhs, "teks": lb[k]})

        return entri

    def cari_global(
        self,
        kata: str,
        desain: SimpananDesain,
        ringkasan: SimpananRingkasan,
        edisi: int,
        peka_huruf: bool = False,
        bagian: str = "semua",
    ) -> dict:
        q = str(kata or "")
        if not q:
            return {"kata": "", "total": 0, "jumlah_item": 0, "hasil": [], "bisa_urung_ganti": self.ada_cadangan_ganti()}
        flags = 0 if peka_huruf else re.IGNORECASE
        pola = re.compile(re.escape(q), flags)
        label_bag = dict(BAGIAN_CARI_SEMUA)
        hasil: list[dict] = []
        total = 0
        for e in self._kumpul_entri_cari(desain, ringkasan, edisi, bagian=bagian):
            cnt, cup = _hitung_dan_cuplikan(e["teks"], pola)
            if cnt > 0:
                total += cnt
                hasil.append({
                    "id": e["id"],
                    "bagian": e["bagian"],
                    "bagian_label": label_bag.get(e["bagian"], e["bagian"]),
                    "lokasi": e["lokasi"],
                    "bahasa": e["bahasa"],
                    "jumlah": cnt,
                    "cuplikan": cup,
                })
        return {
            "kata": q,
            "total": total,
            "jumlah_item": len(hasil),
            "hasil": hasil,
            "bisa_urung_ganti": self.ada_cadangan_ganti(),
        }

    def ganti_global(
        self,
        cari: str,
        ganti: str,
        desain: SimpananDesain,
        ringkasan: SimpananRingkasan,
        edisi: int,
        peka_huruf: bool = False,
        bagian: str = "semua",
        pilih_id: list[str] | None = None,
    ) -> dict:
        q = str(cari or "")
        if not q:
            raise GalatNaskah("Teks yang ingin dicari tidak boleh kosong.")
        rep = str(ganti if ganti is not None else "")
        flags = 0 if peka_huruf else re.IGNORECASE
        pola = re.compile(re.escape(q), flags)
        filter_ids = set(pilih_id) if isinstance(pilih_id, list) else None

        kandidat: list[tuple[dict, str, int]] = []
        for e in self._kumpul_entri_cari(desain, ringkasan, edisi, bagian=bagian):
            if filter_ids is not None and e["id"] not in filter_ids:
                continue
            teks_baru, cnt = pola.subn(lambda _m: rep, e["teks"])
            if cnt > 0 and teks_baru != e["teks"]:
                kandidat.append((e, teks_baru, cnt))

        if not kandidat:
            return {"ok": True, "diganti": 0, "item_diubah": 0, "bisa_urung_ganti": self.ada_cadangan_ganti()}

        # Simpan cadangan atomik ketiga penyimpanan sebelum mengubah agar bisa diurungkan 1 klik
        cadangan = {
            "edisi": edisi,
            "naskah_ada": self.berkas.exists(),
            "naskah": self.berkas.read_text(encoding="utf-8") if self.berkas.exists() else None,
            "desain_ada": desain.berkas.exists(),
            "desain": desain.berkas.read_text(encoding="utf-8") if desain.berkas.exists() else None,
            "ringkasan_ada": ringkasan.berkas.exists(),
            "ringkasan": ringkasan.berkas.read_text(encoding="utf-8") if ringkasan.berkas.exists() else None,
        }
        _tulis_json_atomik(self.berkas_cadangan, cadangan)

        # Terapkan perubahan per penyimpanan
        rg_cur = ringkasan.ambil(edisi)
        rg_ubah = False
        pg_ubah: dict[str, str] = {}
        kt_ubah: dict[str, str] = {}
        tim_peran_baru: list[dict[str, str]] | None = None
        pen_cache: dict[str, dict] = {}
        dp_cache: list[str] | None = None
        lbl_ubah: dict[str, str] = {}
        bab_ubah: dict[int, dict[str, str]] = {}
        tab_ubah: dict[str, dict] = {}

        total_diganti = 0
        for e, teks_baru, cnt in kandidat:
            total_diganti += cnt
            parts = e["id"].split("|")
            jenis = parts[0]
            if jenis == "ringkasan":
                rg_cur[parts[1]] = teks_baru
                rg_ubah = True
            elif jenis == "pengantar":
                pg_ubah[parts[1]] = teks_baru
            elif jenis == "katalog":
                kt_ubah[parts[1]] = teks_baru
            elif jenis == "tim":
                if tim_peran_baru is None:
                    tim_peran_baru = [dict(x) for x in desain.baca(edisi)["tim"]["peran_aktif"]]
                idx = int(parts[1])
                if 0 <= idx < len(tim_peran_baru):
                    tim_peran_baru[idx][parts[2]] = teks_baru
            elif jenis == "penjelasan":
                kode, lang, idx_s = parts[1], parts[2], int(parts[3])
                if kode not in pen_cache:
                    pj = self.ambil_penjelasan(kode)
                    pen_cache[kode] = {"id": copy.deepcopy(pj["id"]), "en": copy.deepcopy(pj["en"])}
                if 0 <= idx_s < len(pen_cache[kode][lang]):
                    pen_cache[kode][lang][idx_s]["teks"] = teks_baru
            elif jenis == "daftar_pustaka":
                if dp_cache is None:
                    dp_cache = list(self.daftar_pustaka()["entri"])
                idx_d = int(parts[1])
                if 0 <= idx_d < len(dp_cache):
                    dp_cache[idx_d] = teks_baru
            elif jenis == "label":
                lbl_ubah[parts[1]] = teks_baru
            elif jenis == "bab":
                no_b = int(parts[1])
                bab_ubah.setdefault(no_b, {})[parts[2]] = teks_baru
            elif jenis == "tabel":
                tid, fld = parts[1], parts[2]
                tab_ubah.setdefault(tid, {})[fld] = teks_baru
            elif jenis == "kolom":
                tid, kk, fld = parts[1], parts[2], parts[3]
                tab_ubah.setdefault(tid, {}).setdefault("kolom", {}).setdefault(kk, {})[fld] = teks_baru

        if rg_ubah:
            ringkasan.simpan(
                edisi,
                rg_cur.get("id", ""),
                rg_cur.get("en", ""),
                periode_id=rg_cur.get("periode_id"),
                periode_en=rg_cur.get("periode_en"),
            )
        if pg_ubah:
            desain.simpan_teks("pengantar", pg_ubah, edisi=edisi)
        if kt_ubah:
            desain.simpan_teks("katalog", kt_ubah, edisi=edisi)
        if tim_peran_baru is not None:
            desain.simpan_teks("tim", {"peran_kustom": tim_peran_baru}, edisi=edisi)
        for kode, blok in pen_cache.items():
            self.simpan_penjelasan(kode, blok["id"], blok["en"])
        if dp_cache is not None:
            self.simpan_daftar_pustaka(dp_cache)
        if lbl_ubah:
            self.simpan_label(lbl_ubah)
        for no_b, bdata in bab_ubah.items():
            self.simpan_bab(no_b, bdata.get("judul_id"), bdata.get("judul_en"))
        for tid, tdata in tab_ubah.items():
            self.simpan_tabel_teks(tid, tdata)

        return {
            "ok": True,
            "diganti": total_diganti,
            "item_diubah": len(kandidat),
            "bisa_urung_ganti": True,
        }

    def urungkan_ganti_terakhir(self, desain: SimpananDesain, ringkasan: SimpananRingkasan) -> dict:
        if not self.berkas_cadangan.exists():
            raise GalatNaskah("Tidak ada penggantian global terakhir yang bisa diurungkan.")
        cad = json.loads(self.berkas_cadangan.read_text(encoding="utf-8"))

        def pulihkan(path: Path, ada: bool, isi: str | None) -> None:
            if ada and isi is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(path.suffix + ".tmp")
                tmp.write_text(isi, encoding="utf-8")
                os.replace(tmp, path)
            elif path.exists():
                path.unlink()

        pulihkan(self.berkas, bool(cad.get("naskah_ada")), cad.get("naskah"))
        pulihkan(desain.berkas, bool(cad.get("desain_ada")), cad.get("desain"))
        pulihkan(ringkasan.berkas, bool(cad.get("ringkasan_ada")), cad.get("ringkasan"))
        self.berkas_cadangan.unlink(missing_ok=True)
        return {"ok": True, "bisa_urung_ganti": False}
