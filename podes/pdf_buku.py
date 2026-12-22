"""Penyusun buku publikasi B5 PDF (17,6 × 25,0 cm) dua-lintas tanpa Adobe InDesign."""
from __future__ import annotations

import colorsys
import io
import json
import os
import re
from pathlib import Path
from typing import Callable

import pymupdf as fitz
from PIL import Image, ImageOps

from .data import GudangData
from .dekorasi import info_tema, normalisasi_tema, render_dekor_tema, warnai_ornamen_raster
from .desain import SimpananDesain
from .katalog import Bab, Katalog, Kolom, PanelTabel, Tabel
from .lokasi import TEMPLATE_BAWAAN
from .naskah import LABEL_BAWAAN, SimpananNaskah
from .ringkasan import SimpananRingkasan
from .warna import SimpananWarna, hex_ke_rgb, warna_teks_kontras

LEBAR_B5 = 498.898
TINGGI_B5 = 708.661

MARGIN_DALAM = 56.7
MARGIN_LUAR = 39.7
KONTEN_LEBAR = LEBAR_B5 - MARGIN_DALAM - MARGIN_LUAR  # 402.498 pt
Y_ATAS = 64.0
Y_BAWAH = 654.0

HITAM = (0.137, 0.122, 0.125)  # #231F20
ABU = (0.36, 0.36, 0.38)
GARIS = (0.82, 0.82, 0.84)
PUTIH = (1.0, 1.0, 1.0)
MERAH_KOSONG = (1.0, 0.87, 0.87)

_FONT_CACHE: dict[str, fitz.Font] = {}
_ADVANCE_CACHE: dict[int, dict[str, float]] = {}
_PENJELASAN_CACHE: dict | None = None
_ORNAMEN_CACHE: dict[tuple[str, str, bool, bool], bytes] = {}
_IKON_BAB_CACHE: dict | None = None


def _lebar_teks(teks: str, font: fitz.Font, ukuran: float) -> float:
    """Ukur lebar teks sangat cepat dengan cache glyph_advance per huruf."""
    if not teks:
        return 0.0
    fid = id(font)
    cache = _ADVANCE_CACHE.get(fid)
    if cache is None:
        cache = {}
        _ADVANCE_CACHE[fid] = cache
    tot = 0.0
    for ch in teks:
        adv = cache.get(ch)
        if adv is None:
            try:
                adv = float(font.glyph_advance(ord(ch)))
            except Exception:
                adv = float(font.text_length(ch, fontsize=1.0))
            cache[ch] = adv
        tot += adv
    return tot * ukuran


def _muat_font() -> dict[str, fitz.Font]:
    if _FONT_CACHE:
        return _FONT_CACHE
    fd = TEMPLATE_BAWAAN / "fonts"
    peta = {
        "m_reg": "Montserrat-Regular.ttf",
        "m_it": "Montserrat-Italic.ttf",
        "m_semi": "Montserrat-SemiBold.ttf",
        "m_semi_it": "Montserrat-SemiBoldItalic.ttf",
        "m_bold": "Montserrat-Bold.ttf",
        "m_bold_it": "Montserrat-BoldItalic.ttf",
        "s_reg": "Segoe UI.ttf",
        "s_it": "Segoe UI Italic.ttf",
        "s_bold": "Segoe UI Bold.ttf",
        "s_bold_it": "Segoe UI Bold Italic.ttf",
    }
    for k, fn in peta.items():
        p = fd / fn
        _FONT_CACHE[k] = fitz.Font(fontfile=str(p)) if p.exists() else fitz.Font("helv")
    return _FONT_CACHE


def _muat_penjelasan() -> dict:
    global _PENJELASAN_CACHE
    if _PENJELASAN_CACHE is None:
        p = TEMPLATE_BAWAAN / "penjelasan_teknis.json"
        _PENJELASAN_CACHE = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _PENJELASAN_CACHE


def _romawi(n: int) -> str:
    if n <= 0:
        return ""
    peta = (
        (1000, "m"),
        (900, "cm"),
        (500, "d"),
        (400, "cd"),
        (100, "c"),
        (90, "xc"),
        (50, "l"),
        (40, "xl"),
        (10, "x"),
        (9, "ix"),
        (5, "v"),
        (4, "iv"),
        (1, "i"),
    )
    hasil = []
    sisa = n
    for val, sym in peta:
        while sisa >= val:
            hasil.append(sym)
            sisa -= val
    return "".join(hasil)


def _subs_teks(teks: str, edisi: int, wil: dict, tahun_tabel: int | None = None) -> str:
    t = str(tahun_tabel if tahun_tabel is not None else edisi)
    hasil = (
        (teks or "")
        .replace("{tahun}", t)
        .replace("{tahun_lalu}", str(edisi - 1))
        .replace("{kabupaten}", wil.get("nama_kab_lengkap", "Kabupaten Belitung"))
        .replace("{kabupaten_en}", wil.get("nama_kab_en", "Belitung Regency"))
    )
    if edisi != 2026:
        hasil = (
            hasil.replace("PODES2026", f"PODES{edisi}")
            .replace("Mei 2026", f"Mei {edisi}")
            .replace("May 2026", f"May {edisi}")
            .replace("Province 2026", f"Province {edisi}")
        )
    return hasil


def _bungkus(teks: str, font: fitz.Font, ukuran: float, lebar_maks: float) -> list[str]:
    """Bungkus teks ke beberapa baris sesuai lebar maksimum dalam poin."""
    if not teks:
        return [""]
    baris_out: list[str] = []
    for parag in teks.split("\n"):
        kata_raw = parag.split()
        # Pecah token berslash panjang ('Pabrik/Industri/Usaha') menjadi token terbungkus rapi
        kata_list: list[str] = []
        for k in kata_raw:
            if "/" in k and _lebar_teks(k, font, ukuran) > lebar_maks:
                bag = k.split("/")
                for bi, b in enumerate(bag):
                    kata_list.append(b + ("/" if bi < len(bag) - 1 else ""))
            else:
                kata_list.append(k)
        if not kata_list:
            baris_out.append("")
            continue
        baris = kata_list[0]
        for kata in kata_list[1:]:
            uji = f"{baris} {kata}"
            if _lebar_teks(uji, font, ukuran) <= lebar_maks:
                baris = uji
            else:
                # Pecah kata yang sangat panjang bila melebihi lebar kotak
                if _lebar_teks(baris, font, ukuran) > lebar_maks and len(baris) > 4:
                    baris_out.extend(_pecah_kata_panjang(baris, font, ukuran, lebar_maks))
                else:
                    baris_out.append(baris)
                baris = kata
        if _lebar_teks(baris, font, ukuran) > lebar_maks and len(baris) > 4:
            baris_out.extend(_pecah_kata_panjang(baris, font, ukuran, lebar_maks))
        else:
            baris_out.append(baris)
    return baris_out or [""]


def _superskrip_catatan(teks: str) -> str:
    """Ubah penanda catatan kaki 'Kecamatan 1' / 'District 1' menjadi superskrip ¹."""
    t = re.sub(r"\b(Kecamatan|District|Desa/Kelurahan)\s*1\b", r"\1¹", teks)
    t = re.sub(r"^(Catatan:\s*)1\s+", r"\1¹", t)
    t = re.sub(r"^(Note:\s*)1\s+", r"\1¹", t)
    return t


def _ornamen_berwarna(nama_berkas: str, hex_aksen: str, flip_x: bool = False, rot180: bool = False) -> bytes | None:
    """Muat PNG ornamen resmi BPS Podes dan sesuaikan rona/kecerahan sesuai Warna Tema."""
    return warnai_ornamen_raster(nama_berkas, hex_aksen, flip_x=flip_x, rot180=rot180)


def _gambar_ikon_bab(page: fitz.Page, x: float, y: float, warna: tuple[float, float, float]) -> None:
    """Gambar ikon lencana desa vektor 8-jalur resmi BPS Podes di running head bab."""
    global _IKON_BAB_CACHE
    if _IKON_BAB_CACHE is None:
        p = TEMPLATE_BAWAAN / "aset_bawaan" / "ikon_bab.json"
        _IKON_BAB_CACHE = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"paths": []}
    paths = _IKON_BAB_CACHE.get("paths", [])
    if not paths:
        return
    sh = page.new_shape()
    for ent in paths:
        for it in ent.get("items", []):
            op = it[0]
            if op == "l":
                sh.draw_line((x + it[1][0], y + it[1][1]), (x + it[2][0], y + it[2][1]))
            elif op == "c":
                sh.draw_bezier(
                    (x + it[1][0], y + it[1][1]),
                    (x + it[2][0], y + it[2][1]),
                    (x + it[3][0], y + it[3][1]),
                    (x + it[4][0], y + it[4][1]),
                )
            elif op == "re":
                r = it[1]
                sh.draw_rect(fitz.Rect(x + r[0], y + r[1], x + r[2], y + r[3]))
        sh.finish(color=None, fill=warna, closePath=ent.get("closePath", False), even_odd=ent.get("even_odd", False))
    sh.commit()


def _gambar_kapsul_sudut(
    page: fitz.Page,
    sudut: str,
    aksen: tuple[float, float, float],
    kuning: tuple[float, float, float],
    skala: float = 1.0,
) -> None:
    """Cadangan vektor bila PNG ornamen tidak tersedia."""
    sh = page.new_shape()
    garis = [
        (-10.0, 26.0, 32.0, -16.0, 15.0, aksen),
        (-10.0, 52.0, 58.0, -16.0, 13.5, kuning),
        (18.0, 50.0, 74.0, -6.0, 9.5, aksen),
        (6.0, 74.0, 42.0, 38.0, 8.5, kuning),
    ]
    titik = (22.0, 82.0, 4.2, aksen)

    def pt(dx: float, dy: float) -> tuple[float, float]:
        sx, sy = dx * skala, dy * skala
        if sudut == "kanan_atas":
            return (LEBAR_B5 - sx, sy)
        if sudut == "kiri_atas":
            return (sx, sy)
        if sudut == "kanan_bawah":
            return (LEBAR_B5 - sx, TINGGI_B5 - sy)
        return (sx, TINGGI_B5 - sy)

    for x1, y1, x2, y2, w_g, col in garis:
        sh.draw_line(pt(x1, y1), pt(x2, y2))
        sh.finish(color=col, width=w_g * skala, lineCap=1)
    cx, cy = pt(titik[0], titik[1])
    sh.draw_circle((cx, cy), titik[2] * skala)
    sh.finish(color=None, fill=titik[3])
    sh.commit()


def _pecah_kata_panjang(kata: str, font: fitz.Font, ukuran: float, lebar_maks: float) -> list[str]:
    potongan: list[str] = []
    sisa = kata
    while sisa:
        if _lebar_teks(sisa, font, ukuran) <= lebar_maks or len(sisa) <= 2:
            potongan.append(sisa)
            break
        n = len(sisa) - 1
        while n > 1 and _lebar_teks(sisa[:n] + "-", font, ukuran) > lebar_maks:
            n -= 1
        potongan.append(sisa[:n] + "-")
        sisa = sisa[n:]
    return potongan


class _TulisHalaman:
    """Batch TextWriter per warna pada satu halaman agar embedding font cepat dan bersih."""

    def __init__(self, page: fitz.Page, aktif: bool = True):
        self.page = page
        self.aktif = aktif
        self._writers: dict[tuple[float, float, float], fitz.TextWriter] = {}

    def _tw(self, warna: tuple[float, float, float]) -> fitz.TextWriter:
        k = (round(warna[0], 4), round(warna[1], 4), round(warna[2], 4))
        tw = self._writers.get(k)
        if tw is None:
            tw = fitz.TextWriter(self.page.rect)
            self._writers[k] = tw
        return tw

    def teks(
        self,
        x: float,
        y: float,
        teks: str,
        font: fitz.Font,
        ukuran: float,
        warna: tuple[float, float, float] = HITAM,
        rata: str = "kiri",
        lebar: float = 0.0,
    ) -> None:
        if not self.aktif or not teks:
            return
        tx = x
        if rata == "kanan":
            w = _lebar_teks(teks, font, ukuran)
            tx = (x + lebar - w) if lebar > 0 else (x - w)
        elif rata == "tengah":
            w = _lebar_teks(teks, font, ukuran)
            tx = x + (lebar - w) / 2.0
        self._tw(warna).append((tx, y), teks, font=font, fontsize=ukuran)

    def teks_justify(
        self,
        x: float,
        y: float,
        teks: str,
        font: fitz.Font,
        ukuran: float,
        lebar: float,
        warna: tuple[float, float, float] = HITAM,
    ) -> None:
        """Tulis satu baris teks rata kiri-kanan (justify) penuh sesuai lebar kotak."""
        if not self.aktif or not teks:
            return
        kata = teks.split()
        if len(kata) <= 1 or lebar <= 0:
            self.teks(x, y, teks, font, ukuran, warna)
            return
        lebar_kata = [_lebar_teks(k, font, ukuran) for k in kata]
        tot_kata = sum(lebar_kata)
        sisa = lebar - tot_kata
        gap = sisa / (len(kata) - 1)
        sp_norm = _lebar_teks(" ", font, ukuran)
        # Jaga agar baris yang terlalu renggang atau melampaui batas tidak rusak
        if gap < sp_norm * 0.55 or gap > ukuran * 4.5:
            self.teks(x, y, teks, font, ukuran, warna)
            return
        tw = self._tw(warna)
        cx = x
        for i, k in enumerate(kata):
            tw.append((cx, y), k, font=font, fontsize=ukuran)
            cx += lebar_kata[i] + gap

    def teks_justify_campur(
        self,
        x: float,
        y: float,
        token: list[tuple[str, fitz.Font]],
        ukuran: float,
        lebar: float,
        justify: bool = True,
        warna: tuple[float, float, float] = HITAM,
    ) -> None:
        """Tulis satu baris teks multi-font (mis. biasa + miring), opsional rata kiri-kanan."""
        if not self.aktif or not token:
            return
        lebar_kata = [_lebar_teks(k, fk, ukuran) for k, fk in token]
        sp_norm = _lebar_teks(" ", token[0][1], ukuran)
        if justify and len(token) > 1 and lebar > 0:
            gap = (lebar - sum(lebar_kata)) / (len(token) - 1)
            if gap < sp_norm * 0.55 or gap > ukuran * 2.2:
                gap = sp_norm
        else:
            gap = sp_norm
        tw = self._tw(warna)
        cx = x
        for i, (k, fk) in enumerate(token):
            tw.append((cx, y), k, font=fk, fontsize=ukuran)
            cx += lebar_kata[i] + gap

    def selesai(self) -> None:
        if not self.aktif:
            return
        for warna, tw in self._writers.items():
            tw.write_text(self.page, color=warna)
        self._writers.clear()


class _PenyusunBuku:
    def __init__(
        self,
        gudang: GudangData,
        desain: SimpananDesain,
        ringkasan: SimpananRingkasan,
        warna: SimpananWarna,
        edisi: int,
        latihan: bool = False,
        tandai_kosong: bool = False,
        progres_cb: Callable[[int, str], None] | None = None,
        naskah: SimpananNaskah | None = None,
        muat_semua_tabel: bool = True,
        draf_info_desain: dict | None = None,
        draf_ringkasan: dict | None = None,
        draf_penjelasan_bagian: tuple[str, dict] | None = None,
        draf_pustaka: list[str] | None = None,
        draf_label: dict | None = None,
        draf_bab: tuple[int, dict] | None = None,
        draf_tabel: tuple[str, dict] | None = None,
    ):
        self.gudang = gudang
        self.desain = desain
        self.ringkasan = ringkasan
        self.warna_simpan = warna
        self.edisi = edisi
        self.latihan = latihan
        self.tandai_kosong = tandai_kosong
        self.progres_cb = progres_cb
        self.naskah = naskah

        self.katalog: Katalog = naskah.katalog_efektif() if naskah is not None else gudang.katalog
        self.wil = gudang.wilayah(edisi)
        self.info_desain = draf_info_desain if draf_info_desain is not None else desain.baca(edisi)
        self.tema_dekor = normalisasi_tema(self.info_desain.get("tema_dekorasi"))
        self.info_tema_dekor = info_tema(self.tema_dekor)
        self.teks_ringkasan = draf_ringkasan if draf_ringkasan is not None else ringkasan.ambil(edisi)
        self.palet_hex = warna.baca()
        self.palet = {k: hex_ke_rgb(v) for k, v in self.palet_hex.items()}
        self.teks_header = warna_teks_kontras(self.palet_hex["header"])
        self.teks_subtotal = warna_teks_kontras(self.palet_hex["sub_total"])
        self.fonts = _muat_font()
        self.penjelasan = naskah.penjelasan_efektif() if naskah is not None else _muat_penjelasan()
        if draf_penjelasan_bagian is not None:
            bag_d, blok_d = draf_penjelasan_bagian
            self.penjelasan[bag_d] = blok_d
        self._draf_pustaka = draf_pustaka
        self.label = naskah.label_baku()["nilai"] if naskah is not None else dict(LABEL_BAWAAN)
        if draf_label is not None:
            self.label = {**self.label, **{k: str(v) for k, v in draf_label.items() if k in LABEL_BAWAAN and v is not None}}
        self._draf_bab = draf_bab
        self._draf_tabel = draf_tabel

        # Pre-ambil data semua 63 tabel sekali saja (dilewati pada pratinjau cepat 1 bagian)
        self.data_tabel: dict[str, dict] = {}
        self.sel_kosong_total = 0
        if muat_semua_tabel:
            for t in self.katalog.tabel:
                d = gudang.ambil_tabel(edisi, t.id)
                self.data_tabel[t.id] = d
                if t.id != "lampiran_1":
                    self.sel_kosong_total += d["kosong"]

        self._cache_aset_bytes: dict[str, tuple[str, bytes]] = {}
        self._cache_dekor_kustom: dict[tuple[str, bool, bool], bytes] = {}
        self._kues_path = desain.path_aset("kuesioner")
        self._tulis_aktif = True

    def _buat_tw(self, page: fitz.Page) -> _TulisHalaman:
        return _TulisHalaman(page, aktif=self._tulis_aktif)

    def _lapor(self, persen: int, pesan: str) -> None:
        if self.progres_cb:
            try:
                self.progres_cb(persen, pesan)
            except Exception:
                pass

    def _ambil_aset(self, slot: str) -> tuple[str, bytes] | None:
        if slot not in self._cache_aset_bytes:
            p = self.desain.path_aset(slot)
            if p and p.exists():
                self._cache_aset_bytes[slot] = (p.suffix.lower(), p.read_bytes())
            else:
                self._cache_aset_bytes[slot] = ("", b"")
        ext, raw = self._cache_aset_bytes[slot]
        return (ext, raw) if raw else None

    def _tempel_penuh(self, page: fitz.Page, slot: str, judul_cadangan: str = "") -> None:
        if not self._tulis_aktif:
            return
        aset = self._ambil_aset(slot)
        rect = fitz.Rect(0, 0, LEBAR_B5, TINGGI_B5)
        if aset:
            ext, raw = aset
            if ext == ".pdf":
                src = fitz.open(stream=raw, filetype="pdf")
                try:
                    if len(src) > 0:
                        page.show_pdf_page(rect, src, 0, keep_proportion=False)
                finally:
                    src.close()
                return
            try:
                page.insert_image(rect, stream=raw, keep_proportion=False)
                return
            except Exception:
                pass
        # Fallback vektor rapi bila aset tidak tersedia
        page.draw_rect(rect, color=None, fill=self.palet["aksen"])
        tw = self._buat_tw(page)
        tw.teks(40, 290, judul_cadangan or slot.upper(), self.fonts["m_bold"], 22, PUTIH, "tengah", LEBAR_B5 - 80)
        tw.teks(
            40,
            325,
            f"Statistik Potensi Desa {self.wil.get('nama_kab_lengkap', 'Kabupaten Belitung')} {self.edisi}",
            self.fonts["m_semi"],
            12,
            PUTIH,
            "tengah",
            LEBAR_B5 - 80,
        )
        tw.selesai()

    def _tambah_watermark(self, page: fitz.Page) -> None:
        if not self._tulis_aktif or not self.latihan:
            return
        tw = fitz.TextWriter(page.rect)
        f = self.fonts["m_bold"]
        teks = "LATIHAN"
        w = _lebar_teks(teks, f, 74)
        cx, cy = LEBAR_B5 / 2.0, TINGGI_B5 / 2.0
        tw.append((cx - w / 2.0, cy + 24), teks, font=f, fontsize=74)
        tw.write_text(
            page,
            color=(0.75, 0.16, 0.16),
            opacity=0.14,
            morph=(fitz.Point(cx, cy), fitz.Matrix(35)),
        )

    def _x_konten(self, nomor_fisik_1based: int) -> tuple[float, float]:
        if nomor_fisik_1based % 2 == 1:
            return (MARGIN_DALAM, LEBAR_B5 - MARGIN_LUAR)
        return (MARGIN_LUAR, LEBAR_B5 - MARGIN_DALAM)

    def _tempel_ornamen(
        self,
        page: fitz.Page,
        nama_berkas: str,
        rect: fitz.Rect,
        sudut_cadangan: str,
        flip_x: bool = False,
        rot180: bool = False,
        skala_cadangan: float = 1.0,
    ) -> None:
        if not self._tulis_aktif:
            return
        raw = _ornamen_berwarna(nama_berkas, self.palet_hex["aksen"], flip_x=flip_x, rot180=rot180)
        if raw:
            page.insert_image(rect, stream=raw, keep_proportion=False)
        else:
            _gambar_kapsul_sudut(page, sudut_cadangan, self.palet["aksen"], self.palet["header"], skala=skala_cadangan)

    def _tempel_dekor(
        self,
        page: fitz.Page,
        slot: str,
        rect: fitz.Rect,
        flip_x: bool = False,
        rot180: bool = False,
    ) -> bool:
        """Tempel dekorasi pinggir resmi 2026 atau unggahan kustom pengguna.

        Unggahan kustom dirender apa adanya tanpa pergeseran rona warna tema;
        aset bawaan otomatis menyesuaikan Warna Tema sambil menjaga area abu-abu netral.
        """
        if not self._tulis_aktif:
            return True
        kustom = self.desain._cari_kustom_slot(slot)
        if kustom is not None and kustom.exists():
            kunci = (slot, flip_x, rot180)
            raw = self._cache_dekor_kustom.get(kunci)
            if raw is None:
                try:
                    if kustom.suffix.lower() == ".pdf":
                        src = fitz.open(kustom)
                        try:
                            if len(src) == 0:
                                return False
                            pix = src[0].get_pixmap(matrix=fitz.Matrix(3.0, 3.0), alpha=True)
                            raw_base = pix.tobytes("png")
                        finally:
                            src.close()
                        if flip_x or rot180:
                            with Image.open(io.BytesIO(raw_base)) as im0:
                                im = im0.convert("RGBA")
                            if flip_x:
                                im = ImageOps.mirror(im)
                            if rot180:
                                im = im.rotate(180)
                            buf = io.BytesIO()
                            im.save(buf, format="PNG")
                            raw = buf.getvalue()
                        else:
                            raw = raw_base
                    elif not flip_x and not rot180:
                        raw = kustom.read_bytes()
                    else:
                        with Image.open(kustom) as im0:
                            im = im0.convert("RGBA")
                        if flip_x:
                            im = ImageOps.mirror(im)
                        if rot180:
                            im = im.rotate(180)
                        buf = io.BytesIO()
                        im.save(buf, format="PNG")
                        raw = buf.getvalue()
                    self._cache_dekor_kustom[kunci] = raw
                except Exception:
                    raw = None
            if raw:
                page.insert_image(rect, stream=raw, keep_proportion=False)
                return True
            return False

        raw = render_dekor_tema(self.tema_dekor, slot, self.palet_hex, flip_x=flip_x, skala=2.5)
        if raw and rot180:
            with Image.open(io.BytesIO(raw)) as im0:
                im = im0.convert("RGBA").rotate(180)
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            raw = buf.getvalue()
        if raw:
            page.insert_image(rect, stream=raw, keep_proportion=False)
            return True
        return False

    def _hiasan_halaman(
        self,
        page: fitz.Page,
        tw: _TulisHalaman,
        nomor_fisik: int,
        label_hal: str,
        header_kanan_id: str = "",
        footer_kanan_en: str = "",
        mode_bab: bool = False,
        tampil_pita_atas: bool = True,
        tampil_siluet_bawah: bool = True,
    ) -> None:
        if not self._tulis_aktif:
            return
        ganjil = nomor_fisik % 2 == 1
        aksen = self.palet["aksen"]
        kab_id_u = self.wil.get("nama_kab_lengkap", "KABUPATEN BELITUNG").upper()
        kab_en_u = self.wil.get("nama_kab_en", "BELITUNG REGENCY").upper()
        hdr_kiri = _subs_teks(self.label.get("header_id", ""), self.edisi, self.wil).strip() or f"STATISTIK POTENSI DESA {kab_id_u} {self.edisi}"
        ftr_kiri = _subs_teks(self.label.get("footer_en", ""), self.edisi, self.wil).strip() or f"VILLAGE POTENTIAL STATISTICS OF {kab_en_u} {self.edisi}"

        kustom_hdr = self.desain._cari_kustom_slot("dekor_header") is not None
        kustom_ftr = self.desain._cari_kustom_slot("dekor_footer") is not None

        # Mode khusus Resmi BPS 2025 (kapsul sudut + pil nomor halaman tepi)
        if self.tema_dekor == "bps_2025" and not kustom_hdr and not kustom_ftr:
            if tampil_pita_atas:
                if ganjil:
                    self._tempel_ornamen(page, "ornamen_sudut.png", fitz.Rect(LEBAR_B5 - 64.0, 0.0, LEBAR_B5, 64.0), "kanan_atas", flip_x=False, skala_cadangan=0.82)
                else:
                    self._tempel_ornamen(page, "ornamen_sudut.png", fitz.Rect(0.0, 0.0, 64.0, 64.0), "kiri_atas", flip_x=True, skala_cadangan=0.82)
            sh = page.new_shape()
            if not ganjil:
                sh.draw_rect(fitz.Rect(0, 673.3, 51.8, 696.4))
                sh.finish(color=None, fill=aksen)
                sh.draw_circle((51.8, 684.85), 11.55)
                sh.finish(color=None, fill=aksen)
                sh.commit()
                tw.teks(0, 688.0, label_hal, self.fonts["m_bold"], 9.0, PUTIH, "tengah", 63.4)
                if mode_bab:
                    _gambar_ikon_bab(page, 60.0, 32.8, aksen)
                    tw.teks(85.5, 45.2, hdr_kiri, self.fonts["m_semi"], 8.0, aksen, "kiri")
                    tw.teks(70.0, 688.0, ftr_kiri, self.fonts["m_semi_it"], 8.0, aksen, "kiri")
            else:
                sh.draw_rect(fitz.Rect(LEBAR_B5 - 51.8, 673.3, LEBAR_B5, 696.4))
                sh.finish(color=None, fill=aksen)
                sh.draw_circle((LEBAR_B5 - 51.8, 684.85), 11.55)
                sh.finish(color=None, fill=aksen)
                sh.commit()
                tw.teks(LEBAR_B5 - 63.4, 688.0, label_hal, self.fonts["m_bold"], 9.0, PUTIH, "tengah", 63.4)
                if mode_bab:
                    _gambar_ikon_bab(page, 416.5, 32.8, aksen)
                    tw.teks(413.5, 45.2, header_kanan_id.upper(), self.fonts["m_semi"], 8.0, aksen, "kanan")
                    tw.teks(LEBAR_B5 - 70.0, 688.0, footer_kanan_en.upper(), self.fonts["m_semi_it"], 8.0, aksen, "kanan")
            return

        # Pita atas sesuai tema aktif (bps_2026 memakai bleed -20..37; tema vektor & kustom 0..34)
        if tampil_pita_atas:
            rect_hdr = fitz.Rect(0.0, -20.0, LEBAR_B5, 37.0) if (self.tema_dekor == "bps_2026" and not kustom_hdr) else fitz.Rect(0.0, 0.0, LEBAR_B5, 34.0)
            if not self._tempel_dekor(page, "dekor_header", rect_hdr, flip_x=(not ganjil)):
                if ganjil:
                    self._tempel_ornamen(page, "ornamen_sudut.png", fitz.Rect(419.5, 0.0, LEBAR_B5, 79.4), "kanan_atas", flip_x=False)
                else:
                    self._tempel_ornamen(page, "ornamen_sudut.png", fitz.Rect(0.0, 0.0, 79.4, 79.4), "kiri_atas", flip_x=True)

        # Dekorasi bawah + lencana nomor halaman (lingkaran / kotak / kapsul mengikuti gaya tema)
        gaya_no = self.info_tema_dekor.get("gaya_nomor", "lingkaran")
        w_lbl_86 = _lebar_teks(label_hal, self.fonts["m_bold"], 8.6)
        uk_hal = 8.6 if w_lbl_86 <= 16.5 else max(6.4, 8.6 * (16.5 / w_lbl_86))
        y_hal = 675.7 + uk_hal * 0.36
        sh = page.new_shape()
        cx_no = 453.2 if ganjil else 47.8
        if ganjil:
            if tampil_siluet_bawah:
                self._tempel_dekor(page, "dekor_footer", fitz.Rect(339.1, 660.2, 449.1, 686.0), flip_x=False)
        else:
            if tampil_siluet_bawah:
                self._tempel_dekor(page, "dekor_footer", fitz.Rect(51.8, 660.2, 161.8, 686.0), flip_x=True)

        if gaya_no == "kotak_bulat":
            sh.draw_rect(fitz.Rect(cx_no - 9.9, 665.8, cx_no + 9.9, 685.6))
            sh.finish(color=None, fill=aksen)
            sh.commit()
            tw.teks(cx_no - 9.9, y_hal, label_hal, self.fonts["m_bold"], uk_hal, PUTIH, "tengah", 19.8)
        elif gaya_no == "kapsul":
            sh.draw_rect(fitz.Rect(cx_no - 7.5, 666.8, cx_no + 7.5, 684.6))
            sh.finish(color=None, fill=aksen)
            sh.draw_circle((cx_no - 7.5, 675.7), 8.9)
            sh.finish(color=None, fill=aksen)
            sh.draw_circle((cx_no + 7.5, 675.7), 8.9)
            sh.finish(color=None, fill=aksen)
            sh.commit()
            tw.teks(cx_no - 9.9, y_hal, label_hal, self.fonts["m_bold"], uk_hal, PUTIH, "tengah", 19.8)
        elif gaya_no == "bingkai":
            sh.draw_rect(fitz.Rect(cx_no - 11.4, 664.3, cx_no + 11.4, 687.1))
            sh.finish(color=aksen, width=1.25, fill=PUTIH)
            sh.draw_rect(fitz.Rect(cx_no - 8.4, 667.3, cx_no + 8.4, 684.1))
            sh.finish(color=None, fill=aksen)
            sh.commit()
            uk_b = min(uk_hal, 8.2)
            tw.teks(cx_no - 8.4, 675.7 + uk_b * 0.36, label_hal, self.fonts["m_bold"], uk_b, PUTIH, "tengah", 16.8)
        elif gaya_no == "garis":
            px = 459.0 if ganjil else 40.0
            sh.draw_rect(fitz.Rect(px - (2.2 if ganjil else 0.0), 667.7, px + (0.0 if ganjil else 2.2), 683.7))
            sh.finish(color=None, fill=aksen)
            sh.commit()
            if ganjil:
                tw.teks(px - 8.5, 675.7 + 9.8 * 0.36, label_hal, self.fonts["m_bold"], 9.8, aksen, "kanan")
            else:
                tw.teks(px + 8.5, 675.7 + 9.8 * 0.36, label_hal, self.fonts["m_bold"], 9.8, aksen, "kiri")
        else:
            sh.draw_circle((cx_no, 675.7), 9.9)
            sh.finish(color=None, fill=aksen)
            sh.commit()
            tw.teks(cx_no - 9.9, y_hal, label_hal, self.fonts["m_bold"], uk_hal, PUTIH, "tengah", 19.8)

        if ganjil:
            if mode_bab and (header_kanan_id or footer_kanan_en):
                if header_kanan_id:
                    tw.teks(56.7, 675.5, header_kanan_id.upper(), self.fonts["m_semi"], 6.2, aksen, "kiri")
                if footer_kanan_en:
                    tw.teks(56.7, 683.8, footer_kanan_en.upper(), self.fonts["m_semi_it"], 6.2, aksen, "kiri")
        else:
            if mode_bab:
                tw.teks(442.2, 675.5, hdr_kiri, self.fonts["m_semi"], 6.2, aksen, "kanan")
                tw.teks(442.2, 683.8, ftr_kiri, self.fonts["m_semi_it"], 6.2, aksen, "kanan")

    def _susun_sekali(self, toc_in: dict | None, tulis_akhir: bool) -> tuple[fitz.Document, dict]:
        self._tulis_aktif = tulis_akhir
        doc = fitz.open()
        peta_halaman: list[dict] = []

        hal_bagian: dict[str, str] = {}
        hal_bab: dict[int, int] = {}
        hal_tabel: dict[str, int] = {}
        hal_lampiran: dict[str, int] = {}

        rom_counter = 0  # halaman 3 = i (1)
        arab_counter = 0
        mode_nomor = "tanpa"  # "tanpa" | "romawi" | "arab"

        def halaman_baru(jenis: str, judul: str = "") -> tuple[fitz.Page, int, str]:
            nonlocal rom_counter, arab_counter
            p = doc.new_page(width=LEBAR_B5, height=TINGGI_B5)
            idx = len(doc)
            label = ""
            if mode_nomor == "romawi":
                rom_counter += 1
                label = _romawi(rom_counter)
            elif mode_nomor == "arab":
                arab_counter += 1
                label = str(arab_counter)
            peta_halaman.append({"halaman": idx, "label": label, "jenis": jenis, "judul": judul})
            return p, idx, label

        def pastikan_ganjil_berikutnya(jenis_kosong: str = "kosong") -> None:
            # Halaman berikutnya akan berindeks len(doc) + 1. Agar ganjil, len(doc) harus genap.
            if len(doc) % 2 == 1:
                halaman_baru(jenis_kosong, "Halaman Kosong")

        # === 1. SAMPUL DEPAN & JUDUL DALAM & KATALOG & TIM PENYUSUN ===
        # Hal 1 (ganjil): Sampul Depan
        p1, _, _ = halaman_baru("sampul", "Sampul Depan")
        self._tempel_penuh(p1, "sampul_depan", f"STATISTIK POTENSI DESA {self.edisi}")

        # Hal 2 (genap): Kosong
        halaman_baru("kosong", "Kosong")

        # Mulai penomoran romawi sejak Hal 3 (i=Judul Dalam, ii=Katalog, iii=Tim, iv=Kosong, v=Kata Pengantar)
        mode_nomor = "romawi"

        # Hal 3 (i, ganjil): Judul Dalam
        p3, _, _ = halaman_baru("judul_dalam", "Halaman Judul Dalam")
        self._tempel_penuh(p3, "judul_dalam", f"STATISTIK POTENSI DESA {self.edisi}")

        # Hal 4 (ii, genap): Halaman Katalog
        p4, idx4, _ = halaman_baru("katalog", "Halaman Katalog")
        self._gambar_katalog(p4, idx4, toc_in)
        self._tambah_watermark(p4)

        # Hal 5 (iii, ganjil): Tim Penyusun
        p5, idx5, _ = halaman_baru("tim", "Tim Penyusun")
        self._gambar_tim(p5, idx5)
        self._tambah_watermark(p5)

        # Hal 6 (iv, genap): Kosong verso Tim Penyusun
        halaman_baru("kosong", "Kosong")

        # === 2. KATA PENGANTAR (v, ganjil) & PREFACE (vi, genap) ===
        p7, idx7, lbl7 = halaman_baru("pengantar", "Kata Pengantar")
        hal_bagian["kata_pengantar"] = lbl7
        self._gambar_pengantar(p7, idx7, lbl7, bahasa="id")
        self._tambah_watermark(p7)

        p8, idx8, lbl8 = halaman_baru("pengantar", "Preface")
        hal_bagian["preface"] = lbl8
        self._gambar_pengantar(p8, idx8, lbl8, bahasa="en")
        self._tambah_watermark(p8)

        # === 3. RINGKASAN EKSEKUTIF (ID & EN, masing-masing mulai di halaman ganjil) ===
        pastikan_ganjil_berikutnya()
        hal_bagian["ringkasan_id"] = _romawi(rom_counter + 1)
        self._gambar_ringkasan(halaman_baru, "id")
        pastikan_ganjil_berikutnya()
        hal_bagian["ringkasan_en"] = _romawi(rom_counter + 1)
        self._gambar_ringkasan(halaman_baru, "en")

        # === 4. DAFTAR ISI (mulai ganjil) ===
        pastikan_ganjil_berikutnya()
        hal_bagian["daftar_isi"] = _romawi(rom_counter + 1)
        self._gambar_daftar_isi(halaman_baru, toc_in)

        # === 5. DAFTAR TABEL (mulai ganjil) ===
        pastikan_ganjil_berikutnya()
        hal_bagian["daftar_tabel"] = _romawi(rom_counter + 1)
        self._gambar_daftar_tabel(halaman_baru, toc_in)

        # === 6. DAFTAR LAMPIRAN (mulai ganjil) ===
        pastikan_ganjil_berikutnya()
        hal_bagian["daftar_lampiran"] = _romawi(rom_counter + 1)
        self._gambar_daftar_lampiran(halaman_baru, toc_in)

        # === 7. PENJELASAN TEKNIS UMUM (mulai ganjil) ===
        pastikan_ganjil_berikutnya()
        hal_bagian["penjelasan_teknis"] = _romawi(rom_counter + 1)
        self._gambar_penjelasan_2kolom(
            halaman_baru,
            f"Penjelasan Teknis\nPemutakhiran Data\nPerkembangan Desa {self.edisi}\n(Potensi Desa {self.edisi})",
            f"Technical Notes on\nVillage Development\nData Update {self.edisi}\n(Village Potential {self.edisi})",
            self.penjelasan.get("umum", {"id": [], "en": []}),
            jenis="penjelasan",
            mode_bab=False,
        )

        # Pastikan Bab 1 (Arab hal 1) selalu mulai di halaman ganjil (recto)
        pastikan_ganjil_berikutnya()
        romawi_akhir = _romawi(rom_counter)

        # === 8. BAB 1 .. BAB 11 (penomoran Arab mulai 1) ===
        mode_nomor = "arab"
        for idx_b, bab in enumerate(self.katalog.bab):
            if tulis_akhir:
                self._lapor(20 + int((idx_b / 11) * 58), f"Menyusun Bab {bab.nomor}: {bab.judul_id}...")
            pastikan_ganjil_berikutnya()
            p_div, _, lbl_div = halaman_baru("pembatas_bab", f"Bab {bab.nomor} — {bab.judul_id}")
            hal_bab[bab.nomor] = int(lbl_div)
            self._tempel_penuh(p_div, bab.slot_pembatas, f"BAB {bab.nomor}\n{bab.judul_id}")
            # Halaman verso pembatas bab kosong
            halaman_baru("kosong", f"Kosong Bab {bab.nomor}")

            # Penjelasan Teknis Bab (2 kolom ID/EN)
            blok_pt = self.penjelasan.get(f"bab{bab.nomor}", {"id": [], "en": []})
            if blok_pt.get("id") or blok_pt.get("en"):
                self._gambar_penjelasan_2kolom(
                    halaman_baru,
                    f"Penjelasan Teknis\n{bab.judul_id}",
                    f"Technical Notes\n{bab.judul_en}",
                    blok_pt,
                    jenis="penjelasan_bab",
                    hdr_kanan_id=bab.judul_id,
                    ftr_kanan_en=bab.judul_en,
                    mode_bab=True,
                )

            # Semua tabel pada Bab ini
            self._gambar_tabel_bab(halaman_baru, bab, hal_tabel)

        # === 9. DAFTAR PUSTAKA (mulai ganjil) ===
        pastikan_ganjil_berikutnya()
        hal_bagian["daftar_pustaka"] = str(arab_counter + 1)
        self._gambar_daftar_pustaka(halaman_baru)

        # === 10. PEMBATAS LAMPIRAN + LAMPIRAN 1 + LAMPIRAN 2 (KUESIONER) ===
        pastikan_ganjil_berikutnya()
        p_lamp_div, _, lbl_ld = halaman_baru("pembatas_lampiran", "Pembatas Lampiran")
        hal_lampiran["pembatas"] = int(lbl_ld)
        self._tempel_penuh(p_lamp_div, "pembatas_lampiran", "LAMPIRAN\nAPPENDIX")
        halaman_baru("kosong", "Kosong Lampiran")

        # Lampiran 1
        t_lamp1 = self.katalog.tabel_per_id.get("lampiran_1")
        if t_lamp1 is not None:
            self._gambar_lampiran_1(halaman_baru, t_lamp1, hal_lampiran)

        # Lampiran 2: Kuesioner PDF (seluruh N halaman dinamis, langsung setelah Lampiran 1 seperti 2025)
        if tulis_akhir:
            self._lapor(85, "Menyisipkan halaman Kuesioner Podes...")
        self._gambar_kuesioner(halaman_baru, hal_lampiran)

        arab_akhir = arab_counter

        # === 11. SAMPUL BELAKANG (selalu halaman genap terakhir!) ===
        mode_nomor = "tanpa"
        # Agar Sampul Belakang menjadi halaman GENAP, len(doc) sebelum menambahnya harus GANJIL.
        if len(doc) % 2 == 0:
            halaman_baru("kosong", "Halaman Kosong Akhir")
        p_end, _, _ = halaman_baru("sampul", "Sampul Belakang")
        self._tempel_penuh(p_end, "sampul_belakang", f"BPS {self.wil.get('nama_kab_lengkap', 'Kabupaten Belitung')}")

        toc_out = {
            "romawi_akhir": romawi_akhir,
            "arab_akhir": arab_akhir,
            "hal_bagian": hal_bagian,
            "hal_bab": hal_bab,
            "hal_tabel": hal_tabel,
            "hal_lampiran": hal_lampiran,
            "peta_halaman": peta_halaman,
        }
        return doc, toc_out

    # ------------------------------------------------------------------
    # RENDER BAGIAN DEPAN
    # ------------------------------------------------------------------
    def _gambar_katalog(self, page: fitz.Page, idx: int, toc_in: dict | None) -> None:
        x0, x1 = self._x_konten(idx)
        w = x1 - x0
        kat = self.info_desain["katalog"]
        kab_id = self.wil.get("nama_kab_lengkap", "Kabupaten Belitung")
        kab_en = self.wil.get("nama_kab_en", "Belitung Regency")
        rom_ak = (toc_in or {}).get("romawi_akhir", "xxiv")
        arab_ak = (toc_in or {}).get("arab_akhir", 150)
        jml_hal_str = f"{rom_ak}+{arab_ak} Halaman/Pages"

        kustom_kat = self.desain._cari_kustom_slot("dekor_katalog") is not None
        if self.tema_dekor == "bps_2025" and not kustom_kat:
            self._tempel_ornamen(page, "ornamen_katalog.png", fitz.Rect(215.5, -0.4, LEBAR_B5, 282.9), "kanan_atas", skala_cadangan=1.35)
        else:
            rect_kat = fitz.Rect(117.2, 20.8, LEBAR_B5, 164.0) if (self.tema_dekor == "bps_2026" and not kustom_kat) else fitz.Rect(0.0, 0.0, LEBAR_B5, 168.0)
            if not self._tempel_dekor(page, "dekor_katalog", rect_kat):
                self._tempel_ornamen(page, "ornamen_katalog.png", fitz.Rect(215.5, -0.4, LEBAR_B5, 282.9), "kanan_atas", skala_cadangan=1.35)

        tw = self._buat_tw(page)
        y = 300.0
        tw.teks(x0, y, f"Statistik Potensi Desa {kab_id} {self.edisi}", self.fonts["s_bold"], 9.0, HITAM)
        y += 10.5
        tw.teks(x0, y, f"Village Potential Statistics of {kab_en} {self.edisi}", self.fonts["s_it"], 9.0, HITAM)
        y += 10.5
        tw.teks(x0, y, f"Volume {kat.get('volume', 3)}, {self.edisi}", self.fonts["s_reg"], 9.0, HITAM)
        y += 21.0

        def baris_inline(lbl_id: str, lbl_en: str, val: str, jarak_bawah: float = 10.5) -> None:
            nonlocal y
            cx = x0
            if lbl_en:
                tw.teks(cx, y, lbl_id, self.fonts["s_bold"], 8.0, HITAM)
                cx += _lebar_teks(lbl_id, self.fonts["s_bold"], 8.0)
                tw.teks(cx, y, "/", self.fonts["s_reg"], 8.0, HITAM)
                cx += _lebar_teks("/", self.fonts["s_reg"], 8.0)
                tw.teks(cx, y, lbl_en, self.fonts["s_it"], 8.0, HITAM)
                cx += _lebar_teks(lbl_en, self.fonts["s_it"], 8.0)
                tw.teks(cx, y, f": {val}", self.fonts["s_reg"], 8.0, HITAM)
            else:
                tw.teks(cx, y, f"{lbl_id}. {val}", self.fonts["s_reg"], 8.0, HITAM)
            y += jarak_bawah

        baris_inline("Katalog", "Catalogue", kat.get("kode_katalog", "1105014.1902"))
        baris_inline("ISSN", "", kat.get("issn", "-"))
        isbn_val = str(kat.get("isbn", "") or "").strip()
        ada_isbn = bool(isbn_val and isbn_val != "-")
        if ada_isbn:
            baris_inline("ISBN", "", isbn_val)
        tgl_id = str(kat.get("tanggal_terbit_id", "") or "").strip()
        tgl_en = str(kat.get("tanggal_terbit_en", "") or "").strip()
        ada_tgl = bool(tgl_id or tgl_en)
        baris_inline("Nomor Publikasi", "Publication Number", kat.get("nomor_publikasi", ""), 16.0 if (ada_isbn or ada_tgl) else 20.0)
        baris_inline("Ukuran Buku", "Book Size", kat.get("ukuran_buku", "17,6 cm x 25 cm"))
        baris_inline("Jumlah Halaman", "Number of Pages", jml_hal_str, 16.0 if (ada_isbn or ada_tgl) else 20.0)
        if ada_tgl:
            tgl_tampil = f"{tgl_id} / {tgl_en}" if (tgl_id and tgl_en) else (tgl_id or tgl_en)
            baris_inline("Tanggal Terbit", "Release Date", tgl_tampil, 15.0)

        def_id = f"Badan Pusat Statistik {kab_id}"
        def_en = f"BPS-Statistics of {kab_en}"
        peny_def_id = kat.get("penyusun_id") or def_id
        peny_def_en = kat.get("penyusun_en") or def_en
        penerbit_id = str(kat.get("penerbit_id", "") or "").strip() or f"©Badan Pusat Statistik {kab_id}"
        penerbit_en = str(kat.get("penerbit_en", "") or "").strip() or def_en
        jeda_blok = 7.0 if (ada_isbn or ada_tgl) else 9.5

        blok_info = [
            ("Penyusun Naskah", "Manuscript Drafter", "", str(kat.get("penyusun_naskah_id") or peny_def_id), str(kat.get("penyusun_naskah_en") or peny_def_en)),
            ("Penyunting", "Editor", ":", str(kat.get("penyunting_id") or peny_def_id), str(kat.get("penyunting_en") or peny_def_en)),
            ("Pembuat Kover", "Cover Designer", ":", str(kat.get("pembuat_kover_id") or peny_def_id), str(kat.get("pembuat_kover_en") or peny_def_en)),
            ("Diterbitkan oleh", "Published by", ":", penerbit_id, penerbit_en),
            ("Sumber Ilustrasi", "Illustration Source", ":", kat.get("sumber_ilustrasi", "canva.com, freepik.com, unsplash.com"), ""),
        ]
        for j_id, j_en, tanda, v_id, v_en in blok_info:
            cx = x0
            tw.teks(cx, y, j_id, self.fonts["s_bold"], 8.0, HITAM)
            cx += _lebar_teks(j_id, self.fonts["s_bold"], 8.0)
            tw.teks(cx, y, "/", self.fonts["s_reg"], 8.0, HITAM)
            cx += _lebar_teks("/", self.fonts["s_reg"], 8.0)
            tw.teks(cx, y, f"{j_en}{tanda}", self.fonts["s_it"], 8.0, HITAM)
            y += 10.2
            tw.teks(x0, y, v_id, self.fonts["s_reg"], 8.0, HITAM)
            y += 10.2
            if v_en:
                tw.teks(x0, y, v_en, self.fonts["s_it"], 8.0, HITAM)
                y += 10.2
            y += jeda_blok

        y += 8.0 if (ada_isbn or ada_tgl) else 12.0
        izin_id = _subs_teks(self.label.get("larangan_id") or LABEL_BAWAAN["larangan_id"], self.edisi, self.wil)
        izin_en = _subs_teks(self.label.get("larangan_en") or LABEL_BAWAAN["larangan_en"], self.edisi, self.wil)
        brs_id = _bungkus(izin_id, self.fonts["s_reg"], 8.0, w)
        for bi, br in enumerate(brs_id):
            if bi < len(brs_id) - 1:
                tw.teks_justify(x0, y, br, self.fonts["s_reg"], 8.0, w, HITAM)
            else:
                tw.teks(x0, y, br, self.fonts["s_reg"], 8.0, HITAM)
            y += 10.2
        y += 2.0
        brs_en = _bungkus(izin_en, self.fonts["s_it"], 8.0, w)
        for bi, br in enumerate(brs_en):
            if bi < len(brs_en) - 1:
                tw.teks_justify(x0, y, br, self.fonts["s_it"], 8.0, w, HITAM)
            else:
                tw.teks(x0, y, br, self.fonts["s_it"], 8.0, HITAM)
            y += 10.2

        tw.selesai()

    def _gambar_tim(self, page: fitz.Page, idx: int) -> None:
        x0, x1 = self._x_konten(idx)
        w = x1 - x0
        tim = self.info_desain["tim"]
        kat = self.info_desain["katalog"]
        kab_id = self.wil.get("nama_kab_lengkap", "Kabupaten Belitung")
        kab_en = self.wil.get("nama_kab_en", "Belitung Regency")

        kustom_tim = self.desain._cari_kustom_slot("dekor_tim") is not None
        if self.tema_dekor == "bps_2025" and not kustom_tim:
            self._tempel_ornamen(page, "ornamen_tim.png", fitz.Rect(0.0, -0.4, 141.7, 141.2), "kiri_atas", flip_x=True, skala_cadangan=1.05)
            self._tempel_ornamen(page, "ornamen_tim.png", fitz.Rect(357.2, 567.0, LEBAR_B5, TINGGI_B5), "kanan_bawah", flip_x=True, rot180=True, skala_cadangan=1.05)
        else:
            rect_tim = fitz.Rect(0.0, 486.5, LEBAR_B5, 681.9) if (self.tema_dekor == "bps_2026" and not kustom_tim) else fitz.Rect(0.0, TINGGI_B5 - 195.0, LEBAR_B5, TINGGI_B5)
            if not self._tempel_dekor(page, "dekor_tim", rect_tim):
                self._tempel_ornamen(page, "ornamen_tim.png", fitz.Rect(0.0, -0.4, 141.7, 141.2), "kiri_atas", flip_x=True, skala_cadangan=1.05)
                self._tempel_ornamen(page, "ornamen_tim.png", fitz.Rect(357.2, 567.0, LEBAR_B5, TINGGI_B5), "kanan_bawah", flip_x=True, rot180=True, skala_cadangan=1.05)

        tw = self._buat_tw(page)
        y = 104.0
        tw.teks(x0, y, "Tim Penyusun", self.fonts["m_bold"], 32, self.palet["aksen"], "tengah", w)
        y += 28.0
        tw.teks(x0, y, "Compilers", self.fonts["m_bold_it"], 21, self.palet["aksen"], "tengah", w)
        y += 30.0
        tw.teks(x0, y, f"Statistik Potensi Desa {kab_id} {self.edisi}", self.fonts["s_bold"], 9.0, HITAM, "tengah", w)
        y += 11.2
        tw.teks(x0, y, f"Village Potential Statistics of {kab_en} {self.edisi}", self.fonts["s_it"], 9.0, HITAM, "tengah", w)
        y += 11.2
        tw.teks(x0, y, f"Volume {kat.get('volume', 3)}, {self.edisi}", self.fonts["s_reg"], 9.0, HITAM, "tengah", w)
        y += 23.0

        peran_aktif = tim.get("peran_aktif")
        if isinstance(peran_aktif, list) and peran_aktif:
            peran_list = [(str(p.get("judul_id", "")), str(p.get("judul_en", "")), str(p.get("nama", ""))) for p in peran_aktif]
        else:
            peran_list = [
                ("Pengarah", "Director", tim.get("pengarah", "")),
                ("Penanggung Jawab", "Person in Charge", tim.get("penanggung_jawab", "")),
                ("Penyunting", "Editors", tim.get("penyunting", "")),
                ("Pengolah Data, Penulis Naskah, dan Penerjemah", "Data Processors, Writers, and Translators", tim.get("pengolah", "")),
                ("Penata Letak", "Layouters", tim.get("penata_letak", "")),
            ]
        jeda_peran = 18.0 if len(peran_list) <= 5 else (13.0 if len(peran_list) <= 7 else 9.5)
        for j_id, j_en, isi in peran_list:
            # Inline Bold ID/Italic EN terpusat dalam 1 baris (sesuai publikasi resmi 2025)
            w_id = _lebar_teks(j_id, self.fonts["s_bold"], 9.0)
            w_sl = _lebar_teks("/", self.fonts["s_bold"], 9.0) if (j_id and j_en) else 0.0
            w_en = _lebar_teks(j_en, self.fonts["s_it"], 9.0) if j_en else 0.0
            tot_j = w_id + w_sl + w_en
            if tot_j <= w:
                cx = x0 + (w - tot_j) / 2.0
                if j_id:
                    tw.teks(cx, y, j_id, self.fonts["s_bold"], 9.0, HITAM)
                    cx += w_id
                if j_id and j_en:
                    tw.teks(cx, y, "/", self.fonts["s_bold"], 9.0, HITAM)
                    cx += w_sl
                if j_en:
                    tw.teks(cx, y, j_en, self.fonts["s_it"], 9.0, HITAM)
                y += 11.5
            else:
                if j_id:
                    tw.teks(x0, y, j_id + ("/" if j_en else ""), self.fonts["s_bold"], 9.0, HITAM, "tengah", w)
                    y += 11.0
                if j_en:
                    tw.teks(x0, y, j_en, self.fonts["s_it"], 9.0, HITAM, "tengah", w)
                    y += 11.5
            nama_list = [n.strip() for n in re.split(r"[;\n]+", isi or "") if n.strip()]
            if not nama_list:
                nama_list = ["-"]
            baris_gabung = " • ".join(nama_list)
            for br in _bungkus(baris_gabung, self.fonts["s_reg"], 9.0, w - 12.0):
                tw.teks(x0, y, br, self.fonts["s_reg"], 9.0, HITAM, "tengah", w)
                y += 11.5
            y += jeda_peran

        tw.selesai()

    def _gambar_pengantar(self, page: fitz.Page, idx: int, label_hal: str, bahasa: str) -> None:
        peng = self.info_desain["pengantar"]
        is_id = bahasa == "id"

        # Dekorasi samping Kata Pengantar / Preface mengikuti tema dekorasi aktif
        kustom_peng = self.desain._cari_kustom_slot("dekor_pengantar") is not None
        if self._tulis_aktif:
            if self.tema_dekor == "bps_2025" and not kustom_peng:
                sh_side = page.new_shape()
                if is_id:
                    sh_side.draw_rect(fitz.Rect(0, 0, 44.4, TINGGI_B5))
                else:
                    sh_side.draw_rect(fitz.Rect(LEBAR_B5 - 44.4, 0, LEBAR_B5, TINGGI_B5))
                sh_side.finish(color=None, fill=self.palet["header"])
                sh_side.commit()
            elif self.tema_dekor == "bps_2026" and not kustom_peng:
                sh_side = page.new_shape()
                if is_id:
                    sh_side.draw_rect(fitz.Rect(0, 0, 18.4, TINGGI_B5))
                else:
                    sh_side.draw_rect(fitz.Rect(LEBAR_B5 - 18.4, 0, LEBAR_B5, TINGGI_B5))
                sh_side.finish(color=None, fill=self.palet["aksen"])
                sh_side.commit()
                if is_id:
                    self._tempel_dekor(page, "dekor_pengantar", fitz.Rect(-1.0, 0.0, 160.2, 461.1), flip_x=False)
                else:
                    self._tempel_dekor(page, "dekor_pengantar", fitz.Rect(338.9, 0.0, 499.9, 461.1), flip_x=True)
            else:
                sh_side = page.new_shape()
                if is_id:
                    sh_side.draw_rect(fitz.Rect(0, 0, 14.0, TINGGI_B5))
                else:
                    sh_side.draw_rect(fitz.Rect(LEBAR_B5 - 14.0, 0, LEBAR_B5, TINGGI_B5))
                sh_side.finish(color=None, fill=self.palet["aksen"])
                sh_side.commit()
                if is_id:
                    self._tempel_dekor(page, "dekor_pengantar", fitz.Rect(0.0, 0.0, 64.0, 461.1), flip_x=False)
                else:
                    self._tempel_dekor(page, "dekor_pengantar", fitz.Rect(LEBAR_B5 - 64.0, 0.0, LEBAR_B5, 461.1), flip_x=True)

        tw = self._buat_tw(page)
        self._hiasan_halaman(
            page,
            tw,
            idx,
            label_hal,
            mode_bab=False,
            tampil_pita_atas=False,
            tampil_siluet_bawah=False,
        )

        x0 = 78.0 if is_id else 39.0
        x1 = 461.7 if is_id else 422.7
        w = x1 - x0

        # Judul besar 32pt Title Case oranye tanpa garis bawah (sesuai publikasi resmi 2025)
        if is_id:
            tw.teks(x0, 116.0, "Kata", self.fonts["m_bold"], 32, self.palet["aksen"], "kiri")
            tw.teks(x0, 150.0, "Pengantar", self.fonts["m_bold"], 32, self.palet["aksen"], "kiri")
            y_mulai = 183.0
        else:
            tw.teks(x0, 116.0, "Preface", self.fonts["m_bold_it"], 32, self.palet["aksen"], "kiri")
            y_mulai = 162.0

        teks_mentah = _subs_teks(peng.get("teks_id" if is_id else "teks_en", ""), self.edisi, self.wil)
        parags = [p.strip() for p in re.split(r"\n\s*\n", teks_mentah) if p.strip()]
        foto = self._ambil_aset("foto_kepala")

        f_body = self.fonts["s_reg"] if is_id else self.fonts["s_it"]
        # Drop cap tegak Segoe UI 50pt pada kedua halaman (sesuai publikasi resmi 2025!)
        f_drop = self.fonts["s_reg"]
        foto_siap: tuple[fitz.Rect, bytes] | None = None
        if foto:
            _, raw_foto = foto
            try:
                if not is_id:
                    im = Image.open(io.BytesIO(raw_foto))
                    im = ImageOps.mirror(im)
                    buf = io.BytesIO()
                    im.save(buf, format="PNG")
                    raw_foto = buf.getvalue()
                    foto_siap = (fitz.Rect(334.5, 268.2, 500.0, 709.7), raw_foto)
                else:
                    foto_siap = (fitz.Rect(-1.0, 268.2, 162.8, 709.7), raw_foto)
            except Exception:
                foto_siap = None

        # Geometri pembungkus teks di sekitar kontur foto per baris (seperti InDesign Text Wrap)
        y_foto_mulai = 248.0 if is_id else 286.0

        def kotak_baris(y_cur: float) -> tuple[float, float]:
            if foto_siap is None or y_cur < y_foto_mulai:
                return (x0, w)
            if is_id:
                return (188.0, x1 - 188.0)
            # Mengikuti kontur kanan (kepala -> bahu -> lengan) seperti Preface resmi 2025
            if y_cur < 342.0:
                x_batas = 392.0
            elif y_cur < 382.0:
                x_batas = 374.0
            elif y_cur < 410.0:
                x_batas = 356.0
            else:
                x_batas = 344.0
            return (x0, x_batas - x0)

        # Pilih ukuran font adaptif (utamakan 10.0pt seperti 2025) agar muat di atas blok tanda tangan
        batas_y = 516.0
        uk, spasi, jeda_p = 10.0, 14.0, 8.5
        for kand_uk, kand_sp, kand_jd in ((10.0, 14.0, 8.5), (9.5, 13.3, 7.5), (9.0, 12.6, 6.5), (8.4, 11.6, 5.5)):
            y_sim = y_mulai
            for pi, p_txt in enumerate(parags):
                if pi == 0 and len(p_txt) > 3:
                    uk_d = (54.0 if p_txt[0] == "V" else 50.0) * (kand_uk / 10.0)
                    w_d = _lebar_teks(p_txt[0], f_drop, uk_d) + 1.0
                    ks = p_txt[1:].split()
                    for _ in range(3):
                        if not ks:
                            break
                        br = ks.pop(0)
                        while ks and _lebar_teks(f"{br} {ks[0]}", f_body, kand_uk) <= (w - w_d):
                            br = f"{br} {ks.pop(0)}"
                        y_sim += kand_sp
                    if ks:
                        y_sim += len(_bungkus(" ".join(ks), f_body, kand_uk, w)) * kand_sp
                else:
                    ks = p_txt.split()
                    while ks:
                        _, w_b = kotak_baris(y_sim)
                        br = ks.pop(0)
                        while ks and _lebar_teks(f"{br} {ks[0]}", f_body, kand_uk) <= w_b:
                            br = f"{br} {ks.pop(0)}"
                        y_sim += kand_sp
                y_sim += kand_jd
            uk, spasi, jeda_p = kand_uk, kand_sp, kand_jd
            if y_sim <= batas_y:
                break

        if foto_siap is not None and self._tulis_aktif:
            page.insert_image(foto_siap[0], stream=foto_siap[1], keep_proportion=True)

        y = y_mulai
        for pi, p_txt in enumerate(parags):
            if pi == 0 and len(p_txt) > 3:
                huruf = p_txt[0]
                sisa = p_txt[1:]
                # Ukuran drop cap presisi 50pt (S) / 54pt (V) seperti publikasi resmi 2025
                uk_drop = (54.0 if huruf == "V" else 50.0) * (uk / 10.0)
                w_drop = _lebar_teks(huruf, f_drop, uk_drop) + 1.0
                tw.teks(x0 - 1.5, y + 2.0 * spasi + 0.8, huruf, f_drop, uk_drop, self.palet["aksen"])

                kata_sisa = sisa.split()
                baris_p0: list[tuple[float, float, str]] = []
                for _ in range(3):
                    if not kata_sisa:
                        break
                    br = kata_sisa.pop(0)
                    while kata_sisa and _lebar_teks(f"{br} {kata_sisa[0]}", f_body, uk) <= (w - w_drop):
                        br = f"{br} {kata_sisa.pop(0)}"
                    baris_p0.append((x0 + w_drop, w - w_drop, br))
                while kata_sisa:
                    br = kata_sisa.pop(0)
                    while kata_sisa and _lebar_teks(f"{br} {kata_sisa[0]}", f_body, uk) <= w:
                        br = f"{br} {kata_sisa.pop(0)}"
                    baris_p0.append((x0, w, br))
                for bi, (bx, bw, btxt) in enumerate(baris_p0):
                    if bi < len(baris_p0) - 1:
                        tw.teks_justify(bx, y, btxt, f_body, uk, bw, HITAM)
                    else:
                        tw.teks(bx, y, btxt, f_body, uk, HITAM)
                    y += spasi
                y += jeda_p
            else:
                kata_p = p_txt.split()
                baris_p: list[tuple[float, float, float, str]] = []
                y_tmp = y
                while kata_p:
                    bx, bw = kotak_baris(y_tmp)
                    br = kata_p.pop(0)
                    while kata_p and _lebar_teks(f"{br} {kata_p[0]}", f_body, uk) <= bw:
                        br = f"{br} {kata_p.pop(0)}"
                    baris_p.append((bx, y_tmp, bw, br))
                    y_tmp += spasi
                for bi, (bx, by, bw, btxt) in enumerate(baris_p):
                    if bi < len(baris_p) - 1:
                        tw.teks_justify(bx, by, btxt, f_body, uk, bw, HITAM)
                    else:
                        tw.teks(bx, by, btxt, f_body, uk, HITAM)
                y = y_tmp + jeda_p

        # Blok Tanda Tangan (tebal 10pt, terpusat di kolom teks sebelah foto)
        y_ttd = min(max(y + 10.0, 512.0), 548.0)
        tempat = peng.get("tempat", "Belitung")
        bulan = peng.get("bulan_id" if is_id else "bulan_en", "Desember" if is_id else "December")
        jabatan = peng.get("jabatan_id" if is_id else "jabatan_en", "")
        nama = peng.get("nama_kepala", "")

        f_sig = self.fonts["s_bold"] if is_id else self.fonts["s_bold_it"]
        col_sig_x, col_sig_w = kotak_baris(520.0)
        w_sig = min(230.0, col_sig_w)
        x_sig = col_sig_x + (col_sig_w - w_sig) / 2.0 if foto_siap is not None else (col_sig_x + max(0.0, col_sig_w - w_sig))
        tw.teks(x_sig, y_ttd, f"{tempat}, {bulan} {self.edisi}", f_sig, 10.0, HITAM, "tengah", w_sig)
        y_ttd += 12.5
        for j_br in jabatan.split("\n"):
            tw.teks(x_sig, y_ttd, j_br.strip(), f_sig, 10.0, HITAM, "tengah", w_sig)
            y_ttd += 12.0

        ttd_aset = self._ambil_aset("ttd")
        if ttd_aset and self._tulis_aktif:
            try:
                rect_ttd = fitz.Rect(x_sig + (w_sig - 74) / 2.0, y_ttd + 4, x_sig + (w_sig + 74) / 2.0, y_ttd + 54)
                page.insert_image(rect_ttd, stream=ttd_aset[1], keep_proportion=True)
            except Exception:
                pass
        y_ttd += 60.0
        tw.teks(x_sig, y_ttd, nama, f_sig, 10.0, HITAM, "tengah", w_sig)
        tw.selesai()

    def _gambar_ringkasan(self, halaman_baru: Callable, bahasa: str) -> None:
        is_id = bahasa == "id"
        judul = "Ringkasan Eksekutif" if is_id else "Executive Summary"
        teks = self.teks_ringkasan["id" if is_id else "en"]
        parags = [p.strip() for p in re.split(r"\n\s*\n", teks) if p.strip()]
        f_body = self.fonts["s_reg"] if is_id else self.fonts["s_it"]
        f_drop = self.fonts["s_reg"] if is_id else self.fonts["s_it"]
        uk = 10.0
        spasi = 14.0 if is_id else 15.0

        page, idx, lbl = halaman_baru("ringkasan", judul)
        tw = self._buat_tw(page)
        self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
        x0, x1 = self._x_konten(idx)
        w = x1 - x0

        # Judul 1 baris besar 32pt Title Case oranye tanpa garis bawah
        y = 108.0
        tw.teks(x0, y, judul, self.fonts["m_bold"] if is_id else self.fonts["m_bold_it"], 32, self.palet["aksen"])
        y += 38.0

        pertama = True
        for p_txt in parags:
            if pertama and len(p_txt) > 3:
                pertama = False
                huruf = p_txt[0]
                sisa = p_txt[1:]
                uk_drop = 50.0 if is_id else 52.5
                w_drop = _lebar_teks(huruf, f_drop, uk_drop) + 1.5
                tw.teks(x0 - 2.0, y + 2.0 * spasi + 0.8, huruf, f_drop, uk_drop, self.palet["aksen"])

                kata_sisa = sisa.split()
                baris_semua: list[tuple[float, float, str]] = []
                for _ in range(3):
                    if not kata_sisa:
                        break
                    br = kata_sisa.pop(0)
                    while kata_sisa and _lebar_teks(f"{br} {kata_sisa[0]}", f_body, uk) <= (w - w_drop):
                        br = f"{br} {kata_sisa.pop(0)}"
                    baris_semua.append((x0 + w_drop, w - w_drop, br))
                if kata_sisa:
                    for br in _bungkus(" ".join(kata_sisa), f_body, uk, w):
                        baris_semua.append((x0, w, br))

                for bi, (bx, bw, br) in enumerate(baris_semua):
                    if y + spasi > Y_BAWAH:
                        tw.selesai()
                        self._tambah_watermark(page)
                        page, idx, lbl = halaman_baru("ringkasan", judul)
                        tw = self._buat_tw(page)
                        self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
                        x0, x1 = self._x_konten(idx)
                        w = x1 - x0
                        bx, bw = x0, w
                        y = Y_ATAS + 14.0
                    if bi < len(baris_semua) - 1:
                        tw.teks_justify(bx, y, br, f_body, uk, bw, HITAM)
                    else:
                        tw.teks(bx, y, br, f_body, uk, HITAM)
                    y += spasi
            else:
                baris_lanj = _bungkus(p_txt, f_body, uk, w)
                for bi, br in enumerate(baris_lanj):
                    if y + spasi > Y_BAWAH:
                        tw.selesai()
                        self._tambah_watermark(page)
                        page, idx, lbl = halaman_baru("ringkasan", judul)
                        tw = self._buat_tw(page)
                        self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
                        x0, x1 = self._x_konten(idx)
                        w = x1 - x0
                        y = Y_ATAS + 14.0
                    if bi < len(baris_lanj) - 1:
                        tw.teks_justify(x0, y, br, f_body, uk, w, HITAM)
                    else:
                        tw.teks(x0, y, br, f_body, uk, HITAM)
                    y += spasi
            y += 12.0

        tw.selesai()
        self._tambah_watermark(page)

    def _gambar_dot_leader(
        self,
        tw: _TulisHalaman,
        x_mulai: float,
        x_akhir: float,
        y: float,
        hal_str: str,
        font_hal: fitz.Font,
        uk_hal: float,
        warna_hal: tuple[float, float, float] = HITAM,
    ) -> None:
        x_kanan = x_akhir + 24.0
        w_hal = _lebar_teks(hal_str, font_hal, uk_hal)
        x_dot_akhir = x_kanan - w_hal - 4.0
        if x_dot_akhir > x_mulai + 4:
            satuan = "."
            dot_w = _lebar_teks(satuan, self.fonts["s_reg"], uk_hal)
            n = int((x_dot_akhir - x_mulai) / max(dot_w, 1.5))
            if n > 0:
                tw.teks(x_dot_akhir, y, satuan * n, self.fonts["s_reg"], uk_hal, warna_hal, "kanan")
        tw.teks(x_kanan, y, hal_str, font_hal, uk_hal, warna_hal, "kanan")

    def _gambar_daftar_isi(self, halaman_baru: Callable, toc_in: dict | None) -> None:
        hb = (toc_in or {}).get("hal_bagian", {})
        hbab = (toc_in or {}).get("hal_bab", {})
        hlamp = (toc_in or {}).get("hal_lampiran", {})
        kat = self.info_desain["katalog"]
        kab_id = self.wil.get("nama_kab_lengkap", "Kabupaten Belitung")
        kab_en = self.wil.get("nama_kab_en", "Belitung Regency")

        entri: list[tuple[str, str, str, str, float]] = [
            ("", "Kata Pengantar", "Preface", hb.get("kata_pengantar", "v"), 0.0),
            ("", "Ringkasan Eksekutif", "Executive Summary", hb.get("ringkasan_id", "vii"), 0.0),
            ("", "Daftar Isi", "Contents", hb.get("daftar_isi", "xi"), 0.0),
            ("", "Daftar Tabel", "List of Tables", hb.get("daftar_tabel", "xiii"), 0.0),
            ("", "Daftar Lampiran", "List of Appendices", hb.get("daftar_lampiran", "xix"), 0.0),
            (
                "",
                f"Penjelasan Teknis Pemutakhiran Data Perkembangan Desa {self.edisi} (Potensi Desa {self.edisi})",
                f"Technical Notes of Village Development Data Update {self.edisi} (Village Potential {self.edisi})",
                hb.get("penjelasan_teknis", "xxi"),
                14.0,
            ),
        ]
        for b in self.katalog.bab:
            entri.append((f"{b.nomor}.", b.judul_id, b.judul_en, str(hbab.get(b.nomor, 999)), 14.0 if b.nomor == 11 else 0.0))
        entri.append(("", "Daftar Pustaka", "Bibliography", str(hb.get("daftar_pustaka", 999)), 0.0))
        entri.append(("", "Lampiran", "Appendix", str(hlamp.get("pembatas", 999)), 0.0))

        page, idx, lbl = halaman_baru("daftar_isi", "Daftar Isi")
        tw = self._buat_tw(page)
        self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
        x0, x1 = self._x_konten(idx)

        y = 114.0
        tw.teks(x0, y, "Daftar Isi", self.fonts["m_bold"], 32, self.palet["aksen"])
        y += 26.0
        tw.teks(x0, y, "Contents", self.fonts["m_bold_it"], 21, self.palet["aksen"])
        y += 28.0
        tw.teks(x0, y, f"Statistik Potensi Desa {kab_id} {self.edisi}", self.fonts["s_bold"], 12.0, HITAM)
        y += 14.5
        tw.teks(x0, y, f"Village Potential Statistics of {kab_en} {self.edisi}", self.fonts["s_bold_it"], 12.0, HITAM)
        y += 14.5
        tw.teks(x0, y, f"Volume {kat.get('volume', 3)}, {self.edisi}", self.fonts["s_bold"], 12.0, HITAM)
        y += 16.0

        tw.teks(x1, y, "Halaman", self.fonts["s_bold"], 8.0, HITAM, "kanan")
        tw.teks(x1, y + 9.0, "Pages", self.fonts["s_bold_it"], 8.0, HITAM, "kanan")
        y += 22.0

        uk = 9.5
        for no_bab, jid, jen, hal_str, jeda_stlh in entri:
            if y > Y_BAWAH:
                tw.selesai()
                self._tambah_watermark(page)
                page, idx, lbl = halaman_baru("daftar_isi", "Daftar Isi")
                tw = self._buat_tw(page)
                self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
                x0, x1 = self._x_konten(idx)
                y = Y_ATAS + 14.0
            x_teks_mulai = x0 + (18.0 if no_bab else 0.0)
            if no_bab:
                tw.teks(x0, y, no_bab, self.fonts["s_reg"], uk, HITAM)
            batas_teks = (x1 - x_teks_mulai) - 30.0
            tok: list[tuple[str, fitz.Font]] = []
            kata_id = jid.split(" ")
            for ki_i, k in enumerate(kata_id):
                tok.append((k + ("/" if ki_i == len(kata_id) - 1 else ""), self.fonts["s_reg"]))
            for k in jen.split(" "):
                tok.append((k, self.fonts["s_it"]))
            baris_tok: list[list[tuple[str, fitz.Font]]] = []
            cur: list[tuple[str, fitz.Font]] = []
            cur_w = 0.0
            sp_w = _lebar_teks(" ", self.fonts["s_reg"], uk)
            for k, fk in tok:
                kw = _lebar_teks(k, fk, uk)
                extra = 0.0 if (not cur or cur[-1][0].endswith("/")) else sp_w
                if cur and cur_w + extra + kw > batas_teks:
                    baris_tok.append(cur)
                    cur = [(k, fk)]
                    cur_w = kw
                else:
                    cur.append((k, fk))
                    cur_w += extra + kw
            if cur:
                baris_tok.append(cur)
            for bi, b_tok in enumerate(baris_tok):
                cx = x_teks_mulai
                for ti, (k, fk) in enumerate(b_tok):
                    tw.teks(cx, y, k, fk, uk, HITAM)
                    cx += _lebar_teks(k, fk, uk)
                    if ti < len(b_tok) - 1 and not k.endswith("/"):
                        cx += sp_w
                if bi == len(baris_tok) - 1:
                    self._gambar_dot_leader(tw, cx + 2.0, x1 - 24, y, hal_str, self.fonts["s_reg"], uk)
                y += 14.0
            y += jeda_stlh

        tw.selesai()
        self._tambah_watermark(page)

    def _gambar_daftar_tabel(self, halaman_baru: Callable, toc_in: dict | None) -> None:
        ht = (toc_in or {}).get("hal_tabel", {})
        hbab = (toc_in or {}).get("hal_bab", {})

        page, idx, lbl = halaman_baru("daftar_tabel", "Daftar Tabel")
        tw = self._buat_tw(page)
        self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
        x0, x1 = self._x_konten(idx)

        def gambar_kop_kolom(y_pos: float) -> float:
            tw.teks(x0, y_pos, "Tabel", self.fonts["s_bold"], 8.0, HITAM)
            tw.teks(x0, y_pos + 9.0, "Tables", self.fonts["s_bold_it"], 8.0, HITAM)
            tw.teks(x1, y_pos, "Halaman", self.fonts["s_bold"], 8.0, HITAM, "kanan")
            tw.teks(x1, y_pos + 9.0, "Pages", self.fonts["s_bold_it"], 8.0, HITAM, "kanan")
            return y_pos + 24.0

        y = 114.0
        tw.teks(x0, y, "Daftar Tabel", self.fonts["m_bold"], 32, self.palet["aksen"])
        y += 26.0
        tw.teks(x0, y, "List of Tables", self.fonts["m_bold_it"], 21, self.palet["aksen"])
        y += 22.0
        y = gambar_kop_kolom(y)

        x_no_off = 5.5
        x_tx_off = 24.0
        uk = 9.0

        def halaman_lanjutan() -> None:
            nonlocal page, idx, lbl, tw, x0, x1, y
            tw.selesai()
            self._tambah_watermark(page)
            page, idx, lbl = halaman_baru("daftar_tabel", "Daftar Tabel")
            tw = self._buat_tw(page)
            self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
            x0, x1 = self._x_konten(idx)
            y = gambar_kop_kolom(Y_ATAS + 8.0)

        for bab in self.katalog.bab:
            w_teks = (x1 - x0) - x_tx_off - 28.0
            if y + 32.0 > Y_BAWAH:
                halaman_lanjutan()
            tw.teks(x0 + x_no_off, y, f"{bab.nomor}.", self.fonts["s_bold"], 9.0, self.palet["aksen"])
            tw.teks(x0 + x_tx_off, y, bab.judul_id.upper(), self.fonts["s_bold"], 9.0, self.palet["aksen"])
            y += 10.5
            brs_ben = _bungkus(bab.judul_en.upper(), self.fonts["s_bold_it"], 9.0, w_teks)
            for i_b, br in enumerate(brs_ben):
                tw.teks(x0 + x_tx_off, y, br, self.fonts["s_bold_it"], 9.0, self.palet["aksen"])
                if i_b == len(brs_ben) - 1:
                    self._gambar_dot_leader(
                        tw,
                        x0 + x_tx_off + _lebar_teks(br, self.fonts["s_bold_it"], 9.0) + 3,
                        x1 - 24,
                        y,
                        str(hbab.get(bab.nomor, 999)),
                        self.fonts["s_bold"],
                        9.0,
                        self.palet["aksen"],
                    )
                y += 10.5
            y += 4.0

            for t in self.katalog.tabel_bab(bab.nomor):
                th_t = self.edisi + t.tahun_offset
                jid = _superskrip_catatan(_subs_teks(t.judul_id, self.edisi, self.wil, th_t))
                jen = _superskrip_catatan(_subs_teks(t.judul_en, self.edisi, self.wil, th_t))
                w_teks = (x1 - x0) - x_tx_off - 28.0
                brs_id = _bungkus(jid, self.fonts["s_reg"], uk, w_teks)
                brs_en = _bungkus(jen, self.fonts["s_it"], uk, w_teks)
                est_h = (len(brs_id) + len(brs_en)) * 10.2 + 4.5
                if y + est_h > Y_BAWAH:
                    halaman_lanjutan()
                    w_teks = (x1 - x0) - x_tx_off - 28.0
                tw.teks(x0 + x_no_off, y, t.id, self.fonts["s_reg"], uk, HITAM)
                for br in brs_id:
                    tw.teks(x0 + x_tx_off, y, br, self.fonts["s_reg"], uk, HITAM)
                    y += 10.2
                for i_e, br in enumerate(brs_en):
                    tw.teks(x0 + x_tx_off, y, br, self.fonts["s_it"], uk, HITAM)
                    if i_e == len(brs_en) - 1:
                        self._gambar_dot_leader(
                            tw,
                            x0 + x_tx_off + _lebar_teks(br, self.fonts["s_it"], uk) + 3,
                            x1 - 24,
                            y,
                            str(ht.get(t.id, 999)),
                            self.fonts["s_reg"],
                            uk,
                        )
                    y += 10.2
                y += 4.0
            y += 4.5

        tw.selesai()
        self._tambah_watermark(page)

    def _gambar_daftar_lampiran(self, halaman_baru: Callable, toc_in: dict | None) -> None:
        hl = (toc_in or {}).get("hal_lampiran", {})
        t1 = self.katalog.tabel_per_id.get("lampiran_1")
        j1_id = _superskrip_catatan(_subs_teks(t1.judul_id, self.edisi, self.wil)) if t1 else f"Realisasi Cakupan Podes {self.edisi}"
        j1_en = _superskrip_catatan(_subs_teks(t1.judul_en, self.edisi, self.wil)) if t1 else f"Coverage Realization of Podes {self.edisi}"
        entri = [
            ("1.", j1_id, j1_en, str(hl.get("lampiran_1", 999))),
            (
                "2.",
                _subs_teks(self.label.get("lampiran_2_id") or LABEL_BAWAAN["lampiran_2_id"], self.edisi, self.wil),
                _subs_teks(self.label.get("lampiran_2_en") or LABEL_BAWAAN["lampiran_2_en"], self.edisi, self.wil),
                str(hl.get("lampiran_2", 999)),
            ),
        ]

        page, idx, lbl = halaman_baru("daftar_lampiran", "Daftar Lampiran")
        tw = self._buat_tw(page)
        self._hiasan_halaman(page, tw, idx, lbl, mode_bab=False)
        x0, x1 = self._x_konten(idx)

        y = 114.0
        tw.teks(x0, y, "Daftar Lampiran", self.fonts["m_bold"], 32, self.palet["aksen"])
        y += 26.0
        tw.teks(x0, y, "List of Appendices", self.fonts["m_bold_it"], 21, self.palet["aksen"])
        y += 26.0

        tw.teks(x0, y, "Lampiran", self.fonts["s_bold"], 8.0, HITAM)
        tw.teks(x0, y + 9.0, "Appendices", self.fonts["s_bold_it"], 8.0, HITAM)
        tw.teks(x1, y, "Halaman", self.fonts["s_bold"], 8.0, HITAM, "kanan")
        tw.teks(x1, y + 9.0, "Pages", self.fonts["s_bold_it"], 8.0, HITAM, "kanan")
        y += 26.0

        x_no_off = 3.0
        x_tx_off = 23.5
        w_teks = (x1 - x0) - x_tx_off - 28.0
        uk = 9.0
        for no_s, jid, jen, hal_str in entri:
            tw.teks(x0 + x_no_off, y, no_s, self.fonts["s_reg"], uk, HITAM)
            for br in _bungkus(jid, self.fonts["s_reg"], uk, w_teks):
                tw.teks(x0 + x_tx_off, y, br, self.fonts["s_reg"], uk, HITAM)
                y += 10.5
            brs_en = _bungkus(jen, self.fonts["s_it"], uk, w_teks)
            for i_e, br in enumerate(brs_en):
                tw.teks(x0 + x_tx_off, y, br, self.fonts["s_it"], uk, HITAM)
                if i_e == len(brs_en) - 1:
                    self._gambar_dot_leader(tw, x0 + x_tx_off + _lebar_teks(br, self.fonts["s_it"], uk) + 3, x1 - 24, y, hal_str, self.fonts["s_reg"], uk)
                y += 10.5
            y += 10.0

        tw.selesai()
        self._tambah_watermark(page)

    # ------------------------------------------------------------------
    # RENDER PENJELASAN TEKNIS 2 KOLOM (ID KIRI / EN KANAN)
    # ------------------------------------------------------------------
    def _gambar_penjelasan_2kolom(
        self,
        halaman_baru: Callable,
        judul_id: str,
        judul_en: str,
        blok: dict,
        jenis: str,
        hdr_kanan_id: str | None = None,
        ftr_kanan_en: str | None = None,
        mode_bab: bool = False,
    ) -> None:
        # Geometri presisi mengikuti publikasi resmi 2025 (lebar total ~405.3 pt, teks 174.2 pt/kolom)
        gutter = 15.7
        col_w = 194.8
        f_id, f_en = self.fonts["s_reg"], self.fonts["s_it"]
        uk = 10.0
        spasi = 15.0
        indent_gantung = 20.6   # 78.0 - 56.7 = 21.3 -> nomor di +1.4, teks di +20.6 (lebar teks = 174.2 pt)
        sub_pref_x = 24.5       # 81.2 - 56.7 (posisi huruf a., b., c.)
        sub_indent = 42.5       # 99.2 - 56.7 (teks sub-poin rata gantung sejajar)

        # Ubah tiap entri (baik item bernomor 1., 2., ... maupun sub-poin a., b., c.)
        # menjadi baris tersinkronisasi per entri antara kolom ID dan EN.
        # Sub-poin a., b., c. memakai spasi rapat (gap=0.0) persis acuan 2025;
        # jeda antar item bernomor adalah 14.0 pt (total dy = 29.0 pt).
        def siapkan_entri(daftar: list[dict], font: fitz.Font) -> list[tuple[str, list[tuple[str, float, str, float, bool]]]]:
            # list of (level, list of (pref, pref_x, teks, indent_x, is_last))
            out: list[tuple[str, list[tuple[str, float, str, float, bool]]]] = []
            no_item = 0
            for ent in daftar:
                lvl = ent.get("level", "item")
                t = _subs_teks(ent.get("teks", ""), self.edisi, self.wil).strip()
                if not t:
                    continue
                m_sub = re.match(r"^([a-z]\.)\s+(.*)$", t)
                if lvl == "sub" or m_sub:
                    pref_s = m_sub.group(1) if m_sub else ""
                    isi_s = m_sub.group(2) if m_sub else t
                    w_sub = col_w - sub_indent
                    brs = _bungkus(isi_s, font, uk, w_sub)
                    baris_ent = [
                        (pref_s if i == 0 else "", sub_pref_x, b, sub_indent, i == len(brs) - 1)
                        for i, b in enumerate(brs)
                    ]
                    out.append(("sub", baris_ent))
                else:
                    no_item += 1
                    pref = f"{no_item}."
                    w_isi = col_w - indent_gantung
                    brs = _bungkus(t, font, uk, w_isi)
                    baris_ent = [
                        (pref if i == 0 else "", 1.4, b, indent_gantung, i == len(brs) - 1)
                        for i, b in enumerate(brs)
                    ]
                    out.append(("item", baris_ent))
            return out

        ent_id = siapkan_entri(blok.get("id", []), f_id)
        ent_en = siapkan_entri(blok.get("en", []), f_en)
        n_ent = max(len(ent_id), len(ent_en))

        judul_id_brs = _bungkus(judul_id, self.fonts["m_bold"], 12.0, col_w)
        judul_en_brs = _bungkus(judul_en, self.fonts["m_bold_it"], 12.0, col_w)
        # Acuan 2025: baseline baris terakhir di ~651.5 pt (y0=641.2)
        batas_bawah = 656.0

        hal_ke = 0
        page: fitz.Page | None = None
        tw: _TulisHalaman | None = None
        x0 = MARGIN_DALAM
        x_en = x0 + col_w + gutter
        y_cur = 84.0

        def buka_hal_pt() -> None:
            nonlocal hal_ke, page, tw, x0, x_en, y_cur
            if tw is not None and page is not None:
                tw.selesai()
                self._tambah_watermark(page)
            hal_ke += 1
            page, idx, lbl = halaman_baru(jenis, hdr_kanan_id or "Penjelasan Teknis")
            tw = self._buat_tw(page)
            self._hiasan_halaman(
                page,
                tw,
                idx,
                lbl,
                hdr_kanan_id or "",
                ftr_kanan_en or "",
                mode_bab=mode_bab,
            )
            x0, _ = self._x_konten(idx)
            x_en = x0 + col_w + gutter
            if hal_ke == 1:
                y_j = 88.5 if not mode_bab else 88.5
                n_j = max(len(judul_id_brs), len(judul_en_brs))
                off_id = (n_j - len(judul_id_brs)) * 7.2
                off_en = (n_j - len(judul_en_brs)) * 7.2
                for j_i, br in enumerate(judul_id_brs):
                    tw.teks(x0, y_j + off_id + j_i * 14.4, br, self.fonts["m_bold"], 12.0, self.palet["aksen"], "tengah", col_w)
                for j_i, br in enumerate(judul_en_brs):
                    tw.teks(x_en, y_j + off_en + j_i * 14.4, br, self.fonts["m_bold_it"], 12.0, self.palet["aksen"], "tengah", col_w)
                y_cur = y_j + n_j * 14.4 + (11.5 if not mode_bab else 9.0)
            else:
                y_cur = 84.0

        buka_hal_pt()

        for gi in range(n_ent):
            lvl_id, lines_id = ent_id[gi] if gi < len(ent_id) else ("item", [])
            lvl_en, lines_en = ent_en[gi] if gi < len(ent_en) else ("item", [])
            lvl_cur = "sub" if (lvl_id == "sub" or lvl_en == "sub") else "item"
            # Tambahkan jeda antar item bernomor SEBELUM item berikutnya (bukan setelah sub-poin a/b/c)
            if gi > 0 and lvl_cur == "item":
                y_cur += 14.0

            if y_cur + spasi > batas_bawah:
                buka_hal_pt()

            i_id = 0
            i_en = 0
            while i_id < len(lines_id) or i_en < len(lines_en):
                y_id = y_cur
                y_en = y_cur
                assert tw is not None
                while i_id < len(lines_id) and y_id <= batas_bawah:
                    pref, pref_x, t, ind, is_last = lines_id[i_id]
                    if pref:
                        tw.teks(x0 + pref_x, y_id, pref, f_id, uk, HITAM)
                    w_baris = col_w - ind
                    if not is_last:
                        tw.teks_justify(x0 + ind, y_id, t, f_id, uk, w_baris, HITAM)
                    else:
                        tw.teks(x0 + ind, y_id, t, f_id, uk, HITAM)
                    y_id += spasi
                    i_id += 1

                while i_en < len(lines_en) and y_en <= batas_bawah:
                    pref, pref_x, t, ind, is_last = lines_en[i_en]
                    if pref:
                        tw.teks(x_en + pref_x, y_en, pref, f_en, uk, HITAM)
                    w_baris = col_w - ind
                    if not is_last:
                        tw.teks_justify(x_en + ind, y_en, t, f_en, uk, w_baris, HITAM)
                    else:
                        tw.teks(x_en + ind, y_en, t, f_en, uk, HITAM)
                    y_en += spasi
                    i_en += 1

                if i_id < len(lines_id) or i_en < len(lines_en):
                    buka_hal_pt()
                else:
                    y_cur = max(y_id, y_en)

        if tw is not None and page is not None:
            tw.selesai()
            self._tambah_watermark(page)

    # ------------------------------------------------------------------
    # RENDER TABEL (1 TABEL/PANEL PER HALAMAN, GAYA RESMI BPS PODES 2025)
    # ------------------------------------------------------------------
    def _gambar_tabel_bab(self, halaman_baru: Callable, bab: Bab, hal_tabel: dict[str, int]) -> None:
        hdr_id = bab.judul_id
        ftr_en = bab.judul_en
        st: dict = {"page": None, "tw": None, "idx": 0, "lbl": "", "y": Y_BAWAH + 100}

        def buka_halaman(judul_hal: str) -> None:
            if st["tw"] is not None:
                st["tw"].selesai()
                self._tambah_watermark(st["page"])
            p, idx, lbl = halaman_baru("tabel", judul_hal)
            tw = self._buat_tw(p)
            self._hiasan_halaman(p, tw, idx, lbl, hdr_id, ftr_en, mode_bab=True)
            st.update({"page": p, "tw": tw, "idx": idx, "lbl": lbl, "y": 82.0})

        for tabel in self.katalog.tabel_bab(bab.nomor):
            self._render_satu_tabel(tabel, st, buka_halaman, hal_tabel)

        if st["tw"] is not None:
            st["tw"].selesai()
            self._tambah_watermark(st["page"])

    def _gambar_lampiran_1(self, halaman_baru: Callable, tabel: Tabel, hal_lampiran: dict[str, int]) -> None:
        st: dict = {"page": None, "tw": None, "idx": 0, "lbl": "", "y": Y_BAWAH + 100}

        def buka_halaman(judul_hal: str) -> None:
            if st["tw"] is not None:
                st["tw"].selesai()
                self._tambah_watermark(st["page"])
            p, idx, lbl = halaman_baru("lampiran", judul_hal)
            tw = self._buat_tw(p)
            self._hiasan_halaman(p, tw, idx, lbl, "LAMPIRAN", "APPENDIX", mode_bab=True)
            st.update({"page": p, "tw": tw, "idx": idx, "lbl": lbl, "y": 82.0})

        hal_tmp: dict[str, int] = {}
        self._render_satu_tabel(tabel, st, buka_halaman, hal_tmp, awalan_id="Lampiran", awalan_en="Appendix", nomor_khusus="1.")
        if "lampiran_1" in hal_tmp:
            hal_lampiran["lampiran_1"] = hal_tmp["lampiran_1"]
        if st["tw"] is not None:
            st["tw"].selesai()
            self._tambah_watermark(st["page"])

    def _render_satu_tabel(
        self,
        tabel: Tabel,
        st: dict,
        buka_halaman: Callable[[str], None],
        hal_rekam: dict[str, int],
        awalan_id: str | None = None,
        awalan_en: str | None = None,
        nomor_khusus: str | None = None,
    ) -> None:
        data = self.data_tabel[tabel.id]
        kec_list = data["kecamatan"]
        th_judul = self.edisi + tabel.tahun_offset
        jid_bersih = _superskrip_catatan(_subs_teks(tabel.judul_id, self.edisi, self.wil, th_judul))
        jen_bersih = _superskrip_catatan(_subs_teks(tabel.judul_en, self.edisi, self.wil, th_judul))
        kol_map = tabel.kolom_per_kunci

        for p_idx, panel in enumerate(tabel.panel):
            panel_cols = [kol_map[k] for k in panel.kolom_kunci if k in kol_map]
            is_last_panel = p_idx == len(tabel.panel) - 1

            # Pecah baris bila jumlah kecamatan > 22 agar rapi di banyak halaman
            ukuran_potong = 22
            potongan = [kec_list[i : i + ukuran_potong] for i in range(0, max(1, len(kec_list)), ukuran_potong)]

            for chunk_idx, sub_kec in enumerate(potongan):
                is_lanj = panel.lanjutan or chunk_idx > 0
                is_last_chunk = is_last_panel and (chunk_idx == len(potongan) - 1)

                # Sesuai publikasi resmi 2025: 1 tabel (atau 1 panel lanjutan) menempati 1 halaman sendiri
                buka_halaman(f"Tabel {tabel.id}" if not awalan_id else f"{awalan_id} {nomor_khusus or ''}".strip())

                if p_idx == 0 and chunk_idx == 0 and tabel.id not in hal_rekam:
                    hal_rekam[tabel.id] = int(st["lbl"])

                x0, x1 = self._x_konten(st["idx"])
                st["y"] = self._gambar_panel(
                    st["page"],
                    st["tw"],
                    x0,
                    x1,
                    st["y"],
                    tabel,
                    panel,
                    panel_cols,
                    sub_kec,
                    data,
                    jid_bersih,
                    jen_bersih,
                    is_lanj=is_lanj,
                    tampil_total=(tabel.baris_total and chunk_idx == len(potongan) - 1),
                    tampil_catatan=is_last_chunk,
                    awalan_id=awalan_id,
                    awalan_en=awalan_en,
                    nomor_khusus=nomor_khusus,
                )

    def _estimasi_tinggi_panel(
        self,
        tabel: Tabel,
        panel_cols: list[Kolom],
        n_baris: int,
        tampil_catatan: bool,
        jid: str,
        jen: str,
    ) -> float:
        ada_grup = any(k.grup_id for k in panel_cols)
        h_judul = (len(_bungkus(jid, self.fonts["s_bold"], 9.0, KONTEN_LEBAR - 64)) + len(_bungkus(jen, self.fonts["s_bold_it"], 8.6, KONTEN_LEBAR - 64))) * 11.2 + 12
        h_hdr = 48.0 if ada_grup else 34.0
        h_colnum = 11.0
        h_rows = (n_baris + (1 if tabel.baris_total else 0)) * 14.0
        h_cat = 26.0 if tampil_catatan else 4.0
        return h_judul + h_hdr + h_colnum + h_rows + h_cat

    def _gambar_panel(
        self,
        page: fitz.Page,
        tw: _TulisHalaman,
        x0: float,
        x1: float,
        y_awal: float,
        tabel: Tabel,
        panel: PanelTabel,
        panel_cols: list[Kolom],
        sub_kec: list[dict],
        data: dict,
        jid: str,
        jen: str,
        is_lanj: bool,
        tampil_total: bool,
        tampil_catatan: bool,
        awalan_id: str | None = None,
        awalan_en: str | None = None,
        nomor_khusus: str | None = None,
    ) -> float:
        w_tot = x1 - x0
        y = y_awal
        sh = page.new_shape()

        # 1. Blok Judul Tabel 3-kolom resmi BPS Podes 2025:
        #    Kolom 1: "Tabel" (8pt Bold) / garis tipis 0.465pt / "Table" (8pt BoldItalic)
        #    Kolom 2: Nomor tabel ("1.1") rata tengah vertikal
        #    Kolom 3: Judul ID tebal 8pt hitam + Judul EN tebal miring 8pt hitam
        lbl_id = awalan_id or ("Lanjutan Tabel" if is_lanj else "Tabel")
        lbl_en = awalan_en or ("Continued Table" if is_lanj else "Table")
        if awalan_id and is_lanj:
            lbl_id = f"Lanjutan {awalan_id}"
            lbl_en = f"Continued {awalan_en or awalan_id}"
        no_str = nomor_khusus if nomor_khusus is not None else tabel.id

        w_lbl = max(_lebar_teks(lbl_id, self.fonts["s_bold"], 8.0), _lebar_teks(lbl_en, self.fonts["s_bold_it"], 8.0)) + 2.0
        w_no = max(24.0, _lebar_teks(no_str, self.fonts["s_bold"], 8.0) + 12.0)
        x_no = x0 + w_lbl + 12.0
        x_j = x_no + w_no
        lebar_j = x1 - x_j

        tw.teks(x0, y, lbl_id, self.fonts["s_bold"], 8.0, HITAM)
        sh.draw_line((x0, y + 2.6), (x0 + w_lbl - 1.0, y + 2.6))
        sh.finish(color=HITAM, width=0.465)
        tw.teks(x0, y + 10.2, lbl_en, self.fonts["s_bold_it"], 8.0, HITAM)
        tw.teks(x_no, y + 5.4, no_str, self.fonts["s_bold"], 8.0, HITAM)

        y_j = y
        br_jid = _bungkus(jid, self.fonts["s_bold"], 8.0, lebar_j)
        for br in br_jid:
            tw.teks(x_j, y_j, br, self.fonts["s_bold"], 8.0, HITAM)
            y_j += 9.4
        br_jen = _bungkus(jen, self.fonts["s_bold_it"], 8.0, lebar_j)
        for br in br_jen:
            tw.teks(x_j, y_j, br, self.fonts["s_bold_it"], 8.0, HITAM)
            y_j += 9.4
        y = max(y + 20.0, y_j) + 8.0

        # 2. Hitung lebar proporsional kolom
        mentah_w = [max(78.0, float(panel.lebar_kolom_kec))] + [max(26.0, float(k.lebar)) for k in panel_cols]
        skala = w_tot / sum(mentah_w)
        col_ws = [v * skala for v in mentah_w]
        col_xs = [x0]
        for cw in col_ws[:-1]:
            col_xs.append(col_xs[-1] + cw)

        ada_grup = any(k.grup_id for k in panel_cols)

        # Ukuran font header resmi 7.0pt (adaptif bila berkolom sangat banyak)
        uk_hdr_id = 7.0 if len(panel_cols) <= 7 else (6.3 if len(panel_cols) <= 10 else 5.7)
        uk_hdr_en = uk_hdr_id

        if not ada_grup:
            # 1-level header (tanpa garis vertikal sesuai publikasi resmi 2025)
            header_sel: list[tuple[list[str], list[str]]] = [
                (["Kecamatan"], ["District"]),
            ]
            for k in panel_cols:
                b_id = _bungkus(k.label_id, self.fonts["s_bold"], uk_hdr_id, col_ws[len(header_sel)] - 6)
                b_en = _bungkus(k.label_en, self.fonts["s_bold_it"], uk_hdr_en, col_ws[len(header_sel)] - 6) if k.label_en else []
                header_sel.append((b_id, b_en))
            max_lines = max(len(a) + len(b) for a, b in header_sel)
            h_hdr = max(34.0, max_lines * (uk_hdr_id + 1.6) + 12.0)

            sh.draw_rect(fitz.Rect(x0, y, x1, y + h_hdr))
            sh.finish(color=None, fill=self.palet["header"])

            for ci, (b_id, b_en) in enumerate(header_sel):
                tot_h = len(b_id) * (uk_hdr_id + 1.5) + len(b_en) * (uk_hdr_en + 1.5)
                cy = y + (h_hdr - tot_h) / 2.0 + uk_hdr_id
                for br in b_id:
                    tw.teks(col_xs[ci], cy, br, self.fonts["s_bold"], uk_hdr_id, self.teks_header, "tengah", col_ws[ci])
                    cy += uk_hdr_id + 1.5
                for br in b_en:
                    tw.teks(col_xs[ci], cy, br, self.fonts["s_bold_it"], uk_hdr_en, self.teks_header, "tengah", col_ws[ci])
                    cy += uk_hdr_en + 1.5
            y += h_hdr
        else:
            # 2-level merged header (tanpa garis vertikal, hanya garis tipis gelap di bawah label grup)
            segmen: list[tuple[str, str, int, int]] = []
            ci = 1
            while ci <= len(panel_cols):
                k = panel_cols[ci - 1]
                if not k.grup_id:
                    segmen.append(("", "", ci, ci + 1))
                    ci += 1
                else:
                    j = ci + 1
                    while j <= len(panel_cols) and panel_cols[j - 1].grup_id == k.grup_id:
                        j += 1
                    segmen.append((k.grup_id, k.grup_en, ci, j))
                    ci = j

            h_r0 = 20.0
            for gid, gen, c_a, c_b in segmen:
                if gid:
                    sw = sum(col_ws[c_a:c_b]) - 6
                    n0 = len(_bungkus(gid, self.fonts["s_bold"], uk_hdr_id, sw)) + (
                        len(_bungkus(gen, self.fonts["s_bold_it"], uk_hdr_en, sw)) if gen else 0
                    )
                    h_r0 = max(h_r0, n0 * (uk_hdr_id + 1.5) + 7.0)
            h_r1 = 22.0
            for c_idx, k in enumerate(panel_cols, start=1):
                if k.grup_id:
                    sw = col_ws[c_idx] - 4
                    n1 = len(_bungkus(k.label_id, self.fonts["s_bold"], uk_hdr_id, sw)) + (
                        len(_bungkus(k.label_en, self.fonts["s_bold_it"], uk_hdr_en, sw)) if k.label_en else 0
                    )
                    h_r1 = max(h_r1, n1 * (uk_hdr_id + 1.5) + 7.0)
            h_tot = h_r0 + h_r1

            sh.draw_rect(fitz.Rect(x0, y, x1, y + h_tot))
            sh.finish(color=None, fill=self.palet["header"])

            cy0 = y + (h_tot - (uk_hdr_id + uk_hdr_en + 3)) / 2.0 + uk_hdr_id
            tw.teks(col_xs[0], cy0, "Kecamatan", self.fonts["s_bold"], uk_hdr_id, self.teks_header, "tengah", col_ws[0])
            tw.teks(col_xs[0], cy0 + uk_hdr_id + 1.5, "District", self.fonts["s_bold_it"], uk_hdr_en, self.teks_header, "tengah", col_ws[0])

            for gid, gen, c_a, c_b in segmen:
                sx0 = col_xs[c_a]
                sw = sum(col_ws[c_a:c_b])
                if not gid:
                    k = panel_cols[c_a - 1]
                    b_id = _bungkus(k.label_id, self.fonts["s_bold"], uk_hdr_id, sw - 4)
                    b_en = _bungkus(k.label_en, self.fonts["s_bold_it"], uk_hdr_en, sw - 4) if k.label_en else []
                    th_b = len(b_id) * (uk_hdr_id + 1.5) + len(b_en) * (uk_hdr_en + 1.5)
                    cy = y + (h_tot - th_b) / 2.0 + uk_hdr_id
                    for br in b_id:
                        tw.teks(sx0, cy, br, self.fonts["s_bold"], uk_hdr_id, self.teks_header, "tengah", sw)
                        cy += uk_hdr_id + 1.5
                    for br in b_en:
                        tw.teks(sx0, cy, br, self.fonts["s_bold_it"], uk_hdr_en, self.teks_header, "tengah", sw)
                        cy += uk_hdr_en + 1.5
                else:
                    sh.draw_line((sx0 + 1.5, y + h_r0), (sx0 + sw - 1.5, y + h_r0))
                    sh.finish(color=self.teks_header, width=0.5)
                    g_id_b = _bungkus(gid, self.fonts["s_bold"], uk_hdr_id, sw - 5)
                    g_en_b = _bungkus(gen, self.fonts["s_bold_it"], uk_hdr_en, sw - 5) if gen else []
                    th_g = len(g_id_b) * (uk_hdr_id + 1.5) + len(g_en_b) * (uk_hdr_en + 1.5)
                    cy = y + (h_r0 - th_g) / 2.0 + uk_hdr_id
                    for br in g_id_b:
                        tw.teks(sx0, cy, br, self.fonts["s_bold"], uk_hdr_id, self.teks_header, "tengah", sw)
                        cy += uk_hdr_id + 1.5
                    for br in g_en_b:
                        tw.teks(sx0, cy, br, self.fonts["s_bold_it"], uk_hdr_en, self.teks_header, "tengah", sw)
                        cy += uk_hdr_en + 1.5

                    for ci_sub in range(c_a, c_b):
                        ks = panel_cols[ci_sub - 1]
                        s_id_b = _bungkus(ks.label_id, self.fonts["s_bold"], uk_hdr_id, col_ws[ci_sub] - 4)
                        s_en_b = _bungkus(ks.label_en, self.fonts["s_bold_it"], uk_hdr_en, col_ws[ci_sub] - 4) if ks.label_en else []
                        th_s = len(s_id_b) * (uk_hdr_id + 1.4) + len(s_en_b) * (uk_hdr_en + 1.4)
                        cy = y + h_r0 + (h_r1 - th_s) / 2.0 + uk_hdr_id
                        for br in s_id_b:
                            tw.teks(col_xs[ci_sub], cy, br, self.fonts["s_bold"], uk_hdr_id, self.teks_header, "tengah", col_ws[ci_sub])
                            cy += uk_hdr_id + 1.4
                        for br in s_en_b:
                            tw.teks(col_xs[ci_sub], cy, br, self.fonts["s_bold_it"], uk_hdr_en, self.teks_header, "tengah", col_ws[ci_sub])
                            cy += uk_hdr_en + 1.4
            y += h_tot

        # 3. Baris Nomor Kolom (1), (2), ... (height 10.2pt, 6.0pt bold)
        h_num = 10.2
        sh.draw_rect(fitz.Rect(x0, y, x1, y + h_num))
        sh.finish(color=None, fill=self.palet["sub_total"])
        tw.teks(col_xs[0], y + 7.4, "(1)", self.fonts["s_bold"], 6.0, self.teks_subtotal, "tengah", col_ws[0])
        for ci_d, k in enumerate(panel_cols, start=1):
            tw.teks(col_xs[ci_d], y + 7.4, f"({k.nomor})", self.fonts["s_bold"], 6.0, self.teks_subtotal, "tengah", col_ws[ci_d])
        y += h_num

        # 4. Baris Data Kecamatan — pola pita 5-baris resmi BPS (4.2pt strip belang1 atas/bawah + blok 5 baris belang2)
        h_row = 11.4
        pad_blok = 4.2
        uk_val = 7.0 if len(panel_cols) <= 9 else 6.4
        fmt_tot = data["terformat"]["total"]

        # Hitung batas kanan rata-optik per kolom angka agar digit satuan lurus di tengah kolom (persis 2025!)
        x_kanan_kol: list[float] = [0.0]
        for ci_d, k in enumerate(panel_cols, start=1):
            lebar_maks_col = 0.0
            for kec in sub_kec:
                t_c = data["terformat"]["kecamatan"].get(kec["kode"], {}).get(k.kunci, "")
                lebar_maks_col = max(lebar_maks_col, _lebar_teks(t_c, self.fonts["s_reg"], uk_val))
            if tampil_total:
                lebar_maks_col = max(lebar_maks_col, _lebar_teks(fmt_tot.get(k.kunci, ""), self.fonts["s_bold"], uk_val))
            lebar_maks_col = min(lebar_maks_col, col_ws[ci_d] - 6.0)
            cx_mid = col_xs[ci_d] + col_ws[ci_d] / 2.0
            x_kanan_kol.append(cx_mid + max(lebar_maks_col, 4.0) / 2.0)

        # Strip pembuka 4.2pt belang1
        sh.draw_rect(fitz.Rect(x0, y, x1, y + pad_blok))
        sh.finish(color=None, fill=self.palet["belang1"])
        y += pad_blok

        for r_i, kec in enumerate(sub_kec):
            ck = kec["kode"]
            bg = self.palet["belang2"] if (r_i % 2 == 0) else self.palet["belang1"]
            sh.draw_rect(fitz.Rect(x0, y, x1, y + h_row))
            sh.finish(color=None, fill=bg)
            tw.teks(col_xs[0] + 5.7, y + 8.2, kec["nama"], self.fonts["s_reg"], uk_val, HITAM, "kiri")
            fmt_row = data["terformat"]["kecamatan"].get(ck, {})
            val_row = data["nilai"].get(ck, {})
            for ci_d, k in enumerate(panel_cols, start=1):
                val_raw = val_row.get(k.kunci)
                if val_raw is None and self.tandai_kosong:
                    sh.draw_rect(fitz.Rect(col_xs[ci_d] + 0.5, y + 0.5, col_xs[ci_d] + col_ws[ci_d] - 0.5, y + h_row - 0.5))
                    sh.finish(color=None, fill=MERAH_KOSONG)
                txt = fmt_row.get(k.kunci, "")
                if txt == "–":
                    tw.teks(col_xs[ci_d], y + 8.2, txt, self.fonts["s_reg"], uk_val, HITAM, "tengah", col_ws[ci_d])
                else:
                    tw.teks(x_kanan_kol[ci_d], y + 8.2, txt, self.fonts["s_reg"], uk_val, HITAM, "kanan")
            y += h_row

        # Strip penutup 4.2pt belang1 sebelum baris total
        sh.draw_rect(fitz.Rect(x0, y, x1, y + pad_blok))
        sh.finish(color=None, fill=self.palet["belang1"])
        y += pad_blok

        # 5. Baris Total Kabupaten (nama Kabupaten RATA TENGAH di kolom 1, tinggi 13.0pt, tanpa garis bawah gelap)
        if tampil_total:
            h_tot_row = 13.0
            sh.draw_rect(fitz.Rect(x0, y, x1, y + h_tot_row))
            sh.finish(color=None, fill=self.palet["sub_total"])
            tw.teks(col_xs[0], y + 9.0, self.wil.get("nama_kab", "Belitung"), self.fonts["s_bold"], uk_val, self.teks_subtotal, "tengah", col_ws[0])
            for ci_d, k in enumerate(panel_cols, start=1):
                txt = fmt_tot.get(k.kunci, "")
                if txt == "–":
                    tw.teks(col_xs[ci_d], y + 9.0, txt, self.fonts["s_reg"], uk_val, self.teks_subtotal, "tengah", col_ws[ci_d])
                else:
                    tw.teks(x_kanan_kol[ci_d], y + 9.0, txt, self.fonts["s_bold"], uk_val, self.teks_subtotal, "kanan")
            y += h_tot_row

        sh.commit()

        # 6. Catatan kaki (hanya bila tabel memiliki catatan, indentasi gantung & rata kiri-kanan)
        if tampil_catatan and (tabel.catatan_id or tabel.catatan_en):
            y += 12.0
            lbl_c_id = (self.label.get("catatan_id") or "Catatan:").strip() or "Catatan:"
            lbl_c_en = (self.label.get("catatan_en") or "Note:").strip() or "Note:"
            ind_cat = max(
                29.0,
                _lebar_teks(lbl_c_id, self.fonts["s_reg"], 6.5) + 5.0,
                _lebar_teks(lbl_c_en, self.fonts["s_it"], 6.5) + 5.0,
            )
            w_cat = w_tot - ind_cat
            if tabel.catatan_id:
                teks_c = _superskrip_catatan(_subs_teks(tabel.catatan_id, self.edisi, self.wil))
                teks_c = re.sub(r"^(?:Catatan|Note):\s*", "", teks_c, flags=re.I)
                tw.teks(x0, y, lbl_c_id, self.fonts["s_reg"], 6.5, HITAM)
                brs_c = _bungkus(teks_c, self.fonts["s_reg"], 6.5, w_cat)
                for bi, br in enumerate(brs_c):
                    if bi < len(brs_c) - 1:
                        tw.teks_justify(x0 + ind_cat, y, br, self.fonts["s_reg"], 6.5, w_cat, HITAM)
                    else:
                        tw.teks(x0 + ind_cat, y, br, self.fonts["s_reg"], 6.5, HITAM)
                    y += 8.6
            if tabel.catatan_en:
                y += 3.0
                teks_e = _superskrip_catatan(_subs_teks(tabel.catatan_en, self.edisi, self.wil))
                teks_e = re.sub(r"^(?:Catatan|Note):\s*", "", teks_e, flags=re.I)
                tw.teks(x0, y, lbl_c_en, self.fonts["s_it"], 6.5, HITAM)
                brs_e = _bungkus(teks_e, self.fonts["s_it"], 6.5, w_cat)
                for bi, br in enumerate(brs_e):
                    if bi < len(brs_e) - 1:
                        tw.teks_justify(x0 + ind_cat, y, br, self.fonts["s_it"], 6.5, w_cat, HITAM)
                    else:
                        tw.teks(x0 + ind_cat, y, br, self.fonts["s_it"], 6.5, HITAM)
                    y += 8.6

        return y

    # ------------------------------------------------------------------
    # DAFTAR PUSTAKA & LAMPIRAN 2 (KUESIONER PDF)
    # ------------------------------------------------------------------
    def _gambar_daftar_pustaka(self, halaman_baru: Callable) -> None:
        page, idx, lbl = halaman_baru("daftar_pustaka", "Daftar Pustaka")
        tw = self._buat_tw(page)
        self._hiasan_halaman(page, tw, idx, lbl, "DAFTAR PUSTAKA", "BIBLIOGRAPHY", mode_bab=True)
        x0, x1 = self._x_konten(idx)
        w = x1 - x0
        y = 108.0
        tw.teks(x0, y, "Daftar Pustaka", self.fonts["m_bold"], 32, self.palet["aksen"])
        y += 28.0
        tw.teks(x0, y, "Bibliography", self.fonts["m_bold_it"], 21, self.palet["aksen"])
        y += 42.0

        if self._draf_pustaka is not None:
            items = [_subs_teks(str(raw), self.edisi, self.wil) for raw in self._draf_pustaka if str(raw).strip()]
        elif self.naskah is not None:
            items = [_subs_teks(raw, self.edisi, self.wil) for raw in self.naskah.daftar_pustaka()["entri"]]
        else:
            dp_list = self.penjelasan.get("daftar_pustaka", {}).get("id", [])
            if not dp_list:
                dp_list = [
                    f"Direktorat Statistik Ketahanan Sosial. {self.edisi}. Buku 1: Pedoman Kepala BPS Provinsi dan Kabupaten/Kota Pemutakhiran Data Perkembangan Desa {self.edisi} (Potensi Desa {self.edisi}). Jakarta: Badan Pusat Statistik.",
                    f"Direktorat Statistik Ketahanan Sosial. {self.edisi}. Buku 3: Pedoman Konsep dan Definisi Pemutakhiran Data Perkembangan Desa {self.edisi} (Potensi Desa {self.edisi}). Jakarta: Badan Pusat Statistik.",
                ]
            items = []
            for raw in dp_list:
                t = _subs_teks(raw, self.edisi, self.wil)
                bagian = re.split(r"(?<=\.)\s+(?=Direktorat Statistik)", t)
                items.extend(b.strip() for b in bagian if b.strip())

        uk = 10.0
        ind = 42.5
        for it in items:
            m = re.match(r"^(.*?\.\s*\d{4}\.\s+)(Buku\s+\d+:[^.]+\.)(\s*.*)$", it)
            if m:
                segmen_teks = [(m.group(1), self.fonts["s_reg"]), (m.group(2), self.fonts["s_it"]), (m.group(3), self.fonts["s_reg"])]
                token: list[tuple[str, fitz.Font]] = []
                for teks_seg, f_seg in segmen_teks:
                    for kata in teks_seg.split():
                        token.append((kata, f_seg))
                baris_tok: list[list[tuple[str, fitz.Font]]] = []
                cur: list[tuple[str, fitz.Font]] = []
                cur_w = 0.0
                sp_w = _lebar_teks(" ", self.fonts["s_reg"], uk)
                for kata, f_k in token:
                    max_w = w if not baris_tok else (w - ind)
                    kw = _lebar_teks(kata, f_k, uk)
                    if cur and cur_w + sp_w + kw > max_w:
                        baris_tok.append(cur)
                        cur = [(kata, f_k)]
                        cur_w = kw
                    else:
                        if cur:
                            cur_w += sp_w
                        cur.append((kata, f_k))
                        cur_w += kw
                if cur:
                    baris_tok.append(cur)
                for bi, b_tok in enumerate(baris_tok):
                    bx = x0 + (0.0 if bi == 0 else ind)
                    bw = w if bi == 0 else (w - ind)
                    tw.teks_justify_campur(bx, y, b_tok, uk, bw, justify=(bi < len(baris_tok) - 1), warna=HITAM)
                    y += 12.5
            else:
                brs = _bungkus(it, self.fonts["s_reg"], uk, w - ind)
                for i, b in enumerate(brs):
                    bx = x0 + (0.0 if i == 0 else ind)
                    bw = w if i == 0 else (w - ind)
                    if i < len(brs) - 1:
                        tw.teks_justify(bx, y, b, self.fonts["s_reg"], uk, bw, HITAM)
                    else:
                        tw.teks(bx, y, b, self.fonts["s_reg"], uk, HITAM)
                    y += 12.5
            y += 10.0

        tw.selesai()
        self._tambah_watermark(page)

    def _gambar_kuesioner(self, halaman_baru: Callable, hal_lampiran: dict[str, int]) -> None:
        if self._kues_path is None or not self._kues_path.exists():
            page, idx, lbl = halaman_baru("kuesioner", "Lampiran 2 — Kuesioner")
            hal_lampiran["lampiran_2"] = int(lbl)
            tw = self._buat_tw(page)
            self._hiasan_halaman(page, tw, idx, lbl, "LAMPIRAN", "APPENDIX", mode_bab=True)
            x0, x1 = self._x_konten(idx)
            tw.teks(x0, 120, f"Lampiran 2: Kuesioner Podes {self.edisi} belum diunggah.", self.fonts["s_reg"], 10, ABU)
            tw.selesai()
            self._tambah_watermark(page)
            return

        kdoc = fitz.open(self._kues_path)
        try:
            for ki in range(len(kdoc)):
                page, idx, lbl = halaman_baru("kuesioner", f"Kuesioner Hal. {ki + 1}")
                if ki == 0:
                    hal_lampiran["lampiran_2"] = int(lbl)
                tw = self._buat_tw(page)
                self._hiasan_halaman(page, tw, idx, lbl, "LAMPIRAN", "APPENDIX", mode_bab=True)
                x0, x1 = self._x_konten(idx)
                y_mulai = 74.0
                if ki == 0:
                    # Blok judul 3-kolom resmi Lampiran 2 (persis publikasi 2025)
                    sh = page.new_shape()
                    w_lbl = max(_lebar_teks("Lampiran", self.fonts["s_bold"], 8.0), _lebar_teks("Appendix", self.fonts["s_bold_it"], 8.0)) + 2.0
                    x_no = x0 + w_lbl + 12.0
                    x_j = x_no + 22.0
                    lebar_j = x1 - x_j
                    y0_k = 82.0
                    tw.teks(x0, y0_k, "Lampiran", self.fonts["s_bold"], 8.0, HITAM)
                    sh.draw_line((x0, y0_k + 2.6), (x0 + w_lbl - 1.0, y0_k + 2.6))
                    sh.finish(color=HITAM, width=0.465)
                    sh.commit()
                    tw.teks(x0, y0_k + 10.2, "Appendix", self.fonts["s_bold_it"], 8.0, HITAM)
                    tw.teks(x_no, y0_k + 5.4, "2.", self.fonts["s_bold"], 8.0, HITAM)
                    y_j = y0_k
                    j_kues_id = _subs_teks(self.label.get("lampiran_2_id") or LABEL_BAWAAN["lampiran_2_id"], self.edisi, self.wil)
                    j_kues_en = _subs_teks(self.label.get("lampiran_2_en") or LABEL_BAWAAN["lampiran_2_en"], self.edisi, self.wil)
                    for br in _bungkus(j_kues_id, self.fonts["s_bold"], 8.0, lebar_j):
                        tw.teks(x_j, y_j, br, self.fonts["s_bold"], 8.0, HITAM)
                        y_j += 9.4
                    for br in _bungkus(j_kues_en, self.fonts["s_bold_it"], 8.0, lebar_j):
                        tw.teks(x_j, y_j, br, self.fonts["s_bold_it"], 8.0, HITAM)
                        y_j += 9.4
                    y_mulai = max(y0_k + 24.0, y_j + 6.0)
                target = fitz.Rect(x0, y_mulai, x1, Y_BAWAH)
                if self._tulis_aktif:
                    page.show_pdf_page(target, kdoc, ki, keep_proportion=True)
                tw.selesai()
                self._tambah_watermark(page)
        finally:
            kdoc.close()

    def bangun(self, tujuan: Path) -> dict:
        self._lapor(5, "Menghitung penomoran halaman & Daftar Isi (Lintas 1)...")
        doc1, toc1 = self._susun_sekali(toc_in=None, tulis_akhir=False)
        doc1.close()

        self._lapor(18, "Menyusun halaman publikasi B5 (Lintas 2)...")
        doc2, toc2 = self._susun_sekali(toc_in=toc1, tulis_akhir=True)
        # Jaga agar halaman benar-benar stabil jika Daftar Isi/Tabel bergeser
        if toc2["romawi_akhir"] != toc1["romawi_akhir"] or toc2["arab_akhir"] != toc1["arab_akhir"]:
            doc2.close()
            doc2, toc2 = self._susun_sekali(toc_in=toc2, tulis_akhir=True)

        self._lapor(95, "Menyimpan berkas PDF...")
        tujuan = Path(tujuan)
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        tmp = tujuan.with_suffix(".pdf.tmp")
        jumlah_halaman = len(doc2)
        try:
            doc2.save(str(tmp), deflate=True, garbage=3)
        finally:
            doc2.close()
        os.replace(tmp, tujuan)
        self._lapor(100, "Selesai menyusun PDF.")

        return {
            "pdf": tujuan,
            "jumlah_halaman": jumlah_halaman,
            "romawi_akhir": toc2["romawi_akhir"],
            "arab_akhir": toc2["arab_akhir"],
            "peta_halaman": toc2["peta_halaman"],
            "sel_kosong": self.sel_kosong_total,
        }


def susun_pdf(
    gudang: GudangData,
    desain: SimpananDesain,
    ringkasan: SimpananRingkasan,
    warna: SimpananWarna,
    edisi: int,
    tujuan: Path,
    latihan: bool = False,
    tandai_kosong: bool = False,
    progres_cb: Callable[[int, str], None] | None = None,
    naskah: SimpananNaskah | None = None,
) -> dict:
    """Susun publikasi buku B5 PDF lengkap 2-lintas tanpa Adobe InDesign."""
    penyusun = _PenyusunBuku(
        gudang=gudang,
        desain=desain,
        ringkasan=ringkasan,
        warna=warna,
        edisi=edisi,
        latihan=latihan,
        tandai_kosong=tandai_kosong,
        progres_cb=progres_cb,
        naskah=naskah,
    )
    return penyusun.bangun(Path(tujuan))


def render_halaman_png(pdf_path: Path, nomor_hal_1based: int, dpi: int = 120) -> bytes:
    """Render satu halaman PDF menjadi gambar PNG untuk pratinjau di aplikasi."""
    doc = fitz.open(pdf_path)
    try:
        if nomor_hal_1based < 1 or nomor_hal_1based > len(doc):
            raise IndexError(f"Nomor halaman di luar rentang (1..{len(doc)}): {nomor_hal_1based}")
        page = doc[nomor_hal_1based - 1]
        skala = dpi / 72.0
        return page.get_pixmap(matrix=fitz.Matrix(skala, skala), alpha=False).tobytes("png")
    finally:
        doc.close()


def pratinjau_bagian_png(
    gudang: GudangData,
    desain: SimpananDesain,
    ringkasan: SimpananRingkasan,
    warna: SimpananWarna,
    naskah: SimpananNaskah,
    edisi: int,
    bagian: str,
    sub: str = "",
    halaman: int = 1,
    lebar: int = 520,
    draf: dict | None = None,
) -> tuple[bytes, int, int, str]:
    """Render pratinjau B5 langsung untuk 1 bagian naskah/desain (mendukung draf belum tersimpan).

    Mengembalikan (png_bytes, total_halaman, halaman_aktif_1based, label_halaman).
    """
    from dataclasses import replace as _replace

    bag = (bagian or "penjelasan").strip().lower()
    sub_clean = (sub or "").strip()
    draf_d = draf if isinstance(draf, dict) else {}

    info_desain = desain.baca(edisi)
    teks_ringkasan = ringkasan.ambil(edisi)
    draf_pen: tuple[str, dict] | None = None
    draf_pustaka: list[str] | None = None
    draf_label: dict | None = None

    if bag == "pengantar" and draf_d:
        pg = dict(info_desain.get("pengantar", {}))
        for k in ("nama_kepala", "tempat", "bulan_id", "bulan_en", "jabatan_id", "jabatan_en", "teks_id", "teks_en"):
            if k in draf_d and draf_d[k] is not None:
                pg[k] = str(draf_d[k])
        info_desain = {**info_desain, "pengantar": pg}
    elif bag == "tim" and draf_d and isinstance(draf_d.get("peran_kustom"), list):
        tim = dict(info_desain.get("tim", {}))
        tim["peran_aktif"] = [
            {
                "judul_id": str(pr.get("judul_id", "")).strip(),
                "judul_en": str(pr.get("judul_en", "")).strip(),
                "nama": str(pr.get("nama", "")).strip(),
            }
            for pr in draf_d["peran_kustom"]
            if isinstance(pr, dict)
            and (str(pr.get("judul_id", "")).strip() or str(pr.get("judul_en", "")).strip() or str(pr.get("nama", "")).strip())
        ]
        info_desain = {**info_desain, "tim": tim}
    elif bag == "katalog" and draf_d:
        kat = dict(info_desain.get("katalog", {}))
        for k, v in draf_d.items():
            if v is not None:
                kat[k] = int(v) if k == "volume" and str(v).isdigit() else str(v)
        info_desain = {**info_desain, "katalog": kat}
    elif bag == "ringkasan" and draf_d:
        teks_ringkasan = {
            **teks_ringkasan,
            "id": str(draf_d.get("id", teks_ringkasan.get("id", ""))),
            "en": str(draf_d.get("en", teks_ringkasan.get("en", ""))),
        }
    elif bag == "penjelasan" and draf_d:
        target_bag = sub_clean if (sub_clean == "umum" or sub_clean.startswith("bab")) else "umum"
        items_id = draf_d.get("id")
        items_en = draf_d.get("en")
        if isinstance(items_id, list) and isinstance(items_en, list):
            draf_pen = (target_bag, {"id": items_id, "en": items_en})
    elif bag == "pustaka" and draf_d and isinstance(draf_d.get("entri"), list):
        draf_pustaka = [str(x) for x in draf_d["entri"]]
    elif bag == "label" and draf_d:
        src_lbl = draf_d.get("nilai") if isinstance(draf_d.get("nilai"), dict) else draf_d
        draf_label = dict(src_lbl)

    penyusun = _PenyusunBuku(
        gudang=gudang,
        desain=desain,
        ringkasan=ringkasan,
        warna=warna,
        edisi=edisi,
        latihan=False,
        tandai_kosong=False,
        naskah=naskah,
        muat_semua_tabel=False,
        draf_info_desain=info_desain,
        draf_ringkasan=teks_ringkasan,
        draf_penjelasan_bagian=draf_pen,
        draf_pustaka=draf_pustaka,
        draf_label=draf_label,
    )
    penyusun._tulis_aktif = True
    doc = fitz.open()
    label_list: list[str] = []

    def buat_hal(jenis: str, judul: str = "", idx_fisik_paksa: int | None = None, lbl_paksa: str | None = None):
        p = doc.new_page(width=LEBAR_B5, height=TINGGI_B5)
        idx = idx_fisik_paksa if idx_fisik_paksa is not None else len(doc)
        lbl = lbl_paksa if lbl_paksa is not None else str(len(doc))
        label_list.append(judul or lbl)
        return p, idx, lbl

    try:
        if bag == "katalog":
            p, idx, _ = buat_hal("katalog", "Halaman Katalog", idx_fisik_paksa=4, lbl_paksa="ii")
            penyusun._gambar_katalog(p, idx, None)
        elif bag == "tim":
            p, idx, _ = buat_hal("tim", "Tim Penyusun", idx_fisik_paksa=5, lbl_paksa="iii")
            penyusun._gambar_tim(p, idx)
        elif bag == "pengantar":
            p1, idx1, lbl1 = buat_hal("pengantar", "Kata Pengantar (ID)", idx_fisik_paksa=7, lbl_paksa="v")
            penyusun._gambar_pengantar(p1, idx1, lbl1, bahasa="id")
            p2, idx2, lbl2 = buat_hal("pengantar", "Preface (EN)", idx_fisik_paksa=8, lbl_paksa="vi")
            penyusun._gambar_pengantar(p2, idx2, lbl2, bahasa="en")
        elif bag == "ringkasan":
            penyusun._gambar_ringkasan(lambda j, jud="": buat_hal(j, f"Ringkasan Eksekutif (ID)"), "id")
            penyusun._gambar_ringkasan(lambda j, jud="": buat_hal(j, f"Executive Summary (EN)"), "en")
        elif bag == "pustaka":
            penyusun._gambar_daftar_pustaka(lambda j, jud="": buat_hal(j, "Daftar Pustaka"))
        elif bag == "lampiran_2":
            penyusun._gambar_kuesioner(lambda j, jud="": buat_hal(j, jud or "Lampiran 2"), {})
        elif bag == "tabel":
            tid = sub_clean if sub_clean in penyusun.katalog.tabel_per_id else "1.1"
            t_obj = penyusun.katalog.tabel_per_id[tid]
            if draf_d:
                kol_draf = draf_d.get("kolom") if isinstance(draf_d.get("kolom"), dict) else {}
                kol_baru = []
                for k in t_obj.kolom:
                    ko = kol_draf.get(k.kunci)
                    if isinstance(ko, dict):
                        kol_baru.append(
                            _replace(
                                k,
                                label_id=str(ko.get("label_id", k.label_id)),
                                label_en=str(ko.get("label_en", k.label_en)),
                                grup_id=str(ko.get("grup_id", k.grup_id)),
                                grup_en=str(ko.get("grup_en", k.grup_en)),
                            )
                        )
                    else:
                        kol_baru.append(k)
                t_obj = _replace(
                    t_obj,
                    judul_id=str(draf_d.get("judul_id", t_obj.judul_id)),
                    judul_en=str(draf_d.get("judul_en", t_obj.judul_en)),
                    catatan_id=str(draf_d.get("catatan_id", t_obj.catatan_id)),
                    catatan_en=str(draf_d.get("catatan_en", t_obj.catatan_en)),
                    kolom=tuple(kol_baru),
                )
            penyusun.data_tabel[tid] = gudang.ambil_tabel(edisi, tid)
            bab_obj = penyusun.katalog.bab_per_nomor.get(t_obj.bab)
            st = {"page": None, "tw": None, "idx": 0, "lbl": "", "y": Y_BAWAH + 100}

            def buka_tbl(judul_hal: str) -> None:
                if st["tw"] is not None:
                    st["tw"].selesai()
                p_t, idx_t, lbl_t = buat_hal("tabel", judul_hal)
                tw_t = penyusun._buat_tw(p_t)
                penyusun._hiasan_halaman(
                    p_t,
                    tw_t,
                    idx_t,
                    lbl_t,
                    bab_obj.judul_id if bab_obj else "LAMPIRAN",
                    bab_obj.judul_en if bab_obj else "APPENDIX",
                    mode_bab=True,
                )
                st.update({"page": p_t, "tw": tw_t, "idx": idx_t, "lbl": lbl_t, "y": 82.0})

            awalan_id = "Lampiran" if tid == "lampiran_1" else None
            awalan_en = "Appendix" if tid == "lampiran_1" else None
            nomor_kh = "1." if tid == "lampiran_1" else None
            penyusun._render_satu_tabel(t_obj, st, buka_tbl, {}, awalan_id=awalan_id, awalan_en=awalan_en, nomor_khusus=nomor_kh)
            if st["tw"] is not None:
                st["tw"].selesai()
        else:  # penjelasan (umum | bab1..bab11)
            target_bag = sub_clean if (sub_clean == "umum" or sub_clean.startswith("bab")) else "umum"
            blok_pt = penyusun.penjelasan.get(target_bag, {"id": [], "en": []})
            if target_bag == "umum":
                penyusun._gambar_penjelasan_2kolom(
                    lambda j, jud="": buat_hal(j, "Penjelasan Teknis Umum"),
                    f"Penjelasan Teknis\nPemutakhiran Data\nPerkembangan Desa {edisi}\n(Potensi Desa {edisi})",
                    f"Technical Notes on\nVillage Development\nData Update {edisi}\n(Village Potential {edisi})",
                    blok_pt,
                    jenis="penjelasan",
                    mode_bab=False,
                )
            else:
                no_bab = int(target_bag[3:]) if target_bag[3:].isdigit() else 1
                bab_obj = penyusun.katalog.bab_per_nomor.get(no_bab)
                j_id = bab_obj.judul_id if bab_obj else f"Bab {no_bab}"
                j_en = bab_obj.judul_en if bab_obj else f"Chapter {no_bab}"
                penyusun._gambar_penjelasan_2kolom(
                    lambda j, jud="": buat_hal(j, f"Penjelasan Bab {no_bab}"),
                    f"Penjelasan Teknis\n{j_id}",
                    f"Technical Notes\n{j_en}",
                    blok_pt,
                    jenis="penjelasan_bab",
                    hdr_kanan_id=j_id,
                    ftr_kanan_en=j_en,
                    mode_bab=True,
                )

        total = len(doc)
        if total == 0:
            doc.new_page(width=LEBAR_B5, height=TINGGI_B5)
            total = 1
            label_list.append("Kosong")
        hal_idx = max(1, min(total, int(halaman)))
        page = doc[hal_idx - 1]
        skala = max(160, min(1100, int(lebar))) / max(1.0, page.rect.width)
        png = page.get_pixmap(matrix=fitz.Matrix(skala, skala), alpha=False).tobytes("png")
        lbl_aktif = label_list[hal_idx - 1] if hal_idx - 1 < len(label_list) else str(hal_idx)
        return png, total, hal_idx, lbl_aktif
    finally:
        doc.close()
