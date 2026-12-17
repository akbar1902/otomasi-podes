"""Penyusun paket Adobe InDesign (.idml + Links/ + .zip) dari template resmi BPS Podes."""
from __future__ import annotations

import copy
import io
import os
import re
import shutil
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pymupdf as fitz
from PIL import Image

from .data import GudangData
from .desain import SimpananDesain
from .katalog import PanelTabel, Tabel
from .lokasi import TEMPLATE_BAWAAN
from .ringkasan import SimpananRingkasan
from .warna import SimpananWarna, hex_ke_rgb255

IDPKG_NS = "http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging"
ET.register_namespace("idPkg", IDPKG_NS)

# Pemetaan nama berkas tautan bawaan di IDML 2026 ke slot desain aplikasi
PETA_TAUTAN_SLOT: dict[str, str] = {
    "Cover 1 Podes 2026.png": "sampul_depan",
    "Cover 1a Podes 2026.png": "judul_dalam",
    "Cover 2 Podes 2026.png": "sampul_belakang",
    "Cover Lampiran Podes 2026.png": "pembatas_lampiran",
    "21-04-2026 Kuesioner Podes2026-Desa [Kondisi Infra].pdf": "kuesioner",
    **{f"BAB {i}.png": f"bab{i}" for i in range(1, 12)},
}

# Pemetaan swatch warna RGB di Resources/Graphic.xml ke 5 peran warna Podes
SWATCH_KE_PERAN: dict[str, str] = {
    "R=248 G=144 B=57": "aksen",
    "r248g144b57": "aksen",
    "R=251 G=175 B=37": "header",
    "R=254 G=188 B=39": "header",
    "R=254 G=205 B=100": "sub_total",
    "R=254 G=205 B=100 2": "sub_total",
    "R=255 G=239 B=188": "belang1",
    "R=255 G=251 B=239": "belang2",
}


def _tulis_xml(root: ET.Element) -> bytes:
    return b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + ET.tostring(root, encoding="utf-8")


def _set_isi_sel(cell: ET.Element, teks: str) -> None:
    """Isi teks pada sel IDML sambil mempertahankan ParagraphStyleRange dan CharacterStyleRange."""
    contents = list(cell.iter("Content"))
    if contents:
        contents[0].text = teks
        for extra in contents[1:]:
            extra.text = ""
        return
    csr = cell.find(".//CharacterStyleRange")
    if csr is not None:
        c = ET.SubElement(csr, "Content")
        c.text = teks
        return
    psr = cell.find(".//ParagraphStyleRange")
    if psr is None:
        psr = ET.SubElement(cell, "ParagraphStyleRange", {"AppliedParagraphStyle": "ParagraphStyle/Podes Isi Tabel"})
    csr = ET.SubElement(psr, "CharacterStyleRange", {"AppliedCharacterStyle": "CharacterStyle/$ID/[No character style]"})
    c = ET.SubElement(csr, "Content")
    c.text = teks


def _kolom_data_indeks(tbl: ET.Element) -> list[int]:
    """Kembalikan indeks kolom data aktual (mengabaikan kolom pemisah kosong selebar <= 5 pt)."""
    hasil: list[int] = []
    for col in tbl.findall("Column"):
        idx = int(col.attrib["Name"])
        lebar = float(col.attrib.get("SingleColumnWidth", "50"))
        if lebar > 5.0:
            hasil.append(idx)
    return sorted(hasil)


def _isi_tabel_idml(
    xml_bytes: bytes,
    tabel: Tabel,
    panel: PanelTabel,
    data: dict,
    wil: dict,
    peringatan: list[str],
) -> bytes:
    """Pangkas baris kosong 43->(header+colnum+spacer+K kec+total) dan isi data pada satu Story tabel."""
    root = ET.fromstring(xml_bytes)
    tbl = root.find(".//Table")
    if tbl is None:
        peringatan.append(f"Tabel {tabel.id} panel {panel.index}: elemen <Table> tidak ditemukan.")
        return xml_bytes

    rows = sorted(tbl.findall("Row"), key=lambda r: int(r.attrib["Name"]))
    all_cells = tbl.findall("Cell")
    cells_by_row: dict[int, list[ET.Element]] = {}
    for c in all_cells:
        col_s, row_s = c.attrib["Name"].split(":")
        cells_by_row.setdefault(int(row_s), []).append(c)

    # Cari baris nomor kolom `(1)`
    r_num = 1
    for r_idx in range(min(5, len(rows))):
        teks_r = "".join("".join(e.text or "" for e in c.iter("Content")) for c in cells_by_row.get(r_idx, []))
        if "(1)" in teks_r:
            r_num = r_idx
            break

    # Deteksi baris spacer tipis persis sesudah baris nomor kolom
    r_hdr_end = r_num
    if r_num + 1 < len(rows):
        sel_next = cells_by_row.get(r_num + 1, [])
        if sel_next and all(
            c.attrib.get("TextTopInset", "") in ("0", "0.0")
            and not "".join(e.text or "" for e in c.iter("Content")).strip()
            for c in sel_next
        ):
            r_hdr_end = r_num + 1

    r_body_start = r_hdr_end + 1
    r_total = len(rows) - 1
    body_pool = list(range(r_body_start, max(r_body_start, r_total)))

    kec_list = data["kecamatan"]
    k_kec = len(kec_list)

    # Susun daftar baris baru: (src_row_idx, is_clone, clone_tag, role, kec_obj_or_None)
    rencana: list[tuple[int, bool, str, str, dict | None]] = []
    for r in range(0, r_hdr_end + 1):
        rencana.append((r, False, "", "header", None))

    for i, kec in enumerate(kec_list):
        if i < len(body_pool):
            rencana.append((body_pool[i], False, "", "body", kec))
        else:
            # Jika kabupaten punya >39 kecamatan, gandakan baris belang bergantian dengan ID Self unik
            sumber = body_pool[-2 + (i % 2)] if len(body_pool) >= 2 else (body_pool[-1] if body_pool else r_total)
            rencana.append((sumber, True, f"x{i}", "body", kec))

    if tabel.baris_total and r_total > r_hdr_end:
        rencana.append((r_total, False, "", "total", None))

    # Tentukan indeks kolom data (melewati spacer 3 pt pada tabel multi-grup)
    kol_aktif = _kolom_data_indeks(tbl)
    kol_kec = kol_aktif[0] if kol_aktif else 0
    kol_nilai = kol_aktif[1:]
    if len(kol_nilai) != len(panel.kolom_kunci):
        peringatan.append(
            f"Tabel {tabel.id} panel {panel.index}: jumlah kolom template ({len(kol_nilai)}) "
            f"berbeda dari katalog ({len(panel.kolom_kunci)})."
        )

    # Simpan posisi penyisipan (tepat setelah elemen Column terakhir)
    anak = list(tbl)
    for el in anak:
        if el.tag in ("Row", "Cell"):
            tbl.remove(el)

    new_rows: list[ET.Element] = []
    new_cells: list[ET.Element] = []
    row_by_idx = {int(r.attrib["Name"]): r for r in rows}

    for new_r, (src_r, is_clone, tag, role, kec) in enumerate(rencana):
        r_el = copy.deepcopy(row_by_idx[src_r]) if is_clone else row_by_idx[src_r]
        r_el.attrib["Name"] = str(new_r)
        if is_clone and "Self" in r_el.attrib:
            r_el.attrib["Self"] = f"{r_el.attrib['Self']}{tag}"
        new_rows.append(r_el)

        src_cells = sorted(cells_by_row.get(src_r, []), key=lambda c: int(c.attrib["Name"].split(":")[0]))
        for c_src in src_cells:
            c_el = copy.deepcopy(c_src) if is_clone else c_src
            col_i = int(c_el.attrib["Name"].split(":")[0])
            c_el.attrib["Name"] = f"{col_i}:{new_r}"
            if is_clone and "Self" in c_el.attrib:
                c_el.attrib["Self"] = f"{c_el.attrib['Self']}{tag}"

            if role == "body" and kec is not None:
                if col_i == kol_kec:
                    _set_isi_sel(c_el, kec["nama"])
                elif col_i in kol_nilai:
                    pos = kol_nilai.index(col_i)
                    if pos < len(panel.kolom_kunci):
                        kk = panel.kolom_kunci[pos]
                        val_str = data["terformat"]["kecamatan"].get(kec["kode"], {}).get(kk, "")
                        _set_isi_sel(c_el, val_str)
            elif role == "total":
                if col_i == kol_kec:
                    _set_isi_sel(c_el, wil.get("nama_kab", "Belitung"))
                elif col_i in kol_nilai:
                    pos = kol_nilai.index(col_i)
                    if pos < len(panel.kolom_kunci):
                        kk = panel.kolom_kunci[pos]
                        val_str = data["terformat"]["total"].get(kk, "")
                        _set_isi_sel(c_el, val_str)
            new_cells.append(c_el)

    for r_el in new_rows:
        tbl.append(r_el)
    for c_el in new_cells:
        tbl.append(c_el)

    # Sesuaikan BodyRowCount agar cocok dengan jumlah baris baru
    hdr_cnt = int(tbl.attrib.get("HeaderRowCount", "0"))
    ftr_cnt = int(tbl.attrib.get("FooterRowCount", "0"))
    tbl.attrib["BodyRowCount"] = str(max(0, len(new_rows) - hdr_cnt - ftr_cnt))

    return _tulis_xml(root)


def _ganti_narasi_story(xml_bytes: bytes, paragraf_list: list[str], pertahankan_dropcap: bool = True) -> bytes:
    """Ganti isi paragraf pada story narasi IDML sambil mempertahankan style paragraf utamanya."""
    if not paragraf_list:
        return xml_bytes
    root = ET.fromstring(xml_bytes)
    story = root.find("Story")
    if story is None:
        return xml_bytes

    psrs = story.findall("ParagraphStyleRange")
    if not psrs:
        return xml_bytes

    # Ambil template ParagraphStyleRange pertama (untuk drop-cap jika ada) dan kedua (untuk paragraf biasa)
    psr_pertama = copy.deepcopy(psrs[0])
    psr_biasa = copy.deepcopy(psrs[1] if len(psrs) > 1 else psrs[0])

    for p in psrs:
        story.remove(p)

    for idx, parag in enumerate(paragraf_list):
        el = copy.deepcopy(psr_pertama if (idx == 0 and pertahankan_dropcap) else psr_biasa)
        csrs = el.findall("CharacterStyleRange")
        if idx == 0 and pertahankan_dropcap and len(csrs) >= 2 and len(parag) > 1:
            # Pertahankan gaya huruf pertama (drop cap) pada CSR 0 dan sisa paragraf pada CSR 1
            for extra in csrs[2:]:
                el.remove(extra)
            _set_csr_teks(csrs[0], parag[0], akhir_br=False)
            _set_csr_teks(csrs[1], parag[1:], akhir_br=(idx < len(paragraf_list) - 1))
        else:
            if csrs:
                for extra in csrs[1:]:
                    el.remove(extra)
                _set_csr_teks(csrs[0], parag, akhir_br=(idx < len(paragraf_list) - 1))
            else:
                csr = ET.SubElement(el, "CharacterStyleRange", {"AppliedCharacterStyle": "CharacterStyle/$ID/[No character style]"})
                _set_csr_teks(csr, parag, akhir_br=(idx < len(paragraf_list) - 1))
        story.append(el)

    return _tulis_xml(root)


def _set_csr_teks(csr: ET.Element, teks: str, akhir_br: bool) -> None:
    for child in list(csr):
        if child.tag in ("Content", "Br"):
            csr.remove(child)
    c = ET.SubElement(csr, "Content")
    c.text = teks
    if akhir_br:
        ET.SubElement(csr, "Br")


def _perbarui_warna_graphic(xml_bytes: bytes, palet_hex: dict[str, str]) -> bytes:
    """Perbarui definisi swatch RGB di Resources/Graphic.xml sesuai 5 peran warna aktif."""
    root = ET.fromstring(xml_bytes)
    rgb_peran = {k: " ".join(str(v) for v in hex_ke_rgb255(h)) for k, h in palet_hex.items()}

    for color in root.findall(".//Color"):
        nama = color.attrib.get("Name", "")
        peran = SWATCH_KE_PERAN.get(nama)
        if peran is None and color.attrib.get("Space") == "RGB" and color.attrib.get("ColorValue") == "248 138 45":
            peran = "aksen"
        if peran and peran in rgb_peran:
            color.attrib["Space"] = "RGB"
            color.attrib["ColorValue"] = rgb_peran[peran]
    return _tulis_xml(root)


def _konversi_ke_png(src: Path, dst: Path) -> None:
    """Salin gambar/PDF ke PNG untuk memenuhi ekstensi tautan IDML (.png)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()
    if ext == ".png":
        shutil.copy2(src, dst)
        return
    if ext == ".pdf":
        doc = fitz.open(src)
        try:
            pix = doc[0].get_pixmap(dpi=200, alpha=False)
            pix.save(str(dst))
        finally:
            doc.close()
        return
    im = Image.open(src)
    im.save(dst, format="PNG")


def _urutan_spread_designmap(zf: zipfile.ZipFile) -> list[str]:
    """Baca daftar path Spreads/*.xml sesuai urutan resmi di designmap.xml."""
    dmap = ET.fromstring(zf.read("designmap.xml"))
    return [el.attrib.get("src", "") for el in dmap.iter() if el.tag.endswith("Spread") and el.attrib.get("src")]


def _cari_urutan_tabel_spread(zf: zipfile.ZipFile) -> list[str]:
    """Kumpulkan nama file Story yang memuat <Table> sesuai urutan kemunculan di Spreads."""
    semua_tabel_story = set()
    for name in zf.namelist():
        if name.startswith("Stories/") and name.endswith(".xml"):
            if b"<Table " in zf.read(name):
                semua_tabel_story.add(name)

    spread_srcs = _urutan_spread_designmap(zf)
    urutan: list[str] = []
    terlihat: set[str] = set()
    for sp in spread_srcs:
        if sp not in zf.namelist():
            continue
        sp_root = ET.fromstring(zf.read(sp))
        for tf in sp_root.findall(".//TextFrame"):
            ps = tf.attrib.get("ParentStory", "")
            sn = f"Stories/Story_{ps}.xml"
            if sn in semua_tabel_story and sn not in terlihat:
                urutan.append(sn)
                terlihat.add(sn)
    for sn in sorted(semua_tabel_story):
        if sn not in terlihat:
            urutan.append(sn)
    return urutan


def _petakan_story_tabel_kustom(
    zf: zipfile.ZipFile,
    daftar_panel: list[tuple[Tabel, PanelTabel, dict]],
    peringatan: list[str],
) -> dict[str, tuple[Tabel, PanelTabel, dict]]:
    """Cocokkan story tabel pada template IDML kustom berdasarkan jumlah kolom & urutan spread."""
    urutan_spread = _cari_urutan_tabel_spread(zf)
    if len(urutan_spread) != len(daftar_panel):
        peringatan.append(
            f"Template IDML kustom memiliki {len(urutan_spread)} tabel, berbeda dari {len(daftar_panel)} panel katalog."
        )
    peta: dict[str, tuple[Tabel, PanelTabel, dict]] = {}
    terpakai: set[int] = set()
    # Lintas 1: cocokkan indeks sejajar yang jumlah kolom datanya identik
    for idx, sn in enumerate(urutan_spread):
        if idx >= len(daftar_panel):
            break
        tbl = ET.fromstring(zf.read(sn)).find(".//Table")
        n_kol = max(0, len(_kolom_data_indeks(tbl)) - 1) if tbl is not None else -1
        if n_kol == len(daftar_panel[idx][1].kolom_kunci):
            peta[sn] = daftar_panel[idx]
            terpakai.add(idx)
    # Lintas 2: isi sisa yang belum tercocokkan berdasarkan kecocokan jumlah kolom terdekat, lalu urutan
    sisa_idx = [i for i in range(len(daftar_panel)) if i not in terpakai]
    for sn in urutan_spread:
        if sn in peta or not sisa_idx:
            continue
        tbl = ET.fromstring(zf.read(sn)).find(".//Table")
        n_kol = max(0, len(_kolom_data_indeks(tbl)) - 1) if tbl is not None else -1
        cocok_i = next((i for i in sisa_idx if len(daftar_panel[i][1].kolom_kunci) == n_kol), sisa_idx[0])
        peta[sn] = daftar_panel[cocok_i]
        sisa_idx.remove(cocok_i)
    return peta


def _ganti_ttd_pengantar_story(xml_bytes: bytes, baris: list[str]) -> bytes:
    """Perbarui story blok tanda tangan Kata Pengantar / Preface (tempat/tanggal, jabatan, nama kepala)."""
    root = ET.fromstring(xml_bytes)
    contents = [c for c in root.iter("Content") if c.text and c.text.strip()]
    if not contents:
        return xml_bytes
    for i, c in enumerate(contents):
        c.text = baris[i] if i < len(baris) else ""
    return _tulis_xml(root)


def _format_daftar_tim(teks: str) -> str:
    nama = [n.strip() for n in re.split(r"[;\n]+", teks or "") if n.strip()]
    return " • ".join(nama) if nama else "-"


def _ganti_teks_xml_umum(
    raw: str,
    edisi: int,
    wil: dict,
    kat_desain: dict,
    tim: dict,
    story_name: str,
) -> str:
    kab_id = wil.get("nama_kab_lengkap", "Kabupaten Belitung")
    kab_en = wil.get("nama_kab_en", "Belitung Regency")

    out = raw
    # Ganti placeholder 'X' & BPS RI pada Katalog, Tim Penyusun, Half-Title, dan running header/footer
    out = out.replace("Statistik Potensi Desa X 2026", f"Statistik Potensi Desa {kab_id} {edisi}")
    out = out.replace("Statistik Potensi Desa X", f"Statistik Potensi Desa {kab_id}")
    out = out.replace("Village Potential Statistics of X 2026", f"Village Potential Statistics of {kab_en} {edisi}")
    out = out.replace("Village Potential Statistics of X", f"Village Potential Statistics of {kab_en}")
    out = out.replace("STATISTIK POTENSI DESA INDONESIA 2026", f"STATISTIK POTENSI DESA {kab_id.upper()} {edisi}")
    out = out.replace("VILLAGE POTENTIAL STATISTICS OF INDONESIA 2026", f"VILLAGE POTENTIAL STATISTICS OF {kab_en.upper()} {edisi}")
    out = out.replace("Volume 17, 2026", f"Volume {kat_desain.get('volume', 3)}, {edisi}")

    if story_name == "Stories/Story_uec57.xml":
        peny_id = kat_desain.get("penyusun_id") or f"Badan Pusat Statistik {kab_id}"
        peny_en = kat_desain.get("penyusun_en") or f"BPS-Statistics of {kab_en}"
        out = out.replace(">1105014<", f">{kat_desain.get('kode_katalog', '1105014.1902')}<")
        out = out.replace("04300.26027", str(kat_desain.get("nomor_publikasi", "19020.26019")))
        out = out.replace("ISSN. 2714-8521", f"ISSN. {kat_desain.get('issn', '-')}")
        out = out.replace("17,6 cm x 25 cm", str(kat_desain.get("ukuran_buku", "17,6 cm x 25 cm")))
        out = out.replace("Direktorat Statistik Ketahanan Sosial", peny_id)
        out = out.replace("Directorate of Social Resilience Statistics", peny_en)
        out = out.replace("canva.com, chatgpt.com", str(kat_desain.get("sumber_ilustrasi", "canva.com, freepik.com, unsplash.com")))
        out = out.replace("©Badan Pusat Statistik", f"©{peny_id}")
        out = out.replace("Badan Pusat Statistik.", f"{peny_id}.")
        out = out.replace("Badan Pusat Statistik</Content>", f"{peny_id}</Content>")
        out = out.replace("BPS-Statistics Indonesia.", f"{peny_en}.")
        out = out.replace("BPS-Statistics Indonesia</Content>", f"{peny_en}</Content>")

    if story_name == "Stories/Story_uec94.xml":
        out = out.replace("M. Nashrul Wajdi", _format_daftar_tim(tim.get("pengarah", "Baiq Kurniawati")))
        out = out.replace("Budi Santoso", _format_daftar_tim(tim.get("penanggung_jawab", "Irma Setiyani Rahayu")))
        out = out.replace("Mohamad Fadlian Syah", _format_daftar_tim(tim.get("penyunting", "")))
        out = out.replace(
            " Eko Hadi Nurcahyo • Novilya Limayani • Dwi Agus Prastiwi",
            _format_daftar_tim(tim.get("pengolah", "")),
        )
        out = out.replace(" • Astri Pamela Dewi • Elda Herinda Br Tobing • Hamada Syafia", "")
        out = out.replace("Hamada Syafia", _format_daftar_tim(tim.get("penata_letak", "")))

    if story_name == "Stories/Story_uf1ef.xml":
        out = re.sub(
            r"Pada pelaksanaan Pemutakhiran Data Perkembangan Desa[^<]*?Lampiran 1\.",
            f"Cakupan desa/kelurahan yang berhasil dicacah di {kab_id} menurut kecamatan disajikan pada Lampiran 1.",
            out,
        )

    if story_name == "Stories/Story_uf206.xml":
        out = re.sub(
            r"During the implementation of the Village Development Data Update[^<]*?Appendix 1\.",
            f"The coverage of successfully enumerated villages/subdistricts in {kab_en} by district is presented in Appendix 1.",
            out,
        )

    if story_name == "Stories/Story_u19a38.xml":
        out = out.replace(
            "Pemutakhiran Data Perkembangan Desa 2025 (Potensi Desa 2025)",
            f"Pemutakhiran Data Perkembangan Desa {edisi} (Potensi Desa {edisi})",
        )
        out = out.replace(
            "Village Development Data Update 2025 (Potential Village 2025)",
            f"Village Development Data Update {edisi} (Village Potential {edisi})",
        )

    # Ganti tahun 2026 -> edisi aktif pada seluruh teks cerita & master spread (kecuali tautan berkas .png/.pdf)
    if edisi != 2026:
        if story_name.startswith("Stories/"):
            # Ganti tahun lalu (2025 -> edisi-1) lebih dulu sebelum 2026 -> edisi agar tidak tertimpa ganda
            out = out.replace("Peraturan Desa Tahun 2025", f"Peraturan Desa Tahun {edisi - 1}")
            out = out.replace("Village Regulation for 2025", f"Village Regulation for {edisi - 1}")
            out = out.replace("Januari 2025", f"Januari {edisi - 1}")
            out = out.replace("January 2025", f"January {edisi - 1}")
            out = out.replace("PODES2026", f"PODES{edisi}")
            out = out.replace("2026", str(edisi))
        elif story_name.startswith("MasterSpreads/"):
            out = re.sub(r"(?<!PODES )(?<!Podes )2026(?!</Link)", str(edisi), out)

    return out


def susun_idml(
    gudang: GudangData,
    desain: SimpananDesain,
    ringkasan: SimpananRingkasan,
    warna: SimpananWarna,
    edisi: int,
    folder_tujuan: Path,
) -> dict:
    """Susun berkas .idml siap buka di Adobe InDesign beserta folder Links/ dan paket .zip."""
    peringatan: list[str] = []
    folder_tujuan = Path(folder_tujuan)
    folder_tujuan.mkdir(parents=True, exist_ok=True)
    dir_links = folder_tujuan / "Links"
    dir_links.mkdir(parents=True, exist_ok=True)

    template_idml = desain.path_aset("idml_kustom")
    if template_idml is None or not template_idml.exists():
        template_idml = TEMPLATE_BAWAAN / "indesign" / "Publikasi Podes 2026 - Kabko.idml"
    if not template_idml.exists():
        raise FileNotFoundError(f"Template IDML tidak ditemukan: {template_idml}")

    wil = gudang.wilayah(edisi)
    info_desain = desain.baca(edisi)
    teks_ringk = ringkasan.ambil(edisi)
    palet_hex = warna.baca()

    # 1. Siapkan semua berkas aset di folder Links/
    for nama_link, slot in PETA_TAUTAN_SLOT.items():
        p_aset = desain.path_aset(slot)
        if p_aset is None or not p_aset.exists():
            continue
        tujuan_link = dir_links / nama_link
        if nama_link.lower().endswith(".pdf"):
            shutil.copy2(p_aset, tujuan_link)
        else:
            _konversi_ke_png(p_aset, tujuan_link)

    # Salin HEADER & FOOTER PODES 2026 bawaan dari template/indesign/Links/
    dir_links_bawaan = TEMPLATE_BAWAAN / "indesign" / "Links"
    if dir_links_bawaan.exists():
        for aset_hf in dir_links_bawaan.iterdir():
            if aset_hf.is_file():
                shutil.copy2(aset_hf, dir_links / aset_hf.name)

    # Salin opsional Foto Kepala & TTD agar mudah dipasang di InDesign bila diinginkan
    for slot_ops, nama_ops in (("foto_kepala", "Foto Kepala.png"), ("ttd", "Tanda Tangan.png")):
        p_ops = desain.path_aset(slot_ops)
        if p_ops and p_ops.exists():
            _konversi_ke_png(p_ops, dir_links / nama_ops)

    # Hitung jumlah halaman Kuesioner PDF aktif
    p_kues = desain.path_aset("kuesioner")
    n_kues_hal = 0
    if p_kues and p_kues.exists():
        kd = fitz.open(p_kues)
        n_kues_hal = len(kd)
        kd.close()

    # 2. Siapkan peta 72 panel katalog -> data tabel
    daftar_panel: list[tuple[Tabel, PanelTabel, dict]] = []
    for t in gudang.katalog.tabel:
        d_tab = gudang.ambil_tabel(edisi, t.id)
        for pn in t.panel:
            daftar_panel.append((t, pn, d_tab))

    # 3. Proses isi zip template IDML
    entri_baru: dict[str, bytes] = {}
    tabel_terisi = 0
    kues_slot_total = 0

    with zipfile.ZipFile(template_idml, "r") as zin:
        nama_semua = zin.namelist()
        # Pemetaan story_idml -> (Tabel, PanelTabel, data)
        peta_story_tabel: dict[str, tuple[Tabel, PanelTabel, dict]] = {}
        semua_ada = all(pn.story_idml and pn.story_idml in nama_semua for _, pn, _ in daftar_panel)
        if semua_ada:
            for item in daftar_panel:
                peta_story_tabel[item[1].story_idml] = item
        else:
            peta_story_tabel = _petakan_story_tabel_kustom(zin, daftar_panel, peringatan)

        # Hitung peta urutan bingkai <PDF> Kuesioner berdasarkan urutan spread resmi di designmap.xml
        urutan_spread_dmap = _urutan_spread_designmap(zin)
        kues_frame_map: dict[tuple[str, str], int] = {}
        kues_seq = 0
        for sp_name in urutan_spread_dmap:
            if sp_name not in nama_semua:
                continue
            sp_r = ET.fromstring(zin.read(sp_name))
            for pdf_el in sp_r.findall(".//PDF"):
                kues_seq += 1
                kues_frame_map[(sp_name, pdf_el.attrib.get("Self", str(kues_seq)))] = kues_seq
        kues_slot_total = kues_seq

        # Siapkan paragraf Kata Pengantar, Tanda Tangan & Ringkasan Eksekutif
        peng = info_desain["pengantar"]
        kab_id = wil.get("nama_kab_lengkap", "Kabupaten Belitung")
        kab_en = wil.get("nama_kab_en", "Belitung Regency")
        peng_id_txt = (
            peng.get("teks_id", "")
            .replace("{tahun}", str(edisi))
            .replace("{kabupaten}", kab_id)
            .replace("{kabupaten_en}", kab_en)
        )
        peng_en_txt = (
            peng.get("teks_en", "")
            .replace("{tahun}", str(edisi))
            .replace("{kabupaten}", kab_id)
            .replace("{kabupaten_en}", kab_en)
        )
        par_peng_id = [p.strip() for p in re.split(r"\n\s*\n", peng_id_txt) if p.strip()]
        par_peng_en = [p.strip() for p in re.split(r"\n\s*\n", peng_en_txt) if p.strip()]
        par_ringk_id = [p.strip() for p in re.split(r"\n\s*\n", teks_ringk["id"]) if p.strip()]
        par_ringk_en = [p.strip() for p in re.split(r"\n\s*\n", teks_ringk["en"]) if p.strip()]

        tempat = peng.get("tempat", "Belitung")
        bln_id = peng.get("bulan_id", "Desember")
        bln_en = peng.get("bulan_en", "December")
        jab_id = " ".join(x.strip() for x in (peng.get("jabatan_id") or f"Kepala Badan Pusat Statistik {kab_id}").splitlines() if x.strip())
        jab_en_lines = [x.strip() for x in (peng.get("jabatan_en") or f"Chief Statistician\nBPS-Statistics of {kab_en}").splitlines() if x.strip()]
        nama_kep = peng.get("nama_kepala", "Baiq Kurniawati")
        ttd_id_baris = [f"{tempat}, {bln_id} {edisi}", jab_id, nama_kep]
        ttd_en_baris = [
            f"{tempat}, {bln_en} {edisi}",
            jab_en_lines[0] if jab_en_lines else "Chief Statistician",
            jab_en_lines[1] if len(jab_en_lines) > 1 else f"BPS-Statistics of {kab_en}",
            nama_kep,
        ]

        for name in nama_semua:
            raw = zin.read(name)

            if name == "Resources/Graphic.xml":
                entri_baru[name] = _perbarui_warna_graphic(raw, palet_hex)
                continue

            if name in peta_story_tabel:
                t, pn, d_tab = peta_story_tabel[name]
                entri_baru[name] = _isi_tabel_idml(raw, t, pn, d_tab, wil, peringatan)
                tabel_terisi += 1
                continue

            if name == "Stories/Story_u1cfef.xml":
                entri_baru[name] = _ganti_narasi_story(raw, par_peng_id, pertahankan_dropcap=True)
                continue
            if name == "Stories/Story_u1d058.xml":
                entri_baru[name] = _ganti_narasi_story(raw, par_peng_en, pertahankan_dropcap=False)
                continue
            if name in ("Stories/Story_u1d01d.xml", "Stories/Story_ucba.xml"):
                entri_baru[name] = _ganti_ttd_pengantar_story(raw, ttd_id_baris)
                continue
            if name == "Stories/Story_u1d03f.xml":
                entri_baru[name] = _ganti_ttd_pengantar_story(raw, ttd_en_baris)
                continue
            if name == "Stories/Story_ued4f.xml":
                entri_baru[name] = _ganti_narasi_story(raw, par_ringk_id, pertahankan_dropcap=True)
                continue
            if name == "Stories/Story_ued9c.xml":
                entri_baru[name] = _ganti_narasi_story(raw, par_ringk_en, pertahankan_dropcap=True)
                continue

            if name.startswith("Spreads/") or name.startswith("MasterSpreads/"):
                txt = raw.decode("utf-8", errors="ignore")
                txt = _ganti_teks_xml_umum(txt, edisi, wil, info_desain["katalog"], info_desain["tim"], name)

                # Tulis ulang LinkResourceURI agar menunjuk ke folder lokal Links/
                root_sp = ET.fromstring(txt.encode("utf-8"))
                berubah = False
                for link in root_sp.findall(".//Link"):
                    uri = link.attrib.get("LinkResourceURI", "")
                    if not uri:
                        continue
                    decoded = urllib.parse.unquote(uri)
                    basename = decoded.replace("\\", "/").rsplit("/", 1)[-1]
                    if (dir_links / basename).exists():
                        link.attrib["LinkResourceURI"] = f"file:Links/{urllib.parse.quote(basename)}"
                        berubah = True

                # Tautkan halaman Kuesioner berurutan 1..n_kues_hal; hapus bingkai <PDF> berlebih agar tidak menduplikasi halaman terakhir
                if name.startswith("Spreads/") and n_kues_hal > 0:
                    parent_map = {child: parent for parent in root_sp.iter() for child in parent}
                    for pdf_el in list(root_sp.findall(".//PDF")):
                        seq = kues_frame_map.get((name, pdf_el.attrib.get("Self", "")), 0)
                        if seq <= 0:
                            continue
                        if seq > n_kues_hal:
                            par = parent_map.get(pdf_el)
                            if par is not None:
                                par.remove(pdf_el)
                                berubah = True
                        else:
                            attr = pdf_el.find("PDFAttribute")
                            if attr is not None and attr.attrib.get("PageNumber") != str(seq):
                                attr.attrib["PageNumber"] = str(seq)
                                berubah = True

                entri_baru[name] = _tulis_xml(root_sp) if berubah else txt.encode("utf-8")
                continue

            if name.startswith("Stories/") and name.endswith(".xml"):
                txt = raw.decode("utf-8", errors="ignore")
                baru = _ganti_teks_xml_umum(txt, edisi, wil, info_desain["katalog"], info_desain["tim"], name)
                entri_baru[name] = baru.encode("utf-8")
                continue

            entri_baru[name] = raw

    if n_kues_hal > kues_slot_total and kues_slot_total > 0:
        peringatan.append(
            f"Kuesioner PDF memiliki {n_kues_hal} halaman, sedangkan template IDML memiliki {kues_slot_total} bingkai Kuesioner. "
            f"Halaman 1–{kues_slot_total} telah ditautkan otomatis; tambahkan {n_kues_hal - kues_slot_total} halaman di Adobe InDesign "
            f"atau gunakan keluaran PDF langsung yang memuat seluruh {n_kues_hal} halaman."
        )
    elif 0 < n_kues_hal < kues_slot_total:
        peringatan.append(
            f"Kuesioner PDF memiliki {n_kues_hal} halaman (lebih sedikit dari {kues_slot_total} bingkai pada template IDML). "
            f"Halaman 1–{n_kues_hal} ditautkan berurutan dan {kues_slot_total - n_kues_hal} bingkai sisa dikosongkan agar tidak ada halaman ganda."
        )

    # 4. Tulis berkas .idml valid (syarat wajib Adobe IDML: mimetype entri pertama, ZIP_STORED)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", wil.get("nama_kab", "Belitung")).strip("_") or "Belitung"
    idml_path = folder_tujuan / f"Statistik_Potensi_Desa_{slug}_{edisi}.idml"
    tmp_idml = idml_path.with_suffix(".idml.tmp")
    with zipfile.ZipFile(tmp_idml, "w") as zout:
        if "mimetype" in entri_baru:
            zi = zipfile.ZipInfo("mimetype")
            zi.compress_type = zipfile.ZIP_STORED
            zout.writestr(zi, entri_baru["mimetype"])
        for name, data_b in entri_baru.items():
            if name == "mimetype":
                continue
            zout.writestr(name, data_b, compress_type=zipfile.ZIP_DEFLATED)
    os.replace(tmp_idml, idml_path)

    # 5. Kemas paket .zip lengkap (.idml + folder Links/) agar mudah dipindah/dibagikan
    zip_path = folder_tujuan / f"Paket_InDesign_Podes_{slug}_{edisi}.zip"
    tmp_zip = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zp:
        zp.write(idml_path, idml_path.name)
        for lk in sorted(dir_links.iterdir()):
            if lk.is_file():
                zp.write(lk, f"Links/{lk.name}")
    os.replace(tmp_zip, zip_path)

    return {
        "idml": idml_path,
        "folder": folder_tujuan,
        "zip": zip_path,
        "links": dir_links,
        "tabel_terisi": tabel_terisi,
        "peringatan": peringatan,
    }
