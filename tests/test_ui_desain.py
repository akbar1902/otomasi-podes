"""Tes regresi sistem desain UI baru (token kontras, anti-slop, ikon, font offline, & kontrak DOM)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "podes" / "static"


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _extract_block_vars(css: str, selector_regex: str) -> dict[str, str]:
    m = re.search(selector_regex + r"\s*\{([^}]*)\}", css, re.S)
    if not m:
        return {}
    return {k: v.strip() for k, v in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", m.group(1))}


class TestUiDesain(unittest.TestCase):
    def setUp(self):
        self.html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.css = (STATIC / "css" / "podes.css").read_text(encoding="utf-8")
        self.fonts_css = (STATIC / "fonts" / "fonts.css").read_text(encoding="utf-8")
        self.desktop = (ROOT / "desktop.py").read_text(encoding="utf-8")

    def test_font_dm_sans_offline_dan_tanpa_cdn(self):
        self.assertIn("DM Sans", self.fonts_css)
        self.assertIn("IBM Plex Mono", self.fonts_css)
        woffs = re.findall(r"url\(([^)]+\.woff2)\)", self.fonts_css)
        self.assertGreaterEqual(len(woffs), 4)
        for name in woffs:
            p = STATIC / "fonts" / name.strip("'\"")
            self.assertTrue(p.exists(), f"Font lokal tidak ditemukan: {p}")
            self.assertGreater(p.stat().st_size, 5000)

        for label, txt in (("index.html", self.html), ("podes.css", self.css), ("fonts.css", self.fonts_css)):
            self.assertNotRegex(txt, r"https?://", f"Ditemukan URL CDN eksternal di {label}")

    def test_pustaka_ikon_solid_kustom_tersedia(self):
        ikon_js = STATIC / "js" / "ikon.js"
        self.assertTrue(ikon_js.exists(), "podes/static/js/ikon.js belum dibuat")
        src = ikon_js.read_text(encoding="utf-8")
        self.assertIn("window.PodesIkon", src)
        self.assertIn("window.PodesIkonDaftar", src)
        wajib = (
            "beranda", "data", "desain", "susun", "panduan", "infografis",
            "sampul", "dekorasi", "warna", "kuesioner", "ringkasan",
            "pengantar", "naskah", "tim", "idml", "cari", "unggah",
            "unduh", "folder", "tema-terang", "tema-gelap", "tema-sistem",
            "latihan", "undo", "redo", "kiri", "kanan", "chevron",
            "perbesar", "fokus", "tutup-fokus", "edit", "tutup", "tukar",
        )
        for nama in wajib:
            self.assertRegex(src, rf'(?:["\']?{re.escape(nama)}["\']?\s*:)', f"Ikon wajib '{nama}' tidak ada di ikon.js")
        self.assertIn("/podes/static/js/ikon.js", self.html)

    def test_kontras_wcag_aa_terang_dan_gelap(self):
        light = _extract_block_vars(self.css, r":root")
        dark = _extract_block_vars(self.css, r':root\[data-tema="dark"\]')
        for mode_name, tok in (("light", light), ("dark", dark)):
            for key in ("--kanvas", "--sidebar", "--permukaan", "--tinta", "--sekunder", "--redup", "--aksen", "--tinta-di-aksen", "--aksen-tinta"):
                self.assertIn(key, tok, f"Token {key} tidak ada pada tema {mode_name}")

        checks = [
            ("light tinta/sidebar", light["--tinta"], light["--sidebar"]),
            ("light sekunder/sidebar", light["--sekunder"], light["--sidebar"]),
            ("light redup/sidebar", light["--redup"], light["--sidebar"]),
            ("light redup/permukaan", light["--redup"], light["--permukaan"]),
            ("light aksen/tinta-di-aksen", light["--aksen"], light["--tinta-di-aksen"]),
            ("light aksen-tinta/permukaan", light["--aksen-tinta"], light["--permukaan"]),
            ("dark tinta/permukaan", dark["--tinta"], dark["--permukaan"]),
            ("dark sekunder/permukaan", dark["--sekunder"], dark["--permukaan"]),
            ("dark redup/permukaan", dark["--redup"], dark["--permukaan"]),
            ("dark aksen/tinta-di-aksen", dark["--aksen"], dark["--tinta-di-aksen"]),
            ("dark aksen-tinta/permukaan", dark["--aksen-tinta"], dark["--permukaan"]),
        ]
        for label, fg, bg in checks:
            self.assertGreaterEqual(_contrast(fg, bg), 4.5, f"Kontras gagal AA ({label}: {fg} on {bg})")

    def test_pagar_anti_slop_dan_stabilitas_css_html(self):
        self.assertNotRegex(self.css, r"transition\s*:\s*all\b", "Dilarang memakai transition: all")
        self.assertIn("overflow-x: clip", self.css)
        self.assertIn("scrollbar-gutter: stable", self.css)
        self.assertIn("prefers-reduced-motion", self.css)
        self.assertIn("--garis-input", self.css)
        self.assertIn("--ease-out", self.css)
        self.assertIn("scroll-margin-top", self.css)
        self.assertIn("174.2pt", self.css)
        self.assertIn("152.3pt", self.css)

        # Tidak ada lagi tombol ikon berbasis entitas HTML mentah
        for ent in ("&#8630;", "&#8631;", "&#8249;", "&#8250;", "&#9888;"):
            self.assertNotIn(ent, self.html, f"Masih ada ikon entitas HTML mentah {ent} di index.html")

        # Tidak ada topbar lama & tidak ada eyebrow di atas H1 Beranda
        self.assertNotIn('class="topbar"', self.html)
        self.assertNotRegex(self.html, r'<p class="konteks-hal"[^>]*>.*?</p>\s*<h1', "Dilarang eyebrow di atas H1")

    def test_struktur_sidebar_menyatu_dan_id_dom_wajib(self):
        for dom_id in (
            "sidebarApp", "segMode", "sidebarBeranda", "sidebarData", "sidebarDesain",
            "tickBarProgres", "layar-beranda", "layar-data", "layar-desain", "layar-susun",
            "layar-panduan", "pohonBab", "wadahGrid", "gridInfografis", "gridSlot",
            "gridTemaDekor", "gridDekor", "gridKuesioner", "daftarPtPasangan",
            "daftarPeriksa", "panggungSpread", "modalCari", "modalEdisi",
            "modalZoom", "modalEditTabel", "toast",
        ):
            self.assertIn(f'id="{dom_id}"', self.html, f"ID DOM wajib #{dom_id} hilang dari index.html")

    def test_desktop_canvas_selaras_token(self):
        self.assertIn("#121210", self.desktop)
        self.assertIn("#EFEFED", self.desktop)

    def test_rute_statis_flask_aktif(self):
        import app_podes

        client = app_podes.app.test_client()
        for url in ("/podes/", "/podes/static/css/podes.css", "/podes/static/js/ikon.js", "/podes/static/fonts/fonts.css"):
            r = client.get(url)
            try:
                self.assertEqual(r.status_code, 200, f"Gagal muat {url}")
            finally:
                r.close()


if __name__ == "__main__":
    unittest.main()
