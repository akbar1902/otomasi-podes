"""Bangun aplikasi desktop + pemasang Otomasi Podes.

    python kemasan\\bangun.py

Hasil di folder Rilis\\ :
  * Setup Otomasi Podes <versi>.exe          — pemasang Windows (tanpa hak admin)
  * Otomasi Podes <versi> (portabel).zip      — versi portabel tanpa pasang
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

AKAR = Path(__file__).resolve().parent.parent
KEMASAN = AKAR / "kemasan"
KERJA = KEMASAN / "_bangun"
RILIS = AKAR / "Rilis"
VERSI = re.search(r'VERSI = "([^"]+)"', (AKAR / "app_podes.py").read_text(encoding="utf-8")).group(1)
SEP = os.pathsep
NAMA = "Otomasi Podes"

EKSTENSI_TERLARANG = {".dbf", ".sav", ".spv"}
KATA_TERLARANG = ("podes2026_desa", "gabungan")


def buat_ikon(tujuan: Path) -> Path:
    """Bangun kemasan/ikon.ico multi-resolusi (16..256 px) — Tajuk Desa (terakota BRS)."""
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    sumber_png = AKAR / "aset-logo" / "Podes-Tajuk-Desa" / "ikon-1024.png"
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    if sumber_png.exists():
        Image.open(sumber_png).convert("RGBA").save(tujuan, format="ICO", sizes=sizes)
        return tujuan
    skala = 4
    sz = 256 * skala
    im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((4 * skala, 4 * skala, 252 * skala, 252 * skala), radius=56 * skala, fill=(247, 246, 242, 255), outline=(222, 219, 210, 255), width=3 * skala)
    def t(x: float, y: float) -> tuple[float, float]:
        return ((128 + (x - 128) * 0.74) * skala, (128 + (y - 128) * 0.74) * skala)
    terakota = (217, 85, 26, 255)
    bx0, by0 = t(108, 56); bx1, by1 = t(148, 220)
    dr.rounded_rectangle((bx0, by0, bx1, by1), radius=int(20 * 0.74 * skala), fill=terakota)
    for cy, rx, ry in ((64, 54, 26), (130, 92, 30)):
        x0, y0 = t(128 - rx, cy - ry); x1, y1 = t(128 + rx, cy + ry)
        dr.ellipse((x0, y0, x1, y1), fill=terakota)
    im.resize((256, 256), Image.Resampling.LANCZOS).save(tujuan, format="ICO", sizes=sizes)
    return tujuan


def kumpulkan_berkas_template() -> list[Path]:
    """Daftar seluruh berkas di template/ dan podes/static/ yang akan ikut dikemas."""
    hasil: list[Path] = []
    for akar_sub in (AKAR / "template", AKAR / "podes" / "static"):
        if not akar_sub.exists():
            continue
        for p in sorted(akar_sub.rglob("*")):
            if p.is_file() and not p.name.startswith("~$") and not p.name.endswith(".tmp"):
                hasil.append(p)
    return hasil


def _pastikan_bebas_data_mikro(daftar: list[Path]) -> None:
    terlarang = [
        p
        for p in daftar
        if p.suffix.lower() in EKSTENSI_TERLARANG
        or any(k in p.name.lower() for k in KATA_TERLARANG)
    ]
    if terlarang:
        raise RuntimeError(f"GAGAL KEMAS: ditemukan berkas data mikro rahasia di sumber kemasan: {terlarang}")


def _salin_sumber() -> Path:
    berkas = kumpulkan_berkas_template()
    _pastikan_bebas_data_mikro(berkas)
    tujuan = KERJA / "sumber"
    if tujuan.exists():
        shutil.rmtree(tujuan)
    shutil.copytree(AKAR / "template", tujuan / "template", ignore=shutil.ignore_patterns("~$*", "*.tmp", "*.dbf", "*.sav", "*.spv"))
    shutil.copytree(AKAR / "podes" / "static", tujuan / "static", ignore=shutil.ignore_patterns("_uji*", "*.tmp"))
    return tujuan


def _pyinstaller(argumen: list[str]) -> None:
    import PyInstaller.__main__

    PyInstaller.__main__.run(
        argumen
        + [
            "--noconfirm",
            "--clean",
            "--log-level",
            "WARN",
            "--workpath",
            str(KERJA / "work"),
            "--specpath",
            str(KERJA),
        ]
    )


def main() -> int:
    KERJA.mkdir(parents=True, exist_ok=True)
    RILIS.mkdir(exist_ok=True)
    ikon = KEMASAN / "ikon.ico"
    if not ikon.exists():
        buat_ikon(ikon)

    sumber = _salin_sumber()
    dist = KERJA / "dist"

    print(f"== 1/3 Membangun aplikasi desktop {NAMA} {VERSI}")
    _pyinstaller(
        [
            str(AKAR / "desktop.py"),
            "--name",
            NAMA,
            "--windowed",
            "--onedir",
            "--icon",
            str(ikon),
            "--distpath",
            str(dist),
            "--paths",
            str(AKAR),
            "--add-data",
            f"{sumber / 'template'}{SEP}template",
            "--add-data",
            f"{sumber / 'static'}{SEP}podes/static",
            "--collect-submodules",
            "podes",
            "--hidden-import",
            "app_podes",
            "--hidden-import",
            "server",
            "--hidden-import",
            "pasang",
            "--hidden-import",
            "webview.platforms.edgechromium",
            "--hidden-import",
            "webview.platforms.winforms",
            "--exclude-module",
            "pandas",
            "--exclude-module",
            "matplotlib",
            "--exclude-module",
            "scipy",
            "--exclude-module",
            "tkinter",
            "--exclude-module",
            "_tkinter",
            "--exclude-module",
            "IPython",
            "--exclude-module",
            "pytest",
        ]
    )

    app_dir = dist / NAMA
    for sisa in ("pymupdf/layout", "pymupdf/mupdf-devel"):
        shutil.rmtree(app_dir / "_internal" / sisa, ignore_errors=True)

    # Verifikasi ulang hasil build juga bebas data mikro
    _pastikan_bebas_data_mikro([p for p in app_dir.rglob("*") if p.is_file()])

    print("== 2/3 Mengemas arsip portabel & payload")
    payload = KERJA / "payload.zip"
    portabel = RILIS / f"{NAMA} {VERSI} (portabel).zip"
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in app_dir.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(app_dir))
    with zipfile.ZipFile(portabel, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in app_dir.rglob("*"):
            if f.is_file():
                z.write(f, Path(NAMA) / f.relative_to(app_dir))
    (KERJA / "versi.txt").write_text(VERSI, encoding="utf-8")

    print("== 3/3 Membangun Setup installer Windows")
    _pyinstaller(
        [
            str(KEMASAN / "setup_pemasang.py"),
            "--name",
            f"Setup {NAMA} {VERSI}",
            "--onefile",
            "--windowed",
            "--icon",
            str(ikon),
            "--distpath",
            str(RILIS),
            "--paths",
            str(AKAR),
            "--add-data",
            f"{payload}{SEP}.",
            "--add-data",
            f"{KERJA / 'versi.txt'}{SEP}.",
            "--add-data",
            f"{ikon}{SEP}.",
            "--exclude-module",
            "pymupdf",
            "--exclude-module",
            "fitz",
            "--exclude-module",
            "PIL",
            "--exclude-module",
            "flask",
            "--exclude-module",
            "webview",
            "--exclude-module",
            "openpyxl",
            "--exclude-module",
            "podes",
        ]
    )

    print("== Selesai. Berkas rilis:")
    for f in sorted(RILIS.iterdir()):
        print(f"   {f.name}  ({f.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
