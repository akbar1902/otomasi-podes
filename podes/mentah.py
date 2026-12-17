"""Pembaca & pengolah data mikro mentah Podes (.xlsx part-1/part-2, gabungan, maupun .dbf)."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

import openpyxl

from .katalog import Katalog, muat_katalog
from .lokasi import TEMPLATE_BAWAAN


class GalatMentah(Exception):
    """Kesalahan pembacaan atau pengenalan berkas data mentah Podes."""


def baca_dbf(path: Path) -> tuple[list[str], list[dict[str, object]]]:
    """Pembaca berkas dBASE III/IV murni Python (tanpa pustaka luar)."""
    with open(path, "rb") as f:
        header = f.read(32)
        if len(header) < 32:
            raise GalatMentah(f"Berkas DBF rusak atau kosong: {path.name}")
        num_records = struct.unpack("<I", header[4:8])[0]
        header_len = struct.unpack("<H", header[8:10])[0]
        record_len = struct.unpack("<H", header[10:12])[0]
        fields: list[tuple[str, str, int]] = []
        while f.tell() < header_len - 1:
            desc = f.read(32)
            if not desc or desc[0] == 0x0D:
                break
            name = desc[:11].split(b"\x00")[0].decode("latin1").strip().lower()
            ftype = chr(desc[11])
            flen = desc[16]
            fields.append((name, ftype, flen))
        f.seek(header_len)
        rows: list[dict[str, object]] = []
        for _ in range(num_records):
            rec = f.read(record_len)
            if len(rec) < record_len:
                break
            if rec[0:1] == b"*":  # record terhapus
                continue
            pos = 1
            row: dict[str, object] = {}
            for name, ftype, flen in fields:
                raw = rec[pos : pos + flen]
                pos += flen
                txt = raw.decode("cp1252", errors="replace").strip()
                if txt == "":
                    row[name] = None
                elif ftype in ("N", "F"):
                    try:
                        fv = float(txt)
                        row[name] = int(round(fv)) if abs(fv - round(fv)) < 1e-9 else fv
                    except ValueError:
                        row[name] = txt
                elif ftype == "L":
                    row[name] = txt.upper() in ("T", "Y", "1")
                else:
                    row[name] = txt
            rows.append(row)
    return [f[0] for f in fields], rows


def _norm_iddesa(val: object) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if s.endswith(".0"):
        s = s[:-2]
    digits = re.sub(r"\D", "", s)
    return digits


def _norm_kode_kec(row: dict[str, object], iddesa: str) -> str:
    if len(iddesa) >= 7:
        return iddesa[4:7]
    r103 = row.get("r103")
    if r103 is not None and str(r103).strip():
        d = re.sub(r"\D", "", str(r103).split(".")[0])
        if d:
            return d.zfill(3)
    return ""


def _norm_kode_kab(row: dict[str, object], iddesa: str) -> str:
    if len(iddesa) >= 4:
        return iddesa[:4]
    r101, r102 = row.get("r101"), row.get("r102")
    if r101 is not None and r102 is not None:
        d1 = re.sub(r"\D", "", str(r101).split(".")[0]).zfill(2)
        d2 = re.sub(r"\D", "", str(r102).split(".")[0]).zfill(2)
        return d1 + d2
    return ""


def _judul_kec(nama: str) -> str:
    s = " ".join(str(nama or "").strip().split())
    return s.title() if s else ""


def _baca_excel_mentah(path: Path) -> list[dict[str, object]]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        bagian: list[list[dict[str, object]]] = []
        for sname in wb.sheetnames:
            if "infra" in sname.lower():
                continue
            ws = wb[sname]
            it = ws.iter_rows(values_only=True)
            hdr_row = next(it, None)
            if not hdr_row:
                continue
            hdr = [str(v).strip().lower() if v is not None else "" for v in hdr_row]
            if not any(k in hdr for k in ("iddesa", "kodedesa", "r301")):
                continue
            recs = []
            for r in it:
                d = {hdr[i]: r[i] for i in range(min(len(hdr), len(r))) if hdr[i]}
                if _norm_iddesa(d.get("iddesa") or d.get("kodedesa")):
                    recs.append(d)
            if recs:
                bagian.append(recs)
        if not bagian:
            raise GalatMentah(f"Tidak ditemukan lembar data desa (IDDESA/R301) di {path.name}.")
        return _gabung_per_iddesa(bagian)
    finally:
        wb.close()


def _gabung_per_iddesa(daftar_tabel: list[list[dict[str, object]]]) -> list[dict[str, object]]:
    """Gabungkan beberapa bagian (part-1, part-2) berdasarkan IDDESA 10 digit."""
    gabung: dict[str, dict[str, object]] = {}
    urutan: list[str] = []
    for recs in daftar_tabel:
        for r in recs:
            did = _norm_iddesa(r.get("iddesa") or r.get("kodedesa"))
            if not did:
                continue
            if did not in gabung:
                gabung[did] = {"iddesa": did}
                urutan.append(did)
            tujuan = gabung[did]
            for k, v in r.items():
                if k not in tujuan or (tujuan[k] is None and v is not None):
                    tujuan[k] = v
    return [gabung[did] for did in urutan]


def deteksi_mentah(berkas: list[Path]) -> bool:
    """Deteksi cepat apakah daftar berkas merupakan data mikro mentah Podes (.dbf / .xlsx)."""
    if not berkas:
        return False
    for p in berkas:
        suf = p.suffix.lower()
        if suf == ".dbf":
            return True
        if suf in (".xlsx", ".xlsm"):
            try:
                wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
                try:
                    for sn in wb.sheetnames:
                        if "infra" in sn.lower():
                            continue
                        row1 = next(wb[sn].iter_rows(min_row=1, max_row=1, values_only=True), None)
                        if row1:
                            cols = {str(v).strip().lower() for v in row1 if v is not None}
                            if ("iddesa" in cols or "kodedesa" in cols) and ("r301" in cols or "r704ak2" in cols or "r702ak2" in cols):
                                return True
                finally:
                    wb.close()
            except Exception:
                continue
    return False


def _muat_skema() -> dict:
    p = TEMPLATE_BAWAAN / "skema_mentah.json"
    return json.loads(p.read_text(encoding="utf-8"))["skema"]


def _deteksi_nama_skema(baris: list[dict[str, object]], skema_semua: dict) -> str:
    kolom_ada: set[str] = set()
    for r in baris[:5]:
        kolom_ada.update(k.lower() for k in r.keys())
    terbaik, skor_max = "", -1
    for nama, cfg in skema_semua.items():
        penanda = [p.lower() for p in cfg.get("penanda", [])]
        skor = sum(1 for p in penanda if p in kolom_ada)
        if skor > skor_max:
            terbaik, skor_max = nama, skor
    if skor_max <= 0:
        raise GalatMentah(
            "Skema variabel kuesioner data mentah tidak dikenali (kolom penanda 2025/2026 tidak ditemukan). "
            "Gunakan Excel hasil olahan SPSS atau perbarui template/skema_mentah.json."
        )
    return terbaik


def _num(val: object) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if s == "":
        return None
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def _cocok_eq(val: object, target: object) -> bool:
    if val is None:
        return False
    if isinstance(target, str):
        return str(val).strip().upper() == target.strip().upper()
    nv = _num(val)
    nt = _num(target)
    if nv is None or nt is None:
        return False
    return abs(nv - nt) < 1e-6


def _eval_rule(row: dict[str, object], rule: dict) -> bool:
    op = rule["op"]
    if op == "eq":
        return _cocok_eq(row.get(rule["var"]), rule["val"])
    if op == "in":
        v = row.get(rule["var"])
        return any(_cocok_eq(v, t) for t in rule["vals"])
    if op == "any_gt0":
        for vr in rule["vars"]:
            nv = _num(row.get(vr))
            if nv is not None and nv > 0:
                return True
        return False
    if op == "all_eq":
        for vr in rule["vars"]:
            if not _cocok_eq(row.get(vr), rule["val"]):
                return False
        return True
    if op == "all_zero":
        # Seperti SPSS: seluruh variabel harus bernilai 0 (tidak kosong semua)
        ada = False
        for vr in rule["vars"]:
            nv = _num(row.get(vr))
            if nv is None:
                return False
            ada = True
            if abs(nv) > 1e-6:
                return False
        return ada
    if op == "range":
        nv = _num(row.get(rule["var"]))
        if nv is None:
            return False
        return float(rule["lo"]) <= nv <= float(rule["hi"])
    if op == "char_in":
        v = row.get(rule["var"])
        if v is None:
            return False
        return str(rule["char"]).upper() in str(v).upper()
    if op == "or":
        return any(_eval_rule(row, sub) for sub in rule["rules"])
    if op == "and":
        return all(_eval_rule(row, sub) for sub in rule["rules"])
    raise ValueError(f"Operator aturan tidak dikenal: {op}")


def _hitung_aturan_kelompok(rows: list[dict[str, object]], rule: dict) -> int:
    if rule["op"] == "sum":
        total = 0.0
        for r in rows:
            for vr in rule["vars"]:
                nv = _num(r.get(vr))
                if nv is not None:
                    total += nv
        return int(round(total))
    return sum(1 for r in rows if _eval_rule(r, rule))


def olah_mentah_baris(
    baris_semua: list[dict[str, object]],
    kode_kab: str = "1902",
    katalog: Katalog | None = None,
) -> dict:
    """Agregasi daftar record desa mentah menjadi 62 tabel + Lampiran 1 + indikator infografis."""
    kat = katalog or muat_katalog()
    skema_semua = _muat_skema()

    # Normalisasi nama kolom lowercase dan saring baris kosong
    bersih: list[dict[str, object]] = []
    for r in baris_semua:
        low = {str(k).strip().lower(): v for k, v in r.items() if k is not None}
        did = _norm_iddesa(low.get("iddesa") or low.get("kodedesa"))
        if not did:
            continue
        low["iddesa"] = did
        low["_kode_kab"] = _norm_kode_kab(low, did)
        low["_kode_kec"] = _norm_kode_kec(low, did)
        bersih.append(low)

    if not bersih:
        raise GalatMentah("Tidak ada baris desa yang valid pada berkas data mentah.")

    # Filter kode_kab (jika file berisi banyak kabupaten, saring sesuai kode_kab;
    # bila kode_kab tidak ditemukan dan file hanya punya 1 kabupaten, gunakan kabupaten tunggal tersebut)
    kab_tersedia = sorted({r["_kode_kab"] for r in bersih if r["_kode_kab"]})
    target_kab = str(kode_kab).strip()
    if target_kab in kab_tersedia:
        terpilih = [r for r in bersih if r["_kode_kab"] == target_kab]
    elif len(kab_tersedia) == 1:
        target_kab = kab_tersedia[0]
        terpilih = bersih
    else:
        raise GalatMentah(
            f"Kode kabupaten '{target_kab}' tidak ditemukan di data mentah (kode tersedia: {', '.join(kab_tersedia[:10])})."
        )

    nama_skema = _deteksi_nama_skema(terpilih, skema_semua)
    cfg = skema_semua[nama_skema]

    # Kelompokkan per kecamatan berurut sesuai kode kecamatan 3 digit
    per_kec: dict[str, list[dict[str, object]]] = {}
    nama_kec_map: dict[str, str] = {}
    pakai_bawaan_kec = target_kab == str(kat.wilayah_bawaan.get("kode_kab", "")).strip()
    bawaan_nama = {k["kode"]: k["nama"] for k in kat.wilayah_bawaan["kecamatan"]} if pakai_bawaan_kec else {}
    for r in terpilih:
        ck = r["_kode_kec"]
        if not ck:
            continue
        per_kec.setdefault(ck, []).append(r)
        if ck not in nama_kec_map:
            nama_kec_map[ck] = bawaan_nama.get(ck) or _judul_kec(str(r.get("nama_kec") or ck))

    daftar_kec = [{"kode": ck, "nama": nama_kec_map[ck]} for ck in sorted(per_kec.keys())]
    wilayah = dict(kat.wilayah_bawaan)
    wilayah["kode_kab"] = target_kab
    wilayah["kecamatan"] = daftar_kec

    # Hitung 62 tabel utama
    hasil_tabel: dict[str, dict[str, dict[str, int]]] = {}
    aturan_tabel = cfg["tabel"]
    for t in kat.tabel_utama():
        aturan_t = aturan_tabel.get(t.id, {})
        baris_t: dict[str, dict[str, int]] = {}
        for kec in daftar_kec:
            ck = kec["kode"]
            rows_k = per_kec[ck]
            if t.khusus_desa:
                # Kecualikan kelurahan (r301 == 2) pada tabel khusus desa (Bab 6)
                rows_k = [r for r in rows_k if _num(r.get("r301")) != 2]
            baris_t[ck] = {
                kol_kunci: _hitung_aturan_kelompok(rows_k, rule)
                for kol_kunci, rule in aturan_t.items()
            }
        hasil_tabel[t.id] = baris_t

    # Hitung Lampiran 1 (Realisasi Cakupan)
    hasil_tabel["lampiran_1"] = {
        kec["kode"]: {"berhasil": len(per_kec[kec["kode"]]), "tidak_berhasil": 0}
        for kec in daftar_kec
    }

    # Hitung indikator khusus Infografis dari data mentah (tingkat kabupaten)
    infografis_khusus = {
        kunci: _hitung_aturan_kelompok(terpilih, rule)
        for kunci, rule in cfg.get("infografis_khusus", {}).items()
    }
    infografis_khusus["total_desa"] = len(terpilih)

    return {
        "skema": nama_skema,
        "wilayah": wilayah,
        "tabel": hasil_tabel,
        "infografis_mentah": infografis_khusus,
        "ringkasan_impor": {
            "jenis": "mentah",
            "skema": nama_skema,
            "kode_kab": target_kab,
            "jumlah_desa": len(terpilih),
            "jumlah_kecamatan": len(daftar_kec),
            "tabel_terbaca": len(kat.tabel_utama()),
        },
    }


def olah_mentah(
    berkas: list[Path],
    kode_kab: str = "1902",
    katalog: Katalog | None = None,
) -> dict:
    """Baca satu atau banyak berkas mentah (.xlsx / .dbf), gabungkan per IDDESA, lalu olah."""
    if not berkas:
        raise GalatMentah("Belum ada berkas data mentah yang diunggah.")
    bagian: list[list[dict[str, object]]] = []
    nama_berkas: list[str] = []
    for p in berkas:
        path = Path(p)
        nama_berkas.append(path.name)
        suf = path.suffix.lower()
        if suf == ".dbf":
            if "infra" in path.name.lower():
                continue
            fields, rows = baca_dbf(path)
            if any(k in fields for k in ("iddesa", "kodedesa")):
                bagian.append(rows)
        elif suf in (".xlsx", ".xlsm"):
            bagian.append(_baca_excel_mentah(path))
        else:
            raise GalatMentah(f"Format berkas mentah tidak didukung: {path.name}")
    if not bagian:
        raise GalatMentah("Tidak ada data desa (part-1/part-2) yang valid untuk diolah.")
    gabungan = _gabung_per_iddesa(bagian)
    # Pastikan variabel inti dari part-1 DAN part-2 sama-sama tersedia agar tabel tidak diam-diam terisi nol
    kol_terbaca: set[str] = set()
    for r in gabungan[:5]:
        kol_terbaca.update(k.lower() for k in r.keys())
    ada_part1 = any(v in kol_terbaca for v in ("r301", "r303a", "r501a1", "r503"))
    ada_part2 = any(v in kol_terbaca for v in ("r901a", "r801a", "r1008a", "r906a", "r1401ak2", "r1201ak2"))
    if not (ada_part1 and ada_part2):
        kurang = "part-2" if ada_part1 else "part-1"
        raise GalatMentah(
            f"Berkas data mentah belum lengkap (bagian {kurang} tidak ditemukan). "
            "Harap unggah berkas gabungan atau pilih pasangan part-1 dan part-2 sekaligus."
        )
    hasil = olah_mentah_baris(gabungan, kode_kab=kode_kab, katalog=katalog)
    hasil["ringkasan_impor"]["berkas"] = nama_berkas
    return hasil
