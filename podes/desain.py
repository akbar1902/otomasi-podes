"""Pengelola aset desain publikasi Podes: 15 slot halaman, Kuesioner PDF, Pengantar, Tim, Katalog, & IDML kustom."""
from __future__ import annotations

import io
import json
import os
import re
import threading
import zipfile
from pathlib import Path

import pymupdf as fitz
from PIL import Image

from .lokasi import TEMPLATE_BAWAAN

SLOT_HALAMAN: tuple[tuple[str, str], ...] = (
    ("sampul_depan", "Sampul Depan"),
    ("judul_dalam", "Halaman Judul Dalam"),
    ("bab1", "Pembatas Bab 1 — Keterangan Umum Desa"),
    ("bab2", "Pembatas Bab 2 — Perumahan & Lingkungan"),
    ("bab3", "Pembatas Bab 3 — Pendidikan & Kesehatan"),
    ("bab4", "Pembatas Bab 4 — Angkutan & Komunikasi"),
    ("bab5", "Pembatas Bab 5 — Sarana Ekonomi & Industri"),
    ("bab6", "Pembatas Bab 6 — Keuangan & Aset Desa"),
    ("bab7", "Pembatas Bab 7 — Pemerintahan Desa"),
    ("bab8", "Pembatas Bab 8 — Bencana & Keamanan"),
    ("bab9", "Pembatas Bab 9 — Infrastruktur Pendidikan"),
    ("bab10", "Pembatas Bab 10 — Infrastruktur Kesehatan"),
    ("bab11", "Pembatas Bab 11 — Infrastruktur Ekonomi"),
    ("pembatas_lampiran", "Pembatas Lampiran"),
    ("sampul_belakang", "Sampul Belakang"),
)

SLOT_HALAMAN_KUNCI = {k for k, _ in SLOT_HALAMAN}
SLOT_KHUSUS = {"kuesioner", "foto_kepala", "ttd", "idml_kustom"}


class GalatDesain(Exception):
    """Kesalahan validasi aset atau teks desain."""


def _tulis_json_atomik(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _majukan_nomor_publikasi(nomor_acuan: str, tahun_acuan: int, edisi: int) -> str:
    """Majukan 2 digit tahun pada nomor publikasi BPS (mis. 19020.25019 -> 19020.26019)."""
    aa = f"{tahun_acuan % 100:02d}"
    bb = f"{edisi % 100:02d}"
    return re.sub(rf"(\.){aa}(\d+)", rf"\g<1>{bb}\2", nomor_acuan, count=1)


def _jumlah_halaman_pdf(path: Path | None) -> int:
    if path is None or not path.exists():
        return 0
    try:
        doc = fitz.open(path)
        n = len(doc)
        doc.close()
        return n
    except Exception:
        return 0


class SimpananDesain:
    def __init__(self, dir_data: Path):
        self.dir_data = Path(dir_data)
        self.dir_aset = self.dir_data / "aset"
        self.berkas = self.dir_data / "desain.json"
        self._bawaan: dict | None = None
        self._kunci = threading.RLock()

    def _muat_bawaan(self) -> dict:
        if self._bawaan is None:
            p = TEMPLATE_BAWAAN / "desain_bawaan.json"
            self._bawaan = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        return self._bawaan

    def _baca_mentah(self) -> dict:
        if not self.berkas.exists():
            return {}
        try:
            return json.loads(self.berkas.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _simpan_mentah(self, data: dict) -> None:
        _tulis_json_atomik(self.berkas, data)

    def _cari_bawaan_slot(self, slot: str) -> Path | None:
        aset_b = TEMPLATE_BAWAAN / "aset_bawaan"
        if slot == "kuesioner":
            p = aset_b / "kuesioner_2026.pdf"
            return p if p.exists() else None
        if slot == "idml_kustom":
            p = TEMPLATE_BAWAAN / "indesign" / "Publikasi Podes 2026 - Kabko.idml"
            return p if p.exists() else None
        if slot == "ttd":
            return None
        for ext in (".png", ".jpg", ".jpeg", ".pdf"):
            p = aset_b / f"{slot}{ext}"
            if p.exists():
                return p
        return None

    def _validasi_slot(self, slot: str) -> str:
        if slot not in SLOT_HALAMAN_KUNCI and slot not in SLOT_KHUSUS:
            raise GalatDesain(f"Slot desain tidak dikenal: {slot}")
        return slot

    def _cari_kustom_slot(self, slot: str) -> Path | None:
        self._validasi_slot(slot)
        if not self.dir_aset.exists():
            return None
        for ext in (".png", ".jpg", ".jpeg", ".pdf", ".idml"):
            p = self.dir_aset / f"{slot}{ext}"
            if p.exists():
                return p
        return None

    def path_aset(self, slot: str) -> Path | None:
        self._validasi_slot(slot)
        kustom = self._cari_kustom_slot(slot)
        if kustom is not None:
            return kustom
        return self._cari_bawaan_slot(slot)

    def baca_katalog_edisi(self, edisi: int) -> dict:
        b = self._muat_bawaan().get("katalog_acuan", {})
        th_ac = int(b.get("tahun_acuan", 2025))
        vol_ac = int(b.get("volume_acuan", 2))
        no_ac = str(b.get("nomor_acuan", "19020.25019"))
        delta = edisi - th_ac
        dasar = {
            "volume": max(1, vol_ac + delta),
            "nomor_publikasi": _majukan_nomor_publikasi(no_ac, th_ac, edisi),
            "kode_katalog": b.get("kode_katalog", "1105014.1902"),
            "issn": b.get("issn", "-"),
            "ukuran_buku": b.get("ukuran_buku", "17,6 cm x 25 cm"),
            "penyusun_id": b.get("penyusun_id", "Badan Pusat Statistik Kabupaten Belitung"),
            "penyusun_en": b.get("penyusun_en", "BPS-Statistics of Belitung Regency"),
            "sumber_ilustrasi": b.get("sumber_ilustrasi", "canva.com, freepik.com, unsplash.com"),
        }
        mentah = self._baca_mentah()
        kustom_ed = mentah.get("katalog_per_edisi", {}).get(str(edisi), {})
        dasar.update({k: v for k, v in kustom_ed.items() if v is not None})
        return dasar

    def baca(self, edisi: int) -> dict:
        bawaan = self._muat_bawaan()
        mentah = self._baca_mentah()

        halaman = {}
        for kode, label in SLOT_HALAMAN:
            pk = self._cari_kustom_slot(kode)
            pb = self._cari_bawaan_slot(kode)
            aktif = pk or pb
            halaman[kode] = {
                "kode": kode,
                "label": label,
                "kustom": pk is not None,
                "ada": aktif is not None,
                "nama": aktif.name if aktif else "",
            }

        pkues_k = self._cari_kustom_slot("kuesioner")
        pkues = pkues_k or self._cari_bawaan_slot("kuesioner")
        kuesioner = {
            "kustom": pkues_k is not None,
            "ada": pkues is not None,
            "nama": mentah.get("nama_kuesioner", pkues.name) if pkues_k else (pkues.name if pkues else ""),
            "jumlah_halaman": _jumlah_halaman_pdf(pkues),
        }

        pidml_k = self._cari_kustom_slot("idml_kustom")
        pidml = pidml_k or self._cari_bawaan_slot("idml_kustom")
        idml_info = {
            "kustom": pidml_k is not None,
            "ada": pidml is not None,
            "nama": mentah.get("nama_idml_kustom", pidml.name) if pidml_k else (pidml.name if pidml else ""),
        }

        pengantar = dict(bawaan.get("pengantar", {}))
        pengantar.update(mentah.get("pengantar", {}))
        tim = dict(bawaan.get("tim", {}))
        tim.update(mentah.get("tim", {}))

        return {
            "edisi": edisi,
            "halaman": halaman,
            "urutan_halaman": [k for k, _ in SLOT_HALAMAN],
            "kuesioner": kuesioner,
            "foto_kepala": {
                "ada": self.path_aset("foto_kepala") is not None,
                "kustom": self._cari_kustom_slot("foto_kepala") is not None,
            },
            "ttd": {"ada": self._cari_kustom_slot("ttd") is not None},
            "pengantar": pengantar,
            "tim": tim,
            "katalog": self.baca_katalog_edisi(edisi),
            "idml": idml_info,
        }

    def simpan_slot(self, slot: str, nama_file: str, isi: bytes) -> dict:
        if slot not in SLOT_HALAMAN_KUNCI and slot not in SLOT_KHUSUS:
            raise GalatDesain(f"Slot desain tidak dikenal: {slot}")
        ext = Path(nama_file).suffix.lower()
        if slot == "kuesioner":
            if ext != ".pdf":
                raise GalatDesain("Kuesioner harus berupa berkas PDF.")
            try:
                doc = fitz.open(stream=isi, filetype="pdf")
                if len(doc) == 0:
                    raise GalatDesain("Berkas PDF Kuesioner kosong.")
                doc.close()
            except GalatDesain:
                raise
            except Exception as exc:
                raise GalatDesain(f"PDF Kuesioner tidak valid: {exc}") from exc
        elif slot == "idml_kustom":
            if ext != ".idml":
                raise GalatDesain("Template InDesign harus berupa berkas .idml.")
            try:
                with zipfile.ZipFile(io.BytesIO(isi)) as zf:
                    if "designmap.xml" not in zf.namelist():
                        raise GalatDesain("Berkas .idml tidak memiliki designmap.xml.")
            except GalatDesain:
                raise
            except Exception as exc:
                raise GalatDesain(f"Berkas .idml tidak valid: {exc}") from exc
        elif slot in ("foto_kepala", "ttd"):
            if ext not in (".png", ".jpg", ".jpeg"):
                raise GalatDesain("Foto dan tanda tangan harus berformat PNG atau JPG.")
            try:
                Image.open(io.BytesIO(isi)).verify()
            except Exception as exc:
                raise GalatDesain(f"Gambar tidak valid: {exc}") from exc
        else:
            if ext not in (".png", ".jpg", ".jpeg", ".pdf"):
                raise GalatDesain("Halaman desain harus berformat PNG, JPG, atau PDF.")
            if ext == ".pdf":
                try:
                    doc = fitz.open(stream=isi, filetype="pdf")
                except Exception as exc:
                    raise GalatDesain(f"PDF desain tidak valid: {exc}") from exc
                try:
                    if len(doc) == 0:
                        raise GalatDesain("PDF desain kosong.")
                    # Simpan halaman pertama sebagai PDF tunggal
                    satu = fitz.open()
                    satu.insert_pdf(doc, from_page=0, to_page=0)
                    isi = satu.tobytes()
                    satu.close()
                finally:
                    doc.close()
            else:
                try:
                    Image.open(io.BytesIO(isi)).verify()
                except Exception as exc:
                    raise GalatDesain(f"Gambar tidak valid: {exc}") from exc

        self.dir_aset.mkdir(parents=True, exist_ok=True)
        for ext_lama in (".png", ".jpg", ".jpeg", ".pdf", ".idml"):
            lama = self.dir_aset / f"{slot}{ext_lama}"
            if lama.exists():
                lama.unlink()
        tujuan = self.dir_aset / f"{slot}{ext}"
        tujuan.write_bytes(isi)

        if slot == "idml_kustom":
            m = self._baca_mentah()
            m["nama_idml_kustom"] = Path(nama_file).name
            self._simpan_mentah(m)
        elif slot == "kuesioner":
            m = self._baca_mentah()
            m["nama_kuesioner"] = Path(nama_file).name
            self._simpan_mentah(m)
        return {"slot": slot, "nama": tujuan.name, "ukuran": len(isi)}

    def simpan_banyak_halaman(self, berkas: list[tuple[str, bytes]]) -> dict:
        """Unggah banyak gambar sekaligus atau 1 berkas PDF multi-halaman (hingga 15 slot)."""
        if not berkas:
            raise GalatDesain("Tidak ada berkas yang diunggah.")
        urutan = [k for k, _ in SLOT_HALAMAN]
        terpasang: list[str] = []
        if len(berkas) == 1 and Path(berkas[0][0]).suffix.lower() == ".pdf":
            try:
                doc = fitz.open(stream=berkas[0][1], filetype="pdf")
            except Exception as exc:
                raise GalatDesain(f"PDF multi-halaman tidak valid: {exc}") from exc
            try:
                for i in range(min(len(doc), len(urutan))):
                    satu = fitz.open()
                    satu.insert_pdf(doc, from_page=i, to_page=i)
                    self.simpan_slot(urutan[i], f"{urutan[i]}.pdf", satu.tobytes())
                    satu.close()
                    terpasang.append(urutan[i])
            finally:
                doc.close()
            return {"terpasang": terpasang}

        # Cocokkan nama berkas cerdas (mis. 'BAB 1.png', 'Cover 1.png', 'Cover 2.png') atau urut abjad
        sisa_slot = list(urutan)
        belum_cocok: list[tuple[str, bytes]] = []
        for nama, isi in sorted(berkas, key=lambda x: x[0].lower()):
            low = Path(nama).stem.lower()
            target = None
            m_bab = re.search(r"\bbab[\s_-]*(\d{1,2})\b", low)
            if m_bab and f"bab{int(m_bab.group(1))}" in sisa_slot:
                target = f"bab{int(m_bab.group(1))}"
            elif ("lampiran" in low or "appendix" in low) and "pembatas_lampiran" in sisa_slot:
                target = "pembatas_lampiran"
            elif ("belakang" in low or "cover 2" in low or "back" in low) and "sampul_belakang" in sisa_slot:
                target = "sampul_belakang"
            elif ("dalam" in low or "1a" in low or "judul" in low) and "judul_dalam" in sisa_slot:
                target = "judul_dalam"
            elif ("depan" in low or "cover 1" in low or "cover" in low) and "sampul_depan" in sisa_slot:
                target = "sampul_depan"

            if target:
                self.simpan_slot(target, nama, isi)
                sisa_slot.remove(target)
                terpasang.append(target)
            else:
                belum_cocok.append((nama, isi))

        for (nama, isi), target in zip(belum_cocok, sisa_slot):
            self.simpan_slot(target, nama, isi)
            terpasang.append(target)
        return {"terpasang": terpasang}

    def _tulis_slot_mentah(self, slot: str, ext: str, isi: bytes) -> Path:
        self.dir_aset.mkdir(parents=True, exist_ok=True)
        tujuan = self.dir_aset / f"{slot}{ext}"
        tmp = self.dir_aset / f".__tmp_{slot}{ext}"
        tmp.write_bytes(isi)
        os.replace(tmp, tujuan)
        for ext_lama in (".png", ".jpg", ".jpeg", ".pdf", ".idml"):
            if ext_lama == ext:
                continue
            lama = self.dir_aset / f"{slot}{ext_lama}"
            if lama.exists():
                lama.unlink()
        return tujuan

    def tukar_slot(self, slot_a: str, slot_b: str) -> None:
        if slot_a not in SLOT_HALAMAN_KUNCI or slot_b not in SLOT_HALAMAN_KUNCI or slot_a == slot_b:
            raise GalatDesain("Slot yang ditukar tidak valid.")
        with self._kunci:
            pa = self.path_aset(slot_a)
            pb = self.path_aset(slot_b)
            ba = (pa.suffix.lower(), pa.read_bytes()) if pa else None
            bb = (pb.suffix.lower(), pb.read_bytes()) if pb else None
            if ba:
                self._tulis_slot_mentah(slot_b, ba[0], ba[1])
            else:
                self.hapus_slot(slot_b)
            if bb:
                self._tulis_slot_mentah(slot_a, bb[0], bb[1])
            else:
                self.hapus_slot(slot_a)

    def hapus_slot(self, slot: str) -> None:
        self._validasi_slot(slot)
        with self._kunci:
            if self.dir_aset.exists():
                for ext in (".png", ".jpg", ".jpeg", ".pdf", ".idml"):
                    f = self.dir_aset / f"{slot}{ext}"
                    if f.exists():
                        f.unlink()
            if slot == "idml_kustom":
                m = self._baca_mentah()
                m.pop("nama_idml_kustom", None)
                self._simpan_mentah(m)
            elif slot == "kuesioner":
                m = self._baca_mentah()
                m.pop("nama_kuesioner", None)
                self._simpan_mentah(m)

    def simpan_teks(self, bagian: str, data: dict, edisi: int | None = None) -> dict:
        if bagian not in ("pengantar", "tim", "katalog"):
            raise GalatDesain(f"Bagian teks desain tidak dikenal: {bagian}")
        m = self._baca_mentah()
        if bagian == "katalog":
            if edisi is None:
                raise GalatDesain("Tahun edisi wajib diisi untuk menyimpan Katalog.")
            per_ed = m.setdefault("katalog_per_edisi", {})
            ent = per_ed.setdefault(str(edisi), {})
            for k in ("volume", "nomor_publikasi", "kode_katalog", "issn", "ukuran_buku", "penyusun_id", "penyusun_en", "sumber_ilustrasi"):
                if k in data:
                    ent[k] = int(data[k]) if k == "volume" and str(data[k]).isdigit() else str(data[k]).strip()
            self._simpan_mentah(m)
            return self.baca_katalog_edisi(edisi)

        blok = m.setdefault(bagian, {})
        for k, v in data.items():
            blok[k] = str(v) if v is not None else ""
        self._simpan_mentah(m)
        return blok

    def render_pratinjau_slot(self, slot: str, lebar: int = 420, halaman: int = 1) -> bytes | None:
        with self._kunci:
            p = self.path_aset(slot)
            if p is None or not p.exists():
                return None
            if p.suffix.lower() == ".pdf":
                doc = fitz.open(p)
                try:
                    if len(doc) == 0:
                        return None
                    idx_hal = max(0, min(len(doc) - 1, int(halaman) - 1))
                    page = doc[idx_hal]
                    skala = lebar / max(1.0, page.rect.width)
                    return page.get_pixmap(matrix=fitz.Matrix(skala, skala)).tobytes("png")
                finally:
                    doc.close()
            if p.suffix.lower() in (".png", ".jpg", ".jpeg"):
                with Image.open(p) as im:
                    im.thumbnail((lebar, int(lebar * 1.6)))
                    buf = io.BytesIO()
                    im.save(buf, format="PNG")
                    return buf.getvalue()
            return None
