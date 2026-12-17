"""Pemuat katalog tabel deklaratif dari template/katalog_podes.json."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .lokasi import TEMPLATE_BAWAAN


@dataclass(frozen=True)
class Kolom:
    kunci: str
    nomor: int
    label_id: str
    label_en: str
    grup_id: str = ""
    grup_en: str = ""
    lebar: float = 1.0
    tipe: str = "int"
    alias_spss: tuple[str, ...] = ()
    hitung: str = ""  # "", "jumlah_baris", "jumlah_grup", "persen_cakupan", "persen_tidak", "persen_total"


@dataclass(frozen=True)
class PanelTabel:
    index: int
    lanjutan: bool
    kolom_kunci: tuple[str, ...]
    lebar_kolom_kec: float = 96.4
    story_idml: str = ""


@dataclass(frozen=True)
class Tabel:
    id: str
    bab: int  # 1..11, 0 for lampiran
    judul_id: str
    judul_en: str
    kolom: tuple[Kolom, ...]
    panel: tuple[PanelTabel, ...]
    baris_total: bool = True
    catatan_id: str = ""
    catatan_en: str = ""
    khusus_desa: bool = False
    tahun_offset: int = 0  # e.g. -1 for Tabel 6.4 (Peraturan Desa Tahun E-1)

    @property
    def kolom_per_kunci(self) -> dict[str, Kolom]:
        return {k.kunci: k for k in self.kolom}

    @property
    def kolom_isian(self) -> tuple[Kolom, ...]:
        return tuple(k for k in self.kolom if not k.hitung)


@dataclass(frozen=True)
class Bab:
    nomor: int
    judul_id: str
    judul_en: str
    slot_pembatas: str


@dataclass(frozen=True)
class Katalog:
    wilayah_bawaan: dict
    bab: tuple[Bab, ...]
    tabel: tuple[Tabel, ...]
    tabel_per_id: dict[str, Tabel] = field(default_factory=dict)
    bab_per_nomor: dict[int, Bab] = field(default_factory=dict)

    def tabel_bab(self, nomor_bab: int) -> list[Tabel]:
        return [t for t in self.tabel if t.bab == nomor_bab]

    def tabel_utama(self) -> list[Tabel]:
        return [t for t in self.tabel if t.id != "lampiran_1"]


_CACHE_KATALOG: dict[Path, Katalog] = {}


def muat_katalog(path: Path | None = None, segarkan: bool = False) -> Katalog:
    p = (path or (TEMPLATE_BAWAAN / "katalog_podes.json")).resolve()
    if not segarkan and p in _CACHE_KATALOG:
        return _CACHE_KATALOG[p]
    mentah = json.loads(p.read_text(encoding="utf-8"))
    daftar_bab = tuple(
        Bab(
            nomor=int(b["nomor"]),
            judul_id=b["judul_id"],
            judul_en=b["judul_en"],
            slot_pembatas=b["slot_pembatas"],
        )
        for b in mentah["bab"]
    )
    daftar_tabel: list[Tabel] = []
    for t in mentah["tabel"]:
        kols = tuple(
            Kolom(
                kunci=k["kunci"],
                nomor=int(k["nomor"]),
                label_id=k["label_id"],
                label_en=k.get("label_en", ""),
                grup_id=k.get("grup_id", ""),
                grup_en=k.get("grup_en", ""),
                lebar=float(k.get("lebar", 60.0)),
                tipe=k.get("tipe", "int"),
                alias_spss=tuple(k.get("alias_spss", ())),
                hitung=k.get("hitung", ""),
            )
            for k in t["kolom"]
        )
        panels = tuple(
            PanelTabel(
                index=int(pn["index"]),
                lanjutan=bool(pn.get("lanjutan", False)),
                kolom_kunci=tuple(pn["kolom_kunci"]),
                lebar_kolom_kec=float(pn.get("lebar_kolom_kec", 96.4)),
                story_idml=pn.get("story_idml", ""),
            )
            for pn in t["panel"]
        )
        daftar_tabel.append(
            Tabel(
                id=str(t["id"]),
                bab=int(t["bab"]),
                judul_id=t["judul_id"],
                judul_en=t["judul_en"],
                kolom=kols,
                panel=panels,
                baris_total=bool(t.get("baris_total", True)),
                catatan_id=t.get("catatan_id", ""),
                catatan_en=t.get("catatan_en", ""),
                khusus_desa=bool(t.get("khusus_desa", False)),
                tahun_offset=int(t.get("tahun_offset", 0)),
            )
        )
    kat = Katalog(
        wilayah_bawaan=mentah["wilayah_bawaan"],
        bab=daftar_bab,
        tabel=tuple(daftar_tabel),
        tabel_per_id={t.id: t for t in daftar_tabel},
        bab_per_nomor={b.nomor: b for b in daftar_bab},
    )
    _CACHE_KATALOG[p] = kat
    return kat
