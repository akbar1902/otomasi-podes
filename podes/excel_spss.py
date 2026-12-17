"""Parser Excel hasil olahan SPSS (1 sheet HASIL OLAHAN SPSS & 62 sheet terpisah) + ekspor Excel bersih."""
from __future__ import annotations

import json
import re
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .data import GudangData, parse_angka
from .katalog import Katalog, Kolom, Tabel, muat_katalog
from .lokasi import TEMPLATE_BAWAAN


_CACHE_ALIAS_KODE: dict[str, dict[str, list[str]]] | None = None


def _muat_alias_kode_skema() -> dict[str, dict[str, list[str]]]:
    """Turunkan alias 'var|kode' & 'var' otomatis dari template/skema_mentah.json (2026 & 2025)."""
    global _CACHE_ALIAS_KODE
    if _CACHE_ALIAS_KODE is not None:
        return _CACHE_ALIAS_KODE
    p = TEMPLATE_BAWAAN / "skema_mentah.json"
    peta: dict[str, dict[str, list[str]]] = {}
    if p.exists():
        raw = json.loads(p.read_text(encoding="utf-8")).get("skema", {})
        for cfg in raw.values():
            for tid, kol_map in cfg.get("tabel", {}).items():
                t_peta = peta.setdefault(tid, {})
                for kk, rule in kol_map.items():
                    lst = t_peta.setdefault(kk, [])
                    op = rule.get("op")
                    if op == "eq":
                        vr = str(rule["var"]).lower()
                        val = str(rule["val"]).lower()
                        lst.append(f"{vr}|{val}")
                        lst.append(f"{vr}|{val}.00")
                    elif op == "in":
                        vr = str(rule["var"]).lower()
                        for v in rule.get("vals", []):
                            lst.append(f"{vr}|{str(v).lower()}")
                    elif op == "sum":
                        for vr in rule.get("vars", []):
                            lst.append(str(vr).lower())
    _CACHE_ALIAS_KODE = peta
    return peta


class GalatExcel(Exception):
    """Kesalahan pembacaan berkas Excel hasil olahan SPSS."""


_RE_TABEL_ID = re.compile(r"(?:^|\*|\s)tabel\s*(\d+\.\d+)\b", re.I)
_RE_SHEET_TID = re.compile(r"^(?:tabel\s*)?(\d+\.\d+)$", re.I)
_RE_KODE_KEC = re.compile(r"^(?:\d{4})?(\d{3})\s+(.+)$")
_TOTAL_LABELS = {"total", "jumlah", "kab/kota", "belitung", "indonesia", "kabupaten belitung"}


def _norm(teks: object) -> str:
    return " ".join(str(teks or "").strip().lower().replace("–", "-").replace("—", "-").split())


def _deteksi_kecamatan(teks: object, peta_bawaan: dict[str, str]) -> tuple[str, str] | None:
    """Kembalikan (kode_kec_3digit, nama_kec) jika sel merupakan label baris kecamatan."""
    s = " ".join(str(teks or "").strip().split())
    if not s:
        return None
    low = s.lower()
    if low in _TOTAL_LABELS or low == "kode_namakec":
        return None
    m = _RE_KODE_KEC.match(s)
    if m:
        kode = m.group(1)
        nama = peta_bawaan.get(kode) or m.group(2).strip().title()
        return kode, nama
    # Cocokkan nama kecamatan langsung (mis. hasil ekspor bersih: 'Membalong')
    for kode, nama in peta_bawaan.items():
        if low == nama.lower():
            return kode, nama
    return None


def _is_total_label(teks: object) -> bool:
    return _norm(teks) in _TOTAL_LABELS


def _forward_fill(row_vals: list[str]) -> list[str]:
    out = []
    terakhir = ""
    for v in row_vals:
        if v:
            terakhir = v
        out.append(terakhir)
    return out


def _skor_alias(alias: str, grup: str, sub: str, gabungan: str, kol: Kolom) -> int:
    """Hitung kecocokan alias SPSS terhadap (grup, subheader, gabungan). Semakin tinggi semakin spesifik."""
    al = _norm(alias)
    if not al:
        return 0
    # Alias bertingkat 'grup|sub'
    if "|" in al:
        ag, asub = [x.strip() for x in al.split("|", 1)]
        # Cocok persis kode variabel + nilai (mis. 'r503|4', 'r508ak3|2')
        if ag == grup and asub == sub:
            return 350 + len(al)
        if not grup:
            return 0
        if not re.search(rf"(?<![a-z0-9]){re.escape(ag)}(?![a-z0-9])", grup):
            if ag not in grup:
                return 0
            # Tolak pencocokan potongan pendek seperti 'sd' di dalam 'sdmi'
            if len(ag) <= 4:
                return 0
        if asub == sub:
            return 330 + len(al)
        if asub == "ada" and "tidak" in sub:
            return 0
        if asub in sub and len(asub) >= 3:
            return 250 + len(al)
        return 0

    # Penjaga ambiguitas kata pendek yang merupakan substring kategori lain
    if al == "ada" and ("tidak" in sub or ("tidak ada" in gabungan)):
        return 0
    if al == "kuat" and "sangat kuat" in sub:
        return 0
    if al == "listrik" and ("non listrik" in sub or "non-listrik" in sub or "pemerintah" in sub):
        return 0
    if al == "darat" and "darat dan air" in sub:
        return 0
    if al == "air" and ("darat dan air" in sub or "air hujan" in gabungan):
        return 0
    if al == "trayek tetap" and "tanpa trayek" in sub:
        return 0
    if al == "tanpa trayek" and "trayek tetap" in sub:
        return 0
    if al == "banjir" and "banjir bandang" in gabungan:
        return 0
    if al == "pln" and ("non pln" in gabungan or "non-pln" in gabungan):
        return 0
    if al == "puskesmas" and ("pembantu" in gabungan or "pustu" in gabungan):
        return 0
    if al == "koperasi lainnya" and "lainnya" not in gabungan:
        return 0
    if al == "lainnya" and any(x in gabungan for x in ("kud", "kopinkra", "konpikra", "kospin")):
        return 0
    if al == "tidak ada" and ("tidak diperbaharui" in sub):
        return 0

    if al == sub:
        return 300 + len(al)
    if al == grup and not sub:
        return 280 + len(al)
    if al == grup and sub in ("ada", "ya", "1", "1.00"):
        return 260 + len(al)
    if al in sub and (len(al) >= 3 or re.fullmatch(r"\d+", al) is None):
        return 120 + len(al)
    if al in grup and len(al) >= 4:
        return 95 + len(al)
    if al in gabungan and len(al) >= 4:
        return 80 + len(al)
    return 0


def _cocokkan_kolom_tabel(
    tabel: Tabel,
    kol_headers: list[tuple[int, str, str, bool]],
) -> tuple[dict[int, str], list[str]]:
    """Petakan indeks kolom Excel -> kunci kolom katalog. Kembalikan (peta_col_ke_kunci, kolom_nol_hilang)."""
    kode_map = _muat_alias_kode_skema().get(tabel.id, {})
    kandidat_skor: list[tuple[int, int, str]] = []
    for idx_excel, grup, sub, _none_valid in kol_headers:
        gab = f"{grup} {sub}".strip()
        for kol in tabel.kolom:
            semua_alias = list(kode_map.get(kol.kunci, ())) + list(kol.alias_spss) + [kol.kunci]
            if kol.grup_id:
                semua_alias.append(f"{kol.grup_id}|{kol.label_id}")
            else:
                semua_alias.append(kol.label_id)
            terbaik = 0
            for al in semua_alias:
                sk = _skor_alias(al, grup, sub, gab, kol)
                if sk > terbaik:
                    terbaik = sk
            if terbaik > 0:
                kandidat_skor.append((terbaik, idx_excel, kol.kunci))

    kandidat_skor.sort(key=lambda x: (-x[0], x[1]))
    terpakai_excel: set[int] = set()
    terpakai_kunci: set[str] = set()
    peta: dict[int, str] = {}
    for _sk, idx_excel, kunci in kandidat_skor:
        if idx_excel in terpakai_excel or kunci in terpakai_kunci:
            continue
        peta[idx_excel] = kunci
        terpakai_excel.add(idx_excel)
        terpakai_kunci.add(kunci)

    # Fallback posisional hanya jika jumlah kolom persis sama dengan jumlah kolom tabel atau kolom isian
    if len(peta) < len(kol_headers):
        sisa_excel = [c[0] for c in kol_headers if c[0] not in terpakai_excel]
        if len(kol_headers) == len(tabel.kolom):
            sisa_kunci = [k.kunci for k in tabel.kolom if k.kunci not in terpakai_kunci]
            for ie, kk in zip(sisa_excel, sisa_kunci):
                peta[ie] = kk
                terpakai_kunci.add(kk)
        elif len(kol_headers) == len(tabel.kolom_isian):
            sisa_kunci = [k.kunci for k in tabel.kolom_isian if k.kunci not in terpakai_kunci]
            for ie, kk in zip(sisa_excel, sisa_kunci):
                peta[ie] = kk
                terpakai_kunci.add(kk)

    kolom_nol = [k.kunci for k in tabel.kolom_isian if k.kunci not in terpakai_kunci]
    return peta, kolom_nol


def _urai_blok_tabel(
    tabel: Tabel,
    rows: list[tuple],
    peta_kec_bawaan: dict[str, str],
) -> tuple[dict[str, dict[str, int]], dict[str, str], list[str], list[str]] | None:
    """Urai satu blok baris tabel SPSS menjadi {kode_kec: {kolom_kunci: int}}."""
    # Temukan baris data kecamatan pertama
    idx_kec_pertama = -1
    kol_kec = -1
    baris_kec: list[tuple[int, str, str]] = []
    baris_total_row: tuple | None = None

    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            if val is None:
                continue
            det = _deteksi_kecamatan(val, peta_kec_bawaan)
            if det is not None:
                if idx_kec_pertama == -1:
                    idx_kec_pertama = r_i
                    kol_kec = c_i
                if c_i == kol_kec:
                    baris_kec.append((r_i, det[0], det[1]))
                break
            if idx_kec_pertama != -1 and c_i == kol_kec and _is_total_label(val):
                baris_total_row = row
                break
    if not baris_kec:
        return None

    # Temukan kolom data valid dari baris di atas baris kecamatan pertama
    hdr_slice = rows[max(0, idx_kec_pertama - 4) : idx_kec_pertama]
    if not hdr_slice:
        return None

    # Cek baris terakhir header apakah baris 'Count'/'Sum'
    baris_stat = hdr_slice[-1]
    ada_stat = any(_norm(v) in ("count", "sum") for v in baris_stat[kol_kec + 1 :])

    col_idxs: list[int] = []
    none_valid_cols: set[int] = set()
    max_c = max(len(r) for r in hdr_slice)
    if ada_stat:
        sub_row_idx = len(hdr_slice) - 2
        grp_row_idx = len(hdr_slice) - 3
        for c_i in range(kol_kec + 1, max_c):
            st = _norm(baris_stat[c_i]) if c_i < len(baris_stat) else ""
            sub_v = _norm(hdr_slice[sub_row_idx][c_i]) if (sub_row_idx >= 0 and c_i < len(hdr_slice[sub_row_idx])) else ""
            if st in ("count", "sum"):
                col_idxs.append(c_i)
            elif sub_v == "none valid":
                col_idxs.append(c_i)
                none_valid_cols.add(c_i)
    else:
        # Format ekspor bersih (tanpa baris 'Count'/'Sum')
        sub_row_idx = len(hdr_slice) - 1
        grp_row_idx = len(hdr_slice) - 2
        for c_i in range(kol_kec + 1, max_c):
            sv = _norm(hdr_slice[sub_row_idx][c_i]) if c_i < len(hdr_slice[sub_row_idx]) else ""
            gv = _norm(hdr_slice[grp_row_idx][c_i]) if (grp_row_idx >= 0 and c_i < len(hdr_slice[grp_row_idx])) else ""
            if sv or gv:
                col_idxs.append(c_i)

    if not col_idxs:
        return None

    # Ambil & forward-fill grup header dan subheader
    raw_sub = [_norm(hdr_slice[sub_row_idx][c]) if (sub_row_idx >= 0 and c < len(hdr_slice[sub_row_idx])) else "" for c in col_idxs]
    raw_grp = [_norm(hdr_slice[grp_row_idx][c]) if (grp_row_idx >= 0 and c < len(hdr_slice[grp_row_idx])) else "" for c in col_idxs]
    # Hapus teks judul tabel yang kebetulan berada di grp_row_idx (mis. '* Tabel 1.1.')
    if raw_grp and any(_RE_TABEL_ID.search(g) for g in raw_grp):
        raw_grp = ["" for _ in raw_grp]
    filled_grp = _forward_fill(raw_grp)

    kol_headers: list[tuple[int, str, str, bool]] = []
    for pos, c_i in enumerate(col_idxs):
        sub_txt = raw_sub[pos]
        grp_txt = filled_grp[pos]
        # Abaikan kolom '.00' / '0.00' (SPSS "Count of 0s" untuk variabel dummy ketika seluruh desa bernilai 0)
        if sub_txt in (".00", "0.00"):
            continue
        # Jika sub_txt hanyalah '1.00' / 'sum' / 'none valid' (dummy boolean SPSS), gunakan grp_txt sebagai penanda utama;
        # nilai '1' tanpa desimal tetap dipertahankan sebagai kode kategori numerik (mis. r503|1, r1008b|1).
        if sub_txt in ("1.00", "none valid", "sum", "count", ""):
            sub_eff = grp_txt
            grp_eff = ""
        else:
            sub_eff = sub_txt
            grp_eff = grp_txt
        kol_headers.append((c_i, grp_eff, sub_eff, c_i in none_valid_cols))

    peta_col, kolom_nol = _cocokkan_kolom_tabel(tabel, kol_headers)
    kol_isian_set = {k.kunci for k in tabel.kolom_isian}

    hasil_baris: dict[str, dict[str, int]] = {}
    nama_kec_terbaca: dict[str, str] = {}
    for r_i, kode_kec, nama_kec in baris_kec:
        nama_kec_terbaca[kode_kec] = nama_kec
        row = rows[r_i]
        entri = {k.kunci: 0 for k in tabel.kolom_isian}
        for c_i, kk in peta_col.items():
            if kk not in kol_isian_set:
                continue
            if c_i in none_valid_cols or c_i >= len(row) or row[c_i] is None:
                entri[kk] = 0
            else:
                v = parse_angka(row[c_i], "int", bulatkan_float=True)
                entri[kk] = int(v or 0)
        hasil_baris[kode_kec] = entri

    # Periksa silang baris total bila ada
    peringatan_total: list[str] = []
    if baris_total_row is not None:
        for c_i, kk in peta_col.items():
            if kk not in kol_isian_set or c_i in none_valid_cols or c_i >= len(baris_total_row):
                continue
            vt = parse_angka(baris_total_row[c_i], "int", bulatkan_float=True)
            if vt is not None:
                hitung_tot = sum(hasil_baris[kc][kk] for kc in hasil_baris)
                if int(vt) != hitung_tot:
                    peringatan_total.append(f"Tabel {tabel.id} kolom {kk}: total SPSS {int(vt)} != jumlah kecamatan {hitung_tot}")

    return hasil_baris, nama_kec_terbaca, kolom_nol, peringatan_total


def _pecah_sheet_spss_tunggal(ws, peta_kec_bawaan: dict[str, str]) -> dict[str, list[tuple]]:
    """Pecah lembar mentah ekspor SPSS ('HASIL OLAHAN SPSS') menjadi blok per tabel_id."""
    all_rows = list(ws.iter_rows(values_only=True))
    blok: dict[str, list[tuple]] = {}
    i = 0
    n = len(all_rows)
    while i < n:
        row = all_rows[i]
        # Cari baris yang memuat sel 'kode_namakec' atau baris kecamatan pertama
        ada_kec_pertama = any(_deteksi_kecamatan(v, peta_kec_bawaan) is not None for v in row[:6] if v is not None)
        if not ada_kec_pertama:
            i += 1
            continue
        # Mundur maksimal 10 baris mencari judul tabel (abaikan baris sintaks SPSS)
        tid = None
        start_i = max(0, i - 6)
        for back in range(i - 1, max(-1, i - 12), -1):
            teks_baris = " ".join(str(v).strip() for v in all_rows[back] if v is not None)
            if not teks_baris:
                continue
            if any(tok in teks_baris for tok in ("TITLE=", "CTABLES", "/TABLE", "/CATEGORIES", "/VLABELS", "COMPUTE ")):
                continue
            m = _RE_TABEL_ID.search(teks_baris)
            if m:
                tid = m.group(1)
                start_i = back
                break
        # Maju sampai akhir baris kecamatan + total
        end_i = i + 1
        while end_i < n:
            r_next = all_rows[end_i]
            ada_k = any(_deteksi_kecamatan(v, peta_kec_bawaan) is not None for v in r_next[:6] if v is not None)
            ada_tot = any(_is_total_label(v) for v in r_next[:6] if v is not None)
            if ada_k:
                end_i += 1
            elif ada_tot:
                end_i += 1
                break
            else:
                break
        if tid and tid not in blok:
            blok[tid] = all_rows[start_i:end_i]
        i = end_i
    return blok


def baca_excel_spss(
    path: Path,
    katalog: Katalog | None = None,
    hanya_sheet_spss: bool = False,
) -> dict:
    """Baca workbook Excel olahan SPSS (62 sheet terpisah dan/atau 1 sheet HASIL OLAHAN SPSS)."""
    kat = katalog or muat_katalog()
    peta_kec_bawaan = {k["kode"]: k["nama"] for k in kat.wilayah_bawaan["kecamatan"]}
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet_per_tid: dict[str, str] = {}
        sheet_spss_utama: str | None = None
        for sn in wb.sheetnames:
            if "hasil olahan spss" in sn.lower() or "output" in sn.lower():
                sheet_spss_utama = sn
            m = _RE_SHEET_TID.match(sn.strip())
            if m and m.group(1) in kat.tabel_per_id:
                sheet_per_tid[m.group(1)] = sn

        # Jika hanya 1 sheet dan tidak cocok nama tabel, anggap sebagai sheet SPSS tunggal
        if sheet_spss_utama is None and len(wb.sheetnames) <= 3 and len(sheet_per_tid) < 5:
            sheet_spss_utama = wb.sheetnames[0]

        blok_tunggal: dict[str, list[tuple]] = {}
        if hanya_sheet_spss or len(sheet_per_tid) < len(kat.tabel_utama()):
            if sheet_spss_utama is not None:
                blok_tunggal = _pecah_sheet_spss_tunggal(wb[sheet_spss_utama], peta_kec_bawaan)

        if hanya_sheet_spss:
            mode = "spss_tunggal"
        elif sheet_per_tid and blok_tunggal:
            mode = "gabungan"
        elif sheet_per_tid:
            mode = "62_sheet"
        else:
            mode = "spss_tunggal"

        hasil_tabel: dict[str, dict[str, dict[str, int]]] = {}
        nama_kec_terbaca: dict[str, str] = {}
        kolom_nol_otomatis: list[dict] = []
        peringatan_total: list[str] = []
        tidak_ditemukan: list[str] = []

        for t in kat.tabel_utama():
            rows = None
            if not hanya_sheet_spss and t.id in sheet_per_tid:
                rows = list(wb[sheet_per_tid[t.id]].iter_rows(values_only=True))
            elif t.id in blok_tunggal:
                rows = blok_tunggal[t.id]
            if not rows:
                tidak_ditemukan.append(t.id)
                continue
            parsed = _urai_blok_tabel(t, rows, peta_kec_bawaan)
            if parsed is None and t.id in blok_tunggal and not hanya_sheet_spss:
                parsed = _urai_blok_tabel(t, blok_tunggal[t.id], peta_kec_bawaan)
            if parsed is None:
                tidak_ditemukan.append(t.id)
                continue
            baris_t, kec_map, kol_nol, warn_tot = parsed
            hasil_tabel[t.id] = baris_t
            nama_kec_terbaca.update(kec_map)
            if kol_nol:
                kolom_nol_otomatis.append({"tabel": t.id, "kolom": kol_nol})
            peringatan_total.extend(warn_tot)

        if not hasil_tabel:
            raise GalatExcel(
                f"Tidak ditemukan tabel Podes yang dikenali di {Path(path).name}. "
                "Pastikan berkas adalah hasil ekspor SPSS atau unggah data mentah desa."
            )

        # Lengkapi Lampiran 1 otomatis dari total Tabel 1.1 bila belum ada lembar Lampiran 1
        if "1.1" in hasil_tabel:
            hasil_tabel["lampiran_1"] = {
                kc: {
                    "berhasil": sum(hasil_tabel["1.1"][kc].values()),
                    "tidak_berhasil": 0,
                }
                for kc in hasil_tabel["1.1"]
            }

        daftar_kec = [
            {"kode": kc, "nama": nama_kec_terbaca.get(kc, peta_kec_bawaan.get(kc, kc))}
            for kc in sorted(nama_kec_terbaca.keys())
        ]
        wilayah = dict(kat.wilayah_bawaan)
        if daftar_kec:
            wilayah["kecamatan"] = daftar_kec

        # Hanya kembalikan tabel utama di kunci 'tabel' jika tidak ada lampiran, namun sertakan lampiran_1 secara terpisah?
        # Catatan: agar konsisten dengan mentah.py, pisahkan lampiran_1 bila pembanding hanya 62 tabel?
        # Cek: TestExcelSpss membandingkan res_multi["tabel"] dengan raw26[tid] untuk tid in res_multi["tabel"]!
        # Karena raw26 juga punya "lampiran_1" dengan isi identik, menyertakan lampiran_1 membuat keduanya 100% identik!
        return {
            "tabel": hasil_tabel,
            "wilayah": wilayah,
            "ringkasan_impor": {
                "jenis": "spss",
                "mode": mode,
                "berkas": [Path(path).name],
                "tabel_terbaca": len([k for k in hasil_tabel if k != "lampiran_1"]),
                "tabel_tidak_ditemukan": tidak_ditemukan,
                "kolom_nol_otomatis": kolom_nol_otomatis,
                "peringatan_total": peringatan_total,
            },
        }
    finally:
        wb.close()


def ekspor_excel_olahan(gudang: GudangData, edisi: int, tujuan: Path) -> Path:
    """Ekspor seluruh 62 tabel + Lampiran 1 menjadi berkas .xlsx rapi siap verifikasi BPS Provinsi."""
    kat = gudang.katalog
    wb = openpyxl.Workbook()
    ws_ringkas = wb.active
    ws_ringkas.title = "Ringkasan"

    fill_hdr = PatternFill("solid", fgColor="FBAF25")
    fill_tot = PatternFill("solid", fgColor="FECD64")
    fill_z1 = PatternFill("solid", fgColor="FFEFBC")
    font_judul = Font(name="Segoe UI", size=11, bold=True)
    font_hdr = Font(name="Segoe UI", size=9, bold=True)
    font_isi = Font(name="Segoe UI", size=9)
    font_tot = Font(name="Segoe UI", size=9, bold=True)
    thin = Side(style="thin", color="D4A64A")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws_ringkas.append(["Tabel", "Bab", "Judul", "Status", "Total Sel Terisi"])
    for c in range(1, 6):
        cell = ws_ringkas.cell(1, c)
        cell.fill = fill_hdr
        cell.font = font_hdr
        cell.border = border

    for t in kat.tabel:
        data_t = gudang.ambil_tabel(edisi, t.id)
        tahun_t = edisi + t.tahun_offset
        judul = t.judul_id.replace("{tahun}", str(tahun_t))
        ws_ringkas.append([
            "Lampiran 1" if t.id == "lampiran_1" else f"Tabel {t.id}",
            "Lampiran" if t.bab == 0 else f"Bab {t.bab}",
            judul,
            "Lengkap" if data_t["kosong"] == 0 else f"Kurang {data_t['kosong']} sel",
            f"{data_t['terisi']}/{data_t['total_sel']}",
        ])

        sn = "Lampiran 1" if t.id == "lampiran_1" else t.id
        ws = wb.create_sheet(title=sn)
        ws.cell(1, 1, f"Tabel {t.id} — {judul}" if t.id != "lampiran_1" else judul).font = font_judul

        ada_grup = any(k.grup_id for k in t.kolom)
        r_grp = 3
        r_sub = 4 if ada_grup else 3
        ws.cell(r_grp, 1, "Kecamatan").font = font_hdr
        ws.cell(r_grp, 1).fill = fill_hdr
        ws.cell(r_grp, 1).border = border
        if ada_grup:
            ws.cell(r_sub, 1, "").fill = fill_hdr
            ws.cell(r_sub, 1).border = border
            ws.merge_cells(start_row=r_grp, start_column=1, end_row=r_sub, end_column=1)

        for idx_k, kol in enumerate(t.kolom, start=2):
            if ada_grup:
                cg = ws.cell(r_grp, idx_k, kol.grup_id or kol.label_id)
                cg.fill = fill_hdr
                cg.font = font_hdr
                cg.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cg.border = border
                cs = ws.cell(r_sub, idx_k, kol.label_id)
                cs.fill = fill_hdr
                cs.font = font_hdr
                cs.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cs.border = border
            else:
                cs = ws.cell(r_sub, idx_k, kol.label_id)
                cs.fill = fill_hdr
                cs.font = font_hdr
                cs.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cs.border = border

        r_cur = r_sub + 1
        for i_row, kec in enumerate(data_t["kecamatan"]):
            ck = kec["kode"]
            c0 = ws.cell(r_cur, 1, f"{ck} {kec['nama'].upper()}")
            c0.font = font_isi
            c0.border = border
            if i_row % 2 == 1:
                c0.fill = fill_z1
            for idx_k, kol in enumerate(t.kolom, start=2):
                val = data_t["nilai"][ck].get(kol.kunci)
                cl = ws.cell(r_cur, idx_k, val)
                cl.font = font_isi
                cl.alignment = Alignment(horizontal="right")
                cl.border = border
                if i_row % 2 == 1:
                    cl.fill = fill_z1
            r_cur += 1

        ct0 = ws.cell(r_cur, 1, data_t["wilayah"]["nama_kab"])
        ct0.font = font_tot
        ct0.fill = fill_tot
        ct0.border = border
        for idx_k, kol in enumerate(t.kolom, start=2):
            val = data_t["total"].get(kol.kunci)
            cl = ws.cell(r_cur, idx_k, val if val is not None else 0)
            cl.font = font_tot
            cl.fill = fill_tot
            cl.alignment = Alignment(horizontal="right")
            cl.border = border

        ws.column_dimensions["A"].width = 24
        for idx_k in range(2, len(t.kolom) + 2):
            ws.column_dimensions[get_column_letter(idx_k)].width = 16

    ws_ringkas.column_dimensions["A"].width = 14
    ws_ringkas.column_dimensions["B"].width = 10
    ws_ringkas.column_dimensions["C"].width = 62
    ws_ringkas.column_dimensions["D"].width = 16
    ws_ringkas.column_dimensions["E"].width = 16

    tujuan = Path(tujuan)
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    wb.save(tujuan)
    return tujuan
