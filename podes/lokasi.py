"""Resolusi jalur berkas untuk mode pengembangan vs aplikasi beku (PyInstaller)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BEKU = getattr(sys, "frozen", False)
MODUL = Path(__file__).resolve().parent

if BEKU:
    _MEI = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    AKAR = _MEI
    STATIC = _MEI / "podes" / "static"
    TEMPLATE_BAWAAN = _MEI / "template"
    _DATA_DEF = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Otomasi Podes"
    _HASIL_DEF = Path.home() / "Documents" / "Otomasi Podes"
else:
    AKAR = MODUL.parent
    STATIC = MODUL / "static"
    TEMPLATE_BAWAAN = AKAR / "template"
    _DATA_DEF = AKAR / "data"
    _HASIL_DEF = AKAR / "hasil"

DATA = Path(os.environ.get("PODES_DATA", str(_DATA_DEF)))
HASIL = Path(os.environ.get("PODES_HASIL", str(_HASIL_DEF)))


def _berkas_mode(dir_data: Path | None = None) -> Path:
    return (dir_data or DATA) / "mode.json"


def latihan_aktif(dir_data: Path | None = None) -> bool:
    p = _berkas_mode(dir_data)
    if not p.exists():
        return False
    try:
        return bool(json.loads(p.read_text(encoding="utf-8")).get("latihan", False))
    except Exception:
        return False


def atur_latihan(aktif: bool, dir_data: Path | None = None) -> bool:
    dasar = dir_data or DATA
    dasar.mkdir(parents=True, exist_ok=True)
    p = _berkas_mode(dasar)
    p.write_text(json.dumps({"latihan": bool(aktif)}, ensure_ascii=False, indent=2), encoding="utf-8")
    return bool(aktif)


def ruang(dir_data: Path | None = None, latihan: bool | None = None) -> Path:
    dasar = dir_data or DATA
    aktif = latihan_aktif(dasar) if latihan is None else latihan
    tujuan = (dasar / "latihan") if aktif else dasar
    tujuan.mkdir(parents=True, exist_ok=True)
    return tujuan


def folder_hasil(edisi: int | None = None, dir_hasil: Path | None = None, latihan: bool | None = None) -> Path:
    dasar = dir_hasil or HASIL
    aktif = latihan_aktif() if latihan is None else latihan
    akar = (dasar / "Latihan") if aktif else dasar
    tujuan = (akar / str(edisi)) if edisi is not None else akar
    tujuan.mkdir(parents=True, exist_ok=True)
    return tujuan
