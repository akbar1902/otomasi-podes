"""Manajemen palet 5 peran warna tema publikasi Podes (PDF & IDML)."""
from __future__ import annotations

import colorsys
import json
import os
import re
from pathlib import Path

PERAN: tuple[str, ...] = ("aksen", "header", "sub_total", "belang1", "belang2")

LABEL_PERAN: dict[str, tuple[str, str]] = {
    "aksen": ("Aksen & pil halaman", "Header, footer, pil nomor halaman, hiasan sudut, judul seksi"),
    "header": ("Kepala tabel", "Latar baris judul kolom tabel"),
    "sub_total": ("Nomor kolom & total", "Baris (1)..(n) dan baris total Kabupaten"),
    "belang1": ("Baris belang 1", "Warna baris kecamatan ganjil"),
    "belang2": ("Baris belang 2", "Warna baris kecamatan genap"),
}

PALET_BAWAAN: dict[str, str] = {
    "aksen": "#F89039",
    "header": "#FBAF25",
    "sub_total": "#FECD64",
    "belang1": "#FFEFBC",
    "belang2": "#FFFBEF",
}

PRESET_WARNA: list[dict[str, str]] = [
    {"nama": "Oranye Podes (Bawaan)", "utama": "#F89039"},
    {"nama": "Biru BPS", "utama": "#0066A4"},
    {"nama": "Toska Laut Belitung", "utama": "#00687A"},
    {"nama": "Hijau Desa", "utama": "#2E7D32"},
    {"nama": "Merah Marun", "utama": "#9A1B1B"},
    {"nama": "Ungu Nila", "utama": "#4A3F8F"},
    {"nama": "Cokelat Lada", "utama": "#8B5A2B"},
    {"nama": "Biru Langit", "utama": "#1976D2"},
]

_RE_HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")


def norm_hex(kode: str) -> str:
    s = (kode or "").strip()
    if not _RE_HEX.match(s):
        raise ValueError(f"Kode warna hex tidak valid: {kode!r}")
    return ("#" + s.lstrip("#")).upper()


def hex_ke_rgb(kode: str) -> tuple[float, float, float]:
    h = norm_hex(kode).lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def hex_ke_rgb255(kode: str) -> tuple[int, int, int]:
    h = norm_hex(kode).lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def rgb_ke_hex(r: float, g: float, b: float) -> str:
    c = lambda v: max(0, min(255, int(round(v * 255))))
    return f"#{c(r):02X}{c(g):02X}{c(b):02X}"


def rgb_ke_cmyk(r: float, g: float, b: float) -> tuple[int, int, int, int]:
    k = 1.0 - max(r, g, b)
    if k >= 0.9999:
        return (0, 0, 0, 100)
    c = (1.0 - r - k) / (1.0 - k)
    m = (1.0 - g - k) / (1.0 - k)
    y = (1.0 - b - k) / (1.0 - k)
    return (int(round(c * 100)), int(round(m * 100)), int(round(y * 100)), int(round(k * 100)))


def _campur_putih(rgb: tuple[float, float, float], faktor: float) -> str:
    """Campur warna dengan putih (faktor=0 warna asli, faktor=1 putih murni)."""
    r, g, b = rgb
    return rgb_ke_hex(r + (1.0 - r) * faktor, g + (1.0 - g) * faktor, b + (1.0 - b) * faktor)


def turunkan(hex_utama: str) -> dict[str, str]:
    """Turunkan 5 peran warna selaras dari satu warna aksen utama."""
    aksen = norm_hex(hex_utama)
    if aksen == PALET_BAWAAN["aksen"]:
        return dict(PALET_BAWAAN)
    r, g, b = hex_ke_rgb(aksen)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    # Header sedikit lebih terang/hangat bila aksen gelap, agar teks gelap tetap terbaca jelas
    h_hdr = h
    l_hdr = max(0.54, min(0.68, l + 0.08))
    s_hdr = min(0.92, max(0.45, s))
    rgb_hdr = colorsys.hls_to_rgb(h_hdr, l_hdr, s_hdr)
    return {
        "aksen": aksen,
        "header": rgb_ke_hex(*rgb_hdr),
        "sub_total": _campur_putih(rgb_hdr, 0.34),
        "belang1": _campur_putih(rgb_hdr, 0.76),
        "belang2": _campur_putih(rgb_hdr, 0.93),
    }


def warna_teks_kontras(hex_bg: str) -> tuple[float, float, float]:
    """Kembalikan warna teks gelap (#231F20) atau putih agar kontras terjaga di latar tabel."""
    r, g, b = hex_ke_rgb(hex_bg)
    luminans = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (0.137, 0.122, 0.125) if luminans >= 0.50 else (1.0, 1.0, 1.0)


class SimpananWarna:
    def __init__(self, dir_data: Path):
        self.dir_data = Path(dir_data)
        self.berkas = self.dir_data / "warna.json"

    def baca(self) -> dict[str, str]:
        if not self.berkas.exists():
            return dict(PALET_BAWAAN)
        try:
            raw = json.loads(self.berkas.read_text(encoding="utf-8"))
            hasil = dict(PALET_BAWAAN)
            for p in PERAN:
                if p in raw:
                    hasil[p] = norm_hex(raw[p])
            return hasil
        except Exception:
            return dict(PALET_BAWAAN)

    def simpan(self, palet: dict[str, str]) -> dict[str, str]:
        bersih = dict(self.baca())
        for p in PERAN:
            if p in palet:
                bersih[p] = norm_hex(palet[p])
        self.dir_data.mkdir(parents=True, exist_ok=True)
        tmp = self.berkas.with_suffix(".tmp")
        tmp.write_text(json.dumps(bersih, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.berkas)
        return bersih

    def kembalikan(self) -> dict[str, str]:
        if self.berkas.exists():
            self.berkas.unlink()
        return dict(PALET_BAWAAN)
