"""Penyimpanan data multi-edisi, format angka BPS, dan perhitungan kolom otomatis."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import EDISI_BAWAAN
from .katalog import Katalog, Tabel, muat_katalog
from .lokasi import TEMPLATE_BAWAAN, ruang

NIHIL = "–"
_RE_RIBUAN_ID = re.compile(r"^\d{1,3}(\.\d{3})+$")


def format_bps(nilai: int | float | str | None, tipe: str = "int") -> str:
    """Format nilai sesuai kaidah tabel publikasi BPS (titik ribuan, em-dash untuk 0)."""
    if nilai is None or nilai == "":
        return ""
    if isinstance(nilai, str):
        s = nilai.strip()
        if s in ("", "..."):
            return s
        if s in ("-", "–", "—"):
            return NIHIL
        try:
            nilai = float(s.replace(",", "."))
        except ValueError:
            return s
    if tipe == "persen":
        v = float(nilai)
        if abs(v) < 1e-9:
            return NIHIL
        if abs(v - round(v)) < 1e-6:
            return f"{int(round(v)):,}".replace(",", ".")
        return f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    iv = int(round(float(nilai)))
    if iv == 0:
        return NIHIL
    return f"{iv:,}".replace(",", ".")


def parse_angka(teks: object, tipe: str = "int", bulatkan_float: bool = False) -> int | float | None:
    """Urai input angka dari editor atau Excel dengan validasi ketat untuk bilangan bulat."""
    if teks is None:
        return None
    if isinstance(teks, bool):
        return int(teks)
    if isinstance(teks, int):
        return teks if tipe == "int" else float(teks)
    if isinstance(teks, float):
        if tipe == "int":
            if bulatkan_float or abs(teks - round(teks)) < 1e-4:
                return int(round(teks))
            raise ValueError(f"Harus bilangan bulat, diterima: {teks}")
        return float(teks)
    s = str(teks).strip()
    if s == "":
        return None
    if s in ("-", "–", "—", "−"):
        return 0 if tipe == "int" else 0.0
    if tipe == "int":
        if _RE_RIBUAN_ID.match(s):
            return int(s.replace(".", ""))
        if re.fullmatch(r"-?\d+", s):
            return int(s)
        try:
            fv = float(s.replace(",", "."))
        except ValueError as exc:
            raise ValueError(f"Bukan angka yang valid: {teks!r}") from exc
        if bulatkan_float or abs(fv - round(fv)) < 1e-4:
            return int(round(fv))
        raise ValueError(f"Harus bilangan bulat, diterima: {teks!r}")
    s_norm = s.replace(".", "").replace(",", ".") if ("," in s and "." in s) else s.replace(",", ".")
    try:
        return float(s_norm)
    except ValueError as exc:
        raise ValueError(f"Bukan angka yang valid: {teks!r}") from exc


def _tulis_json_atomik(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _hitung_baris(tabel: Tabel, mentah: dict[str, int | float | None]) -> dict[str, int | float | None]:
    """Lengkapi kolom turunan (`hitung`) untuk satu baris kecamatan atau baris total."""
    hasil: dict[str, int | float | None] = {}
    for k in tabel.kolom:
        if not k.hitung:
            hasil[k.kunci] = mentah.get(k.kunci)
    for k in tabel.kolom:
        if not k.hitung:
            continue
        if k.hitung == "jumlah_baris":
            vals = [hasil[c.kunci] for c in tabel.kolom if not c.hitung and hasil.get(c.kunci) is not None]
            hasil[k.kunci] = sum(vals) if vals else None
        elif k.hitung == "jumlah_grup":
            vals = [
                hasil[c.kunci]
                for c in tabel.kolom
                if not c.hitung and c.grup_id == k.grup_id and hasil.get(c.kunci) is not None
            ]
            hasil[k.kunci] = sum(vals) if vals else None
        elif k.hitung.startswith("sum:"):
            kunci_sumber = [x.strip() for x in k.hitung[4:].split(",") if x.strip()]
            vals = [hasil.get(ks) for ks in kunci_sumber if hasil.get(ks) is not None]
            hasil[k.kunci] = sum(vals) if vals else None
        elif k.hitung in ("persen_cakupan", "persen_tidak", "persen_total"):
            berhasil = hasil.get("berhasil")
            tidak = hasil.get("tidak_berhasil")
            jml = hasil.get("jumlah")
            if jml is None and (berhasil is not None or tidak is not None):
                jml = (berhasil or 0) + (tidak or 0)
            if jml and jml > 0:
                if k.hitung == "persen_cakupan":
                    hasil[k.kunci] = round(((berhasil or 0) / jml) * 100.0, 2)
                elif k.hitung == "persen_tidak":
                    hasil[k.kunci] = round(((tidak or 0) / jml) * 100.0, 2)
                else:
                    hasil[k.kunci] = 100.0
            else:
                hasil[k.kunci] = None
    return hasil


class GudangData:
    """Pengelola penyimpanan data isian 62 tabel + Lampiran 1 per edisi tahun."""

    def __init__(self, dir_data: Path | None = None, katalog: Katalog | None = None):
        self.dir_data = Path(dir_data) if dir_data is not None else ruang()
        self.dir_data.mkdir(parents=True, exist_ok=True)
        self.katalog = katalog or muat_katalog()
        self._p_isian = self.dir_data / "isian.json"
        self._p_atur = self.dir_data / "pengaturan.json"
        self._acuan_2025: dict | None = None

    def _baca_json(self, path: Path) -> dict:
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _muat_acuan_2025(self) -> dict:
        if self._acuan_2025 is None:
            p = TEMPLATE_BAWAAN / "desain_bawaan.json"
            if p.exists():
                self._acuan_2025 = json.loads(p.read_text(encoding="utf-8")).get("acuan_2025", {})
            else:
                self._acuan_2025 = {}
        return self._acuan_2025

    def pengaturan(self) -> dict:
        d = self._baca_json(self._p_atur)
        d.setdefault("edisi_aktif", EDISI_BAWAAN)
        d.setdefault("kode_kab", self.katalog.wilayah_bawaan["kode_kab"])
        d.setdefault("wilayah_per_edisi", {})
        d.setdefault("impor_terakhir", {})
        return d

    def edisi_aktif(self) -> int:
        return int(self.pengaturan().get("edisi_aktif", EDISI_BAWAAN))

    def atur_edisi(self, edisi: int) -> int:
        ed = int(edisi)
        if ed < 2020 or ed > 2100:
            raise ValueError("Tahun edisi tidak valid.")
        p = self.pengaturan()
        p["edisi_aktif"] = ed
        _tulis_json_atomik(self._p_atur, p)
        return ed

    def daftar_edisi(self) -> list[int]:
        isian = self._baca_json(self._p_isian)
        kandidat = {2025, EDISI_BAWAAN, self.edisi_aktif()}
        for k in isian:
            if str(k).isdigit():
                kandidat.add(int(k))
        return sorted(kandidat)

    def wilayah(self, edisi: int) -> dict:
        p = self.pengaturan()
        w = p.get("wilayah_per_edisi", {}).get(str(edisi))
        if w and w.get("kecamatan"):
            return w
        return dict(self.katalog.wilayah_bawaan)

    def atur_wilayah(self, edisi: int, wilayah: dict) -> None:
        p = self.pengaturan()
        p.setdefault("wilayah_per_edisi", {})[str(edisi)] = wilayah
        _tulis_json_atomik(self._p_atur, p)

    def _isian_semua(self) -> dict:
        return self._baca_json(self._p_isian)

    def _mentah_edisi(self, edisi: int) -> dict:
        return self._isian_semua().get(str(edisi), {})

    def _ambil_blok_mentah(self, edisi: int, tabel_id: str) -> tuple[dict, str]:
        ed_map = self._mentah_edisi(edisi)
        entri = ed_map.get(tabel_id)
        if entri:
            return entri.get("baris", {}), entri.get("sumber", "manual")
        return {}, ""

    def _ambil_acuan_mentah(self, edisi: int, tabel_id: str) -> dict:
        tahun_lalu = edisi - 1
        baris_lalu, _ = self._ambil_blok_mentah(tahun_lalu, tabel_id)
        if baris_lalu:
            return baris_lalu
        if tahun_lalu == 2025:
            return self._muat_acuan_2025().get(tabel_id, {})
        return {}

    def simpan_tabel(
        self,
        edisi: int,
        tabel_id: str,
        baris: dict[str, dict[str, object]],
        sumber: str = "manual",
        bulatkan_float: bool = False,
    ) -> dict:
        if tabel_id not in self.katalog.tabel_per_id:
            raise KeyError(f"Tabel tidak dikenal: {tabel_id}")
        tabel = self.katalog.tabel_per_id[tabel_id]
        kol_isian = {k.kunci: k for k in tabel.kolom_isian}

        semua = self._isian_semua()
        ed_key = str(edisi)
        ed_map = semua.setdefault(ed_key, {})
        lama = ed_map.get(tabel_id, {}).get("baris", {})
        baru = {kc: dict(vals) for kc, vals in lama.items()}

        for kode_kec, peta_kol in baris.items():
            ck = str(kode_kec).strip()
            tujuan_kec = baru.setdefault(ck, {})
            for kk, val in peta_kol.items():
                if kk not in kol_isian:
                    continue
                tujuan_kec[kk] = parse_angka(val, kol_isian[kk].tipe, bulatkan_float=bulatkan_float)

        ed_map[tabel_id] = {"baris": baru, "sumber": sumber}
        _tulis_json_atomik(self._p_isian, semua)
        return self.ambil_tabel(edisi, tabel_id)

    def simpan_banyak(
        self,
        edisi: int,
        peta_tabel: dict[str, dict[str, dict[str, object]]],
        sumber: str,
        info_impor: dict | None = None,
        wilayah: dict | None = None,
        timpa_tabel: bool = True,
    ) -> None:
        semua = self._isian_semua()
        ed_map = semua.setdefault(str(edisi), {})
        for tid, baris in peta_tabel.items():
            if tid not in self.katalog.tabel_per_id:
                continue
            tabel = self.katalog.tabel_per_id[tid]
            kol_isian = {k.kunci: k for k in tabel.kolom_isian}
            bersih: dict[str, dict[str, int | float | None]] = {} if timpa_tabel else {
                kc: dict(v) for kc, v in ed_map.get(tid, {}).get("baris", {}).items()
            }
            for kode_kec, peta_kol in baris.items():
                ck = str(kode_kec).strip()
                tujuan = bersih.setdefault(ck, {})
                for kk, val in peta_kol.items():
                    if kk not in kol_isian:
                        continue
                    tujuan[kk] = parse_angka(val, kol_isian[kk].tipe, bulatkan_float=True)
            ed_map[tid] = {"baris": bersih, "sumber": sumber}
        _tulis_json_atomik(self._p_isian, semua)
        if wilayah is not None:
            self.atur_wilayah(edisi, wilayah)
        if info_impor is not None:
            p = self.pengaturan()
            p.setdefault("impor_terakhir", {})[str(edisi)] = info_impor
            _tulis_json_atomik(self._p_atur, p)

    def _susun_grid(self, tabel: Tabel, wilayah: dict, mentah: dict) -> tuple[dict, dict, dict, int]:
        nilai_per_kec: dict[str, dict[str, int | float | None]] = {}
        terformat_kec: dict[str, dict[str, str]] = {}
        kosong = 0
        for kec in wilayah["kecamatan"]:
            ck = kec["kode"]
            baris_m = mentah.get(ck, {})
            lengkap = _hitung_baris(tabel, baris_m)
            nilai_per_kec[ck] = lengkap
            terformat_kec[ck] = {k.kunci: format_bps(lengkap.get(k.kunci), k.tipe) for k in tabel.kolom}
            for k in tabel.kolom_isian:
                if lengkap.get(k.kunci) is None:
                    kosong += 1

        # Hitung baris total kabupaten
        total_mentah: dict[str, int | float | None] = {}
        for k in tabel.kolom_isian:
            vals = [nilai_per_kec[kc["kode"]].get(k.kunci) for kc in wilayah["kecamatan"]]
            terisi = [v for v in vals if v is not None]
            total_mentah[k.kunci] = sum(terisi) if terisi else None
        total = _hitung_baris(tabel, total_mentah)
        terformat_total = {k.kunci: format_bps(total.get(k.kunci), k.tipe) for k in tabel.kolom}
        terformat = {"kecamatan": terformat_kec, "total": terformat_total}
        # Kemudahan akses langsung terformat[kode_kec] juga disediakan
        for ck, fmt_row in terformat_kec.items():
            terformat[ck] = fmt_row
        return nilai_per_kec, total, terformat, kosong

    def ambil_tabel(self, edisi: int, tabel_id: str) -> dict:
        if tabel_id not in self.katalog.tabel_per_id:
            raise KeyError(f"Tabel tidak dikenal: {tabel_id}")
        tabel = self.katalog.tabel_per_id[tabel_id]
        wil = self.wilayah(edisi)
        mentah, sumber = self._ambil_blok_mentah(edisi, tabel_id)
        nilai, total, terformat, kosong = self._susun_grid(tabel, wil, mentah)

        acuan_mentah = self._ambil_acuan_mentah(edisi, tabel_id)
        acuan_nilai, acuan_total, acuan_fmt, _ = self._susun_grid(tabel, wil, acuan_mentah)
        total_sel_isian = len(wil["kecamatan"]) * len(tabel.kolom_isian)
        return {
            "id": tabel.id,
            "edisi": edisi,
            "sumber": sumber,
            "wilayah": wil,
            "kecamatan": wil["kecamatan"],
            "nilai": nilai,
            "total": total,
            "terformat": terformat,
            "acuan": {
                "tahun": edisi - 1,
                "nilai": acuan_nilai,
                "total": acuan_total,
                "terformat": acuan_fmt,
            },
            "kosong": kosong,
            "total_sel": total_sel_isian,
            "terisi": total_sel_isian - kosong,
        }

    def ringkasan_progres(self, edisi: int) -> dict:
        per_tabel: dict[str, dict] = {}
        per_bab: dict[int, dict] = {b.nomor: {"terisi": 0, "total": 0, "tabel_lengkap": 0, "jumlah_tabel": 0} for b in self.katalog.bab}
        per_bab[0] = {"terisi": 0, "total": 0, "tabel_lengkap": 0, "jumlah_tabel": 0}
        total_terisi = 0
        total_sel = 0
        tabel_kosong: list[str] = []
        for t in self.katalog.tabel:
            d = self.ambil_tabel(edisi, t.id)
            lengkap = d["kosong"] == 0 and d["total_sel"] > 0
            per_tabel[t.id] = {
                "terisi": d["terisi"],
                "total": d["total_sel"],
                "kosong": d["kosong"],
                "lengkap": lengkap,
                "sumber": d["sumber"],
            }
            pb = per_bab[t.bab]
            pb["terisi"] += d["terisi"]
            pb["total"] += d["total_sel"]
            pb["jumlah_tabel"] += 1
            if lengkap:
                pb["tabel_lengkap"] += 1
            if t.id != "lampiran_1":
                total_terisi += d["terisi"]
                total_sel += d["total_sel"]
                if not lengkap:
                    tabel_kosong.append(t.id)
        p = self.pengaturan()
        return {
            "edisi": edisi,
            "terisi": total_terisi,
            "total": total_sel,
            "persen": round((total_terisi / total_sel) * 100, 1) if total_sel else 0.0,
            "tabel_lengkap": 62 - len(tabel_kosong),
            "jumlah_tabel": 62,
            "tabel_kosong": tabel_kosong,
            "per_bab": per_bab,
            "per_tabel": per_tabel,
            "impor_terakhir": p.get("impor_terakhir", {}).get(str(edisi)),
        }
