# Otomasi Podes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build **Otomasi Podes**, a standalone local Windows desktop application for BPS Kabupaten Belitung (`1902`) that ingests either raw Podes village microdata (`.xlsx` / `.dbf`) or SPSS-processed Excel outputs, provides interactive table review, Infografis Bab 1–11 cheat sheets, and KCDA-style design customization, and compiles both a direct B5 publication PDF (without Adobe InDesign) and a ready-to-edit `.idml` package (+ optional InDesign COM export).

**Architecture:** A modular Python Flask Blueprint (`podes/`, mounted at `/podes` on exclusive local port `5195`) backed by a single declarative catalog (`template/katalog_podes.json`) and raw-variable schema (`template/skema_mentah.json`) that drive five decoupled pipelines: raw microdata aggregation (`mentah.py`), SPSS Excel parsing/export (`excel_spss.py`), Infografis & Ringkasan Eksekutif generation (`infografis.py`, `ringkasan.py`), two-pass programmatic B5 PDF rendering (`pdf_buku.py`), and structural IDML template filling (`idml.py`). Wrapped in a pywebview/Edge desktop shell (`desktop.py`) with a vanilla HTML/CSS/JS SPA (`podes/static/`) and packaged via PyInstaller (`kemasan/bangun.py`).

**Tech Stack:** Python 3.13, Flask 3.1, PyMuPDF (`pymupdf`), OpenPyXL, Pillow, pywebview (WebView2 / Edge `--app`), PyInstaller, standard `unittest`, vanilla HTML/CSS/JS (no bundler).

**Spec:** `docs/superpowers/specs/2026-12-16-otomasi-podes-design.md`

## Global Constraints

- **Target OS & Python:** Windows 10/11, Python 3.13; use standard library `unittest` (no `pytest` dependency) and pure-Python binary DBF parsing (no external DBF library).
- **Offline & Microdata Confidentiality:** Zero external network calls; never copy or bundle confidential raw microdata (`podes2026_desa_1902.xlsx`, `*.dbf`, `*.sav`) into `Otomasi Podes/` or PyInstaller `Rilis/`; read 2026 raw test fixtures exclusively via `PODES_RAW_2026_DIR` (defaulting to `../Otomasi KDA/Podes/Fwd Perbaikan Data Mikro Podes 2026/1902`) and `skipTest` cleanly if absent.
- **Archive Preservation:** Never modify existing reference files (`Publikasi Podes 2025/`, `Bahan Publikasi Daerah 2026/`, `BPS1902-*.pdf`, `*.zip`).
- **Security & Isolation:** Local-only Origin CSRF check on `POST`/`DELETE` `/api/` routes; exclusive Windows port binding (`SO_EXCLUSIVEADDRUSE`, default port `5195`); frozen `.exe` paths routed through `podes/lokasi.py` (`%LOCALAPPDATA%\Otomasi Podes` for data/logs, `Documents\Otomasi Podes` for output); `Mode Latihan` fully isolated in `DATA/latihan` and `HASIL/Latihan`.
- **Naming & Copy:** All modules, functions, storage keys, and UI copy in concise Indonesian matching Otomasi KCDA/BRS; zero leftover `"Indonesia"` or `"X"` placeholders in generated Kabupaten Belitung (`1902`) outputs; strict BPS number format (`.` thousands separator, `–` em-dash for `0`, comma `,` decimals for percentages).
- **Page & Typography Fidelity:** Direct PDF uses B5 JIS facing pages (`498.90 × 708.66 pt` = `17.6 × 25.0 cm`), bundled `Montserrat` and `Segoe UI` fonts, and 5-role dynamic theme palette (`#F89039`, `#FBAF25`, `#FECD64`, `#FFEFBC`, `#FFFBEF`).

## Review Focus

1. **SPSS omitted zero-count columns & repeated subheaders:** Tabel 2.3 (only 2 of 12 columns present in 2026 SPSS Excel) and Tabel 2.6 (repeated `Pabrik/industri/usaha` / `Lainnya` across Air/Tanah/Udara with `Rumah tangga` omitted) must map to the exact catalog columns and zero-fill missing ones without column shift → pinned in Task 4 (`test_spss_missing_zero_columns_and_repeated_subheaders`).
2. **Multi-kabupaten provincial raw files & mixed code types:** Raw `.xlsx`/`.dbf` containing other regencies alongside `1902`, numeric vs zero-padded string `IDDESA`/`R102`/`R103`, or trailing blank rows must filter cleanly to `kode_kab` and normalize kecamatan names → pinned in Task 3 (`test_raw_multi_kabupaten_filter_and_code_normalization`).
3. **Bab 6 desa-only null semantics & Bab 8 multi-code string `r1102`:** Blank/null values on the 7 kelurahan rows in Bab 6 (`r1201..r1203`) must be excluded (summing to 42 desa, never 49), and multi-character strings in `r1102` (e.g. `"AB"`, `"BD"`) must increment every matching initiator column → pinned in Task 3 (`test_raw_bab6_desa_only_and_bab8_multicode`).
4. **Variable-page Kuesioner PDF (8 vs 11 vs 14 pages) across PDF & IDML:** Direct PDF must dynamically paginate any Kuesioner length while keeping odd/even facing-page parity, final even Cover Belakang, and accurate `xxiv+<N>` Katalog page count; IDML must relink up to template slots (11) without corrupting XML and emit an explicit warning when uploaded Kuesioner exceeds template slots → pinned in Task 7 (`test_pdf_variable_kuesioner_and_facing_parity`) and Task 8 (`test_idml_kuesioner_exceeds_template_slots_warns`).
5. **Practice Mode isolation & zero microdata in build artifacts:** Practice Mode writes/uploads must never mutate production `DATA/isian.json` or `HASIL/<edisi>/`, and `kemasan/bangun.py` must never include `.dbf`/raw microdata files in `payload.zip` or portable zip → pinned in Task 2 (`test_latihan_isolation`), Task 9 (`test_api_latihan_isolation`), and Task 10 (`test_packaging_excludes_microdata`).

---

## File Map

| Path | Responsibility |
|---|---|
| `kemasan/siapkan_template.py` | Idempotent asset builder populating `template/` from reference 2025/2026 files (fonts, IDML, public Kuesioner 2026 PDF, default cover/divider PNGs, extracted `penjelasan_teknis.json`, `katalog_podes.json`, `skema_mentah.json`, `desain_bawaan.json`). |
| `podes/lokasi.py` | Path resolution for dev vs PyInstaller (`BEKU`), env overrides (`PODES_DATA`, `PODES_HASIL`), Practice Mode directory helpers (`ruang()`, `folder_hasil()`). |
| `podes/katalog.py` | Dataclasses & loader for `template/katalog_podes.json` (11 Bab, 62 tables + `lampiran_1`, 72 panels, multi-level headers, SPSS aliases, default Belitung wilayah). |
| `podes/warna.py` | 5-role color theme palette (`aksen`, `header`, `sub_total`, `belang1`, `belang2`), HLS palette derivation (`turunkan()`), RGB/CMYK conversion, presets, and `warna.json` persistence. |
| `podes/data.py` | Multi-edition data store (`GudangData`: `isian.json`, `pengaturan.json`, `mode.json`), `E-1` acuan lookup with 2025 baseline fallback, strict BPS number formatting & validation, auto totals & Lampiran 1 percentages. |
| `podes/mentah.py` | Pure-Python binary DBF reader + multi-sheet/merged Excel reader, auto-schema detector (`2026`/`2025`), `kode_kab` filter, and declarative aggregator executing `template/skema_mentah.json` for 62 tables + Lampiran 1 + 11 Bab Infografis. |
| `podes/excel_spss.py` | Auto-detecting parser for single-sheet `HASIL OLAHAN SPSS` and 62-sheet SPSS Excel exports (header-matched, missing-column zero-fill, float rounding, total check) + clean 62-sheet `.xlsx` exporter. |
| `podes/infografis.py` | Bab 1–11 infographic metric & percentage calculator (100% from raw or ~90% fallback from 62 tables with `butuh_mentah` flags), copy-ready summaries, per-edition `infografis.json`. |
| `podes/ringkasan.py` | Bilingual ID/EN Ringkasan Eksekutif generator from 62-table totals (zero `"Indonesia"` leakage), manual override storage & reset in per-edition `ringkasan.json`. |
| `podes/desain.py` | Design asset manager (`desain.json` + `aset/`): 15 page slots, bulk upload & swap, PDF Kuesioner slot, Foto Kepala & TTD, Kata Pengantar ID/EN, Tim Penyusun, per-edition Katalog auto-increment, custom IDML template slot. |
| `podes/pdf_buku.py` | 2-pass programmatic B5 facing-page PDF compiler (PyMuPDF + Montserrat/Segoe UI + vector swoosh/pill + dynamic TOC/Daftar Tabel/Daftar Lampiran + 2-column Penjelasan Teknis + 72 table panels + dynamic Kuesioner embedding + preview PNG cache + `LATIHAN` watermark). |
| `podes/idml.py` | Structural IDML template filler (maps 72 `<Table>` stories, trims 43→`K+1` rows with clean XML reindexing, fills BPS numbers/styles, updates front matter & color swatches, relinks `Links/` & Kuesioner slots with overflow warnings, creates folder + `.zip`). |
| `podes/indesign.py` | Optional Windows COM (`cscript` + ExtendScript) exporter when Adobe InDesign is installed. |
| `podes/__init__.py` | Flask Blueprint (`/podes`) exposing all REST endpoints, state singletons, pre-build validator (`periksa`), and cache-busted SPA index. |
| `app_podes.py`, `desktop.py`, `server.py`, `pasang.py`, `jalankan.bat` | Flask host (`5195`), CSRF guard, exclusive Windows socket server, WebView2/Edge desktop runner with DWM dark titlebar, user-level installer/uninstaller. |
| `podes/static/` | Vanilla SPA (`index.html`, `css/podes.css`, `js/podes.js`, `favicon.svg`, local fonts) matching Otomasi KCDA aesthetic across Beranda, 01 Data (+ Infografis), 02 Desain, 03 Susun, Panduan. |
| `kemasan/bangun.py`, `kemasan/setup_pemasang.py`, `kemasan/ikon.ico`, `PANDUAN.md` | 3-stage PyInstaller build (`--onedir`, portable `.zip`, onefile `Setup Otomasi Podes <versi>.exe`), GUI installer, user guide. |
| `tests/test_*.py` + `tests/test_podes.py` | Modular `unittest` suites per subsystem plus unified runner `python tests/test_podes.py`. |

---

### Task 1: Template Preparation & Core Foundation (`lokasi`, `katalog`, `warna`)

**Files:**
- Create: `kemasan/siapkan_template.py`
- Create: `template/katalog_podes.json`, `template/skema_mentah.json`, `template/penjelasan_teknis.json`, `template/desain_bawaan.json` (generated/maintained cleanly)
- Create: `template/fonts/*`, `template/indesign/*`, `template/aset_bawaan/*` (populated by `siapkan_template.py`)
- Create: `podes/__init__.py` (minimal package init first; expanded in Task 9)
- Create: `podes/lokasi.py`
- Create: `podes/katalog.py`
- Create: `podes/warna.py`
- Test: `tests/test_fondasi.py`

**Interfaces:**
- Consumes: Reference files in `Bahan Publikasi Daerah 2026/`, `Publikasi Podes 2025/`, and `../Otomasi KDA/Podes/Kuesioner Podes2026-Desa [Kondisi Infra].pdf` (build-time extraction only).
- Produces:
  - `podes/lokasi.py`: `BEKU: bool`, `AKAR: Path`, `STATIC: Path`, `TEMPLATE_BAWAAN: Path`, `DATA: Path`, `HASIL: Path`, `latihan_aktif() -> bool`, `atur_latihan(aktif: bool) -> None`, `ruang() -> Path`, `folder_hasil(edisi: int | None = None) -> Path`
  - `podes/katalog.py`: dataclasses `Kolom(kunci, nomor, label_id, label_en, grup_id, grup_en, lebar, tipe, alias_spss, hitung)`, `PanelTabel(index, lanjutan, kolom_kunci)`, `Tabel(id, bab, judul_id, judul_en, kolom, panel, baris_total, catatan_id, catatan_en, khusus_desa)`, `Bab(nomor, judul_id, judul_en, slot_pembatas)`, `Katalog(wilayah_bawaan, bab, tabel, tabel_per_id)`, `muat_katalog(path: Path | None = None) -> Katalog`
  - `podes/warna.py`: `PERAN = ("aksen", "header", "sub_total", "belang1", "belang2")`, `PALET_BAWAAN: dict[str, str]`, `PRESET_WARNA: list[dict]`, `hex_ke_rgb(h: str) -> tuple[float, float, float]`, `rgb_ke_cmyk(r, g, b) -> tuple[int, int, int, int]`, `turunkan(hex_utama: str) -> dict[str, str]`, `class SimpananWarna` with `baca() -> dict[str, str]`, `simpan(palet: dict[str, str]) -> dict[str, str]`, `kembalikan() -> dict[str, str]`

- [ ] **Step 1: Write the failing test (`tests/test_fondasi.py`)**

```python
import os, tempfile, unittest
from pathlib import Path

class TestFondasi(unittest.TestCase):
    def test_katalog_lengkap_62_tabel_dan_72_panel(self):
        from podes.katalog import muat_katalog
        kat = muat_katalog()
        self.assertEqual(len(kat.bab), 11)
        utama = [t for t in kat.tabel if t.id != "lampiran_1"]
        self.assertEqual(len(utama), 62)
        self.assertIn("lampiran_1", kat.tabel_per_id)
        total_panel = sum(len(t.panel) for t in kat.tabel)
        self.assertEqual(total_panel, 72)
        # Verify split table 2.3 has 2 panels covering all 12 data columns
        t23 = kat.tabel_per_id["2.3"]
        self.assertEqual(len(t23.panel), 2)
        self.assertTrue(t23.panel[1].lanjutan)
        self.assertEqual(len(t23.kolom), 12)
        # Verify default Belitung 5 kecamatan
        self.assertEqual(kat.wilayah_bawaan["kode_kab"], "1902")
        self.assertEqual(len(kat.wilayah_bawaan["kecamatan"]), 5)

    def test_aset_template_terpasang_lengkap(self):
        from podes.lokasi import TEMPLATE_BAWAAN
        self.assertTrue((TEMPLATE_BAWAAN / "katalog_podes.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "skema_mentah.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "penjelasan_teknis.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "desain_bawaan.json").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "indesign" / "Publikasi Podes 2026 - Kabko.idml").exists())
        self.assertTrue((TEMPLATE_BAWAAN / "aset_bawaan" / "kuesioner_2026.pdf").exists())
        fonts = list((TEMPLATE_BAWAAN / "fonts").glob("*.ttf"))
        self.assertGreaterEqual(len(fonts), 6)

    def test_warna_turunkan_dan_simpan(self):
        from podes.warna import PALET_BAWAAN, PERAN, turunkan, SimpananWarna
        palet = turunkan("#00687A")
        self.assertEqual(tuple(palet.keys()), PERAN)
        for v in palet.values():
            self.assertRegex(v, r"^#[0-9A-F]{6}$")
        with tempfile.TemporaryDirectory() as d:
            sw = SimpananWarna(Path(d))
            self.assertEqual(sw.baca(), PALET_BAWAAN)
            sw.simpan(palet)
            self.assertEqual(sw.baca()["aksen"], "#00687A")
            sw.kembalikan()
            self.assertEqual(sw.baca(), PALET_BAWAAN)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_fondasi -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'podes'`).

- [ ] **Step 3: Implement `podes/lokasi.py`, `podes/katalog.py`, `podes/warna.py`, and `kemasan/siapkan_template.py`**

- `podes/lokasi.py`: resolve `BEKU = getattr(sys, "frozen", False)`, `AKAR`, `STATIC`, `TEMPLATE_BAWAAN`, `DATA` (respecting `PODES_DATA` env override, `%LOCALAPPDATA%\Otomasi Podes` when frozen), `HASIL` (`PODES_HASIL` override, `Documents\Otomasi Podes` when frozen), plus `latihan_aktif()`, `atur_latihan()`, `ruang()`, `folder_hasil()`.
- `kemasan/siapkan_template.py`: extract fonts from `Bahan Publikasi Daerah 2026/.../InDesign/Fonts/{Montserrat,segoe-ui}.zip` to `template/fonts/`; copy `Publikasi Podes 2026 - Kabko.idml`, `HEADER PODES 2026.png`, `FOOTER PODES 2026.png` to `template/indesign/`; extract default cover/11 chapter dividers/appendix divider/back cover PNGs from `1902_Publikasi Podes 2025_Siap Upload.pdf` and copy public blank `Kuesioner Podes2026-Desa [Kondisi Infra].pdf` to `template/aset_bawaan/kuesioner_2026.pdf`; extract clean structured bilingual `penjelasan_teknis.json` (Umum + Bab 1–11 + Daftar Pustaka) from `Publikasi Podes 2026 - Kabko.idml`; extract exact 62-table + `lampiran_1` metadata (titles, 2-level merged headers, footnotes, 72 panels, column widths, SPSS aliases) into `template/katalog_podes.json`; build `template/skema_mentah.json` (2026 & 2025 raw rules + 11 Bab infographic rules matching the official `.sps` files); extract 2025 Belitung baseline values + default front matter into `template/desain_bawaan.json`. Never copy any `.dbf` or raw village microdata into `template/`.
- `podes/katalog.py`: typed loader reading `template/katalog_podes.json` and exposing `muat_katalog()`, `Tabel`, `Kolom`, `PanelTabel`, `Bab`, `Katalog`.
- `podes/warna.py`: exact 5-role palette (`#F89039`, `#FBAF25`, `#FECD64`, `#FFEFBC`, `#FFFBEF`), HLS-based `turunkan(hex_utama)`, `hex_ke_rgb`, `rgb_ke_cmyk`, BPS color presets, and `SimpananWarna`.

- [ ] **Step 4: Run `siapkan_template.py` and verify tests pass**

Run: `python kemasan/siapkan_template.py` followed by `python -m unittest tests.test_fondasi -v`
Expected: `template/` populated cleanly and all tests in `TestFondasi` PASS.

---

### Task 2: Multi-Edition Data Store & BPS Formatting (`podes/data.py`)

**Files:**
- Create: `podes/data.py`
- Test: `tests/test_data.py`

**Interfaces:**
- Consumes: `podes/katalog.py` (`Katalog`, `Tabel`, `Kolom`, `muat_katalog`), `podes/lokasi.py` (`ruang`, `TEMPLATE_BAWAAN`, `atur_latihan`).
- Produces:
  - `NIHIL = "–"`
  - `format_bps(nilai: int | float | str | None, tipe: str = "int") -> str`
  - `parse_angka(teks: object, tipe: str = "int", bulatkan_float: bool = False) -> int | float | None`
  - `class GudangData`:
    - `__init__(self, dir_data: Path | None = None, katalog: Katalog | None = None)`
    - `edisi_aktif() -> int`, `atur_edisi(edisi: int) -> None`, `daftar_edisi() -> list[int]`
    - `wilayah(edisi: int) -> dict` (`kode_kab`, `nama_kab`, `nama_kab_lengkap`, `nama_kab_en`, `kecamatan: list[dict(kode, nama)]`)
    - `atur_wilayah(edisi: int, wilayah: dict) -> None`
    - `simpan_tabel(edisi: int, tabel_id: str, baris: dict[str, dict[str, int | float | None]], sumber: str = "manual") -> None`
    - `simpan_banyak(edisi: int, peta_tabel: dict[str, dict[str, dict[str, int | float | None]]], sumber: str, info_impor: dict | None = None) -> None`
    - `ambil_tabel(edisi: int, tabel_id: str) -> dict` (returns `kecamatan`, `nilai` per kec, `total`, `acuan` from `edisi-1` or 2025 baseline, `terformat` per kec & total, `sumber`, `kosong: int`)
    - `ringkasan_progres(edisi: int) -> dict` (per-bab & global cell fill counts, empty tables list, last import metadata)

- [ ] **Step 1: Write the failing test (`tests/test_data.py`)**

```python
import tempfile, unittest
from pathlib import Path

class TestData(unittest.TestCase):
    def test_format_bps_dan_parse(self):
        from podes.data import format_bps, parse_angka, NIHIL
        self.assertEqual(format_bps(0), NIHIL)
        self.assertEqual(format_bps(12345), "12.345")
        self.assertEqual(format_bps(100, "persen"), "100")
        self.assertEqual(format_bps(61.224, "persen"), "61,22")
        self.assertEqual(format_bps(None), "")
        self.assertEqual(parse_angka("2.9999999999999996", "int", bulatkan_float=True), 3)
        self.assertEqual(parse_angka("–", "int"), 0)
        with self.assertRaises(ValueError):
            parse_angka("12.5", "int", bulatkan_float=False)

    def test_multi_edisi_acuan_dan_hitung_otomatis(self):
        from podes.data import GudangData
        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            # 2026 automatically uses seeded 2025 baseline as acuan
            t11_26 = g.ambil_tabel(2026, "1.1")
            self.assertEqual(t11_26["acuan"]["total"]["jumlah"], 49)
            # Save 2026 values for 1.1 and verify auto row/col totals
            g.simpan_tabel(2026, "1.1", {
                "010": {"desa": 12, "kelurahan": 0, "upt_spt": 0},
                "060": {"desa": 9, "kelurahan": 7, "upt_spt": 0},
                "061": {"desa": 7, "kelurahan": 0, "upt_spt": 0},
                "062": {"desa": 10, "kelurahan": 0, "upt_spt": 0},
                "063": {"desa": 4, "kelurahan": 0, "upt_spt": 0},
            })
            t11 = g.ambil_tabel(2026, "1.1")
            self.assertEqual(t11["nilai"]["060"]["jumlah"], 16)
            self.assertEqual(t11["total"]["jumlah"], 49)
            self.assertEqual(t11["terformat"]["total"]["upt_spt"], "–")
            # Edition 2027 automatically resolves acuan from 2026
            t11_27 = g.ambil_tabel(2027, "1.1")
            self.assertEqual(t11_27["acuan"]["total"]["jumlah"], 49)
            # Lampiran 1 percentages auto-calculated
            g.simpan_tabel(2026, "lampiran_1", {"010": {"berhasil": 12, "tidak_berhasil": 0}})
            l1 = g.ambil_tabel(2026, "lampiran_1")
            self.assertEqual(l1["nilai"]["010"]["persen_berhasil"], 100.0)

    def test_latihan_isolation(self):
        from podes.data import GudangData
        with tempfile.TemporaryDirectory() as d:
            prod = GudangData(Path(d))
            lat = GudangData(Path(d) / "latihan")
            prod.simpan_tabel(2026, "1.1", {"010": {"desa": 12, "kelurahan": 0, "upt_spt": 0}})
            lat.simpan_tabel(2026, "1.1", {"010": {"desa": 99, "kelurahan": 0, "upt_spt": 0}})
            self.assertEqual(prod.ambil_tabel(2026, "1.1")["nilai"]["010"]["desa"], 12)
            self.assertEqual(lat.ambil_tabel(2026, "1.1")["nilai"]["010"]["desa"], 99)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_data -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'podes.data'`).

- [ ] **Step 3: Implement `podes/data.py`**

Implement `format_bps`, `parse_angka`, and `GudangData` storing `isian.json` keyed by `str(edisi)`, loading 2025 Belitung baseline from `template/desain_bawaan.json` as read-only fallback for `edisi == 2026`, computing `jumlah_baris` and `lampiran_1` percentages dynamically (never persisting derived columns), and atomic JSON writes (`write temp + os.replace`).

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_data -v`
Expected: All tests PASS.

---

### Task 3: Raw Microdata Engine (`podes/mentah.py`)

**Files:**
- Create: `podes/mentah.py`
- Modify: `template/skema_mentah.json` (refine rules if any parity discrepancy appears against 2025/2026 SPSS outputs)
- Test: `tests/test_mentah.py`

**Interfaces:**
- Consumes: `podes/katalog.py` (`Katalog`, `muat_katalog`), `template/skema_mentah.json`.
- Produces:
  - `class GalatMentah(Exception)`
  - `baca_dbf(path: Path) -> tuple[list[str], list[dict[str, object]]]`
  - `deteksi_mentah(berkas: list[Path]) -> bool` (returns `True` if uploaded `.xlsx`/`.dbf` files contain village microdata with `IDDESA`/`R301` columns)
  - `olah_mentah(berkas: list[Path], kode_kab: str = "1902", katalog: Katalog | None = None) -> dict` returning:
    - `skema: str` (`"2026"` or `"2025"`)
    - `wilayah: dict` (detected `kode_kab`, `kecamatan` list sorted by 3-digit `kode_kec`)
    - `tabel: dict[str, dict[str, dict[str, int]]]` (all 62 tables + `lampiran_1` keyed by `tabel_id -> kode_kec -> kolom_kunci`)
    - `infografis_mentah: dict[str, dict]` (all raw-level Bab 1–11 infographic counts & percentages)
    - `ringkasan_impor: dict` (`jumlah_desa`, `jumlah_kecamatan`, `skema`, `kode_kab`, `berkas`)

- [ ] **Step 1: Write the failing test (`tests/test_mentah.py`)**

```python
import os, unittest
from pathlib import Path

RAW_2026_DIR = Path(os.environ.get(
    "PODES_RAW_2026_DIR",
    r"c:\Users\muhak\Documents\BRS\Otomasi KDA\Podes\Fwd Perbaikan Data Mikro Podes 2026\1902",
))
SPSS_2026_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx")
RAW_2025_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Publikasi Podes 2025\Publikasi Podes 2025\1902 (2)\Data Gabungan Podes Excel.xlsx")
SPSS_2025_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Publikasi Podes 2025\Publikasi Podes 2025\Tabel Hasil Olahan Podes 2025_1902.xlsx")

class TestMentah(unittest.TestCase):
    def test_raw_2026_excel_dan_dbf_paritas_penuh_62_tabel(self):
        from podes.mentah import olah_mentah
        if not RAW_2026_DIR.exists():
            self.skipTest("Data mikro 2026 tidak tersedia di komputer ini")
        xl = RAW_2026_DIR / "podes2026_desa_1902.xlsx"
        dbfs = [
            RAW_2026_DIR / "1902_podes2026-desa[part-1].dbf",
            RAW_2026_DIR / "1902_podes2026-desa[part-2].dbf",
        ]
        res_xl = olah_mentah([xl], kode_kab="1902")
        res_dbf = olah_mentah(dbfs, kode_kab="1902")
        self.assertEqual(res_xl["skema"], "2026")
        self.assertEqual(res_xl["ringkasan_impor"]["jumlah_desa"], 49)
        self.assertEqual(res_xl["tabel"], res_dbf["tabel"])
        # Spot-check key 2026 SPSS ground truth across chapters + Bab 6 desa-only (42) + Bab 9 sums
        self.assertEqual(res_xl["tabel"]["1.1"]["060"]["kelurahan"], 7)
        self.assertEqual(sum(r["sd_negeri"] for r in res_xl["tabel"]["9.1"].values()), 114)
        self.assertEqual(sum(r["ada_diperbaharui"] + r["ada_tidak_diperbaharui"] + r["tidak_ada"] for r in res_xl["tabel"]["6.1"].values()), 42)
        self.assertEqual(sum(r["berhasil"] for r in res_xl["tabel"]["lampiran_1"].values()), 49)
        # Full 62-table cell-by-cell comparison against SPSS 2026 output verified via helper
        self._bandingkan_dengan_spss_2026(res_xl["tabel"])

    def test_raw_2025_excel_paritas_62_tabel(self):
        from podes.mentah import olah_mentah
        if not RAW_2025_XL.exists():
            self.skipTest("Data mikro 2025 tidak tersedia")
        res = olah_mentah([RAW_2025_XL], kode_kab="1902")
        self.assertEqual(res["skema"], "2025")
        self.assertEqual(res["ringkasan_impor"]["jumlah_desa"], 49)
        self.assertEqual(sum(r["pertanian"] for r in res["tabel"]["1.4"].values()), 28)
        self.assertEqual(sum(r["air"] for r in res["tabel"]["2.5"].values()), 6)

    def test_raw_multi_kabupaten_filter_and_code_normalization(self):
        """Review Focus #2: filter 1902 from provincial file with int/str codes & blank rows."""
        from podes.mentah import olah_mentah_baris
        baris = [
            {"iddesa": 1902010001, "r101": 19, "r102": 2, "r103": 10, "nama_kec": "MEMBALONG", "r301": 1},
            {"iddesa": "1906010001", "r101": "19", "r102": "06", "r103": "010", "nama_kec": "DENDANG", "r301": 1},
            {"iddesa": "", "r101": None, "r102": None, "r103": None, "nama_kec": None, "r301": None},
        ]
        # Add minimal 2026 marker cols
        baris[0].update({"r1401ak2": 1, "r1008a": 1, "r704ak2": 0, "r901a": 1})
        baris[1].update({"r1401ak2": 1, "r1008a": 1, "r704ak2": 0, "r901a": 1})
        res = olah_mentah_baris(baris, kode_kab="1902")
        self.assertEqual(res["ringkasan_impor"]["jumlah_desa"], 1)
        self.assertEqual([k["kode"] for k in res["wilayah"]["kecamatan"]], ["010"])

    def test_raw_bab6_desa_only_and_bab8_multicode(self):
        """Review Focus #3: Bab 6 ignores kelurahan blanks; Bab 8 r1102 parses multi-letter strings."""
        from podes.mentah import olah_mentah_baris
        baris = [
            {"iddesa": "1902060001", "r103": "060", "nama_kec": "TANJUNGPANDAN", "r301": 1,
             "r1401ak2": 1, "r1008a": 1, "r704ak2": 0, "r901a": 1, "r1201a": 1, "r1102": "AC"},
            {"iddesa": "1902060002", "r103": "060", "nama_kec": "TANJUNGPANDAN", "r301": 2,
             "r1401ak2": 1, "r1008a": 3, "r704ak2": 0, "r901a": 1, "r1201a": None, "r1102": "BD"},
        ]
        res = olah_mentah_baris(baris, kode_kab="1902")
        self.assertEqual(res["tabel"]["6.1"]["060"]["ada_diperbaharui"], 1)
        self.assertEqual(res["tabel"]["6.1"]["060"]["tidak_ada"], 0)
        t87 = res["tabel"]["8.7"]["060"]
        self.assertEqual((t87["aparat_keamanan"], t87["aparat_pemerintah"], t87["tokoh_masyarakat"], t87["tokoh_agama"]), (1, 1, 1, 1))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_mentah -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'podes.mentah'`).

- [ ] **Step 3: Implement `podes/mentah.py` and verify 100% 62-table parity on 2026 & 2025**

Implement `baca_dbf()` (pure-Python dBASE III/IV parser supporting `C`, `N`, `F`, `L`, `D` fields and deleted-record skip `0x2A`), Excel multi-sheet (`part-1` + `part-2` join on normalized 10-digit `iddesa`) and single-sheet reader, automatic schema detection (`2026` vs `2025`), `kode_kab` filtering, declarative rule evaluator over `template/skema_mentah.json` (covering `count_eq`, `count_in`, `count_any_gt0`, `count_all_eq`, `count_range`, `count_char_in`, `count_cond`, `sum_vars`), plus full 11-Bab infographic variable calculation. Include helper `_bandingkan_dengan_spss_2026` in `tests/test_mentah.py` comparing every cell of all 62 tables against `1902_Output Olah Podes 2026.xlsx`.

- [ ] **Step 4: Run test to verify 100% parity PASS**

Run: `python -m unittest tests.test_mentah -v`
Expected: All tests PASS with 0 cell discrepancies across all 62 tables!

---

### Task 4: SPSS Processed Excel Parser & Clean Exporter (`podes/excel_spss.py`)

**Files:**
- Create: `podes/excel_spss.py`
- Test: `tests/test_excel_spss.py`

**Interfaces:**
- Consumes: `podes/katalog.py` (`Katalog`, `muat_katalog`), `podes/data.py` (`GudangData`, `parse_angka`, `format_bps`).
- Produces:
  - `class GalatExcel(Exception)`
  - `baca_excel_spss(path: Path, katalog: Katalog | None = None, hanya_sheet_spss: bool = False) -> dict` returning:
    - `tabel: dict[str, dict[str, dict[str, int]]]` (matched tables keyed by `tabel_id -> kode_kec -> kolom_kunci`)
    - `wilayah: dict` (detected kecamatan list)
    - `ringkasan_impor: dict` (`mode`: `"62_sheet"` | `"spss_tunggal"` | `"gabungan"`, `tabel_terbaca: int`, `tabel_tidak_ditemukan: list[str]`, `kolom_nol_otomatis: list[dict]`, `peringatan_total: list[str]`)
  - `ekspor_excel_olahan(gudang: GudangData, edisi: int, tujuan: Path) -> Path`

- [ ] **Step 1: Write the failing test (`tests/test_excel_spss.py`)**

```python
import tempfile, unittest
from pathlib import Path

SPSS_2026_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx")
SPSS_2025_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Publikasi Podes 2025\Publikasi Podes 2025\Tabel Hasil Olahan Podes 2025_1902.xlsx")

class TestExcelSpss(unittest.TestCase):
    def test_spss_2026_multisheet_dan_single_sheet_identik(self):
        from podes.excel_spss import baca_excel_spss
        res_multi = baca_excel_spss(SPSS_2026_XL)
        res_single = baca_excel_spss(SPSS_2026_XL, hanya_sheet_spss=True)
        self.assertEqual(res_multi["ringkasan_impor"]["tabel_terbaca"], 62)
        self.assertEqual(res_single["ringkasan_impor"]["tabel_terbaca"], 62)
        self.assertEqual(res_multi["tabel"], res_single["tabel"])
        # Verify floating-point rounding on Tabel 9.1 (113.99999999999997 -> 114)
        self.assertEqual(sum(r["sd_negeri"] for r in res_multi["tabel"]["9.1"].values()), 114)

    def test_spss_missing_zero_columns_and_repeated_subheaders(self):
        """Review Focus #1: Tabel 2.3 (2 of 12 cols) & Tabel 2.6 (repeated subheaders across 3 groups)."""
        from podes.excel_spss import baca_excel_spss
        res = baca_excel_spss(SPSS_2026_XL)
        # Tabel 2.3: Elpiji 3 kg mapped correctly; other 10 fuel types auto-filled 0
        t23 = res["tabel"]["2.3"]
        self.assertEqual(t23["010"]["elpiji_3kg"], 12)
        self.assertEqual(t23["010"]["listrik"], 0)
        self.assertEqual(t23["010"]["kayu_bakar"], 0)
        # Tabel 2.6: Pabrik/Lainnya under Air, Tanah, Udara distinguished by group header
        t26 = res["tabel"]["2.6"]
        self.assertEqual(t26["010"]["air_pabrik"], 3)
        self.assertEqual(t26["010"]["air_rt"], 0)
        self.assertEqual(t26["060"]["tanah_pabrik"], 1)
        self.assertEqual(t26["060"]["udara_pabrik"], 1)
        self.assertEqual(t26["060"]["udara_lainnya"], 1)
        self.assertTrue(len(res["ringkasan_impor"]["kolom_nol_otomatis"]) >= 7)

    def test_spss_2025_dan_ekspor_bolak_balik(self):
        from podes.excel_spss import baca_excel_spss, ekspor_excel_olahan
        from podes.data import GudangData
        res25 = baca_excel_spss(SPSS_2025_XL)
        self.assertEqual(res25["ringkasan_impor"]["tabel_terbaca"], 62)
        self.assertEqual(res25["tabel"]["1.4"]["010"]["pertanian"], 12)
        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            g.simpan_banyak(2026, res25["tabel"], sumber="spss")
            out = ekspor_excel_olahan(g, 2026, Path(d) / "ekspor.xlsx")
            res_rt = baca_excel_spss(out)
            self.assertEqual(res_rt["tabel"], res25["tabel"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_excel_spss -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'podes.excel_spss'`).

- [ ] **Step 3: Implement `podes/excel_spss.py`**

Implement multi-sheet parser (`1.1`..`11.5` and `tabel 1.1`..`tabel 11.5`), single-sheet `HASIL OLAHAN SPSS` block splitter (detecting `* Tabel X.Y` / `Tabel X.Y` table headers followed by `kode_namakec` rows), vertical multi-row merged-header forward-fill (crucial for distinguishing repeated subheaders like Tabel 2.6 Air/Tanah/Udara and Tabel 2.7/2.8 Ada/Tidak), alias matcher against `katalog_podes.json`, zero-fill reporting, float rounding, total-row cross-check, and styled 62-sheet + `Ringkasan` + `Lampiran 1` Excel exporter.

- [ ] **Step 4: Run test to verify it passes (and cross-check 100% equality with Task 3 raw 2026!)**

Run: `python -m unittest tests.test_excel_spss tests.test_mentah -v`
Expected: All tests PASS!

---

### Task 5: Infografis Calculator & Ringkasan Eksekutif Generator (`podes/infografis.py`, `podes/ringkasan.py`)

**Files:**
- Create: `podes/infografis.py`
- Create: `podes/ringkasan.py`
- Test: `tests/test_narasi.py`

**Interfaces:**
- Consumes: `podes/data.py` (`GudangData`, `format_bps`), `podes/katalog.py` (`Katalog`).
- Produces:
  - `podes/infografis.py`: `class SimpananInfografis(dir_data: Path, gudang: GudangData)`:
    - `simpan_dari_mentah(edisi: int, infografis_mentah: dict) -> dict`
    - `ambil(edisi: int) -> dict` (returns `sumber`: `"mentah"` | `"tabel"`, `bab: list[dict(nomor, judul, item: list[dict(label, nilai, persen, butuh_mentah)], teks_salin)]`)
  - `podes/ringkasan.py`: `class SimpananRingkasan(dir_data: Path, gudang: GudangData)`:
    - `susun_otomatis(edisi: int, periode_id: str | None = None, periode_en: str | None = None) -> dict[str, str]` (`{"id": "...", "en": "..."}`)
    - `ambil(edisi: int) -> dict` (`id`, `en`, `otomatis_id`, `otomatis_en`, `disunting: bool`, `periode_id`, `periode_en`)
    - `simpan(edisi: int, teks_id: str, teks_en: str, periode_id: str | None = None, periode_en: str | None = None) -> dict`
    - `kembalikan(edisi: int) -> dict`

- [ ] **Step 1: Write the failing test (`tests/test_narasi.py`)**

```python
import tempfile, unittest
from pathlib import Path

SPSS_2026_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx")

class TestNarasi(unittest.TestCase):
    def test_ringkasan_eksekutif_otomatis_tanpa_indonesia_dan_bisa_disunting(self):
        from podes.data import GudangData
        from podes.excel_spss import baca_excel_spss
        from podes.ringkasan import SimpananRingkasan
        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            sr = SimpananRingkasan(Path(d), g)
            r = sr.ambil(2026)
            self.assertIn("49 wilayah administrasi", r["id"])
            self.assertIn("42 desa", r["id"])
            self.assertIn("7 kelurahan", r["id"])
            self.assertIn("Belitung Regency", r["en"])
            self.assertNotIn("Indonesia", r["id"])
            self.assertNotIn("Indonesia", r["en"])
            self.assertNotIn(" X ", r["id"])
            # Manual edit & reset
            sr.simpan(2026, "Suntingan ID", "Edited EN")
            self.assertTrue(sr.ambil(2026)["disunting"])
            self.assertEqual(sr.ambil(2026)["id"], "Suntingan ID")
            sr.kembalikan(2026)
            self.assertFalse(sr.ambil(2026)["disunting"])

    def test_infografis_dari_tabel_vs_mentah(self):
        from podes.data import GudangData
        from podes.excel_spss import baca_excel_spss
        from podes.infografis import SimpananInfografis
        with tempfile.TemporaryDirectory() as d:
            g = GudangData(Path(d))
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            si = SimpananInfografis(Path(d), g)
            inf = si.ambil(2026)
            self.assertEqual(inf["sumber"], "tabel")
            self.assertEqual(len(inf["bab"]), 11)
            # Bab 1 tepi laut: 30/49 = 61,22%
            b1_teks = inf["bab"][0]["teks_salin"]
            self.assertIn("61,22%", b1_teks)
            # Some raw-only metrics flagged butuh_mentah when only SPSS loaded
            raw_flags = [it for b in inf["bab"] for it in b["item"] if it.get("butuh_mentah")]
            self.assertGreater(len(raw_flags), 0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_narasi -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement `podes/infografis.py` and `podes/ringkasan.py`**

Implement Bab 1–11 infographic computation (supporting both saved raw-metrics mode and table-computed fallback mode with `butuh_mentah=True` indicators, Indonesian comma percentages, and copyable text blocks per Bab) and bilingual ID/EN Ringkasan Eksekutif generator with natural zero-value phrasing (e.g., `"tidak terdapat pencemaran tanah"` when 0, dynamic disaster listing, dynamic UPT/SPT mention) and per-edition persistence.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_narasi -v`
Expected: All tests PASS.

---

### Task 6: Design Asset Manager (`podes/desain.py`)

**Files:**
- Create: `podes/desain.py`
- Test: `tests/test_desain.py`

**Interfaces:**
- Consumes: `podes/lokasi.py` (`TEMPLATE_BAWAAN`), `podes/katalog.py` (`muat_katalog`).
- Produces:
  - `SLOT_HALAMAN`: 15 ordered slot keys (`sampul_depan`, `judul_dalam`, `bab1`..`bab11`, `pembatas_lampiran`, `sampul_belakang`)
  - `class SimpananDesain(dir_data: Path)`:
    - `baca(edisi: int) -> dict` (full design state: `halaman`, `kuesioner` with `jumlah_halaman`, `foto_kepala`, `ttd`, `pengantar`, `tim`, `katalog` with auto-incremented `volume` & `nomor_publikasi` for `edisi`, `idml_kustom`)
    - `simpan_slot(slot: str, nama_file: str, isi: bytes) -> dict` (supports PNG/JPG/PDF for page slots, PDF for `kuesioner`, PNG/JPG for `foto_kepala`/`ttd`, `.idml` for `idml_kustom`)
    - `simpan_banyak_halaman(berkas: list[tuple[str, bytes]]) -> dict` (supports multi-file upload or single multi-page PDF split into up to 15 slots)
    - `tukar_slot(slot_a: str, slot_b: str) -> None`
    - `hapus_slot(slot: str) -> None` (reverts to bundled default)
    - `path_aset(slot: str) -> Path | None` (resolves user upload or fallback in `template/aset_bawaan/` / `template/indesign/`)
    - `simpan_teks(bagian: str, data: dict, edisi: int | None = None) -> dict` (`pengantar`, `tim`, `katalog`)

- [ ] **Step 1: Write the failing test (`tests/test_desain.py`)**

```python
import tempfile, unittest
from pathlib import Path

class TestDesain(unittest.TestCase):
    def test_bawaan_kuesioner_dan_katalog_auto_maju(self):
        from podes.desain import SimpananDesain, SLOT_HALAMAN
        self.assertEqual(len(SLOT_HALAMAN), 15)
        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            d26 = sd.baca(2026)
            self.assertEqual(d26["kuesioner"]["jumlah_halaman"], 11)
            self.assertEqual(d26["katalog"]["volume"], 3)  # Vol 2 in 2025 -> Vol 3 in 2026
            self.assertIn(".26", d26["katalog"]["nomor_publikasi"])
            d27 = sd.baca(2027)
            self.assertEqual(d27["katalog"]["volume"], 4)
            self.assertIn(".27", d27["katalog"]["nomor_publikasi"])

    def test_unggah_tukar_dan_kembalikan_slot(self):
        from PIL import Image
        import io
        from podes.desain import SimpananDesain
        buf1, buf2 = io.BytesIO(), io.BytesIO()
        Image.new("RGB", (100, 140), (200, 100, 50)).save(buf1, "PNG")
        Image.new("RGB", (100, 140), (50, 100, 200)).save(buf2, "PNG")
        with tempfile.TemporaryDirectory() as d:
            sd = SimpananDesain(Path(d))
            sd.simpan_slot("bab1", "b1.png", buf1.getvalue())
            sd.simpan_slot("bab2", "b2.png", buf2.getvalue())
            p1 = sd.path_aset("bab1").read_bytes()
            sd.tukar_slot("bab1", "bab2")
            self.assertEqual(sd.path_aset("bab2").read_bytes(), p1)
            sd.hapus_slot("bab1")
            self.assertEqual(sd.baca(2026)["halaman"]["bab1"]["kustom"], False)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_desain -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'podes.desain'`).

- [ ] **Step 3: Implement `podes/desain.py`**

Implement shared design storage (`desain.json` + `aset/`), per-edition `katalog` overrides with automatic volume & 2-digit year advancement (`2025` Vol 2 → `2026` Vol 3 → `2027` Vol 4), 15 full-page slot handling + multi-page PDF splitter (rasterizing/extracting single pages via PyMuPDF), Kuesioner PDF page counting, Foto Kepala/TTD slots, custom IDML template slot validation (checking zip has `designmap.xml`), and clean fallback to `template/aset_bawaan/`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_desain -v`
Expected: All tests PASS.

---

### Task 7: Programmatic B5 PDF Book Compiler (`podes/pdf_buku.py`)

**Files:**
- Create: `podes/pdf_buku.py`
- Test: `tests/test_pdf_buku.py`

**Interfaces:**
- Consumes: `podes/katalog.py`, `podes/data.py` (`GudangData`, `format_bps`), `podes/desain.py` (`SimpananDesain`), `podes/ringkasan.py` (`SimpananRingkasan`), `podes/warna.py` (`SimpananWarna`, `hex_ke_rgb`), `template/fonts/`, `template/penjelasan_teknis.json`.
- Produces:
  - `LEBAR_B5 = 498.898`, `TINGGI_B5 = 708.661`
  - `susun_pdf(gudang: GudangData, desain: SimpananDesain, ringkasan: SimpananRingkasan, warna: SimpananWarna, edisi: int, tujuan: Path, latihan: bool = False, tandai_kosong: bool = False, progres_cb: Callable[[int, str], None] | None = None) -> dict` returning `{"pdf": Path, "jumlah_halaman": int, "romawi_akhir": str, "arab_akhir": int, "peta_halaman": list[dict], "sel_kosong": int}`
  - `render_halaman_png(pdf_path: Path, nomor_hal_1based: int, dpi: int = 120) -> bytes`

- [ ] **Step 1: Write the failing test (`tests/test_pdf_buku.py`)**

```python
import tempfile, unittest
from pathlib import Path
import pymupdf as fitz

SPSS_2026_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx")

class TestPdfBuku(unittest.TestCase):
    def test_susun_pdf_2026_lengkap_dan_toc_akurat(self):
        from podes.data import GudangData
        from podes.excel_spss import baca_excel_spss
        from podes.desain import SimpananDesain
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna
        from podes.pdf_buku import susun_pdf, LEBAR_B5, TINGGI_B5
        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            sd, sr, sw = SimpananDesain(dp), SimpananRingkasan(dp, g), SimpananWarna(dp)
            out = dp / "podes_2026.pdf"
            info = susun_pdf(g, sd, sr, sw, 2026, out)
            self.assertTrue(out.exists())
            doc = fitz.open(out)
            self.assertAlmostEqual(doc[0].rect.width, LEBAR_B5, delta=1.0)
            self.assertAlmostEqual(doc[0].rect.height, TINGGI_B5, delta=1.0)
            # Cover Belakang must be an even page (bookbinding parity)
            self.assertEqual(len(doc) % 2, 0)
            # Katalog page (p.4) shows dynamic page count matching actual romawi + arab
            p4_txt = doc[3].get_text("text")
            self.assertIn(f"{info['romawi_akhir']}+{info['arab_akhir']}", p4_txt)
            self.assertIn("2026", p4_txt)
            # Verify all 62 table numbers appear in rendered PDF and TOC matches
            full_txt = "\n".join(p.get_text("text") for p in doc)
            for tid in ("1.1", "2.3", "6.1", "8.2", "9.1", "11.5"):
                self.assertIn(tid, full_txt)
            self.assertNotIn("2.999999", full_txt)
            doc.close()

    def test_pdf_variable_kuesioner_and_facing_parity(self):
        """Review Focus #4: 8-page vs 14-page Kuesioner PDF dynamically paginates & updates Katalog."""
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna
        from podes.pdf_buku import susun_pdf
        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g, sd, sr, sw = GudangData(dp), SimpananDesain(dp), SimpananRingkasan(dp, GudangData(dp)), SimpananWarna(dp)
            # Create synthetic 14-page Kuesioner PDF
            kdoc = fitz.open()
            for i in range(14):
                p = kdoc.new_page(width=595, height=842)
                p.insert_text((72, 100), f"Kuesioner Halaman {i + 1}")
            sd.simpan_slot("kuesioner", "k14.pdf", kdoc.tobytes())
            kdoc.close()
            info14 = susun_pdf(g, sd, sr, sw, 2026, dp / "p14.pdf", latihan=True)
            doc14 = fitz.open(dp / "p14.pdf")
            self.assertEqual(len(doc14) % 2, 0)
            self.assertIn("LATIHAN", doc14[10].get_text("text"))
            self.assertIn("Kuesioner Halaman 14", "\n".join(p.get_text("text") for p in doc14[-18:]))
            doc14.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_pdf_buku -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'podes.pdf_buku'`).

- [ ] **Step 3: Implement `podes/pdf_buku.py`**

Build clean 2-pass B5 PDF renderer using PyMuPDF (`fitz.Font` + `TextWriter` / `Shape`) with bundled `Montserrat` and `Segoe UI` fonts:
- Helper `_hiasan_halaman()` drawing facing-page mirrored corner swoosh (colored with `aksen`), running header (`STATISTIK POTENSI DESA KABUPATEN BELITUNG <edisi>` on even, Bab ID on odd), bottom orange pill page number, and running English footer.
- Front matter renderers: Cover Depan, blank, Cover Dalam, Halaman Katalog (auto `romawi+arab`), Tim Penyusun, blank, Kata Pengantar (`v`) & Preface (`vi`) with mirrored bottom-side Foto Kepala cutout + TTD PNG (full-width text fallback when no photo), Ringkasan Eksekutif ID/EN (`vii`–`x`) with drop cap, dynamic Daftar Isi, Daftar Tabel (all 62 tables with dot leaders & exact Arabic page numbers), Daftar Lampiran, 2-column Penjelasan Teknis Umum.
- Chapter loop (each starting on odd Arabic page): Pembatas Bab full-page image + blank verso + 2-column Penjelasan Teknis Bab (wrapping ID left / EN right cleanly from `template/penjelasan_teknis.json` with `{tahun}`/`{kabupaten}` substitution) + `gambar_tabel()` for every panel in the chapter (1- and 2-level merged headers, `(1)..(n)` row, zebra rows, bold total row, `Lanjutan Tabel`, footnotes, vertical page-break if >20 rows, optional soft-red empty cell highlight).
- Back matter: Daftar Pustaka (odd page), Pembatas Lampiran (odd page), Lampiran 1 table, Lampiran 2 (`show_pdf_page` for every page of active Kuesioner PDF scaled inside B5 margins with running header/footer & page number), Cover Belakang (always final even page).
- Optional diagonal `LATIHAN` watermark on content pages when `latihan=True`, plus `render_halaman_png()`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_pdf_buku -v`
Expected: All tests PASS. Visually spot-check 3 rendered sample pages (Katalog, Tabel 2.1 multi-header, Penjelasan Teknis) via PyMuPDF render during verification.

---

### Task 8: IDML Template Filler & InDesign COM Exporter (`podes/idml.py`, `podes/indesign.py`)

**Files:**
- Create: `podes/idml.py`
- Create: `podes/indesign.py`
- Test: `tests/test_idml.py`

**Interfaces:**
- Consumes: `podes/katalog.py`, `podes/data.py` (`GudangData`), `podes/desain.py` (`SimpananDesain`), `podes/ringkasan.py` (`SimpananRingkasan`), `podes/warna.py` (`SimpananWarna`), `template/indesign/Publikasi Podes 2026 - Kabko.idml`.
- Produces:
  - `podes/idml.py`: `susun_idml(gudang: GudangData, desain: SimpananDesain, ringkasan: SimpananRingkasan, warna: SimpananWarna, edisi: int, folder_tujuan: Path) -> dict` returning `{"idml": Path, "folder": Path, "zip": Path, "links": Path, "tabel_terisi": int, "peringatan": list[str]}`
  - `podes/indesign.py`: `indesign_tersedia() -> bool`, `HasilInDesign`, `ekspor_indesign(idml: Path, pdf: Path, indd: Path | None = None, batas_detik: int = 420) -> HasilInDesign`

- [ ] **Step 1: Write the failing test (`tests/test_idml.py`)**

```python
import tempfile, unittest, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import pymupdf as fitz

SPSS_2026_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx")

class TestIdml(unittest.TestCase):
    def test_susun_idml_2026_trim_baris_isi_72_tabel_dan_links(self):
        from podes.data import GudangData
        from podes.excel_spss import baca_excel_spss
        from podes.desain import SimpananDesain
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna
        from podes.idml import susun_idml
        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g = GudangData(dp)
            g.simpan_banyak(2026, baca_excel_spss(SPSS_2026_XL)["tabel"], sumber="spss")
            sd, sr, sw = SimpananDesain(dp), SimpananRingkasan(dp, g), SimpananWarna(dp)
            sw.simpan({"aksen": "#00687A", "header": "#008B9A", "sub_total": "#66C2CC", "belang1": "#D9F0F2", "belang2": "#F2FAFB"})
            res = susun_idml(g, sd, sr, sw, 2026, dp / "paket")
            self.assertEqual(res["tabel_terisi"], 72)
            self.assertTrue(res["idml"].exists())
            self.assertTrue(res["zip"].exists())
            self.assertTrue((res["links"] / "Cover 1 Podes 2026.png").exists())
            with zipfile.ZipFile(res["idml"]) as zf:
                # Every <Table> must be well-formed XML, trimmed from 43->9 or 10 rows (header+colnum+spacer+5 kec+1 total), sequential Cell/@Name
                tbl_checked = 0
                for name in zf.namelist():
                    if name.startswith("Stories/") and name.endswith(".xml"):
                        root = ET.fromstring(zf.read(name))
                        for tbl in root.findall(".//Table"):
                            tbl_checked += 1
                            rows = tbl.findall("Row")
                            self.assertLessEqual(len(rows), 10)  # 2 hdr + 1 num + 1 spacer + 5 kec + 1 total
                            self.assertEqual(int(tbl.attrib["BodyRowCount"]), len(rows))
                            row_names = [int(r.attrib["Name"]) for r in rows]
                            self.assertEqual(row_names, list(range(len(rows))))
                            texts = " ".join(e.text for e in tbl.iter("Content") if e.text)
                            self.assertIn("Membalong", texts)
                            self.assertIn("Belitung", texts)
                self.assertEqual(tbl_checked, 72)
                # Verify color swatch updated in Resources/Graphic.xml
                gfx = zf.read("Resources/Graphic.xml").decode("utf-8")
                self.assertIn("0 104 122", gfx)
                # Verify no leftover 'Statistik Potensi Desa X' placeholder
                katalog_xml = zf.read("Stories/Story_uec57.xml").decode("utf-8")
                self.assertIn("Kabupaten Belitung", katalog_xml)
                self.assertNotIn("Desa X 2026", katalog_xml)

    def test_idml_kuesioner_exceeds_template_slots_warns(self):
        """Review Focus #4: >11-page Kuesioner warns cleanly without crashing IDML."""
        from podes.data import GudangData
        from podes.desain import SimpananDesain
        from podes.ringkasan import SimpananRingkasan
        from podes.warna import SimpananWarna
        from podes.idml import susun_idml
        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            g, sd, sr, sw = GudangData(dp), SimpananDesain(dp), SimpananRingkasan(dp, GudangData(dp)), SimpananWarna(dp)
            kdoc = fitz.open()
            for _ in range(14):
                kdoc.new_page()
            sd.simpan_slot("kuesioner", "k14.pdf", kdoc.tobytes())
            kdoc.close()
            res = susun_idml(g, sd, sr, sw, 2026, dp / "paket")
            self.assertTrue(res["idml"].exists())
            self.assertTrue(any("14" in w and "11" in w for w in res["peringatan"]))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_idml -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'podes.idml'`).

- [ ] **Step 3: Implement `podes/idml.py` and `podes/indesign.py`**

- `podes/idml.py`:
  - Map all 72 `<Table>` stories in spread order against the 72 panels of `katalog_podes.json` (verifying column count & title/header match; emitting clear warnings on mismatch when a custom IDML template is uploaded).
  - Row trimmer: find the `(1)` column-number row index `r_num`, keep rows `0..r_num+1` (headers + colnum + spacer), keep the next `K` body rows (preserving `Podes Isi Tabel` / `Podes Isi Tabel angka` styles; clone last body row if `K` ever exceeds template body count), keep the final Total row (`Podes Isi Tabel Total`), delete excess `<Row>` & `<Cell>` elements, reindex `Row/@Name` (`0..N-1`) and `Cell/@Name` (`col:new_row`), and update `BodyRowCount`.
  - Populate Katalog, Tim Penyusun, Kata Pengantar ID/EN, Ringkasan Eksekutif ID/EN, MasterSpreads running headers/footers, and `Resources/Graphic.xml` RGB swatches (`R=248 G=144 B=57`, `r248g144b57`, `R=251 G=175 B=37`, `R=254 G=188 B=39`, `R=254 G=205 B=100`, `R=255 G=239 B=188`, `R=255 G=251 B=239`).
  - Copy all active assets (covers, 11 dividers, appendix divider, header/footer, Kuesioner PDF, plus Foto Kepala & TTD PNGs for optional manual placement) to `Links/`, rewrite `LinkResourceURI` attributes to local `Links/...`, relink Kuesioner `<PDF PageNumber>` frames up to `min(kuesioner_pages, template_slots)` with clear warning if exceeded, and write uncompressed `mimetype` first inside the `.idml` zip (Adobe InDesign IDML spec requirement!) + bundle `.zip`.
- `podes/indesign.py`: port proven Windows registry check + `cscript` COM ExtendScript exporter from `Otomasi BRS/brs/indesign.py`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_idml -v`
Expected: All tests PASS.

---

### Task 9: Flask Blueprint API, Desktop Shell, & Vanilla SPA Frontend

**Files:**
- Create: `server.py`, `app_podes.py`, `desktop.py`, `pasang.py`, `jalankan.bat`
- Modify: `podes/__init__.py` (full Flask Blueprint `/podes` API routes)
- Create: `podes/static/index.html`, `podes/static/css/podes.css`, `podes/static/js/podes.js`, `podes/static/favicon.svg`, `podes/static/fonts/fonts.css` (copy IBM Plex Mono / UI font from `Otomasi KDA` or bundle `Montserrat`/`Segoe UI`)
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: All modules in `podes/` (`lokasi`, `katalog`, `data`, `mentah`, `excel_spss`, `infografis`, `ringkasan`, `desain`, `warna`, `pdf_buku`, `idml`, `indesign`).
- Produces:
  - Flask app in `app_podes.py` (`VERSI = "2026.12.1"`, `PORT = 5195`) with Blueprint `/podes` exposing:
    - `GET /podes/`, `GET /podes/api/versi`, `POST /podes/api/tema`, `GET /podes/api/keadaan`
    - `POST /podes/api/edisi`, `POST /podes/api/latihan` (toggle / reset)
    - `GET /podes/api/katalog`, `GET /podes/api/tabel/<tabel_id>`, `POST /podes/api/tabel/<tabel_id>`
    - `POST /podes/api/unggah-data` (auto-detects raw `.xlsx`/`.dbf` vs SPSS `.xlsx`, returns `ringkasan_impor`), `GET /podes/api/ekspor-excel`
    - `GET /podes/api/infografis`, `GET /podes/api/ringkasan`, `POST /podes/api/ringkasan`, `POST /podes/api/ringkasan/kembalikan`
    - `GET /podes/api/desain`, `POST /podes/api/desain/slot/<slot>`, `DELETE /podes/api/desain/slot/<slot>`, `POST /podes/api/desain/halaman-banyak`, `POST /podes/api/desain/tukar`, `POST /podes/api/desain/teks/<bagian>`, `GET /podes/api/desain/pratinjau/<slot>`
    - `GET /podes/api/warna`, `POST /podes/api/warna`, `POST /podes/api/warna/kembalikan`
    - `GET /podes/api/periksa`, `POST /podes/api/susun` (`mode`: `"pdf"` | `"idml"` | `"keduanya"`), `POST /podes/api/ekspor-indesign`, `GET /podes/api/pratinjau-pdf/<int:hal>`, `GET /podes/api/unduh/<jenis>`, `POST /podes/api/buka-folder`

- [ ] **Step 1: Write the failing test (`tests/test_api.py`)**

```python
import io, os, tempfile, unittest
from pathlib import Path

SPSS_2026_XL = Path(r"c:\Users\muhak\Documents\BRS\Otomasi Podes\Bahan Publikasi Daerah 2026\Bahan Publikasi Daerah 2026\1902_Output Olah Podes 2026.xlsx")

class TestApi(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["PODES_DATA"] = str(Path(self._tmp.name) / "data")
        os.environ["PODES_HASIL"] = str(Path(self._tmp.name) / "hasil")
        import importlib
        import podes.lokasi as lok; importlib.reload(lok)
        import podes; importlib.reload(podes)
        import app_podes; importlib.reload(app_podes)
        self.client = app_podes.app.test_client()

    def tearDown(self):
        self._tmp.cleanup()

    def test_alur_unggah_spss_susun_keduanya_dan_csrf(self):
        # Reject foreign Origin on POST /api/
        r_bad = self.client.post("/podes/api/edisi", json={"edisi": 2026}, headers={"Origin": "https://evil.example"})
        self.assertEqual(r_bad.status_code, 403)
        # Upload SPSS 2026 Excel
        with open(SPSS_2026_XL, "rb") as f:
            r_up = self.client.post("/podes/api/unggah-data", data={"file": (f, SPSS_2026_XL.name)}, content_type="multipart/form-data")
        self.assertEqual(r_up.status_code, 200)
        body = r_up.get_json()
        self.assertEqual(body["jenis"], "spss")
        self.assertEqual(body["ringkasan_impor"]["tabel_terbaca"], 62)
        # Check Infografis & Ringkasan endpoints
        self.assertEqual(len(self.client.get("/podes/api/infografis").get_json()["bab"]), 11)
        self.assertIn("49 wilayah", self.client.get("/podes/api/ringkasan").get_json()["id"])
        # Build both PDF + IDML
        r_build = self.client.post("/podes/api/susun", json={"mode": "keduanya"})
        self.assertEqual(r_build.status_code, 200)
        b_json = r_build.get_json()
        self.assertTrue(b_json["pdf"]["ada"])
        self.assertTrue(b_json["idml"]["ada"])
        # Preview page 1 PNG
        r_png = self.client.get("/podes/api/pratinjau-pdf/1")
        self.assertEqual(r_png.status_code, 200)
        self.assertTrue(r_png.data.startswith(b"\x89PNG"))

    def test_api_latihan_isolation(self):
        """Review Focus #5: Practice mode mutations via API never touch production data."""
        self.client.post("/podes/api/tabel/1.1", json={"baris": {"010": {"desa": 12, "kelurahan": 0, "upt_spt": 0}}})
        self.client.post("/podes/api/latihan", json={"aktif": True})
        self.client.post("/podes/api/tabel/1.1", json={"baris": {"010": {"desa": 77, "kelurahan": 0, "upt_spt": 0}}})
        self.assertEqual(self.client.get("/podes/api/tabel/1.1").get_json()["nilai"]["010"]["desa"], 77)
        self.client.post("/podes/api/latihan", json={"aktif": False})
        self.assertEqual(self.client.get("/podes/api/tabel/1.1").get_json()["nilai"]["010"]["desa"], 12)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_api -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app_podes'`).

- [ ] **Step 3: Implement backend API, desktop runner, and complete SPA frontend**

- `server.py`, `app_podes.py`, `desktop.py`, `pasang.py`, `jalankan.bat`: follow `Otomasi KDA`'s exact hardened patterns (exclusive Windows port `5195`, CSRF origin check, WebView2 + Edge `--app` fallback, Windows DWM dark titlebar, background pre-warming, user-level install/uninstall).
- `podes/__init__.py`: implement all REST endpoints listed in Interfaces, returning clear Indonesian error messages (`galat`), auto-detecting raw vs SPSS uploads cleanly (supporting multi-file uploads for `.dbf` pairs!), caching page preview PNGs by file mtime, and exposing pre-build check items (`periksa`).
- `podes/static/` (`index.html`, `css/podes.css`, `js/podes.js`, `favicon.svg`): craft a cohesive, clean, responsive vanilla SPA inspired by `Otomasi KCDA` (light `#EFEEEA` / dark `#101010`, top 3-step pill nav `01 Data · 02 Desain · 03 Susun`, Practice Mode ribbon, `Ctrl+K` quick search, drag-and-drop overlay anywhere):
  - **Beranda:** book cover preview + 3-step guide + Practice Mode shortcut.
  - **01 Data:** unified drag-and-drop upload (Raw `.xlsx`/`.dbf` OR SPSS `.xlsx`) + import summary banner + Export Excel button; left tree of 11 Bab → 62 Tabel + Lampiran 1 + **Angka Infografis (Bab 1–11)**; right Excel-style editable grid (multi-cell paste `Ctrl+V`, undo/redo `Ctrl+Z`/`Ctrl+Y`, toggle 2025 acuan, formatted BPS view) OR copy-ready 11-Bab Infografis cards.
  - **02 Desain:** 6 sub-tabs (`Halaman & Kuesioner`, `Ringkasan Eksekutif`, `Kata Pengantar`, `Tim & Katalog`, `Warna`, `Template IDML`) + live right-side preview panel.
  - **03 Susun:** pre-build checklist, facing-page spread book preview + fullscreen zoom viewer, action buttons (**Susun PDF**, **Buat Paket IDML**, **Susun Keduanya**, optional **Ekspor via InDesign** when detected, **Unduh PDF / ZIP IDML / Buka Folder**).
  - **Panduan:** built-in interactive user guide.

- [ ] **Step 4: Run API & UI sanity tests**

Run: `python -m unittest tests.test_api -v`
Expected: All tests PASS. Also boot `python app_podes.py` briefly in headless mode (`PODES_TANPA_BROWSER=1`) or verify via `test_client` that `/podes/` serves HTML + CSS + JS with HTTP 200 and zero syntax errors (`node --check podes/static/js/podes.js` if Node is available).

---

### Task 10: Desktop Packaging (`kemasan/`), Documentation, & Full Regression Suite

**Files:**
- Create: `kemasan/ikon.ico` (generated cleanly via Pillow from bespoke Podes SVG/vector motif)
- Create: `kemasan/setup_pemasang.py`
- Create: `kemasan/bangun.py`
- Create: `PANDUAN.md`
- Create: `tests/test_podes.py` (unified test suite runner + packaging guardrail test)

**Interfaces:**
- Consumes: `desktop.py`, `app_podes.py`, `pasang.py`, `podes/`, `template/`.
- Produces:
  - `Rilis/Otomasi Podes <versi> (portabel).zip`
  - `Rilis/Setup Otomasi Podes <versi>.exe`
  - Unified regression test command: `python tests/test_podes.py`

- [ ] **Step 1: Write the failing test (`tests/test_podes.py` with packaging guardrail)**

```python
import unittest
from pathlib import Path

class TestKemasanGuardrail(unittest.TestCase):
    def test_packaging_excludes_microdata(self):
        """Review Focus #5: template/ & build sources contain zero .dbf/.sav/raw microdata files."""
        from kemasan.bangun import kumpulkan_berkas_template
        berkas = kumpulkan_berkas_template()
        terlarang = [p for p in berkas if p.suffix.lower() in (".dbf", ".sav", ".spv") or "podes2026_desa" in p.name.lower() or "gabungan" in p.name.lower()]
        self.assertEqual(terlarang, [], f"Berkas data mikro tidak boleh ikut dikemas: {terlarang}")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_podes -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'kemasan.bangun'`).

- [ ] **Step 3: Implement `kemasan/bangun.py`, `kemasan/setup_pemasang.py`, `kemasan/ikon.ico`, `PANDUAN.md`, and unified `tests/test_podes.py`**

- Generate crisp multi-resolution `kemasan/ikon.ico` (16/32/48/64/128/256 px) matching the orange/amber BPS Podes identity.
- Implement `kemasan/setup_pemasang.py` and `kemasan/bangun.py` mirroring `Otomasi KDA`'s 3-stage PyInstaller flow (`--onedir` → `payload.zip` + portable `.zip` → onefile `Setup Otomasi Podes <versi>.exe`), bundling only `template/` and `podes/static/` with explicit exclusion assertion (`kumpulkan_berkas_template()`).
- Write clear Indonesian `PANDUAN.md` covering installation, daily workflow (Raw vs SPSS upload, Infografis Canva, Desain, PDF + IDML + InDesign export), and how to add/modify tables in `template/katalog_podes.json` & `template/skema_mentah.json`.
- Wire `tests/test_podes.py` to discover and execute all `tests/test_*.py` suites in one command.

- [ ] **Step 4: Run complete regression suite & build executable**

Run:
1. `python tests/test_podes.py` — Expected: 100% PASS across all test suites (`test_fondasi`, `test_data`, `test_mentah` with 62-table 2026 & 2025 parity, `test_excel_spss`, `test_narasi`, `test_desain`, `test_pdf_buku`, `test_idml`, `test_api`, `test_podes`).
2. `python kemasan/bangun.py` — Expected: builds `Rilis/Otomasi Podes 2026.12.1 (portabel).zip` and `Rilis/Setup Otomasi Podes 2026.12.1.exe` with zero errors and verifies payload contains zero microdata.
3. Smoke-test built `Otomasi Podes.exe --server 5199` (check HTTP 200 on `/podes/api/versi` then terminate cleanly).
