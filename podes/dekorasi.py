"""Mesin 12 tema dekorasi pinggir publikasi Podes (2 resmi BPS + 10 kurasi editorial) yang otomatis mengikuti Warna Tema."""
from __future__ import annotations

import colorsys
import io
import math

import pymupdf as fitz
from PIL import Image, ImageOps

from .lokasi import TEMPLATE_BAWAAN
from .warna import PALET_BAWAAN, hex_ke_rgb, warna_teks_kontras

LEBAR_B5 = 498.898
TINGGI_B5 = 708.661

ABU_NETRAL = (0.925, 0.933, 0.945)  # #ECEEF1
ABU_GARIS = (0.831, 0.843, 0.863)   # #D4D7DC
ABU_MUDA = (0.886, 0.898, 0.918)    # #E2E5EA
PUTIH = (1.0, 1.0, 1.0)
HITAM = (0.137, 0.122, 0.125)

# Daftar 12 tema dekorasi pinggir bawaan (2 Resmi BPS + 10 kurasi editorial yang disetujui)
TEMA_DEKORASI: tuple[dict[str, str], ...] = (
    {
        "id": "bps_2026",
        "nama": "Resmi BPS 2026",
        "sub": "Siluet Desa & Pita Miring",
        "kategori": "Resmi BPS",
        "gaya_nomor": "lingkaran",
    },
    {
        "id": "bps_2025",
        "nama": "Resmi BPS 2025",
        "sub": "Kapsul Sudut & Pil Halaman",
        "kategori": "Resmi BPS",
        "gaya_nomor": "pil",
    },
    {
        "id": "topografi_kontur",
        "nama": "Topografi & Garis Kontur",
        "sub": "Garis Kontur & Koordinat Mikro",
        "kategori": "Geospasial",
        "gaya_nomor": "lingkaran",
    },
    {
        "id": "pesisir_belitung",
        "nama": "Pesisir & Mercusuar Belitung",
        "sub": "Granit, Mercusuar & Perahu Layar",
        "kategori": "Khas Daerah",
        "gaya_nomor": "lingkaran",
    },
    {
        "id": "terasering_desa",
        "nama": "Terasering & Lanskap Desa",
        "sub": "Bukit Sawah & Rumah Desa Minimalis",
        "kategori": "Potensi Desa",
        "gaya_nomor": "lingkaran",
    },
    {
        "id": "swiss_presisi",
        "nama": "Swiss Editorial",
        "sub": "Garis Rambut & Blok Presisi",
        "kategori": "Minimalis",
        "gaya_nomor": "garis",
    },
    {
        "id": "pita_kinetik",
        "nama": "Pita Diagonal Kinetik",
        "sub": "Potongan Sejajar 55° Tiga Nada",
        "kategori": "Modern",
        "gaya_nomor": "kapsul",
    },
    {
        "id": "matriks_halftone",
        "nama": "Matriks Data & Halftone",
        "sub": "Gradien Titik Presisi Statistik",
        "kategori": "Statistik",
        "gaya_nomor": "lingkaran",
    },
    {
        "id": "mega_mendung",
        "nama": "Mega Mendung Halus",
        "sub": "Lengkung Awan Bertingkat 3 Nada",
        "kategori": "Nusantara",
        "gaya_nomor": "lingkaran",
    },
    {
        "id": "filigri_songket",
        "nama": "Filigri Songket Halus",
        "sub": "Garis Tenun Emas Presisi",
        "kategori": "Nusantara",
        "gaya_nomor": "kotak_bulat",
    },
    {
        "id": "kurva_organik",
        "nama": "Kurva Organik Transparan",
        "sub": "Lapisan Pita Lengkung Lembut",
        "kategori": "Modern",
        "gaya_nomor": "lingkaran",
    },
    {
        "id": "arsitektur_sudut",
        "nama": "Bingkai Sudut Arsitektur",
        "sub": "Siku Bertingkat & Garis Ganda",
        "kategori": "Formal",
        "gaya_nomor": "bingkai",
    },
)

TEMA_DEKORASI_MAP: dict[str, dict[str, str]] = {t["id"]: t for t in TEMA_DEKORASI}
TEMA_BAWAAN = "bps_2026"

# Dimensi kanvas logis (pt) untuk setiap slot vektor
UKURAN_SLOT: dict[str, tuple[float, float]] = {
    "dekor_header": (LEBAR_B5, 34.0),
    "dekor_footer": (110.0, 26.0),
    "dekor_katalog": (LEBAR_B5, 168.0),
    "dekor_tim": (LEBAR_B5, 195.0),
    "dekor_pengantar": (64.0, 461.1),
}

_CACHE_SLOT: dict[tuple[str, str, tuple[str, ...], bool, float], bytes] = {}
_CACHE_RASTER: dict[tuple[str, str, bool, bool], bytes] = {}
_CACHE_MINI: dict[tuple[str, tuple[str, ...], int], bytes] = {}


def normalisasi_tema(tema_id: str | None) -> str:
    tid = (tema_id or "").strip().lower()
    return tid if tid in TEMA_DEKORASI_MAP else TEMA_BAWAAN


def info_tema(tema_id: str | None) -> dict[str, str]:
    return TEMA_DEKORASI_MAP[normalisasi_tema(tema_id)]


def _gelapkan(rgb: tuple[float, float, float], faktor: float = 0.72) -> tuple[float, float, float]:
    return (max(0.0, rgb[0] * faktor), max(0.0, rgb[1] * faktor), max(0.0, rgb[2] * faktor))


def _terangkan(rgb: tuple[float, float, float], faktor: float = 0.84) -> tuple[float, float, float]:
    return (
        min(1.0, rgb[0] + (1.0 - rgb[0]) * faktor),
        min(1.0, rgb[1] + (1.0 - rgb[1]) * faktor),
        min(1.0, rgb[2] + (1.0 - rgb[2]) * faktor),
    )


def _palet_kunci(palet_hex: dict[str, str] | None) -> tuple[str, ...]:
    p = {**PALET_BAWAAN, **(palet_hex or {})}
    return tuple(str(p[k]).upper() for k in ("aksen", "header", "sub_total", "belang1", "belang2"))


def _palet_rgb(palet_hex: dict[str, str] | None) -> dict[str, tuple[float, float, float]]:
    p = {**PALET_BAWAAN, **(palet_hex or {})}
    aksen = hex_ke_rgb(p["aksen"])
    hdr = hex_ke_rgb(p["header"])
    sub = hex_ke_rgb(p["sub_total"])
    b1 = hex_ke_rgb(p["belang1"])
    b2 = hex_ke_rgb(p["belang2"])
    soft = hex_ke_rgb("#FFE4C8") if p["aksen"].upper() == "#F89039" else _terangkan(aksen, 0.84)
    return {
        "aksen": aksen,
        "gelap": _gelapkan(aksen, 0.72),
        "header": hdr,
        "sub_total": sub,
        "belang1": b1,
        "belang2": b2,
        "soft": soft,
    }


def warnai_ornamen_raster(
    nama_berkas: str,
    hex_aksen: str,
    flip_x: bool = False,
    rot180: bool = False,
) -> bytes | None:
    """Muat PNG ornamen raster resmi BPS dan sesuaikan rona/kecerahan sesuai Warna Tema (abu-abu netral tetap utuh)."""
    hx = (hex_aksen or PALET_BAWAAN["aksen"]).upper()
    kunci = (nama_berkas, hx, flip_x, rot180)
    if kunci in _CACHE_RASTER:
        return _CACHE_RASTER[kunci]
    p = TEMPLATE_BAWAAN / "aset_bawaan" / nama_berkas
    if not p.exists():
        return None
    try:
        if hx == "#F89039" and not flip_x and not rot180:
            raw = p.read_bytes()
            _CACHE_RASTER[kunci] = raw
            return raw
        with Image.open(p) as src:
            im = src.convert("RGBA")
        if hx != "#F89039":
            tr, tg, tb = hex_ke_rgb(hx)
            h_target, s_target, v_target = colorsys.rgb_to_hsv(tr, tg, tb)
            h_ref, s_ref, v_ref = colorsys.rgb_to_hsv(0.973, 0.565, 0.224)
            dh_byte = int(round((h_target - h_ref) * 255.0)) % 256
            skala_s = (s_target / max(s_ref, 0.01)) if s_target < 0.95 else 1.0
            skala_v = 0.18 + 0.82 * (v_target / max(v_ref, 0.01))
            _, _, _, a_ch = im.split()
            h_ch, s_ch, v_ch = im.convert("RGB").convert("HSV").split()
            h_new = h_ch.point(lambda x: (x + dh_byte) & 255)
            s_new = s_ch.point(lambda x: min(255, max(0, int(round(x * skala_s)))))
            v_new = v_ch.point(lambda x: min(255, max(0, int(round(x * skala_v)))))
            mask = s_ch.point(lambda x: 255 if x >= 31 else 0)
            h_fin = Image.composite(h_new, h_ch, mask)
            s_fin = Image.composite(s_new, s_ch, mask)
            v_fin = Image.composite(v_new, v_ch, mask)
            r1, g1, b1 = Image.merge("HSV", (h_fin, s_fin, v_fin)).convert("RGB").split()
            im = Image.merge("RGBA", (r1, g1, b1, a_ch))
        if flip_x:
            im = ImageOps.mirror(im)
        if rot180:
            im = im.rotate(180)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        raw = buf.getvalue()
        _CACHE_RASTER[kunci] = raw
        return raw
    except Exception:
        return None


# ----------------------------------------------------------------------
# HELPER KOORDINAT & PRIMITIF KURVA
# ----------------------------------------------------------------------
def _tr(pt: tuple[float, float], ox: float, oy: float) -> tuple[float, float]:
    return (pt[0] - ox, pt[1] - oy)


def _trs(pts: list[tuple[float, float]], ox: float, oy: float) -> list[tuple[float, float]]:
    return [(x - ox, y - oy) for x, y in pts]


def _quad_ke_cubic(
    p0: tuple[float, float],
    q: tuple[float, float],
    p1: tuple[float, float],
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    c1 = (p0[0] + (2.0 / 3.0) * (q[0] - p0[0]), p0[1] + (2.0 / 3.0) * (q[1] - p0[1]))
    c2 = (p1[0] + (2.0 / 3.0) * (q[0] - p1[0]), p1[1] + (2.0 / 3.0) * (q[1] - p1[1]))
    return (c1, c2, p1)


def _jalur(
    sh: fitz.Shape,
    segmen: list[tuple],
    ox: float = 0.0,
    oy: float = 0.0,
    fill: tuple[float, float, float] | None = None,
    color: tuple[float, float, float] | None = None,
    width: float = 1.0,
    fill_opacity: float = 1.0,
    stroke_opacity: float = 1.0,
    close: bool = False,
) -> None:
    """Gambar jalur komposit ('m', pt), ('l', pt), ('c', c1, c2, p3), ('q', q, p1)."""
    cur = (0.0, 0.0)
    for seg in segmen:
        op = seg[0]
        if op == "m":
            cur = _tr(seg[1], ox, oy)
        elif op == "l":
            nxt = _tr(seg[1], ox, oy)
            sh.draw_line(cur, nxt)
            cur = nxt
        elif op == "c":
            c1, c2, p3 = _tr(seg[1], ox, oy), _tr(seg[2], ox, oy), _tr(seg[3], ox, oy)
            sh.draw_bezier(cur, c1, c2, p3)
            cur = p3
        elif op == "q":
            q, p1 = _tr(seg[1], ox, oy), _tr(seg[2], ox, oy)
            c1, c2, p3 = _quad_ke_cubic(cur, q, p1)
            sh.draw_bezier(cur, c1, c2, p3)
            cur = p3
    sh.finish(
        color=color,
        fill=fill,
        width=width,
        fill_opacity=fill_opacity,
        stroke_opacity=stroke_opacity,
        closePath=close,
    )


def _ketupat(cx: float, cy: float, rx: float, ry: float) -> list[tuple[float, float]]:
    return [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]


# ----------------------------------------------------------------------
# 1. RESMI BPS 2025 (cadangan/pratinjau)
# ----------------------------------------------------------------------
def _lukis_bps_2025_slot(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = page.rect.width, page.rect.height
    sh = page.new_shape()
    aks, hdr = pal["aksen"], pal["header"]
    if slot == "dekor_header":
        for x1, y1, x2, y2, wg, col in (
            (w - 58, 22, w + 8, -14, 12.0, aks),
            (w - 92, 30, w - 12, -16, 10.5, hdr),
            (w - 42, 32, w + 10, 2, 7.0, aks),
        ):
            sh.draw_line((x1, y1), (x2, y2))
            sh.finish(color=col, width=wg, lineCap=1)
        sh.draw_circle((w - 72, 26), 3.4)
        sh.finish(color=None, fill=aks)
    elif slot == "dekor_footer":
        sh.draw_rect(fitz.Rect(w - 52, 2, w, 24))
        sh.finish(color=None, fill=aks)
        sh.draw_circle((w - 52, 13), 11.0)
        sh.finish(color=None, fill=aks)
        sh.draw_line((10, 13), (w - 72, 13))
        sh.finish(color=hdr, width=1.6, lineCap=1)
    elif slot == "dekor_pengantar":
        sh.draw_rect(fitz.Rect(0, 0, 44.4, h))
        sh.finish(color=None, fill=hdr)
    else:
        for dx, dy, wg, col in ((10, 40, 22, aks), (46, 68, 19, hdr), (92, 54, 14, aks), (26, 98, 12, hdr)):
            sh.draw_line((w - dx - 120, dy + 80), (w - dx + 20, dy - 60))
            sh.finish(color=col, width=wg, lineCap=1)
        sh.draw_circle((w - 115, 118), 6.5)
        sh.finish(color=None, fill=aks)
    sh.commit()


# ----------------------------------------------------------------------
# 2. TOPOGRAFI & GARIS KONTUR
# ----------------------------------------------------------------------
def _lukis_topografi_kontur(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, sub, soft = pal["aksen"], pal["sub_total"], pal["soft"]

    if slot == "dekor_header":
        sh.draw_rect(fitz.Rect(0, 0, w, 10))
        sh.finish(color=None, fill=ABU_NETRAL)
        sh.draw_polyline([(210, 0), (w, 0), (w, 12), (196, 12)])
        sh.finish(color=None, fill=aks, closePath=True)
        _jalur(sh, [("m", (240, 12)), ("c", (300, 26), (360, 6), (425, 22)), ("c", (455, 29), (480, 18), (w, 14))], color=aks, width=0.9, stroke_opacity=0.45)
        _jalur(sh, [("m", (285, 12)), ("c", (345, 30), (398, 10), (452, 26)), ("c", (474, 32), (488, 24), (w, 21))], color=aks, width=0.7, stroke_opacity=0.28)
        _jalur(sh, [("m", (335, 12)), ("c", (382, 28), (430, 15), (470, 30)), ("c", (482, 34), (492, 31), (w, 29))], color=aks, width=0.6, stroke_opacity=0.18)
        sh.draw_line((226, 22), (232, 22))
        sh.draw_line((229, 19), (229, 25))
        sh.finish(color=aks, width=0.8, stroke_opacity=0.65)
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        _jalur(
            sh,
            [("m", (339.1, 686)), ("c", (362, 668), (388, 682), (414, 668)), ("c", (428, 661), (440, 664), (449, 671)), ("l", (449, 686))],
            ox=ox, oy=oy, fill=soft, close=True,
        )
        _jalur(
            sh,
            [("m", (350, 686)), ("c", (374, 672), (396, 682), (422, 670)), ("c", (432, 665), (441, 668), (449, 674))],
            ox=ox, oy=oy, color=aks, width=1.0, stroke_opacity=0.75,
        )
        _jalur(
            sh,
            [("m", (368, 686)), ("c", (390, 676), (410, 682), (430, 674)), ("c", (438, 671), (444, 673), (449, 678))],
            ox=ox, oy=oy, color=aks, width=0.85, stroke_opacity=0.48,
        )
        _jalur(
            sh,
            [("m", (388, 686)), ("c", (406, 680), (422, 684), (438, 679))],
            ox=ox, oy=oy, color=aks, width=0.7, stroke_opacity=0.30,
        )
        sh.draw_line(_tr((341, 676), ox, oy), _tr((354, 676), ox, oy))
        sh.finish(color=aks, width=0.7, stroke_opacity=0.5)
        sh.draw_circle(_tr((341.5, 676), ox, oy), 1.8)
        sh.finish(color=None, fill=aks)
    elif slot == "dekor_katalog":
        _jalur(
            sh,
            [("m", (120, 0)), ("l", (w, 0)), ("l", (w, 166)), ("c", (435, 148), (390, 118), (320, 128)), ("c", (248, 138), (196, 84), (120, 0))],
            fill=soft, fill_opacity=0.85, close=True,
        )
        _jalur(
            sh,
            [("m", (210, 0)), ("l", (w, 0)), ("l", (w, 132)), ("c", (448, 114), (408, 88), (350, 96)), ("c", (292, 104), (258, 54), (210, 0))],
            fill=sub, fill_opacity=0.55, close=True,
        )
        _jalur(
            sh,
            [("m", (312, 0)), ("l", (w, 0)), ("l", (w, 90)), ("c", (464, 72), (426, 54), (382, 60)), ("c", (345, 65), (332, 30), (312, 0))],
            fill=aks, fill_opacity=0.92, close=True,
        )
        _jalur(sh, [("m", (150, 22)), ("c", (228, 104), (282, 142), (355, 132)), ("c", (412, 122), (452, 144), (w, 160))], color=aks, width=1.1, stroke_opacity=0.55)
        _jalur(sh, [("m", (185, 10)), ("c", (252, 86), (302, 118), (368, 108)), ("c", (420, 100), (458, 122), (w, 140))], color=aks, width=0.9, stroke_opacity=0.42)
        _jalur(sh, [("m", (236, 4)), ("c", (288, 66), (332, 92), (386, 84)), ("c", (430, 78), (464, 98), (w, 114))], color=PUTIH, width=1.0, stroke_opacity=0.7)
        _jalur(sh, [("m", (294, 0)), ("c", (334, 46), (368, 64), (410, 58)), ("c", (446, 53), (472, 68), (w, 80))], color=PUTIH, width=0.9, stroke_opacity=0.6)
        sh.draw_line((168, 114), (178, 114))
        sh.draw_line((173, 109), (173, 119))
        sh.draw_line((286, 150), (294, 150))
        sh.draw_line((290, 146), (290, 154))
        sh.finish(color=aks, width=1.0, stroke_opacity=0.65)
    elif slot == "dekor_tim":
        oy = h - 195.0
        _jalur(sh, [("m", (0, h)), ("l", (0, 564)), ("c", (78, 540), (144, 586), (226, 562)), ("c", (308, 538), (386, 580), (w, 536)), ("l", (w, h))], oy=oy, fill=soft, fill_opacity=0.9, close=True)
        _jalur(sh, [("m", (0, h)), ("l", (0, 604)), ("c", (92, 580), (164, 622), (252, 598)), ("c", (340, 574), (410, 612), (w, 576)), ("l", (w, h))], oy=oy, fill=sub, fill_opacity=0.62, close=True)
        _jalur(sh, [("m", (0, h)), ("l", (0, 644)), ("c", (104, 624), (186, 658), (278, 636)), ("c", (366, 614), (432, 644), (w, 618)), ("l", (w, h))], oy=oy, fill=aks, close=True)
        _jalur(sh, [("m", (0, 582)), ("c", (82, 558), (152, 604), (236, 580)), ("c", (318, 556), (394, 596), (w, 554))], oy=oy, color=aks, width=1.0, stroke_opacity=0.5)
        _jalur(sh, [("m", (0, 624)), ("c", (96, 600), (172, 640), (264, 616)), ("c", (352, 594), (420, 628), (w, 596))], oy=oy, color=aks, width=0.9, stroke_opacity=0.4)
        _jalur(sh, [("m", (0, 664)), ("c", (108, 644), (192, 676), (286, 654)), ("c", (374, 634), (438, 662), (w, 638))], oy=oy, color=PUTIH, width=1.0, stroke_opacity=0.55)
        _jalur(sh, [("m", (0, 686)), ("c", (118, 668), (206, 696), (300, 676)), ("c", (384, 658), (446, 682), (w, 662))], oy=oy, color=PUTIH, width=0.8, stroke_opacity=0.38)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 14, 461.1))
        sh.finish(color=None, fill=aks)
        _jalur(sh, [("m", (14, 0)), ("l", (50, 0)), ("c", (34, 62), (56, 120), (34, 185)), ("c", (16, 238), (42, 275), (14, 320))], fill=soft, close=True)
        _jalur(sh, [("m", (14, 0)), ("l", (34, 0)), ("c", (22, 55), (40, 108), (24, 168)), ("c", (14, 205), (26, 240), (14, 274))], fill=sub, fill_opacity=0.65, close=True)
        _jalur(sh, [("m", (40, 0)), ("c", (26, 64), (48, 122), (26, 188)), ("c", (12, 230), (32, 265), (14, 306))], color=aks, width=0.95, stroke_opacity=0.55)
        _jalur(sh, [("m", (27, 0)), ("c", (16, 58), (34, 112), (18, 174))], color=aks, width=0.8, stroke_opacity=0.4)
    sh.commit()


# ----------------------------------------------------------------------
# 3. PESISIR & MERCUSUAR BELITUNG
# ----------------------------------------------------------------------
def _lukis_pesisir_belitung(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, hdr, sub, soft, glp = pal["aksen"], pal["header"], pal["sub_total"], pal["soft"], pal["gelap"]

    if slot == "dekor_header":
        _jalur(sh, [("m", (0, 0)), ("l", (215, 0)), ("c", (205, 7), (198, 11), (188, 11)), ("l", (0, 11))], fill=ABU_NETRAL, close=True)
        _jalur(sh, [("m", (214, 0)), ("l", (w, 0)), ("l", (w, 13)), ("c", (420, 16), (340, 8), (260, 13)), ("c", (232, 14), (218, 11), (206, 11))], fill=aks, close=True)
        _jalur(sh, [("m", (242, 7)), ("c", (305, 11), (365, 4), (432, 9)), ("c", (462, 11), (482, 9), (w, 8))], color=PUTIH, width=0.9, stroke_opacity=0.55)
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        _jalur(
            sh,
            [("m", (339.1, 686)), ("c", (354, 681), (368, 683), (382, 678)), ("c", (392, 675), (397, 668), (408, 668)), ("c", (416, 668), (421, 672), (426, 672)), ("c", (433, 667), (441, 667), (449, 672)), ("l", (449, 686))],
            ox=ox, oy=oy, fill=aks, close=True,
        )
        # Mercusuar Lengkuas mini
        sh.draw_polyline(_trs([(405, 669), (407.2, 659.8), (409.8, 659.8), (412, 669)], ox, oy))
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_rect(fitz.Rect(*_tr((406.5, 657.2), ox, oy), *_tr((410.5, 659.8), ox, oy)))
        sh.finish(color=None, fill=glp)
        sh.draw_polyline(_trs([(406, 657.2), (408.5, 654.2), (411, 657.2)], ox, oy))
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_line(_tr((406.8, 663), ox, oy), _tr((410.2, 663), ox, oy))
        sh.draw_line(_tr((406.2, 666), ox, oy), _tr((410.8, 666), ox, oy))
        sh.finish(color=PUTIH, width=0.85)
        # Perahu layar mini
        sh.draw_polyline(_trs([(352, 680), (365, 680), (363, 683), (354, 683)], ox, oy))
        sh.finish(color=None, fill=aks, fill_opacity=0.85, closePath=True)
        sh.draw_polyline(_trs([(358, 679), (358, 669), (364, 678)], ox, oy))
        sh.finish(color=None, fill=hdr, closePath=True)
        sh.draw_polyline(_trs([(357, 679), (357, 671), (353, 678)], ox, oy))
        sh.finish(color=None, fill=aks, fill_opacity=0.72, closePath=True)
        _jalur(sh, [("m", (342, 684)), ("c", (364, 681), (388, 685), (412, 681)), ("c", (426, 679), (438, 682), (448, 681))], ox=ox, oy=oy, color=PUTIH, width=0.9, stroke_opacity=0.7)
    elif slot == "dekor_katalog":
        sh.draw_circle((426, 58), 24)
        sh.finish(color=None, fill=soft)
        sh.draw_circle((426, 58), 15)
        sh.finish(color=None, fill=sub, fill_opacity=0.7)
        _jalur(sh, [("m", (270, 46)), ("q", (282, 38), (296, 46)), ("q", (306, 42), (316, 48)), ("l", (266, 48))], fill=soft, close=True)
        _jalur(sh, [("m", (346, 34)), ("q", (356, 28), (368, 34)), ("q", (376, 31), (384, 36)), ("l", (342, 36))], fill=soft, close=True)
        _jalur(
            sh,
            [("m", (135, 140)), ("c", (175, 134), (218, 138), (258, 130)), ("c", (295, 123), (320, 104), (352, 104)), ("c", (372, 104), (384, 116), (396, 114)), ("c", (412, 100), (434, 94), (456, 104)), ("c", (472, 110), (486, 104), (w, 100)), ("l", (w, 146)), ("l", (135, 146))],
            fill=aks, close=True,
        )
        _jalur(sh, [("m", (326, 118)), ("c", (340, 108), (362, 108), (376, 120))], color=PUTIH, width=1.2, stroke_opacity=0.65)
        _jalur(sh, [("m", (408, 118)), ("c", (422, 104), (446, 104), (460, 118))], color=PUTIH, width=1.2, stroke_opacity=0.65)
        # Mercusuar Lengkuas
        sh.draw_polyline([(346, 105), (350, 62), (356, 62), (360, 105)])
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_rect(fitz.Rect(348.5, 55, 357.5, 62))
        sh.finish(color=None, fill=glp)
        sh.draw_polyline([(347.5, 55), (353, 47), (358.5, 55)])
        sh.finish(color=None, fill=aks, closePath=True)
        for ly in (73, 84, 95):
            sh.draw_line((349 - (ly - 73) * 0.09, ly), (357 + (ly - 73) * 0.09, ly))
            sh.finish(color=PUTIH, width=1.4)
        # Perahu layar
        sh.draw_polyline([(214, 132), (244, 132), (238, 138), (220, 138)])
        sh.finish(color=None, fill=glp, closePath=True)
        sh.draw_polyline([(229, 131), (229, 104), (244, 128)])
        sh.finish(color=None, fill=hdr, closePath=True)
        sh.draw_polyline([(227, 131), (227, 111), (216, 129)])
        sh.finish(color=None, fill=aks, fill_opacity=0.8, closePath=True)
        _jalur(sh, [("m", (135, 144)), ("c", (188, 138), (242, 147), (298, 140)), ("c", (354, 133), (418, 146), (w, 138))], color=PUTIH, width=1.3, stroke_opacity=0.8)
        _jalur(sh, [("m", (160, 152)), ("c", (225, 147), (295, 155), (365, 149)), ("c", (420, 145), (462, 152), (w, 149))], color=aks, width=0.9, stroke_opacity=0.35)
    elif slot == "dekor_tim":
        oy = h - 195.0
        sh.draw_circle(_tr((96, 596), 0, oy), 26)
        sh.finish(color=None, fill=soft)
        sh.draw_circle(_tr((96, 596), 0, oy), 16)
        sh.finish(color=None, fill=sub, fill_opacity=0.72)
        _jalur(
            sh,
            [("m", (0, h)), ("l", (0, 642)), ("c", (55, 634), (108, 648), (164, 634)), ("c", (205, 624), (232, 608), (268, 616)), ("c", (298, 622), (320, 636), (355, 626)), ("c", (394, 614), (422, 594), (462, 608)), ("c", (478, 613), (490, 612), (w, 608)), ("l", (w, h))],
            oy=oy, fill=sub, fill_opacity=0.55, close=True,
        )
        _jalur(
            sh,
            [("m", (0, h)), ("l", (0, 662)), ("c", (68, 654), (134, 668), (202, 652)), ("c", (245, 642), (282, 656), (328, 642)), ("c", (368, 628), (408, 618), (446, 632)), ("c", (468, 640), (484, 638), (w, 632)), ("l", (w, h))],
            oy=oy, fill=aks, close=True,
        )
        sh.draw_polyline(_trs([(416, 626), (420, 584), (426, 584), (430, 626)], 0, oy))
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_rect(fitz.Rect(*_tr((418.5, 577), 0, oy), *_tr((427.5, 584), 0, oy)))
        sh.finish(color=None, fill=glp)
        sh.draw_polyline(_trs([(417.5, 577), (423, 569), (428.5, 577)], 0, oy))
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_line(_tr((419, 595), 0, oy), _tr((427, 595), 0, oy))
        sh.draw_line(_tr((418, 606), 0, oy), _tr((428, 606), 0, oy))
        sh.finish(color=PUTIH, width=1.3)
        sh.draw_polyline(_trs([(120, 654), (152, 654), (146, 660), (126, 660)], 0, oy))
        sh.finish(color=None, fill=glp, closePath=True)
        sh.draw_polyline(_trs([(136, 653), (136, 624), (152, 650)], 0, oy))
        sh.finish(color=None, fill=hdr, closePath=True)
        sh.draw_polyline(_trs([(134, 653), (134, 632), (122, 651)], 0, oy))
        sh.finish(color=None, fill=aks, fill_opacity=0.82, closePath=True)
        _jalur(sh, [("m", (352, 652)), ("c", (368, 634), (396, 634), (412, 654))], oy=oy, color=PUTIH, width=1.3, stroke_opacity=0.65)
        _jalur(sh, [("m", (442, 652)), ("c", (458, 636), (480, 638), (494, 652))], oy=oy, color=PUTIH, width=1.2, stroke_opacity=0.6)
        _jalur(sh, [("m", (0, 676)), ("c", (95, 668), (188, 684), (285, 672)), ("c", (370, 662), (435, 678), (w, 670))], oy=oy, color=PUTIH, width=1.3, stroke_opacity=0.65)
        _jalur(sh, [("m", (0, 692)), ("c", (110, 686), (215, 698), (320, 688)), ("c", (400, 681), (456, 693), (w, 688))], oy=oy, color=PUTIH, width=1.0, stroke_opacity=0.45)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 16, 461.1))
        sh.finish(color=None, fill=aks)
        _jalur(sh, [("m", (16, 0)), ("l", (34, 0)), ("c", (28, 55), (44, 105), (26, 162)), ("c", (18, 190), (36, 225), (22, 265)), ("l", (16, 285))], fill=sub, fill_opacity=0.65, close=True)
        _jalur(sh, [("m", (16, 0)), ("l", (26, 0)), ("c", (22, 50), (32, 96), (20, 148)), ("c", (15, 172), (24, 205), (16, 240))], fill=aks, fill_opacity=0.9, close=True)
        _jalur(sh, [("m", (22, 22)), ("c", (18, 65), (34, 112), (20, 164)), ("c", (16, 184), (28, 214), (18, 248))], color=PUTIH, width=1.0, stroke_opacity=0.6)
    sh.commit()


# ----------------------------------------------------------------------
# 4. TERASERING & LANSKAP DESA
# ----------------------------------------------------------------------
def _lukis_terasering_desa(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, hdr, sub, soft, glp = pal["aksen"], pal["header"], pal["sub_total"], pal["soft"], pal["gelap"]

    if slot == "dekor_header":
        sh.draw_rect(fitz.Rect(0, 0, w, 8))
        sh.finish(color=None, fill=ABU_NETRAL)
        _jalur(sh, [("m", (230, 0)), ("l", (w, 0)), ("l", (w, 16)), ("c", (432, 18), (378, 7), (314, 13)), ("c", (272, 17), (248, 10), (230, 8))], fill=aks, close=True)
        _jalur(sh, [("m", (268, 9)), ("c", (326, 15), (384, 5), (442, 12)), ("c", (468, 15), (485, 12), (w, 10))], color=PUTIH, width=0.95, stroke_opacity=0.6)
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        _jalur(sh, [("m", (339.1, 686)), ("c", (366, 672), (392, 676), (418, 666)), ("c", (432, 661), (441, 665), (449, 671)), ("l", (449, 686))], ox=ox, oy=oy, fill=sub, fill_opacity=0.72, close=True)
        _jalur(sh, [("m", (352, 686)), ("c", (380, 675), (406, 678), (430, 670)), ("c", (438, 667), (444, 670), (449, 674)), ("l", (449, 686))], ox=ox, oy=oy, fill=aks, close=True)
        sh.draw_polyline(_trs([(416, 668), (421, 663), (426, 668)], ox, oy))
        sh.finish(color=None, fill=glp, closePath=True)
        sh.draw_rect(fitz.Rect(*_tr((417.5, 668), ox, oy), *_tr((424.5, 672.5), ox, oy)))
        sh.finish(color=None, fill=glp)
        sh.draw_polyline(_trs([(426, 670), (430, 666), (434, 670)], ox, oy))
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_rect(fitz.Rect(*_tr((427.2, 670), ox, oy), *_tr((432.8, 673.8), ox, oy)))
        sh.finish(color=None, fill=aks)
        _jalur(sh, [("m", (362, 684)), ("c", (388, 677), (414, 681), (446, 675))], ox=ox, oy=oy, color=PUTIH, width=0.85, stroke_opacity=0.75)
        _jalur(sh, [("m", (378, 686)), ("c", (402, 681), (426, 684), (448, 680))], ox=ox, oy=oy, color=PUTIH, width=0.75, stroke_opacity=0.5)
    elif slot == "dekor_katalog":
        sh.draw_circle((436, 48), 20)
        sh.finish(color=None, fill=soft)
        _jalur(sh, [("m", (130, 144)), ("c", (195, 112), (260, 124), (328, 96)), ("c", (388, 71), (442, 88), (w, 72)), ("l", (w, 146)), ("l", (130, 146))], fill=soft, close=True)
        _jalur(sh, [("m", (170, 144)), ("c", (236, 116), (296, 128), (362, 104)), ("c", (418, 84), (460, 96), (w, 86)), ("l", (w, 146)), ("l", (170, 146))], fill=sub, fill_opacity=0.75, close=True)
        _jalur(sh, [("m", (210, 146)), ("c", (278, 122), (342, 134), (406, 114)), ("c", (448, 101), (478, 108), (w, 102)), ("l", (w, 146))], fill=aks, close=True)
        sh.draw_polyline([(366, 105), (376, 95), (386, 105)])
        sh.finish(color=None, fill=glp, closePath=True)
        sh.draw_rect(fitz.Rect(369, 105, 383, 115))
        sh.finish(color=None, fill=glp)
        sh.draw_rect(fitz.Rect(374, 108, 378, 112))
        sh.finish(color=None, fill=PUTIH, fill_opacity=0.8)
        sh.draw_polyline([(390, 108), (398, 100), (406, 108)])
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_rect(fitz.Rect(392.5, 108, 403.5, 116))
        sh.finish(color=None, fill=aks)
        sh.draw_circle((354, 101), 6)
        sh.finish(color=None, fill=aks, fill_opacity=0.85)
        sh.draw_line((354, 106), (354, 114))
        sh.finish(color=glp, width=1.3)
        _jalur(sh, [("m", (228, 141)), ("c", (294, 122), (356, 134), (420, 117)), ("c", (454, 108), (480, 113), (w, 109))], color=PUTIH, width=1.2, stroke_opacity=0.72)
        _jalur(sh, [("m", (256, 146)), ("c", (318, 131), (376, 140), (436, 126)), ("c", (464, 120), (484, 123), (w, 120))], color=PUTIH, width=1.0, stroke_opacity=0.55)
    elif slot == "dekor_tim":
        oy = h - 195.0
        _jalur(sh, [("m", (0, h)), ("l", (0, 618)), ("c", (95, 582), (186, 626), (286, 588)), ("c", (368, 556), (436, 592), (w, 568)), ("l", (w, h))], oy=oy, fill=soft, close=True)
        _jalur(sh, [("m", (0, h)), ("l", (0, 642)), ("c", (104, 610), (198, 648), (302, 614)), ("c", (382, 588), (446, 618), (w, 598)), ("l", (w, h))], oy=oy, fill=sub, fill_opacity=0.72, close=True)
        _jalur(sh, [("m", (0, h)), ("l", (0, 666)), ("c", (116, 640), (218, 672), (324, 642)), ("c", (400, 620), (458, 644), (w, 628)), ("l", (w, h))], oy=oy, fill=aks, close=True)
        sh.draw_polyline(_trs([(354, 612), (365, 601), (376, 612)], 0, oy))
        sh.finish(color=None, fill=glp, closePath=True)
        sh.draw_rect(fitz.Rect(*_tr((357, 612), 0, oy), *_tr((373, 624), 0, oy)))
        sh.finish(color=None, fill=glp)
        sh.draw_rect(fitz.Rect(*_tr((362.5, 615), 0, oy), *_tr((367.5, 620), 0, oy)))
        sh.finish(color=None, fill=PUTIH, fill_opacity=0.8)
        sh.draw_polyline(_trs([(382, 616), (391, 607), (400, 616)], 0, oy))
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_rect(fitz.Rect(*_tr((384.5, 616), 0, oy), *_tr((397.5, 626), 0, oy)))
        sh.finish(color=None, fill=aks)
        sh.draw_circle(_tr((338, 608), 0, oy), 7)
        sh.finish(color=None, fill=aks)
        sh.draw_line(_tr((338, 614), 0, oy), _tr((338, 623), 0, oy))
        sh.finish(color=glp, width=1.4)
        sh.draw_circle(_tr((412, 612), 0, oy), 6)
        sh.finish(color=None, fill=hdr)
        sh.draw_line(_tr((412, 617), 0, oy), _tr((412, 625), 0, oy))
        sh.finish(color=glp, width=1.2)
        _jalur(sh, [("m", (0, 678)), ("c", (116, 654), (220, 684), (328, 656)), ("c", (404, 636), (460, 658), (w, 644))], oy=oy, color=PUTIH, width=1.2, stroke_opacity=0.65)
        _jalur(sh, [("m", (0, 694)), ("c", (122, 672), (228, 700), (338, 674)), ("c", (412, 656), (466, 676), (w, 664))], oy=oy, color=PUTIH, width=1.0, stroke_opacity=0.45)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 14, 461.1))
        sh.finish(color=None, fill=aks)
        _jalur(sh, [("m", (14, 0)), ("l", (42, 0)), ("c", (30, 80), (46, 158), (26, 238)), ("l", (14, 274))], fill=soft, close=True)
        _jalur(sh, [("m", (14, 0)), ("l", (28, 0)), ("c", (20, 76), (32, 148), (18, 225)), ("l", (14, 254))], fill=aks, fill_opacity=0.85, close=True)
        _jalur(sh, [("m", (32, 0)), ("c", (22, 78), (36, 152), (20, 230))], color=PUTIH, width=1.0, stroke_opacity=0.65)
    sh.commit()


# ----------------------------------------------------------------------
# 5. SWISS EDITORIAL (ANNUAL REPORT)
# ----------------------------------------------------------------------
def _lukis_swiss_presisi(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, hdr, soft = pal["aksen"], pal["header"], pal["soft"]

    if slot == "dekor_header":
        sh.draw_line((56, 22), (w - 40, 22))
        sh.finish(color=ABU_GARIS, width=0.75)
        sh.draw_rect(fitz.Rect(w - 118, 20, w - 40, 23.2))
        sh.finish(color=None, fill=aks)
        sh.draw_rect(fitz.Rect(w - 40, 16, w - 37.8, 27))
        sh.finish(color=None, fill=aks)
        sh.draw_circle((56, 22), 1.8)
        sh.finish(color=None, fill=aks, fill_opacity=0.6)
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        sh.draw_line(_tr((339.1, 664), ox, oy), _tr((449.1, 664), ox, oy))
        sh.finish(color=ABU_MUDA, width=0.75)
        sh.draw_rect(fitz.Rect(*_tr((411, 663.2), ox, oy), *_tr((449.1, 665.0), ox, oy)))
        sh.finish(color=None, fill=aks)
    elif slot == "dekor_katalog":
        sh.draw_rect(fitz.Rect(w - 188, 36, w - 40, 148))
        sh.finish(color=None, fill=soft, fill_opacity=0.55)
        sh.draw_rect(fitz.Rect(w - 188, 36, w - 144, 42))
        sh.finish(color=None, fill=aks)
        sh.draw_line((40, 148), (w - 40, 148))
        sh.finish(color=ABU_GARIS, width=0.8)
        sh.draw_line((w - 188, 148), (w - 40, 148))
        sh.finish(color=aks, width=2.2)
        sh.draw_line((w - 188, 24), (w - 188, 160))
        sh.finish(color=aks, width=0.75, stroke_opacity=0.55)
        sh.draw_line((w - 46, 42), (w - 34, 42))
        sh.draw_line((w - 40, 36), (w - 40, 48))
        sh.finish(color=aks, width=0.8, stroke_opacity=0.5)
    elif slot == "dekor_tim":
        oy = h - 195.0
        sh.draw_line(_tr((56, 600), 0, oy), _tr((w - 40, 600), 0, oy))
        sh.finish(color=ABU_GARIS, width=0.8)
        sh.draw_rect(fitz.Rect(*_tr((56, 598.5), 0, oy), *_tr((130, 601.7), 0, oy)))
        sh.finish(color=None, fill=aks)
        sh.draw_rect(fitz.Rect(*_tr((136, 599.2), 0, oy), *_tr((164, 601.2), 0, oy)))
        sh.finish(color=None, fill=hdr)
        sh.draw_rect(fitz.Rect(*_tr((56, 614), 0, oy), *_tr((w - 40, 660), 0, oy)))
        sh.finish(color=None, fill=soft, fill_opacity=0.45)
        sh.draw_line(_tr((56, 660), 0, oy), _tr((w - 40, 660), 0, oy))
        sh.finish(color=ABU_GARIS, width=0.75)
        sh.draw_rect(fitz.Rect(*_tr((w - 68, 658.5), 0, oy), *_tr((w - 40, 661.5), 0, oy)))
        sh.finish(color=None, fill=aks)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 12, 461.1))
        sh.finish(color=None, fill=aks)
        sh.draw_line((20, 42), (20, 255))
        sh.finish(color=aks, width=1.2, stroke_opacity=0.55)
        sh.draw_rect(fitz.Rect(18, 88, 22, 120))
        sh.finish(color=None, fill=aks)
        sh.draw_circle((20, 42), 2.2)
        sh.finish(color=None, fill=aks)
    sh.commit()


# ----------------------------------------------------------------------
# 6. PITA DIAGONAL KINETIK
# ----------------------------------------------------------------------
def _lukis_pita_kinetik(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, hdr, sub, soft = pal["aksen"], pal["header"], pal["sub_total"], pal["soft"]

    if slot == "dekor_header":
        sh.draw_polyline([(0, 0), (248, 0), (238, 11), (0, 11)])
        sh.finish(color=None, fill=ABU_NETRAL, closePath=True)
        sh.draw_polyline([(254, 0), (302, 0), (292, 11), (244, 11)])
        sh.finish(color=None, fill=sub, closePath=True)
        sh.draw_polyline([(308, 0), (368, 0), (356, 13), (296, 13)])
        sh.finish(color=None, fill=hdr, closePath=True)
        sh.draw_polyline([(374, 0), (w, 0), (w, 15), (360, 15)])
        sh.finish(color=None, fill=aks, closePath=True)
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        sh.draw_polyline(_trs([(364, 671), (386, 671), (378, 681), (356, 681)], ox, oy))
        sh.finish(color=None, fill=soft, closePath=True)
        sh.draw_polyline(_trs([(390, 671), (414, 671), (406, 681), (382, 681)], ox, oy))
        sh.finish(color=None, fill=sub, closePath=True)
        sh.draw_polyline(_trs([(418, 671), (438, 671), (430, 681), (410, 681)], ox, oy))
        sh.finish(color=None, fill=hdr, closePath=True)
    elif slot == "dekor_katalog":
        sh.draw_polyline([(186, 0), (264, 0), (162, 148), (84, 148)])
        sh.finish(color=None, fill=soft, fill_opacity=0.72, closePath=True)
        sh.draw_polyline([(274, 0), (362, 0), (260, 148), (172, 148)])
        sh.finish(color=None, fill=sub, fill_opacity=0.62, closePath=True)
        sh.draw_polyline([(372, 0), (w, 0), (w, 148), (270, 148)])
        sh.finish(color=None, fill=aks, closePath=True)
        sh.draw_line((268, 0), (166, 148))
        sh.draw_line((366, 0), (264, 148))
        sh.finish(color=PUTIH, width=2.5)
    elif slot == "dekor_tim":
        oy = h - 195.0
        sh.draw_polyline(_trs([(0, h), (0, 636), (160, 636), (116, h)], 0, oy))
        sh.finish(color=None, fill=ABU_NETRAL, closePath=True)
        sh.draw_polyline(_trs([(124, h), (168, 636), (276, 636), (232, h)], 0, oy))
        sh.finish(color=None, fill=sub, fill_opacity=0.78, closePath=True)
        sh.draw_polyline(_trs([(240, h), (284, 622), (396, 622), (352, h)], 0, oy))
        sh.finish(color=None, fill=hdr, closePath=True)
        sh.draw_polyline(_trs([(360, h), (404, 606), (w, 606), (w, h)], 0, oy))
        sh.finish(color=None, fill=aks, closePath=True)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 15, 461.1))
        sh.finish(color=None, fill=aks)
        sh.draw_polyline([(15, 0), (44, 0), (15, 96)])
        sh.finish(color=None, fill=aks, fill_opacity=0.9, closePath=True)
        sh.draw_polyline([(15, 104), (38, 68), (38, 144), (15, 180)])
        sh.finish(color=None, fill=hdr, fill_opacity=0.85, closePath=True)
        sh.draw_polyline([(15, 188), (32, 162), (32, 226), (15, 252)])
        sh.finish(color=None, fill=sub, fill_opacity=0.75, closePath=True)
    sh.commit()


# ----------------------------------------------------------------------
# 7. MATRIKS DATA & HALFTONE
# ----------------------------------------------------------------------
def _lukis_matriks_halftone(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, hdr = pal["aksen"], pal["header"]

    if slot == "dekor_header":
        sh.draw_rect(fitz.Rect(0, 0, w, 3.2))
        sh.finish(color=None, fill=aks)
        sh.draw_line((0, 3.2), (260, 3.2))
        sh.finish(color=(0.835, 0.851, 0.875), width=3.2)
        for col in range(18):
            x = w - 14 - col * 11.0
            fade = max(0.12, 1.0 - col / 18.0)
            for row in range(3):
                if col + row * 4 >= 18:
                    continue
                r = max(0.7, (2.3 - row * 0.55) * fade)
                y = 9.0 + row * 7.5
                sh.draw_circle((x, y), r)
                sh.finish(color=None, fill=aks, fill_opacity=fade * (1.0 - row * 0.22))
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        for col in range(8):
            x = 435 - col * 11.0
            fade = max(0.18, 1.0 - col / 8.5)
            for row in range(2):
                r = max(0.9, (2.4 - row * 0.5) * fade)
                sh.draw_circle(_tr((x, 672 + row * 8), ox, oy), r)
                sh.finish(color=None, fill=aks, fill_opacity=fade)
    elif slot == "dekor_katalog":
        sh.draw_rect(fitz.Rect(0, 0, w, 5))
        sh.finish(color=None, fill=aks)
        for row in range(9):
            for col in range(22):
                dist = (col / 22.0) * 0.65 + (row / 9.0) * 0.65
                if dist > 0.96:
                    continue
                r = max(0.9, 4.4 * (1.0 - dist))
                x = w - 18 - col * 15.0
                y = 18 + row * 15.0
                sh.draw_circle((x, y), r)
                sh.finish(color=None, fill=aks if row < 3 else hdr, fill_opacity=max(0.18, 0.95 - dist))
    elif slot == "dekor_tim":
        oy = h - 195.0
        sh.draw_rect(fitz.Rect(0, 190.0, w, 195.0))
        sh.finish(color=None, fill=aks)
        for row in range(7):
            for col in range(30):
                wave = 0.5 + 0.5 * math.sin(col * 0.35)
                limit = 2.6 + wave * 4.2
                if row > limit:
                    continue
                fade = max(0.15, 1.0 - row / (limit + 0.8))
                r = max(1.0, 4.3 * fade)
                x = 16 + col * 16.0
                y = h - 16 - row * 15.0
                sh.draw_circle(_tr((x, y), 0, oy), r)
                sh.finish(color=None, fill=aks if row < 2 else hdr, fill_opacity=fade)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 13, 461.1))
        sh.finish(color=None, fill=aks)
        for row in range(18):
            for col in range(4):
                fade = max(0.12, (1.0 - col / 4.2) * (1.0 - row / 21.0))
                r = max(0.8, 3.0 * fade)
                sh.draw_circle((22 + col * 9.5, 16 + row * 13.0), r)
                sh.finish(color=None, fill=aks, fill_opacity=fade)
    sh.commit()


# ----------------------------------------------------------------------
# 8. MEGA MENDUNG HALUS
# ----------------------------------------------------------------------
def _lukis_mega_mendung(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, sub, soft = pal["aksen"], pal["sub_total"], pal["soft"]

    if slot == "dekor_header":
        sh.draw_rect(fitz.Rect(0, 0, w, 7.5))
        sh.finish(color=None, fill=ABU_NETRAL)
        _jalur(
            sh,
            [
                ("m", (248, 0)), ("l", (w, 0)), ("l", (w, 14)),
                ("c", (478, 14), (472, 22), (456, 22)),
                ("c", (442, 22), (438, 15), (424, 15)),
                ("c", (410, 15), (406, 20), (394, 20)),
                ("c", (382, 20), (378, 13), (364, 13)),
                ("l", (252, 13)), ("c", (246, 13), (246, 8), (248, 0)),
            ],
            fill=aks, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (368, 8)), ("c", (382, 8), (386, 15), (397, 15)),
                ("c", (408, 15), (412, 9), (426, 9)),
                ("c", (440, 9), (444, 17), (458, 17)),
                ("c", (472, 17), (478, 9), (496, 9)),
            ],
            color=PUTIH, width=1.0, stroke_opacity=0.72,
        )
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        _jalur(
            sh,
            [
                ("m", (342, 684)), ("c", (350, 676), (362, 676), (368, 681)),
                ("c", (375, 672), (390, 672), (398, 679)),
                ("c", (406, 668), (424, 668), (434, 675)),
                ("c", (440, 671), (445, 672), (449, 675)),
                ("l", (449, 686)), ("l", (342, 686)),
            ],
            ox=ox, oy=oy, fill=sub, fill_opacity=0.8, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (362, 686)), ("c", (370, 679), (382, 679), (388, 683)),
                ("c", (396, 674), (412, 673), (422, 680)),
                ("c", (430, 674), (441, 674), (449, 679)),
                ("l", (449, 686)),
            ],
            ox=ox, oy=oy, fill=aks, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (372, 684)), ("c", (380, 680), (388, 684), (396, 681)),
                ("c", (404, 677), (415, 678), (424, 682)),
                ("c", (432, 678), (440, 679), (447, 682)),
            ],
            ox=ox, oy=oy, color=PUTIH, width=0.9, stroke_opacity=0.75,
        )
    elif slot == "dekor_katalog":
        _jalur(
            sh,
            [
                ("m", (168, 0)), ("l", (w, 0)), ("l", (w, 136)),
                ("c", (474, 136), (462, 150), (438, 148)),
                ("c", (414, 146), (404, 126), (376, 130)),
                ("c", (350, 134), (338, 116), (312, 118)),
                ("c", (286, 120), (272, 96), (244, 98)),
                ("c", (218, 100), (202, 68), (178, 64)),
                ("c", (162, 61), (158, 28), (168, 0)),
            ],
            fill=soft, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (226, 0)), ("l", (w, 0)), ("l", (w, 106)),
                ("c", (472, 106), (458, 120), (434, 118)),
                ("c", (410, 116), (400, 98), (372, 102)),
                ("c", (346, 106), (334, 88), (308, 90)),
                ("c", (282, 92), (268, 68), (242, 68)),
                ("c", (226, 68), (220, 34), (226, 0)),
            ],
            fill=sub, fill_opacity=0.78, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (294, 0)), ("l", (w, 0)), ("l", (w, 74)),
                ("c", (472, 74), (456, 88), (432, 86)),
                ("c", (408, 84), (398, 66), (370, 70)),
                ("c", (346, 73), (334, 54), (310, 54)),
                ("c", (296, 54), (290, 26), (294, 0)),
            ],
            fill=aks, close=True,
        )
        _jalur(
            sh,
            [("m", (308, 22)), ("c", (314, 42), (332, 46), (352, 44)), ("c", (378, 41), (392, 62), (418, 62)), ("c", (442, 62), (456, 50), (486, 52))],
            color=PUTIH, width=1.3, stroke_opacity=0.68,
        )
        _jalur(
            sh,
            [("m", (248, 44)), ("c", (260, 68), (282, 76), (308, 72)), ("c", (336, 68), (352, 92), (384, 90)), ("c", (414, 88), (436, 104), (484, 96))],
            color=aks, width=1.1, stroke_opacity=0.48,
        )
    elif slot == "dekor_tim":
        oy = h - 195.0
        _jalur(
            sh,
            [
                ("m", (0, h)), ("l", (0, 618)),
                ("c", (32, 600), (66, 600), (94, 614)),
                ("c", (122, 592), (162, 592), (194, 608)),
                ("c", (226, 584), (274, 584), (308, 604)),
                ("c", (342, 586), (382, 588), (412, 606)),
                ("c", (440, 590), (474, 592), (w, 606)), ("l", (w, h)),
            ],
            oy=oy, fill=soft, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (0, h)), ("l", (0, 644)),
                ("c", (36, 626), (70, 628), (100, 640)),
                ("c", (130, 620), (168, 620), (200, 636)),
                ("c", (234, 612), (280, 614), (314, 632)),
                ("c", (348, 616), (386, 618), (418, 634)),
                ("c", (446, 620), (476, 622), (w, 634)), ("l", (w, h)),
            ],
            oy=oy, fill=sub, fill_opacity=0.78, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (0, h)), ("l", (0, 670)),
                ("c", (40, 654), (74, 656), (104, 668)),
                ("c", (136, 650), (174, 650), (206, 664)),
                ("c", (240, 644), (286, 646), (320, 662)),
                ("c", (354, 648), (392, 650), (424, 664)),
                ("c", (450, 652), (478, 654), (w, 664)), ("l", (w, h)),
            ],
            oy=oy, fill=aks, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (12, 684)), ("c", (48, 672), (80, 674), (108, 684)),
                ("c", (140, 670), (176, 670), (208, 682)),
                ("c", (242, 666), (286, 668), (320, 680)),
                ("c", (354, 668), (390, 670), (422, 682)),
                ("c", (448, 672), (474, 674), (494, 682)),
            ],
            oy=oy, color=PUTIH, width=1.2, stroke_opacity=0.62,
        )
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 14, 461.1))
        sh.finish(color=None, fill=aks)
        _jalur(
            sh,
            [
                ("m", (14, 0)), ("l", (34, 0)),
                ("c", (34, 26), (44, 34), (42, 56)),
                ("c", (40, 76), (28, 84), (30, 108)),
                ("c", (32, 128), (42, 138), (38, 162)),
                ("c", (34, 182), (22, 192), (24, 218)),
                ("c", (25, 234), (20, 250), (14, 264)),
            ],
            fill=soft, close=True,
        )
        _jalur(
            sh,
            [
                ("m", (14, 0)), ("l", (25, 0)),
                ("c", (25, 24), (33, 32), (31, 54)),
                ("c", (29, 72), (20, 82), (22, 104)),
                ("c", (24, 124), (31, 134), (27, 156)),
                ("c", (24, 174), (17, 184), (18, 208)),
                ("l", (14, 234)),
            ],
            fill=aks, fill_opacity=0.9, close=True,
        )
        _jalur(
            sh,
            [("m", (20, 16)), ("c", (25, 30), (28, 44), (24, 60)), ("c", (20, 76), (20, 94), (24, 114)), ("c", (27, 132), (23, 148), (19, 168))],
            color=PUTIH, width=0.95, stroke_opacity=0.68,
        )
    sh.commit()


# ----------------------------------------------------------------------
# 9. FILIGRI SONGKET HALUS
# ----------------------------------------------------------------------
def _lukis_filigri_songket(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, soft = pal["aksen"], pal["soft"]

    if slot == "dekor_header":
        sh.draw_rect(fitz.Rect(0, 0, w, 2.4))
        sh.finish(color=None, fill=aks)
        sh.draw_rect(fitz.Rect(218, 2.4, w, 17.6))
        sh.finish(color=None, fill=soft, fill_opacity=0.72)
        sh.draw_line((0, 17.6), (w, 17.6))
        sh.finish(color=aks, width=0.85, stroke_opacity=0.65)
        sh.draw_line((0, 20.2), (218, 20.2))
        sh.finish(color=(0.835, 0.847, 0.867), width=0.75)
        x = 230.0
        while x < w - 12:
            sh.draw_polyline(_ketupat(x, 10.0, 6.0, 6.0))
            sh.finish(color=aks, width=0.85, stroke_opacity=0.85, closePath=True)
            sh.draw_circle((x, 10.0), 1.4)
            sh.finish(color=None, fill=aks)
            x += 16.0
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        sh.draw_line(_tr((342, 675.5), ox, oy), _tr((442, 675.5), ox, oy))
        sh.finish(color=aks, width=0.6, stroke_opacity=0.35)
        for i in range(6):
            cx = 434 - i * 15.0
            op = max(0.22, 0.92 - i * 0.13)
            sh.draw_polyline(_trs(_ketupat(cx, 675.5, 5.5, 5.5), ox, oy))
            sh.finish(color=aks, width=0.9, stroke_opacity=op, closePath=True)
            sh.draw_circle(_tr((cx, 675.5), ox, oy), 1.4)
            sh.finish(color=None, fill=aks, fill_opacity=op)
    elif slot == "dekor_katalog":
        sh.draw_rect(fitz.Rect(40, 16, w - 40, 90))
        sh.finish(color=None, fill=soft, fill_opacity=0.42)
        sh.draw_line((40, 16), (w - 40, 16))
        sh.finish(color=aks, width=2.2)
        sh.draw_line((40, 20), (w - 40, 20))
        sh.finish(color=aks, width=0.6, stroke_opacity=0.5)
        sh.draw_line((40, 90), (w - 40, 90))
        sh.finish(color=aks, width=1.6)
        sh.draw_line((40, 94), (w - 40, 94))
        sh.finish(color=aks, width=0.6, stroke_opacity=0.45)
        for row in range(2):
            cy = 34.0 + row * 32.0
            x = 56.0 + row * 16.0
            while x < w - 44:
                sh.draw_polyline(_ketupat(x, cy, 13.0, 13.0))
                sh.finish(color=aks, width=0.95, stroke_opacity=0.85 if row == 0 else 0.55, closePath=True)
                sh.draw_polyline(_ketupat(x, cy, 6.0, 6.0))
                sh.finish(color=None, fill=aks, fill_opacity=0.24 if row == 0 else 0.14, closePath=True)
                sh.draw_circle((x, cy), 1.8)
                sh.finish(color=None, fill=aks, fill_opacity=0.9)
                x += 32.0
    elif slot == "dekor_tim":
        oy = h - 195.0
        sh.draw_rect(fitz.Rect(*_tr((56, 616), 0, oy), *_tr((w - 40, 658), 0, oy)))
        sh.finish(color=None, fill=soft, fill_opacity=0.48)
        sh.draw_line(_tr((56, 612), 0, oy), _tr((w - 40, 612), 0, oy))
        sh.finish(color=aks, width=0.65, stroke_opacity=0.5)
        sh.draw_line(_tr((56, 616), 0, oy), _tr((w - 40, 616), 0, oy))
        sh.finish(color=aks, width=1.8)
        sh.draw_line(_tr((56, 658), 0, oy), _tr((w - 40, 658), 0, oy))
        sh.finish(color=aks, width=2.2)
        sh.draw_line(_tr((56, 662), 0, oy), _tr((w - 40, 662), 0, oy))
        sh.finish(color=aks, width=0.65, stroke_opacity=0.5)
        x = 68.0
        while x < w - 52:
            sh.draw_polyline(_trs(_ketupat(x, 637, 11.0, 11.0), 0, oy))
            sh.finish(color=aks, width=0.95, stroke_opacity=0.8, closePath=True)
            sh.draw_polyline(_trs(_ketupat(x, 637, 5.0, 5.0), 0, oy))
            sh.finish(color=None, fill=aks, fill_opacity=0.22, closePath=True)
            sh.draw_circle(_tr((x, 637), 0, oy), 1.6)
            sh.finish(color=None, fill=aks)
            x += 28.0
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 13, 461.1))
        sh.finish(color=None, fill=aks)
        sh.draw_rect(fitz.Rect(13, 0, 39, 248))
        sh.finish(color=None, fill=soft, fill_opacity=0.55)
        sh.draw_line((39, 0), (39, 248))
        sh.finish(color=aks, width=0.85, stroke_opacity=0.6)
        y = 26.0
        while y < 236:
            sh.draw_polyline(_ketupat(26, y, 8.0, 8.0))
            sh.finish(color=aks, width=0.85, stroke_opacity=0.8, closePath=True)
            sh.draw_circle((26, y), 1.4)
            sh.finish(color=None, fill=aks)
            y += 22.0
    sh.commit()


# ----------------------------------------------------------------------
# 10. KURVA ORGANIK TRANSPARAN
# ----------------------------------------------------------------------
def _lukis_kurva_organik(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, hdr, soft = pal["aksen"], pal["header"], pal["soft"]

    if slot == "dekor_header":
        _jalur(sh, [("m", (0, 0)), ("l", (w, 0)), ("l", (w, 22)), ("c", (412, 32), (345, 4), (245, 14)), ("c", (155, 23), (78, 6), (0, 10))], fill=soft, fill_opacity=0.82, close=True)
        _jalur(sh, [("m", (180, 0)), ("l", (w, 0)), ("l", (w, 17)), ("c", (435, 24), (378, 5), (304, 11)), ("c", (254, 15), (218, 7), (180, 0))], fill=hdr, fill_opacity=0.72, close=True)
        _jalur(sh, [("m", (312, 0)), ("l", (w, 0)), ("l", (w, 13)), ("c", (456, 17), (412, 6), (362, 8)), ("c", (338, 9), (322, 4), (312, 0))], fill=aks, close=True)
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        _jalur(sh, [("m", (341, 686)), ("c", (368, 668), (408, 684), (449, 666)), ("l", (449, 686))], ox=ox, oy=oy, fill=soft, fill_opacity=0.88, close=True)
        _jalur(sh, [("m", (366, 686)), ("c", (392, 673), (422, 682), (449, 671)), ("l", (449, 686))], ox=ox, oy=oy, fill=aks, fill_opacity=0.85, close=True)
        _jalur(sh, [("m", (348, 683)), ("c", (376, 670), (412, 682), (447, 670))], ox=ox, oy=oy, color=PUTIH, width=0.95, stroke_opacity=0.75)
    elif slot == "dekor_katalog":
        _jalur(sh, [("m", (110, 0)), ("l", (w, 0)), ("l", (w, 160)), ("c", (418, 170), (346, 110), (262, 116)), ("c", (184, 122), (148, 56), (110, 0))], fill=soft, fill_opacity=0.82, close=True)
        _jalur(sh, [("m", (206, 0)), ("l", (w, 0)), ("l", (w, 120)), ("c", (432, 126), (374, 76), (308, 80)), ("c", (252, 84), (226, 40), (206, 0))], fill=hdr, fill_opacity=0.58, close=True)
        _jalur(sh, [("m", (308, 0)), ("l", (w, 0)), ("l", (w, 82)), ("c", (452, 86), (412, 48), (364, 50)), ("c", (334, 52), (318, 24), (308, 0))], fill=aks, fill_opacity=0.94, close=True)
        _jalur(sh, [("m", (156, 0)), ("c", (192, 74), (244, 114), (322, 104)), ("c", (394, 94), (446, 134), (w, 130))], color=aks, width=1.2, stroke_opacity=0.45)
    elif slot == "dekor_tim":
        oy = h - 195.0
        _jalur(sh, [("m", (0, h)), ("l", (0, 602)), ("c", (110, 564), (212, 638), (334, 592)), ("c", (406, 564), (460, 582), (w, 566)), ("l", (w, h))], oy=oy, fill=soft, fill_opacity=0.85, close=True)
        _jalur(sh, [("m", (0, h)), ("l", (0, 636)), ("c", (122, 602), (224, 662), (350, 620)), ("c", (416, 598), (466, 612), (w, 600)), ("l", (w, h))], oy=oy, fill=hdr, fill_opacity=0.62, close=True)
        _jalur(sh, [("m", (0, h)), ("l", (0, 668)), ("c", (134, 642), (238, 686), (364, 650)), ("c", (426, 632), (470, 644), (w, 634)), ("l", (w, h))], oy=oy, fill=aks, close=True)
        _jalur(sh, [("m", (0, 624)), ("c", (118, 586), (220, 652), (346, 608)), ("c", (414, 584), (464, 600), (w, 586))], oy=oy, color=PUTIH, width=1.3, stroke_opacity=0.65)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 13, 461.1))
        sh.finish(color=None, fill=aks)
        _jalur(sh, [("m", (13, 0)), ("l", (48, 0)), ("c", (24, 90), (54, 162), (24, 255)), ("l", (13, 290))], fill=soft, fill_opacity=0.88, close=True)
        _jalur(sh, [("m", (13, 0)), ("l", (32, 0)), ("c", (18, 78), (36, 144), (18, 224)), ("l", (13, 254))], fill=hdr, fill_opacity=0.65, close=True)
    sh.commit()


# ----------------------------------------------------------------------
# 11. BINGKAI SUDUT ARSITEKTUR
# ----------------------------------------------------------------------
def _lukis_arsitektur_sudut(page: fitz.Page, slot: str, pal: dict[str, tuple[float, float, float]]) -> None:
    w, h = LEBAR_B5, TINGGI_B5
    sh = page.new_shape()
    aks, soft = pal["aksen"], pal["soft"]

    if slot == "dekor_header":
        sh.draw_line((56, 20), (w - 40, 20))
        sh.finish(color=aks, width=1.4)
        sh.draw_line((56, 23.5), (w - 46, 23.5))
        sh.finish(color=aks, width=0.55, stroke_opacity=0.55)
        sh.draw_polyline([(w - 66, 20), (w - 40, 20), (w - 40, 33)])
        sh.finish(color=aks, width=2.2)
        sh.draw_polyline([(w - 60, 24.5), (w - 44.5, 24.5), (w - 44.5, 33)])
        sh.finish(color=aks, width=0.8, stroke_opacity=0.7)
        sh.draw_rect(fitz.Rect(w - 43, 17, w - 37, 23))
        sh.finish(color=None, fill=aks)
    elif slot == "dekor_footer":
        ox, oy = 339.1, 660.2
        sh.draw_line(_tr((339.1, 665), ox, oy), _tr((436, 665), ox, oy))
        sh.finish(color=aks, width=0.6, stroke_opacity=0.4)
        sh.draw_line(_tr((354, 675.5), ox, oy), _tr((436, 675.5), ox, oy))
        sh.finish(color=aks, width=1.2)
        sh.draw_line(_tr((364, 678.5), ox, oy), _tr((436, 678.5), ox, oy))
        sh.finish(color=aks, width=0.55, stroke_opacity=0.55)
        sh.draw_rect(fitz.Rect(*_tr((349.5, 673.2), ox, oy), *_tr((354, 677.7), ox, oy)))
        sh.finish(color=None, fill=aks)
    elif slot == "dekor_katalog":
        sh.draw_rect(fitz.Rect(40, 24, w - 40, 106))
        sh.finish(color=aks, width=1.5, fill=soft, fill_opacity=0.32)
        sh.draw_rect(fitz.Rect(45, 29, w - 45, 101))
        sh.finish(color=aks, width=0.6, stroke_opacity=0.6)
        for rx, ry in ((37, 21), (w - 44, 21), (37, 102), (w - 44, 102)):
            sh.draw_rect(fitz.Rect(rx, ry, rx + 7, ry + 7))
            sh.finish(color=None, fill=aks)
        sh.draw_line((160, 65), (339, 65))
        sh.finish(color=aks, width=0.8, stroke_opacity=0.6)
        sh.draw_polyline(_ketupat(249.5, 65, 12, 12))
        sh.finish(color=aks, width=1.4, fill=PUTIH, closePath=True)
        sh.draw_polyline(_ketupat(249.5, 65, 6, 6))
        sh.finish(color=None, fill=aks, closePath=True)
    elif slot == "dekor_tim":
        oy = h - 195.0
        sh.draw_line(_tr((56, 612), 0, oy), _tr((w - 40, 612), 0, oy))
        sh.draw_line(_tr((56, 668), 0, oy), _tr((w - 40, 668), 0, oy))
        sh.finish(color=aks, width=1.5)
        sh.draw_line(_tr((56, 616), 0, oy), _tr((w - 40, 616), 0, oy))
        sh.draw_line(_tr((56, 664), 0, oy), _tr((w - 40, 664), 0, oy))
        sh.finish(color=aks, width=0.6, stroke_opacity=0.55)
        for pts in (
            [(56, 630), (56, 612), (74, 612)],
            [(w - 40, 630), (w - 40, 612), (w - 58, 612)],
            [(56, 650), (56, 668), (74, 668)],
            [(w - 40, 650), (w - 40, 668), (w - 58, 668)],
        ):
            sh.draw_polyline(_trs(pts, 0, oy))
            sh.finish(color=aks, width=2.4)
        sh.draw_polyline(_trs(_ketupat(257.5, 640, 10, 10), 0, oy))
        sh.finish(color=aks, width=1.3, fill=PUTIH, closePath=True)
        sh.draw_polyline(_trs(_ketupat(257.5, 640, 5, 5), 0, oy))
        sh.finish(color=None, fill=aks, closePath=True)
    else:  # dekor_pengantar
        sh.draw_rect(fitz.Rect(0, 0, 14, 461.1))
        sh.finish(color=None, fill=aks)
        sh.draw_line((21, 24), (21, 255))
        sh.finish(color=aks, width=1.2)
        sh.draw_line((24.5, 30), (24.5, 249))
        sh.finish(color=aks, width=0.55, stroke_opacity=0.6)
        sh.draw_rect(fitz.Rect(18.5, 21.5, 23.5, 26.5))
        sh.draw_rect(fitz.Rect(18.5, 252.5, 23.5, 257.5))
        sh.finish(color=None, fill=aks)
    sh.commit()


_PELUKIS_TEMA = {
    "bps_2025": _lukis_bps_2025_slot,
    "topografi_kontur": _lukis_topografi_kontur,
    "pesisir_belitung": _lukis_pesisir_belitung,
    "terasering_desa": _lukis_terasering_desa,
    "swiss_presisi": _lukis_swiss_presisi,
    "pita_kinetik": _lukis_pita_kinetik,
    "matriks_halftone": _lukis_matriks_halftone,
    "mega_mendung": _lukis_mega_mendung,
    "filigri_songket": _lukis_filigri_songket,
    "kurva_organik": _lukis_kurva_organik,
    "arsitektur_sudut": _lukis_arsitektur_sudut,
}


def render_dekor_tema(
    tema_id: str | None,
    slot: str,
    palet_hex: dict[str, str] | None = None,
    flip_x: bool = False,
    skala: float = 2.5,
) -> bytes | None:
    """Hasilkan PNG RGBA beresolusi tinggi untuk satu slot dekorasi dari tema aktif sesuai Warna Tema."""
    tid = normalisasi_tema(tema_id)
    pk = _palet_kunci(palet_hex)
    hex_aksen = pk[0]

    if tid == "bps_2026":
        return warnai_ornamen_raster(f"{slot}.png", hex_aksen, flip_x=flip_x, rot180=False)

    kunci = (tid, slot, pk, flip_x, round(skala, 2))
    if kunci in _CACHE_SLOT:
        return _CACHE_SLOT[kunci]

    w, h = UKURAN_SLOT.get(slot, (LEBAR_B5, 34.0))
    pal = _palet_rgb(palet_hex)
    pelukis = _PELUKIS_TEMA.get(tid)
    if pelukis is None:
        return None

    doc = fitz.open()
    try:
        page = doc.new_page(width=w, height=h)
        pelukis(page, slot, pal)
        raw = page.get_pixmap(matrix=fitz.Matrix(skala, skala), alpha=True).tobytes("png")
    finally:
        doc.close()

    if flip_x:
        with Image.open(io.BytesIO(raw)) as im0:
            im = ImageOps.mirror(im0.convert("RGBA"))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        raw = buf.getvalue()

    _CACHE_SLOT[kunci] = raw
    return raw


def _gambar_lencana_nomor(
    page: fitz.Page,
    sh: fitz.Shape,
    tw_w: fitz.TextWriter,
    tw_aks: fitz.TextWriter,
    gaya_no: str,
    cx_no: float,
    aks: tuple[float, float, float],
    f_bold: fitz.Font,
    label: str = "8",
) -> None:
    if gaya_no == "kotak_bulat":
        sh.draw_rect(fitz.Rect(cx_no - 10.2, 665.5, cx_no + 10.2, 685.9))
        sh.finish(color=None, fill=aks)
        tw_w.append((cx_no - 2.8, 678.9), label, font=f_bold, fontsize=9.2)
    elif gaya_no == "kapsul":
        sh.draw_rect(fitz.Rect(cx_no - 7.5, 666.8, cx_no + 7.5, 684.6))
        sh.finish(color=None, fill=aks)
        sh.draw_circle((cx_no - 7.5, 675.7), 8.9)
        sh.draw_circle((cx_no + 7.5, 675.7), 8.9)
        sh.finish(color=None, fill=aks)
        tw_w.append((cx_no - 2.8, 678.9), label, font=f_bold, fontsize=9.2)
    elif gaya_no == "bingkai":
        sh.draw_rect(fitz.Rect(cx_no - 11.4, 664.3, cx_no + 11.4, 687.1))
        sh.finish(color=aks, width=1.25, fill=PUTIH)
        sh.draw_rect(fitz.Rect(cx_no - 8.4, 667.3, cx_no + 8.4, 684.1))
        sh.finish(color=None, fill=aks)
        tw_w.append((cx_no - 2.6, 678.8), label, font=f_bold, fontsize=8.8)
    elif gaya_no == "garis":
        px = cx_no + 5.8
        sh.draw_rect(fitz.Rect(px - 2.2, 667.7, px, 683.7))
        sh.finish(color=None, fill=aks)
        tw_aks.append((px - 14.0, 679.2), label, font=f_bold, fontsize=10.5)
    else:
        sh.draw_circle((cx_no, 675.7), 9.9)
        sh.finish(color=None, fill=aks)
        tw_w.append((cx_no - 2.8, 678.9), label, font=f_bold, fontsize=9.2)


def render_pratinjau_halaman_tema(
    tema_id: str | None,
    palet_hex: dict[str, str] | None = None,
    lebar: int = 340,
    jenis: str = "tabel",
    kustom_aset: dict[str, bytes] | None = None,
) -> bytes:
    """Render pratinjau halaman B5 utuh (tabel / katalog / tim / pengantar) sesuai tema, Warna Tema, & unggahan kustom."""
    tid = normalisasi_tema(tema_id)
    jns = (jenis or "tabel").strip().lower()
    if jns not in ("tabel", "katalog", "tim", "pengantar"):
        jns = "tabel"
    pk = _palet_kunci(palet_hex)
    kustom_map = kustom_aset or {}
    pakai_cache = not kustom_map
    kunci = (f"{tid}:{jns}", pk, lebar)
    if pakai_cache and kunci in _CACHE_MINI:
        return _CACHE_MINI[kunci]

    pal = _palet_rgb(palet_hex)
    info = info_tema(tid)
    gaya_no = info["gaya_nomor"]
    aks, hdr, sub, b1, b2 = pal["aksen"], pal["header"], pal["sub_total"], pal["belang1"], pal["belang2"]
    teks_hdr = warna_teks_kontras(pk[1])
    teks_sub = warna_teks_kontras(pk[2])
    f_reg = fitz.Font("helv")
    f_bold = fitz.Font("hebo")
    f_it = fitz.Font("heit")
    f_bi = fitz.Font("hebi")

    def _raw_slot(slot: str, skala_r: float = 1.8) -> tuple[bytes | None, bool]:
        if slot in kustom_map and kustom_map[slot]:
            return kustom_map[slot], True
        return render_dekor_tema(tid, slot, palet_hex, flip_x=False, skala=skala_r), False

    doc = fitz.open()
    try:
        page = doc.new_page(width=LEBAR_B5, height=TINGGI_B5)
        sh = page.new_shape()
        sh.draw_rect(fitz.Rect(0, 0, LEBAR_B5, TINGGI_B5))
        sh.finish(color=None, fill=PUTIH)
        sh.commit()

        if jns == "katalog":
            raw_k, is_k = _raw_slot("dekor_katalog", 1.8)
            if tid == "bps_2025" and not is_k:
                raw_o = warnai_ornamen_raster("ornamen_katalog.png", pk[0])
                if raw_o:
                    page.insert_image(fitz.Rect(215.5, -0.4, LEBAR_B5, 282.9), stream=raw_o, keep_proportion=False)
            elif raw_k:
                rect_k = fitz.Rect(117.2, 20.8, LEBAR_B5, 164.0) if (tid == "bps_2026" and not is_k) else fitz.Rect(0.0, 0.0, LEBAR_B5, 168.0)
                page.insert_image(rect_k, stream=raw_k, keep_proportion=False)

            tw = fitz.TextWriter(page.rect)
            x0 = 44.0
            tw.append((x0, 298), "Statistik Potensi Desa Kabupaten Belitung 2026", font=f_bold, fontsize=10.2)
            tw.append((x0, 312), "Village Potential Statistics of Belitung Regency 2026", font=f_it, fontsize=9.8)
            tw.append((x0, 326), "Volume 3, 2026", font=f_reg, fontsize=9.4)
            baris_kat = [
                (356, "Katalog/Catalogue: 1105014.1902", f_reg),
                (370, "ISSN. -", f_reg),
                (384, "Nomor Publikasi/Publication Number: 19020.26019", f_reg),
                (408, "Ukuran Buku/Book Size: 17,6 cm x 25 cm", f_reg),
                (422, "Jumlah Halaman/Number of Pages: xxiv+154 Halaman/Pages", f_reg),
                (452, "Penyusun Naskah/Manuscript Drafter", f_bold),
                (465, "Badan Pusat Statistik Kabupaten Belitung", f_reg),
                (478, "BPS-Statistics of Belitung Regency", f_it),
                (504, "Diterbitkan oleh/Published by:", f_bold),
                (517, "©Badan Pusat Statistik Kabupaten Belitung", f_reg),
                (530, "BPS-Statistics of Belitung Regency", f_it),
            ]
            for yy, txt, fnt in baris_kat:
                tw.append((x0, yy), txt, font=fnt, fontsize=8.8)
            tw.write_text(page, color=HITAM)

            sh_k = page.new_shape()
            for yy, lw in ((588, 380), (600, 356), (618, 372), (630, 310)):
                sh_k.draw_rect(fitz.Rect(x0, yy, x0 + lw, yy + 5.0))
                sh_k.finish(color=None, fill=(0.88, 0.89, 0.90))
            sh_k.commit()

        elif jns == "tim":
            raw_t, is_k = _raw_slot("dekor_tim", 1.8)
            if tid == "bps_2025" and not is_k:
                raw_o1 = warnai_ornamen_raster("ornamen_tim.png", pk[0], flip_x=True)
                raw_o2 = warnai_ornamen_raster("ornamen_tim.png", pk[0], flip_x=True, rot180=True)
                if raw_o1:
                    page.insert_image(fitz.Rect(0.0, -0.4, 141.7, 141.2), stream=raw_o1, keep_proportion=False)
                if raw_o2:
                    page.insert_image(fitz.Rect(357.2, 567.0, LEBAR_B5, TINGGI_B5), stream=raw_o2, keep_proportion=False)
            elif raw_t:
                rect_t = fitz.Rect(0.0, 486.5, LEBAR_B5, 681.9) if (tid == "bps_2026" and not is_k) else fitz.Rect(0.0, TINGGI_B5 - 195.0, LEBAR_B5, TINGGI_B5)
                page.insert_image(rect_t, stream=raw_t, keep_proportion=False)

            tw_a = fitz.TextWriter(page.rect)
            tw_h = fitz.TextWriter(page.rect)
            cx = LEBAR_B5 / 2.0 + 8.0

            def _tengah(tw_obj: fitz.TextWriter, y_pos: float, txt: str, fnt: fitz.Font, sz: float) -> None:
                w_tx = fnt.text_length(txt, fontsize=sz)
                tw_obj.append((cx - w_tx / 2.0, y_pos), txt, font=fnt, fontsize=sz)

            _tengah(tw_a, 108, "Tim Penyusun", f_bold, 29.0)
            _tengah(tw_a, 134, "Compilers", f_bi, 19.0)
            _tengah(tw_h, 164, "Statistik Potensi Desa Kabupaten Belitung 2026", f_bold, 9.2)
            _tengah(tw_h, 177, "Village Potential Statistics of Belitung Regency 2026", f_it, 9.0)
            _tengah(tw_h, 190, "Volume 3, 2026", f_reg, 8.8)

            peran = [
                ("Pengarah / Director", "Kepala BPS Kabupaten Belitung"),
                ("Penanggung Jawab / Person in Charge", "Ketua Tim Statistik Sosial"),
                ("Penyunting / Editors", "Tim Penyunting BPS Kabupaten Belitung"),
                ("Pengolah Data & Penulis Naskah", "Tim Podes BPS Kabupaten Belitung"),
                ("Penata Letak / Layouters", "Tim IPDS BPS Kabupaten Belitung"),
            ]
            for pi, (jd, nm) in enumerate(peran):
                yp = 224 + pi * 52
                _tengah(tw_h, yp, jd, f_bold, 9.0)
                _tengah(tw_h, yp + 14, nm, f_reg, 8.8)
            tw_a.write_text(page, color=aks)
            tw_h.write_text(page, color=HITAM)

        elif jns == "pengantar":
            raw_p, is_k = _raw_slot("dekor_pengantar", 1.8)
            sh_p = page.new_shape()
            if tid == "bps_2025" and not is_k:
                sh_p.draw_rect(fitz.Rect(0, 0, 44.4, TINGGI_B5))
                sh_p.finish(color=None, fill=hdr)
                sh_p.commit()
            elif tid == "bps_2026" and not is_k:
                sh_p.draw_rect(fitz.Rect(0, 0, 18.4, TINGGI_B5))
                sh_p.finish(color=None, fill=aks)
                sh_p.commit()
                if raw_p:
                    page.insert_image(fitz.Rect(-1.0, 0.0, 160.2, 461.1), stream=raw_p, keep_proportion=False)
            else:
                sh_p.draw_rect(fitz.Rect(0, 0, 14.0, TINGGI_B5))
                sh_p.finish(color=None, fill=aks)
                sh_p.commit()
                if raw_p:
                    page.insert_image(fitz.Rect(0.0, 0.0, 64.0, 461.1), stream=raw_p, keep_proportion=False)

            # Siluet area foto Kepala BPS + teks Kata Pengantar + lencana nomor halaman v
            sh_b = page.new_shape()
            sh_b.draw_circle((82, 338), 34)
            sh_b.finish(color=None, fill=(0.80, 0.82, 0.85))
            sh_b.draw_polyline([(12, TINGGI_B5), (12, 430), (36, 386), (128, 386), (154, 430), (156, TINGGI_B5)])
            sh_b.finish(color=None, fill=(0.85, 0.86, 0.89), closePath=True)
            for li in range(4):
                lx = 114 if li < 3 else 78
                sh_b.draw_rect(fitz.Rect(lx, 178 + li * 16, 458, 183.5 + li * 16))
                sh_b.finish(color=None, fill=(0.84, 0.85, 0.87))
            for li in range(12):
                lw = 195 if li in (5, 11) else 280
                sh_b.draw_rect(fitz.Rect(178, 266 + li * 16, 178 + lw, 271.5 + li * 16))
                sh_b.finish(color=None, fill=(0.88, 0.89, 0.91))

            tw_a = fitz.TextWriter(page.rect)
            tw_w = fitz.TextWriter(page.rect)
            tw_h = fitz.TextWriter(page.rect)
            tw_a.append((78, 114), "Kata", font=f_bold, fontsize=29.0)
            tw_a.append((78, 148), "Pengantar", font=f_bold, fontsize=29.0)
            tw_a.append((76, 214), "S", font=f_reg, fontsize=50.0)
            tw_h.append((265, 532), "Belitung, Desember 2026", font=f_bold, fontsize=9.2)
            tw_h.append((248, 546), "Kepala BPS Kabupaten Belitung", font=f_bold, fontsize=9.2)
            tw_h.append((284, 608), "Baiq Kurniawati", font=f_bold, fontsize=9.2)

            if tid == "bps_2025":
                sh_b.draw_rect(fitz.Rect(LEBAR_B5 - 51.8, 673.3, LEBAR_B5, 696.4))
                sh_b.finish(color=None, fill=aks)
                sh_b.draw_circle((LEBAR_B5 - 51.8, 684.85), 11.55)
                sh_b.finish(color=None, fill=aks)
                tw_w.append((LEBAR_B5 - 35.0, 688.2), "v", font=f_bold, fontsize=9.5)
            else:
                _gambar_lencana_nomor(page, sh_b, tw_w, tw_a, gaya_no, 453.2, aks, f_bold, "v")
            sh_b.commit()
            tw_w.write_text(page, color=PUTIH)
            tw_a.write_text(page, color=aks)
            tw_h.write_text(page, color=HITAM)

        else:
            # 1. Dekorasi atas (halaman tabel)
            raw_h, is_kh = _raw_slot("dekor_header", 1.8)
            if tid == "bps_2025" and not is_kh:
                raw_sudut = warnai_ornamen_raster("ornamen_sudut.png", pk[0], flip_x=False)
                if raw_sudut:
                    page.insert_image(fitz.Rect(LEBAR_B5 - 64.0, 0.0, LEBAR_B5, 64.0), stream=raw_sudut, keep_proportion=False)
                elif raw_h:
                    page.insert_image(fitz.Rect(0.0, 0.0, LEBAR_B5, 34.0), stream=raw_h, keep_proportion=False)
            elif tid == "bps_2026" and not is_kh:
                if raw_h:
                    page.insert_image(fitz.Rect(0.0, -20.0, LEBAR_B5, 37.0), stream=raw_h, keep_proportion=False)
            elif raw_h:
                page.insert_image(fitz.Rect(0.0, 0.0, LEBAR_B5, 34.0), stream=raw_h, keep_proportion=False)

            # 2. Miniatur blok Judul & Tabel BPS 1.1 yang presisi
            x0, x1 = 56.7, LEBAR_B5 - 39.7
            wt = x1 - x0

            sh2 = page.new_shape()
            tw = fitz.TextWriter(page.rect)
            tw.append((x0, 92), "Tabel", font=f_bold, fontsize=9.5)
            tw.append((x0, 104), "Table", font=f_bi, fontsize=9.5)
            tw.append((x0 + 44, 98), "1.1", font=f_bold, fontsize=9.5)
            tw.append((x0 + 74, 92), "Banyaknya Desa/Kelurahan Menurut Kecamatan, 2026", font=f_bold, fontsize=9.2)
            tw.append((x0 + 74, 104), "Number of Villages/Subdistricts by District, 2026", font=f_bi, fontsize=9.0)
            sh2.draw_line((x0, 95), (x0 + 28, 95))
            sh2.finish(color=HITAM, width=0.6)

            y = 122.0
            h_hdr = 44.0
            sh2.draw_rect(fitz.Rect(x0, y, x1, y + h_hdr))
            sh2.finish(color=None, fill=hdr)
            y += h_hdr
            sh2.draw_rect(fitz.Rect(x0, y, x1, y + 14.0))
            sh2.finish(color=None, fill=sub)
            y += 14.0
            sh2.draw_rect(fitz.Rect(x0, y, x1, y + 5.0))
            sh2.finish(color=None, fill=b1)
            y += 5.0
            baris_contoh = [
                ("Membalong", "12", "–", "–", "12"),
                ("Tanjungpandan", "9", "7", "–", "16"),
                ("Badau", "7", "–", "–", "7"),
                ("Sijuk", "10", "–", "–", "10"),
                ("Selat Nasik", "4", "–", "–", "4"),
            ]
            col_x = [x0, x0 + 132, x0 + 200, x0 + 268, x0 + 336, x1]
            for ri, (kec, v1, v2, v3, vt) in enumerate(baris_contoh):
                bg = b2 if ri % 2 == 0 else b1
                sh2.draw_rect(fitz.Rect(x0, y, x1, y + 18.0))
                sh2.finish(color=None, fill=bg)
                tw.append((x0 + 8, y + 12.5), kec, font=f_reg, fontsize=8.8)
                for ci, val in enumerate((v1, v2, v3, vt), start=1):
                    cx = (col_x[ci] + col_x[ci + 1]) / 2.0 - 4.0
                    tw.append((cx, y + 12.5), val, font=f_reg, fontsize=8.8)
                y += 18.0
            sh2.draw_rect(fitz.Rect(x0, y, x1, y + 5.0))
            sh2.finish(color=None, fill=b1)
            y += 5.0
            sh2.draw_rect(fitz.Rect(x0, y, x1, y + 20.0))
            sh2.finish(color=None, fill=sub)
            y_tot = y
            y += 20.0

            y_pt = y + 48.0
            sh2.draw_line((x0, y_pt - 18), (x1, y_pt - 18))
            sh2.finish(color=ABU_NETRAL, width=1.0)
            tw_aks = fitz.TextWriter(page.rect)
            tw_aks.append((x0, y_pt), "Penjelasan Teknis", font=f_bold, fontsize=11.5)
            tw_aks.append((x0 + wt * 0.52, y_pt), "Technical Notes", font=f_bi, fontsize=11.5)
            for li in range(11):
                yl = y_pt + 20.0 + li * 16.0
                sh2.draw_rect(fitz.Rect(x0, yl, x0 + wt * (0.45 if li % 4 != 3 else 0.31), yl + 5.0))
                sh2.finish(color=None, fill=(0.86, 0.86, 0.88))
                sh2.draw_rect(fitz.Rect(x0 + wt * 0.52, yl, x0 + wt * (0.98 if li % 4 != 3 else 0.84), yl + 5.0))
                sh2.finish(color=None, fill=(0.89, 0.89, 0.91))

            # 3. Dekorasi bawah + Lencana nomor halaman sesuai gaya tema
            tw_w = fitz.TextWriter(page.rect)
            raw_f, is_kf = _raw_slot("dekor_footer", 1.8)
            if tid == "bps_2025" and not is_kf:
                sh2.draw_rect(fitz.Rect(LEBAR_B5 - 51.8, 673.3, LEBAR_B5, 696.4))
                sh2.finish(color=None, fill=aks)
                sh2.draw_circle((LEBAR_B5 - 51.8, 684.85), 11.55)
                sh2.finish(color=None, fill=aks)
                sh2.commit()
                tw_w.append((LEBAR_B5 - 35.0, 688.2), "8", font=f_bold, fontsize=9.5)
                tw_aks.append((x0, 688.0), "KETERANGAN UMUM DESA", font=f_bold, fontsize=7.5)
            else:
                if raw_f:
                    page.insert_image(fitz.Rect(339.1, 660.2, 449.1, 686.0), stream=raw_f, keep_proportion=False)
                _gambar_lencana_nomor(page, sh2, tw_w, tw_aks, gaya_no, 453.2, aks, f_bold, "8")
                sh2.commit()
                tw_aks.append((x0, 675.5), "KETERANGAN UMUM DESA", font=f_bold, fontsize=6.4)
                tw_aks.append((x0, 684.0), "GENERAL INFORMATION OF THE VILLAGE", font=f_bi, fontsize=6.4)

            tw_w.write_text(page, color=PUTIH)

            tw_hdr = fitz.TextWriter(page.rect)
            for ci, (lid, len_) in enumerate(
                (("Kecamatan", "District"), ("Desa", "Village"), ("Kelurahan", "Subdistrict"), ("UPT/SPT", ""), ("Jumlah", "Total"))
            ):
                cx = col_x[ci] + 10
                tw_hdr.append((cx, 141), lid, font=f_bold, fontsize=8.2)
                if len_:
                    tw_hdr.append((cx, 152), len_, font=f_bi, fontsize=7.6)
            tw_hdr.write_text(page, color=teks_hdr)

            tw_sub = fitz.TextWriter(page.rect)
            for ci in range(5):
                tw_sub.append(((col_x[ci] + col_x[ci + 1]) / 2.0 - 6.0, 176), f"({ci + 1})", font=f_bold, fontsize=7.4)
            tw_sub.append((x0 + 36, y_tot + 13.5), "Belitung", font=f_bold, fontsize=8.8)
            for ci, val in enumerate(("42", "7", "–", "49"), start=1):
                tw_sub.append(((col_x[ci] + col_x[ci + 1]) / 2.0 - 5.0, y_tot + 13.5), val, font=f_bold, fontsize=8.8)
            tw_sub.write_text(page, color=teks_sub)

            tw.write_text(page, color=HITAM)
            tw_aks.write_text(page, color=aks)

        skala = lebar / LEBAR_B5
        raw = page.get_pixmap(matrix=fitz.Matrix(skala, skala), alpha=False).tobytes("png")
    finally:
        doc.close()

    if pakai_cache:
        _CACHE_MINI[kunci] = raw
    return raw
