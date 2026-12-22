"""Paket inti & Flask Blueprint API untuk Otomasi Podes (BPS Kabupaten Belitung)."""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

from flask import Blueprint, Response, jsonify, request, send_file

EDISI_BAWAAN = 2026

from . import lokasi
from .data import GudangData
from .dekorasi import TEMA_DEKORASI_MAP, render_pratinjau_halaman_tema
from .desain import SLOT_HALAMAN, GalatDesain, SimpananDesain
from .excel_spss import baca_excel_spss, ekspor_excel_olahan
from .idml import susun_idml
from .indesign import ekspor_indesign, indesign_tersedia
from .infografis import SimpananInfografis
from .katalog import muat_katalog
from .mentah import GalatMentah, deteksi_mentah, olah_mentah
from .naskah import GalatNaskah, SimpananNaskah
from .pdf_buku import pratinjau_bagian_png, render_halaman_png, susun_pdf
from .ringkasan import SimpananRingkasan
from .warna import LABEL_PERAN, PALET_BAWAAN, PERAN, PRESET_WARNA, SimpananWarna, norm_hex, turunkan

bp = Blueprint("podes", __name__, url_prefix="/podes", static_folder=str(lokasi.STATIC), static_url_path="/static")

_CACHE_PNG: dict[tuple[str, float, int, int], bytes] = {}


def _dir_ruang() -> Path:
    return lokasi.ruang()


def gudang() -> GudangData:
    return GudangData(_dir_ruang(), muat_katalog())


def penyimpan_desain() -> SimpananDesain:
    return SimpananDesain(_dir_ruang())


def penyimpan_warna() -> SimpananWarna:
    return SimpananWarna(_dir_ruang())


def penyimpan_ringkasan(g: GudangData | None = None) -> SimpananRingkasan:
    gd = g or gudang()
    return SimpananRingkasan(_dir_ruang(), gd)


def penyimpan_infografis(g: GudangData | None = None) -> SimpananInfografis:
    gd = g or gudang()
    return SimpananInfografis(_dir_ruang(), gd)


def penyimpan_naskah(g: GudangData | None = None) -> SimpananNaskah:
    gd = g or gudang()
    return SimpananNaskah(_dir_ruang(), gd.katalog)


def _edisi_req(g: GudangData) -> int:
    raw = request.args.get("edisi")
    if raw and str(raw).isdigit():
        return int(raw)
    return g.edisi_aktif()


def _parse_int_opt(nilai: object, bawaan: int, nama: str) -> int:
    if nilai is None or nilai == "":
        return bawaan
    try:
        return int(nilai)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Parameter '{nama}' harus berupa angka bulat.") from exc


def _slug_wil(wil: dict) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", wil.get("nama_kab", "Belitung")).strip("_") or "Belitung"


def _meta_hasil_path(edisi: int) -> Path:
    return lokasi.folder_hasil(edisi) / "_riwayat_susun.json"


def _baca_meta_hasil(edisi: int) -> dict:
    p = _meta_hasil_path(edisi)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _simpan_meta_hasil(edisi: int, data: dict) -> None:
    p = _meta_hasil_path(edisi)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def _ringkas_hasil(edisi: int, wil: dict) -> dict:
    fh = lokasi.folder_hasil(edisi)
    slug = _slug_wil(wil)
    p_pdf = fh / f"Statistik_Potensi_Desa_{slug}_{edisi}.pdf"
    p_idml_dir = fh / f"InDesign_{slug}_{edisi}"
    p_idml = p_idml_dir / f"Statistik_Potensi_Desa_{slug}_{edisi}.idml"
    p_zip = p_idml_dir / f"Paket_InDesign_Podes_{slug}_{edisi}.zip"
    p_ind_pdf = fh / f"Statistik_Potensi_Desa_{slug}_{edisi}_InDesign.pdf"
    p_ind_indd = p_idml_dir / f"Statistik_Potensi_Desa_{slug}_{edisi}.indd"

    meta = _baca_meta_hasil(edisi)
    return {
        "folder": str(fh),
        "pdf": {
            "ada": p_pdf.exists(),
            "nama": p_pdf.name,
            "ukuran_kb": round(p_pdf.stat().st_size / 1024, 1) if p_pdf.exists() else 0,
            "jumlah_halaman": meta.get("jumlah_halaman", 0),
            "romawi_akhir": meta.get("romawi_akhir", ""),
            "arab_akhir": meta.get("arab_akhir", 0),
            "peta_halaman": meta.get("peta_halaman", []),
            "sel_kosong": meta.get("sel_kosong", 0),
            "waktu": p_pdf.stat().st_mtime if p_pdf.exists() else 0,
        },
        "idml": {
            "ada": p_idml.exists(),
            "nama": p_idml.name,
            "zip_ada": p_zip.exists(),
            "zip_nama": p_zip.name,
            "zip_kb": round(p_zip.stat().st_size / 1024, 1) if p_zip.exists() else 0,
            "tabel_terisi": meta.get("tabel_terisi", 0),
            "peringatan": meta.get("peringatan_idml", []),
            "waktu": p_idml.stat().st_mtime if p_idml.exists() else 0,
        },
        "indesign": {
            "tersedia": indesign_tersedia(),
            "pdf_ada": p_ind_pdf.exists(),
            "pdf_nama": p_ind_pdf.name,
            "indd_ada": p_ind_indd.exists(),
            "pesan": meta.get("pesan_indesign", ""),
        },
    }


def _semai_latihan_jika_kosong() -> None:
    """Isi ruang latihan dengan angka publik 2025 Belitung saat pertama kali diaktifkan."""
    dir_lat = lokasi.ruang(latihan=True)
    if (dir_lat / "isian.json").exists():
        return
    p_baw = lokasi.TEMPLATE_BAWAAN / "desain_bawaan.json"
    if not p_baw.exists():
        return
    try:
        acuan = json.loads(p_baw.read_text(encoding="utf-8")).get("acuan_2025", {})
        if acuan:
            g_lat = GudangData(dir_lat, muat_katalog())
            g_lat.simpan_banyak(
                EDISI_BAWAAN,
                acuan,
                sumber="latihan",
                info_impor={"jenis": "latihan", "catatan": "Data contoh publik Podes Belitung untuk latihan"},
            )
    except Exception:
        pass


# ------------------------------------------------------------------ HALAMAN UTAMA SPA
@bp.get("/")
def beranda():
    idx = lokasi.STATIC / "index.html"
    if not idx.exists():
        return Response("<h1>Otomasi Podes</h1>", mimetype="text/html")
    versi = str(int(idx.stat().st_mtime))
    html = idx.read_text(encoding="utf-8").replace("__V__", versi)
    return Response(html, mimetype="text/html; charset=utf-8")


# ------------------------------------------------------------------ KEADAAN, EDISI, LATIHAN
@bp.get("/api/keadaan")
def api_keadaan():
    g = gudang()
    edisi = _edisi_req(g)
    wil = g.wilayah(edisi)
    sw = penyimpan_warna()
    sd = penyimpan_desain()
    return jsonify(
        edisi=edisi,
        daftar_edisi=g.daftar_edisi(),
        latihan=lokasi.latihan_aktif(),
        wilayah=wil,
        progres=g.ringkasan_progres(edisi),
        indesign=indesign_tersedia(),
        hasil=_ringkas_hasil(edisi, wil),
        warna=sw.baca(),
        desain=sd.baca(edisi),
    )


@bp.post("/api/edisi")
def api_edisi():
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        ed = g.atur_edisi(int(body.get("edisi", EDISI_BAWAAN)))
    except Exception as exc:
        return jsonify(galat=str(exc)), 400
    wil = g.wilayah(ed)
    return jsonify(ok=True, edisi=ed, daftar_edisi=g.daftar_edisi(), progres=g.ringkasan_progres(ed), hasil=_ringkas_hasil(ed, wil))


@bp.post("/api/latihan")
def api_latihan():
    body = request.get_json(silent=True) or {}
    if body.get("reset"):
        dir_lat = lokasi.DATA / "latihan"
        has_lat = lokasi.HASIL / "Latihan"
        if dir_lat.exists():
            shutil.rmtree(dir_lat, ignore_errors=True)
        if has_lat.exists():
            shutil.rmtree(has_lat, ignore_errors=True)
        if lokasi.latihan_aktif() or body.get("aktif"):
            lokasi.atur_latihan(True)
            _semai_latihan_jika_kosong()
    if "aktif" in body:
        aktif = lokasi.atur_latihan(bool(body["aktif"]))
        if aktif:
            _semai_latihan_jika_kosong()
    g = gudang()
    ed = g.edisi_aktif()
    wil = g.wilayah(ed)
    return jsonify(
        ok=True,
        latihan=lokasi.latihan_aktif(),
        edisi=ed,
        progres=g.ringkasan_progres(ed),
        hasil=_ringkas_hasil(ed, wil),
    )


# ------------------------------------------------------------------ KATALOG & TABEL DATA
@bp.get("/api/katalog")
def api_katalog():
    sn = penyimpan_naskah()
    kat = sn.katalog_efektif()
    t_ovr = sn.daftar_override_tabel_id()
    return jsonify(
        wilayah_bawaan=kat.wilayah_bawaan,
        bab=[
            {**asdict(b), "disunting": sn.ambil_bab_info(b.nomor)["disunting"]}
            for b in kat.bab
        ],
        tabel=[
            {
                "id": t.id,
                "bab": t.bab,
                "judul_id": t.judul_id,
                "judul_en": t.judul_en,
                "baris_total": t.baris_total,
                "catatan_id": t.catatan_id,
                "catatan_en": t.catatan_en,
                "khusus_desa": t.khusus_desa,
                "tahun_offset": t.tahun_offset,
                "disunting": t.id in t_ovr,
                "kolom": [asdict(k) for k in t.kolom],
                "panel": [asdict(p) for p in t.panel],
            }
            for t in kat.tabel
        ],
    )


@bp.get("/api/tabel/<tabel_id>")
def api_ambil_tabel(tabel_id: str):
    g = gudang()
    sn = penyimpan_naskah(g)
    edisi = _edisi_req(g)
    if tabel_id not in g.katalog.tabel_per_id:
        return jsonify(galat=f"Tabel '{tabel_id}' tidak ditemukan."), 404
    t = sn.tabel_efektif(g.katalog.tabel_per_id[tabel_id])
    data = g.ambil_tabel(edisi, tabel_id)
    data["meta"] = {
        "id": t.id,
        "bab": t.bab,
        "judul_id": t.judul_id,
        "judul_en": t.judul_en,
        "catatan_id": t.catatan_id,
        "catatan_en": t.catatan_en,
        "khusus_desa": t.khusus_desa,
        "tahun_offset": t.tahun_offset,
        "disunting_teks": tabel_id in sn.daftar_override_tabel_id(),
        "kolom": [asdict(k) for k in t.kolom],
        "panel": [asdict(p) for p in t.panel],
    }
    return jsonify(data)


@bp.post("/api/tabel/<tabel_id>")
def api_simpan_tabel(tabel_id: str):
    g = gudang()
    body = request.get_json(silent=True) or {}
    edisi = int(body.get("edisi") or _edisi_req(g))
    baris = body.get("baris")
    if not isinstance(baris, dict):
        return jsonify(galat="Format data baris tidak valid."), 400
    try:
        hasil = g.simpan_tabel(edisi, tabel_id, baris, sumber="manual")
    except (KeyError, ValueError) as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, tabel=hasil, progres=g.ringkasan_progres(edisi))


# ------------------------------------------------------------------ UNGGAH DATA (MENTAH / SPSS) & EKSPOR EXCEL
@bp.post("/api/unggah-data")
def api_unggah_data():
    g = gudang()
    edisi = int(request.form.get("edisi") or _edisi_req(g))
    files = request.files.getlist("files") or request.files.getlist("file")
    files = [f for f in files if f and f.filename]
    if not files:
        return jsonify(galat="Pilih berkas Excel (.xlsx) atau DBF (.dbf) terlebih dahulu."), 400

    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        saved: list[Path] = []
        for idx, f in enumerate(files):
            nama = Path(f.filename).name
            ext = Path(nama).suffix.lower()
            if ext not in (".xlsx", ".xlsm", ".dbf"):
                return jsonify(galat=f"Format berkas '{nama}' tidak didukung. Gunakan .xlsx atau .dbf."), 400
            p = td / nama
            if p.exists():
                p = td / f"{idx}_{nama}"
            f.save(str(p))
            saved.append(p)

        kode_kab = request.form.get("kode_kab") or g.wilayah(edisi).get("kode_kab") or "1902"

        if deteksi_mentah(saved):
            try:
                res = olah_mentah(saved, kode_kab=kode_kab)
            except GalatMentah as exc:
                return jsonify(galat=str(exc)), 400
            ringkasan_impor = dict(res["ringkasan_impor"])
            ringkasan_impor.setdefault("format", "dbf" if any(p.suffix.lower() == ".dbf" for p in saved) else "xlsx")
            g.simpan_banyak(edisi, res["tabel"], sumber="mentah", info_impor=ringkasan_impor, wilayah=res["wilayah"])
            si = penyimpan_infografis(g)
            si.simpan_dari_mentah(edisi, res["infografis_mentah"])
            return jsonify(
                ok=True,
                jenis="mentah",
                edisi=edisi,
                ringkasan_impor=ringkasan_impor,
                progres=g.ringkasan_progres(edisi),
            )

        # Selain data mentah -> parsing Excel hasil olahan SPSS
        xl_files = [p for p in saved if p.suffix.lower() in (".xlsx", ".xlsm")]
        if not xl_files:
            return jsonify(galat="Berkas DBF yang diunggah tidak terbaca sebagai data mikro Podes."), 400
        try:
            res = baca_excel_spss(xl_files[0], katalog=g.katalog)
        except Exception as exc:
            return jsonify(galat=f"Gagal membaca Excel SPSS: {exc}"), 400

        ringkasan_impor = dict(res["ringkasan_impor"])
        g.simpan_banyak(edisi, res["tabel"], sumber="spss", info_impor=ringkasan_impor)
        # Bersihkan cache infografis mentah edisi ini agar angka infografis mengikuti data SPSS terbaru
        si = penyimpan_infografis(g)
        si.hapus_mentah(edisi)
        return jsonify(
            ok=True,
            jenis="spss",
            edisi=edisi,
            ringkasan_impor=ringkasan_impor,
            progres=g.ringkasan_progres(edisi),
        )


@bp.get("/api/ekspor-excel")
def api_ekspor_excel():
    g = gudang()
    edisi = _edisi_req(g)
    wil = g.wilayah(edisi)
    slug = _slug_wil(wil)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / f"Output_Olah_Podes_{slug}_{edisi}.xlsx"
        ekspor_excel_olahan(g, edisi, out)
        raw = out.read_bytes()
    return send_file(
        io.BytesIO(raw),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"Output_Olah_Podes_{slug}_{edisi}.xlsx",
    )


# ------------------------------------------------------------------ INFOGRAFIS & RINGKASAN EKSEKUTIF
@bp.get("/api/infografis")
def api_infografis():
    g = gudang()
    edisi = _edisi_req(g)
    return jsonify(penyimpan_infografis(g).ambil(edisi))


@bp.get("/api/ringkasan")
def api_ambil_ringkasan():
    g = gudang()
    edisi = _edisi_req(g)
    return jsonify(penyimpan_ringkasan(g).ambil(edisi))


@bp.post("/api/ringkasan")
def api_simpan_ringkasan():
    g = gudang()
    body = request.get_json(silent=True) or {}
    edisi = int(body.get("edisi") or _edisi_req(g))
    res = penyimpan_ringkasan(g).simpan(
        edisi,
        str(body.get("id", "")),
        str(body.get("en", "")),
        periode_id=body.get("periode_id"),
        periode_en=body.get("periode_en"),
    )
    return jsonify(ok=True, ringkasan=res)


@bp.post("/api/ringkasan/kembalikan")
def api_kembalikan_ringkasan():
    g = gudang()
    body = request.get_json(silent=True) or {}
    edisi = int(body.get("edisi") or _edisi_req(g))
    res = penyimpan_ringkasan(g).kembalikan(edisi)
    return jsonify(ok=True, ringkasan=res)


# ------------------------------------------------------------------ DESAIN & ASET
@bp.get("/api/desain")
def api_ambil_desain():
    g = gudang()
    edisi = _edisi_req(g)
    sd = penyimpan_desain()
    data = sd.baca(edisi)
    data["daftar_slot"] = [{"kode": k, "label": lbl} for k, lbl in SLOT_HALAMAN]
    return jsonify(data)


@bp.post("/api/desain/slot/<slot>")
def api_simpan_slot(slot: str):
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(galat="Tidak ada berkas yang diunggah."), 400
    g = gudang()
    try:
        edisi = _parse_int_opt(request.form.get("edisi"), _edisi_req(g), "edisi")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    sd = penyimpan_desain()
    try:
        info = sd.simpan_slot(slot, f.filename, f.read())
    except GalatDesain as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, slot=info, desain=sd.baca(edisi))


@bp.delete("/api/desain/slot/<slot>")
def api_hapus_slot(slot: str):
    g = gudang()
    edisi = _edisi_req(g)
    sd = penyimpan_desain()
    try:
        sd.hapus_slot(slot)
    except GalatDesain as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, desain=sd.baca(edisi))


@bp.post("/api/desain/halaman-banyak")
def api_simpan_banyak_halaman():
    files = request.files.getlist("files") or request.files.getlist("file")
    berkas = [(f.filename, f.read()) for f in files if f and f.filename]
    g = gudang()
    try:
        edisi = _parse_int_opt(request.form.get("edisi"), _edisi_req(g), "edisi")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    sd = penyimpan_desain()
    try:
        res = sd.simpan_banyak_halaman(berkas)
    except GalatDesain as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, terpasang=res["terpasang"], desain=sd.baca(edisi))


@bp.post("/api/desain/tukar")
def api_tukar_slot():
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        edisi = _parse_int_opt(body.get("edisi"), _edisi_req(g), "edisi")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    sd = penyimpan_desain()
    try:
        sd.tukar_slot(str(body.get("slot_a", "")), str(body.get("slot_b", "")))
    except GalatDesain as exc:
        return jsonify(galat=str(exc)), 400
    except OSError as exc:
        return jsonify(galat=f"Gagal menukar berkas desain: {exc}"), 500
    return jsonify(ok=True, desain=sd.baca(edisi))


@bp.post("/api/desain/teks/<bagian>")
def api_simpan_teks_desain(bagian: str):
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        edisi = _parse_int_opt(body.get("edisi"), _edisi_req(g), "edisi")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    sd = penyimpan_desain()
    try:
        sd.simpan_teks(bagian, body.get("data", body), edisi=edisi)
    except GalatDesain as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, desain=sd.baca(edisi))


@bp.post("/api/desain/teks/<bagian>/kembalikan")
def api_kembalikan_teks_desain(bagian: str):
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        edisi = _parse_int_opt(body.get("edisi"), _edisi_req(g), "edisi")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    sd = penyimpan_desain()
    try:
        sd.kembalikan_teks(bagian, edisi=edisi)
    except GalatDesain as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, desain=sd.baca(edisi))


# ------------------------------------------------------------------ NASKAH FLEKSIBEL & CARI/GANTI GLOBAL
@bp.get("/api/naskah")
def api_naskah_ringkasan():
    return jsonify(penyimpan_naskah().ringkasan_naskah())


@bp.get("/api/naskah/penjelasan/<bagian>")
def api_naskah_ambil_penjelasan(bagian: str):
    try:
        return jsonify(penyimpan_naskah().ambil_penjelasan(bagian))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400


@bp.post("/api/naskah/penjelasan/<bagian>")
def api_naskah_simpan_penjelasan(bagian: str):
    body = request.get_json(silent=True) or {}
    try:
        res = penyimpan_naskah().simpan_penjelasan(bagian, body.get("id", []), body.get("en", []))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, penjelasan=res)


@bp.post("/api/naskah/penjelasan/<bagian>/kembalikan")
def api_naskah_reset_penjelasan(bagian: str):
    try:
        res = penyimpan_naskah().kembalikan_penjelasan(bagian)
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, penjelasan=res)


@bp.get("/api/naskah/pustaka")
def api_naskah_ambil_pustaka():
    return jsonify(penyimpan_naskah().daftar_pustaka())


@bp.post("/api/naskah/pustaka")
def api_naskah_simpan_pustaka():
    body = request.get_json(silent=True) or {}
    try:
        res = penyimpan_naskah().simpan_daftar_pustaka(body.get("entri", []))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, daftar_pustaka=res)


@bp.post("/api/naskah/pustaka/kembalikan")
def api_naskah_reset_pustaka():
    return jsonify(ok=True, daftar_pustaka=penyimpan_naskah().kembalikan_daftar_pustaka())


@bp.get("/api/naskah/label")
def api_naskah_ambil_label():
    return jsonify(penyimpan_naskah().label_baku())


@bp.post("/api/naskah/label")
def api_naskah_simpan_label():
    body = request.get_json(silent=True) or {}
    try:
        res = penyimpan_naskah().simpan_label(body.get("nilai", body))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, label=res)


@bp.post("/api/naskah/label/kembalikan")
def api_naskah_reset_label():
    return jsonify(ok=True, label=penyimpan_naskah().kembalikan_label())


@bp.get("/api/naskah/bab/<int:nomor>")
def api_naskah_ambil_bab(nomor: int):
    try:
        return jsonify(penyimpan_naskah().ambil_bab_info(nomor))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 404


@bp.post("/api/naskah/bab/<int:nomor>")
def api_naskah_simpan_bab(nomor: int):
    body = request.get_json(silent=True) or {}
    try:
        res = penyimpan_naskah().simpan_bab(nomor, body.get("judul_id"), body.get("judul_en"))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, bab=res)


@bp.post("/api/naskah/bab/<int:nomor>/kembalikan")
def api_naskah_reset_bab(nomor: int):
    try:
        res = penyimpan_naskah().kembalikan_bab(nomor)
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, bab=res)


@bp.get("/api/naskah/tabel/<tabel_id>")
def api_naskah_ambil_tabel(tabel_id: str):
    try:
        return jsonify(penyimpan_naskah().ambil_tabel_teks(tabel_id))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 404


@bp.post("/api/naskah/tabel/<tabel_id>")
def api_naskah_simpan_tabel(tabel_id: str):
    body = request.get_json(silent=True) or {}
    try:
        res = penyimpan_naskah().simpan_tabel_teks(tabel_id, body)
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, tabel=res)


@bp.post("/api/naskah/tabel/<tabel_id>/kembalikan")
def api_naskah_reset_tabel(tabel_id: str):
    try:
        res = penyimpan_naskah().kembalikan_tabel_teks(tabel_id)
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, tabel=res)


@bp.post("/api/naskah/cari")
def api_naskah_cari():
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        edisi = _parse_int_opt(body.get("edisi"), _edisi_req(g), "edisi")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    res = penyimpan_naskah(g).cari_global(
        str(body.get("kata", "")),
        penyimpan_desain(),
        penyimpan_ringkasan(g),
        edisi,
        peka_huruf=bool(body.get("peka_huruf", False)),
        bagian=str(body.get("bagian", "semua")),
    )
    return jsonify(res)


@bp.post("/api/naskah/ganti")
def api_naskah_ganti():
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        edisi = _parse_int_opt(body.get("edisi"), _edisi_req(g), "edisi")
        pilih = body.get("pilih_id")
        res = penyimpan_naskah(g).ganti_global(
            str(body.get("cari", "")),
            str(body.get("ganti", "")),
            penyimpan_desain(),
            penyimpan_ringkasan(g),
            edisi,
            peka_huruf=bool(body.get("peka_huruf", False)),
            bagian=str(body.get("bagian", "semua")),
            pilih_id=pilih if isinstance(pilih, list) else None,
        )
    except (GalatNaskah, ValueError) as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(res)


@bp.post("/api/naskah/ganti/urungkan")
def api_naskah_urung_ganti():
    g = gudang()
    try:
        res = penyimpan_naskah(g).urungkan_ganti_terakhir(penyimpan_desain(), penyimpan_ringkasan(g))
    except GalatNaskah as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(res)


def _palet_dari_query() -> dict[str, str]:
    palet = penyimpan_warna().baca()
    for p in PERAN:
        v = request.args.get(p)
        if v:
            try:
                palet[p] = norm_hex(v)
            except ValueError:
                pass
    return palet


@bp.post("/api/desain/tema-dekorasi")
def api_simpan_tema_dekorasi():
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        edisi = _parse_int_opt(body.get("edisi"), _edisi_req(g), "edisi")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    sd = penyimpan_desain()
    try:
        tema = sd.simpan_tema_dekorasi(str(body.get("tema", "")))
    except GalatDesain as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, tema_dekorasi=tema, desain=sd.baca(edisi))


@bp.get("/api/desain/pratinjau-tema/<tema>")
def api_pratinjau_tema(tema: str):
    tid = (tema or "").strip().lower()
    if tid not in TEMA_DEKORASI_MAP:
        return jsonify(galat=f"Template dekorasi tidak dikenal: {tema}"), 400
    try:
        lebar = _parse_int_opt(request.args.get("lebar"), 340, "lebar")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    jenis = (request.args.get("jenis") or "tabel").strip().lower()
    if jenis not in ("tabel", "katalog", "tim", "pengantar"):
        jenis = "tabel"
    kustom_aset: dict[str, bytes] | None = None
    if request.args.get("kustom") == "1":
        sd = penyimpan_desain()
        kustom_aset = {}
        for sl in ("dekor_header", "dekor_footer", "dekor_katalog", "dekor_tim", "dekor_pengantar"):
            pk = sd._cari_kustom_slot(sl)
            if pk and pk.exists():
                png_k = sd.render_pratinjau_slot(sl, lebar=900)
                if png_k:
                    kustom_aset[sl] = png_k
    png = render_pratinjau_halaman_tema(
        tid,
        _palet_dari_query(),
        lebar=max(140, min(720, lebar)),
        jenis=jenis,
        kustom_aset=kustom_aset,
    )
    return Response(png, mimetype="image/png", headers={"Cache-Control": "no-cache"})


@bp.post("/api/desain/pratinjau-naskah")
def api_pratinjau_naskah():
    body = request.get_json(silent=True) or {}
    g = gudang()
    try:
        edisi = _parse_int_opt(body.get("edisi"), _edisi_req(g), "edisi")
        hal = _parse_int_opt(body.get("halaman"), 1, "halaman")
        lebar = _parse_int_opt(body.get("lebar"), 520, "lebar")
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    bagian = str(body.get("bagian", "penjelasan"))
    sub = str(body.get("sub", ""))
    draf = body.get("draf") if isinstance(body.get("draf"), dict) else None
    try:
        png, total, hal_aktif, lbl_aktif = pratinjau_bagian_png(
            gudang=g,
            desain=penyimpan_desain(),
            ringkasan=penyimpan_ringkasan(g),
            warna=penyimpan_warna(),
            naskah=penyimpan_naskah(g),
            edisi=edisi,
            bagian=bagian,
            sub=sub,
            halaman=max(1, hal),
            lebar=max(200, min(1000, lebar)),
            draf=draf,
        )
    except Exception as exc:
        return jsonify(galat=f"Gagal membuat pratinjau: {exc}"), 500
    return Response(
        png,
        mimetype="image/png",
        headers={
            "Cache-Control": "no-cache",
            "X-Total-Halaman": str(total),
            "X-Halaman-Aktif": str(hal_aktif),
            "X-Label-Halaman": lbl_aktif.encode("latin1", "ignore").decode("latin1"),
        },
    )


@bp.get("/api/desain/pratinjau/<slot>")
def api_pratinjau_slot(slot: str):
    sd = penyimpan_desain()
    try:
        lebar = _parse_int_opt(request.args.get("lebar"), 420, "lebar")
        halaman = _parse_int_opt(request.args.get("halaman"), 1, "halaman")
        png = sd.render_pratinjau_slot(
            slot,
            lebar=max(120, min(900, lebar)),
            halaman=max(1, halaman),
            palet_hex=_palet_dari_query(),
        )
    except (GalatDesain, ValueError) as exc:
        return jsonify(galat=str(exc)), 400
    if png is None:
        return Response(status=404)
    return Response(png, mimetype="image/png", headers={"Cache-Control": "no-cache"})


# ------------------------------------------------------------------ WARNA TEMA
@bp.get("/api/warna")
def api_ambil_warna():
    sw = penyimpan_warna()
    return jsonify(
        palet=sw.baca(),
        bawaan=PALET_BAWAAN,
        preset=PRESET_WARNA,
        peran=[{"kunci": p, "judul": LABEL_PERAN[p][0], "ket": LABEL_PERAN[p][1]} for p in PERAN],
    )


@bp.post("/api/warna")
def api_simpan_warna():
    body = request.get_json(silent=True) or {}
    sw = penyimpan_warna()
    try:
        if "utama" in body:
            palet = sw.simpan(turunkan(str(body["utama"])))
        else:
            sumber = body.get("palet", body)
            palet = sw.simpan(sumber)
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    return jsonify(ok=True, palet=palet)


@bp.post("/api/warna/kembalikan")
def api_kembalikan_warna():
    sw = penyimpan_warna()
    return jsonify(ok=True, palet=sw.kembalikan())


# ------------------------------------------------------------------ PERIKSA, SUSUN (PDF / IDML / INDESIGN), UNDUH
@bp.get("/api/periksa")
def api_periksa():
    g = gudang()
    edisi = _edisi_req(g)
    prog = g.ringkasan_progres(edisi)
    sd = penyimpan_desain().baca(edisi)
    ring = penyimpan_ringkasan(g).ambil(edisi)

    cek: list[dict] = []
    # 1. Kelengkapan 62 tabel utama
    if prog["tabel_lengkap"] == 62:
        cek.append({"kode": "data", "status": "ok", "judul": "Seluruh 62 tabel utama lengkap", "ket": f"{prog['terisi']:,} sel terisi (100%).".replace(",", ".")})
    else:
        kurang = 62 - prog["tabel_lengkap"]
        cek.append({
            "kode": "data",
            "status": "peringatan" if prog["tabel_lengkap"] > 0 else "kurang",
            "judul": f"{kurang} dari 62 tabel masih memiliki sel kosong",
            "ket": f"Baru {prog['tabel_lengkap']} tabel lengkap ({prog['persen']}%). Unggah Excel/DBF di tahap 01 Data.",
        })

    # 2. Lampiran 1
    l1 = prog["per_tabel"].get("lampiran_1", {})
    cek.append({
        "kode": "lampiran_1",
        "status": "ok" if l1.get("lengkap") else "peringatan",
        "judul": "Lampiran 1 (Cakupan Pencacahan)" + (" lengkap" if l1.get("lengkap") else " belum diisi"),
        "ket": "Otomatis terisi penuh bila mengunggah data mentah Podes; dapat juga diisi manual di tahap 01 Data.",
    })

    # 3. Kuesioner PDF
    n_kues = sd["kuesioner"]["jumlah_halaman"]
    if n_kues == 0:
        cek.append({"kode": "kuesioner", "status": "kurang", "judul": "Kuesioner PDF belum tersedia", "ket": "Unggah Kuesioner Podes PDF di tahap 02 Desain."})
    elif n_kues > 11:
        cek.append({
            "kode": "kuesioner",
            "status": "peringatan",
            "judul": f"Kuesioner PDF berisi {n_kues} halaman (>11 bingkai template IDML)",
            "ket": f"PDF langsung akan menyisipkan seluruh {n_kues} halaman otomatis; paket IDML menautkan halaman 1–11 dengan peringatan.",
        })
    else:
        cek.append({"kode": "kuesioner", "status": "ok", "judul": f"Kuesioner PDF siap ({n_kues} halaman)", "ket": sd["kuesioner"]["nama"]})

    # 4. Katalog & Pengantar
    kat_no = sd["katalog"].get("nomor_publikasi", "")
    cek.append({
        "kode": "katalog",
        "status": "ok" if kat_no else "peringatan",
        "judul": f"Katalog edisi {edisi} — Vol. {sd['katalog'].get('volume', '-')}, No. {kat_no or '-'}",
        "ket": "Pastikan nomor publikasi sudah sesuai dengan nomor resmi dari BPS.",
    })

    # 5. Ringkasan Eksekutif
    cek.append({
        "kode": "ringkasan",
        "status": "ok",
        "judul": "Ringkasan Eksekutif (ID & EN) siap",
        "ket": "Disunting manual." if ring["disunting"] else "Tersusun otomatis dari angka 62 tabel.",
    })

    siap = all(c["status"] != "kurang" for c in cek)
    return jsonify(edisi=edisi, siap=siap, daftar=cek, progres=prog, indesign=indesign_tersedia())


@bp.post("/api/susun")
def api_susun():
    body = request.get_json(silent=True) or {}
    mode = str(body.get("mode", "keduanya")).lower()
    if mode not in ("pdf", "idml", "keduanya"):
        return jsonify(galat="Mode penyusunan tidak dikenal. Pilih 'pdf', 'idml', atau 'keduanya'."), 400

    g = gudang()
    edisi = int(body.get("edisi") or _edisi_req(g))
    tandai_kosong = bool(body.get("tandai_kosong", False))
    wil = g.wilayah(edisi)
    slug = _slug_wil(wil)
    fh = lokasi.folder_hasil(edisi)

    sd = penyimpan_desain()
    sr = penyimpan_ringkasan(g)
    sw = penyimpan_warna()
    sn = penyimpan_naskah(g)
    meta = _baca_meta_hasil(edisi)

    if mode in ("pdf", "keduanya"):
        p_pdf = fh / f"Statistik_Potensi_Desa_{slug}_{edisi}.pdf"
        info_pdf = susun_pdf(
            g,
            sd,
            sr,
            sw,
            edisi,
            p_pdf,
            latihan=lokasi.latihan_aktif(),
            tandai_kosong=tandai_kosong,
            naskah=sn,
        )
        meta["jumlah_halaman"] = info_pdf["jumlah_halaman"]
        meta["romawi_akhir"] = info_pdf["romawi_akhir"]
        meta["arab_akhir"] = info_pdf["arab_akhir"]
        meta["peta_halaman"] = info_pdf["peta_halaman"]
        meta["sel_kosong"] = info_pdf["sel_kosong"]
        # Bersihkan cache pratinjau PNG untuk file ini
        k_prefix = str(p_pdf)
        for ck in [k for k in _CACHE_PNG if k[0] == k_prefix]:
            _CACHE_PNG.pop(ck, None)

    if mode in ("idml", "keduanya"):
        p_idml_dir = fh / f"InDesign_{slug}_{edisi}"
        info_idml = susun_idml(g, sd, sr, sw, edisi, p_idml_dir, naskah=sn)
        meta["tabel_terisi"] = info_idml["tabel_terisi"]
        meta["peringatan_idml"] = info_idml["peringatan"]

    _simpan_meta_hasil(edisi, meta)
    hasil = _ringkas_hasil(edisi, wil)
    return jsonify(ok=True, edisi=edisi, mode=mode, **hasil)


@bp.post("/api/ekspor-indesign")
def api_ekspor_indesign():
    if not indesign_tersedia():
        return jsonify(galat="Adobe InDesign tidak terdeteksi di komputer ini."), 400
    body = request.get_json(silent=True) or {}
    g = gudang()
    edisi = int(body.get("edisi") or _edisi_req(g))
    wil = g.wilayah(edisi)
    slug = _slug_wil(wil)
    fh = lokasi.folder_hasil(edisi)
    p_idml_dir = fh / f"InDesign_{slug}_{edisi}"
    # Selalu perbarui paket .idml sebelum ekspor InDesign agar suntingan terbaru ikut terekspor
    info_idml = susun_idml(g, penyimpan_desain(), penyimpan_ringkasan(g), penyimpan_warna(), edisi, p_idml_dir, naskah=penyimpan_naskah(g))
    p_idml = info_idml["idml"]
    p_pdf = fh / f"Statistik_Potensi_Desa_{slug}_{edisi}_InDesign.pdf"
    p_indd = p_idml_dir / f"Statistik_Potensi_Desa_{slug}_{edisi}.indd"
    res = ekspor_indesign(p_idml, p_pdf, p_indd)
    meta = _baca_meta_hasil(edisi)
    meta["tabel_terisi"] = info_idml["tabel_terisi"]
    meta["peringatan_idml"] = info_idml["peringatan"]
    meta["pesan_indesign"] = res.pesan
    _simpan_meta_hasil(edisi, meta)
    if not res.ok:
        return jsonify(galat=res.pesan), 500
    return jsonify(ok=True, pesan=res.pesan, meluap=res.meluap, hasil=_ringkas_hasil(edisi, wil))


@bp.get("/api/pratinjau-pdf/<int:hal>")
def api_pratinjau_pdf(hal: int):
    g = gudang()
    edisi = _edisi_req(g)
    wil = g.wilayah(edisi)
    slug = _slug_wil(wil)
    p_pdf = lokasi.folder_hasil(edisi) / f"Statistik_Potensi_Desa_{slug}_{edisi}.pdf"
    if not p_pdf.exists():
        return jsonify(galat="PDF belum disusun untuk edisi ini."), 404
    try:
        dpi = max(72, min(220, _parse_int_opt(request.args.get("dpi"), 110, "dpi")))
    except ValueError as exc:
        return jsonify(galat=str(exc)), 400
    kunci = (str(p_pdf), p_pdf.stat().st_mtime, hal, dpi)
    png = _CACHE_PNG.get(kunci)
    if png is None:
        try:
            png = render_halaman_png(p_pdf, hal, dpi=dpi)
        except IndexError as exc:
            return jsonify(galat=str(exc)), 404
        if len(_CACHE_PNG) > 80:
            _CACHE_PNG.clear()
        _CACHE_PNG[kunci] = png
    return Response(png, mimetype="image/png", headers={"Cache-Control": "no-cache"})


@bp.get("/api/unduh/<jenis>")
def api_unduh(jenis: str):
    g = gudang()
    edisi = _edisi_req(g)
    wil = g.wilayah(edisi)
    slug = _slug_wil(wil)
    fh = lokasi.folder_hasil(edisi)
    p_idml_dir = fh / f"InDesign_{slug}_{edisi}"
    peta = {
        "pdf": fh / f"Statistik_Potensi_Desa_{slug}_{edisi}.pdf",
        "idml": p_idml_dir / f"Statistik_Potensi_Desa_{slug}_{edisi}.idml",
        "idml_zip": p_idml_dir / f"Paket_InDesign_Podes_{slug}_{edisi}.zip",
        "indesign_pdf": fh / f"Statistik_Potensi_Desa_{slug}_{edisi}_InDesign.pdf",
        "indesign_indd": p_idml_dir / f"Statistik_Potensi_Desa_{slug}_{edisi}.indd",
    }
    target = peta.get(jenis)
    if target is None or not target.exists():
        return jsonify(galat="Berkas yang diminta belum tersedia. Susun terlebih dahulu."), 404
    return send_file(target, as_attachment=True, download_name=target.name)


@bp.post("/api/buka-folder")
def api_buka_folder():
    g = gudang()
    body = request.get_json(silent=True) or {}
    edisi = int(body.get("edisi") or _edisi_req(g))
    fh = lokasi.folder_hasil(edisi)
    fh.mkdir(parents=True, exist_ok=True)
    try:
        if hasattr(os, "startfile"):
            os.startfile(str(fh))
    except Exception as exc:
        return jsonify(galat=str(exc)), 500
    return jsonify(ok=True, folder=str(fh))
