"""Penyiap aset & katalog bawaan di folder template/ (hanya dijalankan saat pengembangan).

Mengekstrak dari berkas referensi resmi (tanpa menyentuh data mikro rahasia):
  - template/fonts/               : Montserrat & Segoe UI TTF
  - template/indesign/            : Publikasi Podes 2026 - Kabko.idml + HEADER/FOOTER PNG
  - template/aset_bawaan/         : sampul & 11 pembatas bab bawaan (dari PDF publik 2025) + Kuesioner Podes 2026 kosong
  - template/katalog_podes.json   : 11 Bab, 62 Tabel utama + Lampiran 1 (72 panel), header 1-2 tingkat, alias SPSS, catatan kaki
  - template/skema_mentah.json    : Aturan agregasi data mentah skema 2026 & 2025 + 11 Bab Infografis
  - template/penjelasan_teknis.json : Teks dwibahasa (ID/EN) Penjelasan Teknis Umum, Bab 1–11, & Daftar Pustaka
  - template/desain_bawaan.json   : Bawaan Katalog, Tim Penyusun, Kata Pengantar ID/EN, & acuan angka 2025 Belitung
"""
from __future__ import annotations

import json
import re
import shutil
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import openpyxl
import pymupdf as fitz

AKAR = Path(__file__).resolve().parent.parent
TPL = AKAR / "template"

REF_2026 = AKAR / "Bahan Publikasi Daerah 2026" / "Bahan Publikasi Daerah 2026"
REF_2025 = AKAR / "Publikasi Podes 2025" / "Publikasi Podes 2025"
IDML_2026 = REF_2026 / "InDesign" / "Publikasi Podes 2026 - Kabko.idml"
PDF_2025 = REF_2025 / "1902_Publikasi Podes 2025_Siap Upload.pdf"
XL_2025 = REF_2025 / "Tabel Hasil Olahan Podes 2025_1902.xlsx"
KUESIONER_2026 = AKAR.parent / "Otomasi KDA" / "Podes" / "Kuesioner Podes2026-Desa [Kondisi Infra].pdf"

WILAYAH_BAWAAN = {
    "kode_kab": "1902",
    "nama_kab": "Belitung",
    "nama_kab_lengkap": "Kabupaten Belitung",
    "nama_kab_en": "Belitung Regency",
    "kecamatan": [
        {"kode": "010", "nama": "Membalong"},
        {"kode": "060", "nama": "Tanjungpandan"},
        {"kode": "061", "nama": "Badau"},
        {"kode": "062", "nama": "Sijuk"},
        {"kode": "063", "nama": "Selat Nasik"},
    ],
}

DAFTAR_BAB = [
    {"nomor": 1, "judul_id": "Keterangan Umum Desa", "judul_en": "General Information of the Village", "slot_pembatas": "bab1"},
    {"nomor": 2, "judul_id": "Perumahan dan Lingkungan", "judul_en": "Settlement and Environment", "slot_pembatas": "bab2"},
    {"nomor": 3, "judul_id": "Pendidikan dan Kesehatan", "judul_en": "Education and Health", "slot_pembatas": "bab3"},
    {"nomor": 4, "judul_id": "Angkutan, Komunikasi, dan Informasi", "judul_en": "Transportation, Communication, and Information", "slot_pembatas": "bab4"},
    {"nomor": 5, "judul_id": "Sarana Ekonomi dan Industri", "judul_en": "Economic and Industry Facilities", "slot_pembatas": "bab5"},
    {"nomor": 6, "judul_id": "Keuangan dan Aset Desa", "judul_en": "Village Financial and Assets", "slot_pembatas": "bab6"},
    {"nomor": 7, "judul_id": "Keterangan Pemerintah Desa/Kelurahan", "judul_en": "Village/Subdistrict Government Information", "slot_pembatas": "bab7"},
    {"nomor": 8, "judul_id": "Bencana Alam dan Gangguan Keamanan", "judul_en": "Natural Disaster and Security Disturbance", "slot_pembatas": "bab8"},
    {"nomor": 9, "judul_id": "Infrastruktur Pendidikan", "judul_en": "Education Infrastructure", "slot_pembatas": "bab9"},
    {"nomor": 10, "judul_id": "Infrastruktur Kesehatan", "judul_en": "Health Infrastructure", "slot_pembatas": "bab10"},
    {"nomor": 11, "judul_id": "Infrastruktur Ekonomi", "judul_en": "Economy Infrastructure", "slot_pembatas": "bab11"},
]

# Urutan 72 panel IDML -> (tabel_id, bab, lanjutan, khusus_desa, tahun_offset)
URUTAN_PANEL: list[tuple[str, int, bool, bool, int]] = [
    ("1.1", 1, False, False, 0),
    ("1.2", 1, False, False, 0),
    ("1.3", 1, False, False, 0),
    ("1.4", 1, False, False, 0),
    ("1.5", 1, False, False, 0),
    ("2.1", 2, False, False, 0),
    ("2.2", 2, False, False, 0),
    ("2.3", 2, False, False, 0),
    ("2.3", 2, True, False, 0),
    ("2.4", 2, False, False, 0),
    ("2.5", 2, False, False, 0),
    ("2.6", 2, False, False, 0),
    ("2.7", 2, False, False, 0),
    ("2.8", 2, False, False, 0),
    ("2.8", 2, True, False, 0),
    ("3.1", 3, False, False, 0),
    ("3.2", 3, False, False, 0),
    ("3.2", 3, True, False, 0),
    ("3.3", 3, False, False, 0),
    ("4.1", 4, False, False, 0),
    ("4.2", 4, False, False, 0),
    ("4.3", 4, False, False, 0),
    ("4.4", 4, False, False, 0),
    ("4.5", 4, False, False, 0),
    ("4.6", 4, False, False, 0),
    ("4.7", 4, False, False, 0),
    ("4.8", 4, False, False, 0),
    ("5.1", 5, False, False, 0),
    ("5.2", 5, False, False, 0),
    ("5.3", 5, False, False, 0),
    ("5.4", 5, False, False, 0),
    ("5.5", 5, False, False, 0),
    ("5.6", 5, False, False, 0),
    ("5.7", 5, False, False, 0),
    ("6.1", 6, False, True, 0),
    ("6.2", 6, False, True, 0),
    ("6.3", 6, False, True, 0),
    ("6.3", 6, True, True, 0),
    ("6.4", 6, False, True, -1),
    ("7.1", 7, False, False, 0),
    ("7.2", 7, False, False, 0),
    ("7.3", 7, False, False, 0),
    ("7.4", 7, False, False, 0),
    ("7.5", 7, False, False, 0),
    ("7.5", 7, True, False, 0),
    ("7.6", 7, False, False, 0),
    ("7.6", 7, True, False, 0),
    ("8.1", 8, False, False, 0),
    ("8.2", 8, False, False, 0),
    ("8.2", 8, True, False, 0),
    ("8.3", 8, False, False, 0),
    ("8.3", 8, True, False, 0),
    ("8.4", 8, False, False, 0),
    ("8.4", 8, True, False, 0),
    ("8.5", 8, False, False, 0),
    ("8.6", 8, False, False, 0),
    ("8.7", 8, False, False, 0),
    ("8.8", 8, False, False, 0),
    ("9.1", 9, False, False, 0),
    ("9.2", 9, False, False, 0),
    ("9.3", 9, False, False, 0),
    ("9.4", 9, False, False, 0),
    ("9.5", 9, False, False, 0),
    ("10.1", 10, False, False, 0),
    ("10.2", 10, False, False, 0),
    ("10.3", 10, False, False, 0),
    ("11.1", 11, False, False, 0),
    ("11.2", 11, False, False, 0),
    ("11.3", 11, False, False, 0),
    ("11.4", 11, False, False, 0),
    ("11.5", 11, False, False, 0),
    ("lampiran_1", 0, False, False, 0),
]

# Definisi kunci kolom, hitung, & alias SPSS per tabel (urutan tepat mengikuti kolom data IDML (2)..(N))
# Format tiap tuple: (kunci, hitung, tipe, [alias_spss])
KOLOM_SPEC: dict[str, list[tuple[str, str, str, list[str]]]] = {
    "1.1": [
        ("desa", "", "int", ["desa"]),
        ("kelurahan", "", "int", ["kelurahan"]),
        ("upt_spt", "", "int", ["upt/spt", "upt"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "1.2": [
        ("dalam_hutan", "", "int", ["di dalam kawasan hutan", "dalam hutan"]),
        ("tepi_hutan", "", "int", ["di tepi/sekitar kawasan hutan", "tepi/sekitar hutan"]),
        ("luar_hutan", "", "int", ["di luar kawasan hutan", "luar hutan"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "1.3": [
        ("tepi_laut", "", "int", ["ada", "tepi laut"]),
        ("bukan_tepi_laut", "", "int", ["tidak ada", "bukan tepi laut"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "1.4": [
        ("pertanian", "", "int", ["pertanian"]),
        ("industri", "", "int", ["industri"]),
        ("jasa", "", "int", ["jasa"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "1.5": [
        ("tanaman_pangan", "", "int", ["tanaman pangan"]),
        ("tanaman_hortikultura", "", "int", ["tanaman hortikultura", "hortikultura"]),
        ("tanaman_perkebunan", "", "int", ["tanaman perkebunan", "perkebunan"]),
        ("peternakan", "", "int", ["peternakan"]),
        ("perikanan", "", "int", ["perikanan"]),
        ("kehutanan", "", "int", ["kehutanan"]),
        ("jasa_pertanian", "", "int", ["jasa pertanian"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "2.1": [
        ("pln", "", "int", ["penggunalistrikpln", "listrik pln", "pln"]),
        ("non_pln", "", "int", ["penggunalistriknonpln", "non pln", "non-pln"]),
        ("bukan_pengguna", "", "int", ["bukanpenggunalistrik", "bukan pengguna listrik"]),
    ],
    "2.2": [
        ("listrik_pemerintah", "", "int", ["listrik diusahakan oleh pemerintah", "listrik pemerintah"]),
        ("listrik_non_pemerintah", "", "int", ["listrik diusahakan oleh non pemerintah", "listrik diusahan oleh non pemerintah", "listrik non pemerintah"]),
        ("non_listrik", "", "int", ["non listrik"]),
        ("tidak_ada", "", "int", ["tidak ada", "tdk ada penerangan"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah desa/kelurahan", "jumlah", "total"]),
    ],
    "2.3": [
        ("listrik", "", "int", ["listrik"]),
        ("elpiji_55kg", "", "int", ["elpiji 5,5 kg", "elpiji 5.5 kg"]),
        ("elpiji_12kg", "", "int", ["elpiji 12 kg"]),
        ("elpiji_3kg", "", "int", ["elpiji 3 kg"]),
        ("gas_kota", "", "int", ["gas kota"]),
        ("biogas", "", "int", ["biogas"]),
        ("minyak_tanah", "", "int", ["minyak tanah"]),
        ("briket", "", "int", ["briket"]),
        ("arang", "", "int", ["arang"]),
        ("kayu_bakar", "", "int", ["kayu bakar"]),
        ("lainnya", "", "int", ["lainnya"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "2.4": [
        ("minyak_tanah", "", "int", ["r1001a", "r901a", "minyak tanah"]),
        ("lpg", "", "int", ["r1001b", "r901b", "lpg"]),
        ("tidak_ada", "", "int", ["agen_bahan_bakar", "tidak ada agen", "tidak ada"]),
    ],
    "2.5": [
        ("air", "", "int", ["r508ak2", "r504ak2", "(air)", "pencemaran air"]),
        ("tanah", "", "int", ["r508bk2", "r504bk2", "(tanah)", "pencemaran tanah"]),
        ("udara", "", "int", ["r508ck2", "r504ck2", "(udara)", "pencemaran udara"]),
        ("tidak_ada", "", "int", ["pencemaran", "tidak ada pencemaran"]),
    ],
    "2.6": [
        ("air_rt", "", "int", ["air|rumah tangga", "r508ak3|rumah tangga", "r504ak3|rumah tangga"]),
        ("air_pabrik", "", "int", ["air|pabrik", "r508ak3|pabrik", "r504ak3|pabrik"]),
        ("air_lainnya", "", "int", ["air|lainnya", "r508ak3|lainnya", "r504ak3|lainnya"]),
        ("tanah_rt", "", "int", ["tanah|rumah tangga", "r508bk3|rumah tangga", "r504bk3|rumah tangga"]),
        ("tanah_pabrik", "", "int", ["tanah|pabrik", "r508bk3|pabrik", "r504bk3|pabrik"]),
        ("tanah_lainnya", "", "int", ["tanah|lainnya", "r508bk3|lainnya", "r504bk3|lainnya"]),
        ("udara_rt", "", "int", ["udara|rumah tangga", "r508ck3|rumah tangga", "r504ck3|rumah tangga"]),
        ("udara_pabrik", "", "int", ["udara|pabrik", "r508ck3|pabrik", "r504ck3|pabrik"]),
        ("udara_lainnya", "", "int", ["udara|lainnya", "r508ck3|lainnya", "r504ck3|lainnya"]),
    ],
    "2.7": [
        ("pohon_ada", "", "int", ["penanaman|ada"]),
        ("pohon_tidak", "", "int", ["penanaman|tidak"]),
        ("sampah_ada", "", "int", ["pengolahansampah|ada", "sampah|ada"]),
        ("sampah_tidak", "", "int", ["pengolahansampah|tidak", "sampah|tidak"]),
        ("pupuk_ada", "", "int", ["penggunaanpupuk|ada", "pupuk|ada"]),
        ("pupuk_tidak", "", "int", ["penggunaanpupuk|tidak", "pupuk|tidak"]),
    ],
    "2.8": [
        ("biopori_ada", "", "int", ["biopori|ada"]),
        ("biopori_tidak", "", "int", ["biopori|tidak"]),
        ("energi_ada", "", "int", ["energiterbarukan|ada", "energi|ada"]),
        ("energi_tidak", "", "int", ["energiterbarukan|tidak", "energi|tidak"]),
        ("tanam_ada", "", "int", ["polatanam|ada", "pola tanam|ada"]),
        ("tanam_tidak", "", "int", ["polatanam|tidak", "pola tanam|tidak"]),
        ("hujan_ada", "", "int", ["penampunganair|ada", "air hujan|ada"]),
        ("hujan_tidak", "", "int", ["penampunganair|tidak", "air hujan|tidak"]),
        ("terasering_ada", "", "int", ["terasering|ada"]),
        ("terasering_tidak", "", "int", ["terasering|tidak"]),
    ],
    "3.1": [
        ("tk_ra", "", "int", ["tkra1", "tk/ra"]),
        ("sd_mi", "", "int", ["sdmi1", "sd/mi"]),
        ("smp_mts", "", "int", ["smpmts1", "smp/mts"]),
        ("sma_ma", "", "int", ["smama1", "sma/ma"]),
        ("smk", "", "int", ["smk1", "smk"]),
        ("akademi_pt", "", "int", ["akademi1", "akademi"]),
    ],
    "3.2": [
        ("rs", "", "int", ["rs", "rumah sakit"]),
        ("klinik_utama", "", "int", ["klinikutama", "klinik utama"]),
        ("balai_kesehatan", "", "int", ["balaikesehatan", "balai kesehatan"]),
        ("puskesmas", "", "int", ["puskesmas"]),
        ("pustu", "", "int", ["pustu", "puskesmas pembantu"]),
        ("klinik_pratama", "", "int", ["klinikpratama", "klinik pratama"]),
        ("praktik_dokter", "", "int", ["praktikdokter", "praktik dokter", "praktik mandiri dokter"]),
        ("praktik_bidan", "", "int", ["praktikbidan", "praktik bidan", "praktik mandiri bidan"]),
        ("poskesdes", "", "int", ["poskesdes"]),
        ("polindes", "", "int", ["polindes"]),
        ("apotek", "", "int", ["apotek"]),
        ("toko_obat", "", "int", ["tokoobat", "toko obat", "toko khusus obat"]),
    ],
    "3.3": [
        ("posyandu_1bln", "", "int", ["posyandu1", "sebulan sekali"]),
        ("posyandu_2bln", "", "int", ["posyandu2", "2 bulan"]),
        ("posbindu", "", "int", ["posbindu"]),
    ],
    "4.1": [
        ("darat", "", "int", ["darat"]),
        ("air", "", "int", ["air"]),
        ("darat_air", "", "int", ["darat dan air"]),
        ("udara", "", "int", ["udara"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "4.2": [
        ("tetap_dan_tanpa", "", "int", ["trayek tetap tanpa trayek", "dengan trayek tetap dan tanpa"]),
        ("trayek_tetap", "", "int", ["trayek tetap"]),
        ("tanpa_trayek", "", "int", ["tanpa trayek"]),
        ("tidak_ada", "", "int", ["tidak ada angkot", "tidak ada angkutan"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah desa/kelurahan", "jumlah", "total"]),
    ],
    "4.3": [
        ("ada", "", "int", ["ada"]),
        ("tidak_ada", "", "int", ["tidak ada"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "4.4": [
        ("aspal_beton", "", "int", ["aspal/beton", "aspal"]),
        ("diperkeras", "", "int", ["diperkeras"]),
        ("tanah", "", "int", ["tanah"]),
        ("lainnya", "", "int", ["lainnya"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "4.5": [
        ("ada", "", "int", ["ada"]),
        ("tidak_ada", "", "int", ["tidak", "tidak ada"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "4.6": [
        ("sangat_kuat", "", "int", ["sangat kuat"]),
        ("kuat", "", "int", ["sinyal kuat", "kuat"]),
        ("lemah", "", "int", ["lemah"]),
        ("tidak_ada", "", "int", ["tidak ada sinyal"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "4.7": [
        ("sinyal_5g_4g", "", "int", ["5g/4g/lte"]),
        ("sinyal_3g", "", "int", ["3g/h/h+"]),
        ("sinyal_25g", "", "int", ["2,5g/e/gprs", "2.5g"]),
        ("tidak_ada", "", "int", ["tidak ada sinyal"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "4.8": [
        ("kantor_pos", "", "int", ["kantorpos", "kantor pos"]),
        ("pos_keliling", "", "int", ["pos keliling", "r905b", "r805b"]),
        ("jasa_ekspedisi", "", "int", ["jasaekspedisi", "ekspedisi"]),
    ],
    "5.1": [
        ("minimarket", "", "int", ["minimarket"]),
        ("restoran", "", "int", ["restoran"]),
        ("hotel", "", "int", ["hotel"]),
        ("penginapan", "", "int", ["penginapan"]),
    ],
    "5.2": [
        ("kelompok_toko", "", "int", ["kelompoktoko", "kelompok pertokoan"]),
        ("pasar_permanen", "", "int", ["pasarpermanen", "bangunan permanen"]),
        ("pasar_semi", "", "int", ["pasarsemi", "semi permanen"]),
        ("pasar_tanpa_bangunan", "", "int", ["pasartanpabangunan", "tanpa bangunan"]),
        ("tidak_ada", "", "int", ["nopsrtoko", "tidak ada kelompok"]),
    ],
    "5.3": [
        ("bank_pemerintah", "", "int", ["bankpemerintah", "bank umum pemerintah"]),
        ("bank_swasta", "", "int", ["bankswasta", "bank umum swasta"]),
        ("bpr", "", "int", ["bpr", "bank perkreditan", "bank perekonomian"]),
        ("tidak_ada", "", "int", ["nobank", "tidak ada bank"]),
    ],
    "5.4": [
        ("kud", "", "int", ["kud", "koperasi unit desa"]),
        ("kopinkra", "", "int", ["konpikra", "kopinkra", "industri kecil"]),
        ("kospin", "", "int", ["kospin", "simpan pinjam"]),
        ("koperasi_lainnya", "", "int", ["koperasi_lainnya", "koperasi lainnya"]),
    ],
    "5.5": [
        ("kur", "", "int", ["r1006a", "r904a", "kur", "kredit usaha rakyat"]),
        ("kkpe", "", "int", ["r1006b", "r904b", "kkp-e", "ketahanan pangan"]),
        ("kuk", "", "int", ["r1006c", "r904c", "kuk", "kredit usaha kecil"]),
        ("kube", "", "int", ["r1006d", "r904d", "kube", "kelompok usaha bersama"]),
    ],
    "5.6": [
        ("imk", "", "int", ["industri_mikrokecil", "industri mikro"]),
        ("sentra_industri", "", "int", ["sentra_industri", "sentra industri"]),
    ],
    "5.7": [
        ("ada", "", "int", ["ada"]),
        ("tidak_ada", "", "int", ["tidak ada"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "6.1": [
        ("ada_diperbaharui", "", "int", ["ada, diperbaharui"]),
        ("ada_tidak_diperbaharui", "", "int", ["ada, tidak diperbaharui"]),
        ("tidak_ada", "", "int", ["tidak ada"]),
    ],
    "6.2": [
        ("ada_diperbaharui", "", "int", ["ada, diperbaharui"]),
        ("ada_tidak_diperbaharui", "", "int", ["ada, tidak diperbaharui"]),
        ("tidak_ada", "", "int", ["tidak ada"]),
    ],
    "6.3": [
        ("bumdes", "", "int", ["bumdes", "badan usaha milik desa"]),
        ("tanah_kas", "", "int", ["r1202b", "r1102b", "tanah kas"]),
        ("tambatan_perahu", "", "int", ["r1202c", "r1102c", "tambatan perahu"]),
        ("pasar_desa", "", "int", ["r1202d", "r1102d", "pasar desa", "pasar (pasar"]),
        ("bangunan_desa", "", "int", ["r1202e", "r1102e", "bangunan milik desa"]),
        ("hutan_desa", "", "int", ["r1202f", "r1102f", "hutan milik desa"]),
        ("mata_air", "", "int", ["r1202g", "r1102g", "mata air"]),
        ("tempat_wisata", "", "int", ["r1202h", "r1102h", "tempat wisata"]),
        ("aset_lainnya", "", "int", ["r1202i", "r1102i", "aset desa lainnya", "lainnya"]),
    ],
    "6.4": [
        ("ada", "", "int", ["ada"]),
        ("tidak_ada", "", "int", ["tidak ada"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "7.1": [
        ("kades", "", "int", ["r1401ak2", "r1201ak2", "kepala desa"]),
        ("sekdes", "", "int", ["r1401bk2", "r1201bk2", "sekretaris desa"]),
        ("pelaksana_kewilayahan", "", "int", ["pelaksana_kewilayahan", "pelaksana kewilayahan"]),
        ("pelaksana_teknis", "", "int", ["pelaksana_teknis", "pelaksana teknis"]),
    ],
    "7.2": [
        ("kades_l", "", "int", ["r1401ak4|laki-laki", "r1201ak4|laki-laki", "kepala desa|laki-laki"]),
        ("kades_p", "", "int", ["r1401ak4|perempuan", "r1201ak4|perempuan", "kepala desa|perempuan"]),
        ("kades_jml", "jumlah_grup", "int", ["r1401ak4|jumlah", "r1201ak4|jumlah", "kepala desa|jumlah"]),
        ("sekdes_l", "", "int", ["r1401bk4|laki-laki", "r1201bk4|laki-laki", "sekretaris|laki-laki"]),
        ("sekdes_p", "", "int", ["r1401bk4|perempuan", "r1201bk4|perempuan", "sekretaris|perempuan"]),
        ("sekdes_jml", "jumlah_grup", "int", ["r1401bk4|jumlah", "r1201bk4|jumlah", "sekretaris|jumlah"]),
    ],
    "7.3": [
        ("u_le24", "", "int", ["0-24", "≤ 24", "<= 24"]),
        ("u_25_34", "", "int", ["25-34", "25 – 34"]),
        ("u_35_44", "", "int", ["35-44", "35 – 44"]),
        ("u_45_54", "", "int", ["45-54", "45 – 54"]),
        ("u_55p", "", "int", ["55+"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "7.4": [
        ("u_le24", "", "int", ["0-24", "≤ 24", "<= 24"]),
        ("u_25_34", "", "int", ["25-34", "25 – 34"]),
        ("u_35_44", "", "int", ["35-44", "35 – 44"]),
        ("u_45_54", "", "int", ["45-54", "45 – 54"]),
        ("u_55p", "", "int", ["55+"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "7.5": [
        ("tidak_sekolah", "", "int", ["tidak pernah sekolah"]),
        ("tidak_tamat_sd", "", "int", ["tidak tamat sd"]),
        ("sd", "", "int", ["tamat sd", "sd dan sederajat"]),
        ("smp", "", "int", ["smp/sederajat", "smp dan sederajat"]),
        ("sma", "", "int", ["smu/sederajat", "smu dan sederajat", "sma"]),
        ("d3", "", "int", ["akademi/diii", "akademi/diploma iii"]),
        ("s1", "", "int", ["diploma iv/s1"]),
        ("s2", "", "int", ["s2"]),
        ("s3", "", "int", ["s3"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "7.6": [
        ("tidak_sekolah", "", "int", ["tidak pernah sekolah"]),
        ("tidak_tamat_sd", "", "int", ["tidak tamat sd"]),
        ("sd", "", "int", ["tamat sd", "sd dan sederajat"]),
        ("smp", "", "int", ["smp/sederajat", "smp dan sederajat"]),
        ("sma", "", "int", ["smu/sederajat", "smu dan sederajat", "sma"]),
        ("d3", "", "int", ["akademi/diii", "akademi/diploma iii"]),
        ("s1", "", "int", ["diploma iv/s1"]),
        ("s2", "", "int", ["s2"]),
        ("s3", "", "int", ["s3"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "8.1": [
        ("peringatan_bencana", "", "int", ["r602a", "peringatan dini bencana"]),
        ("peringatan_tsunami", "", "int", ["r602b", "peringatan dini tsunami"]),
        ("perlengkapan_keselamatan", "", "int", ["r602c", "perlengkapan keselamatan"]),
        ("rambu_evakuasi", "", "int", ["r602d", "rambu", "jalur evakuasi"]),
        ("normalisasi_sungai", "", "int", ["r602e", "pembuatan, perawatan", "normalisasi"]),
    ],
    "8.2": [
        ("tanah_longsor", "", "int", ["r601ak2", "tanah longsor"]),
        ("banjir", "", "int", ["r601bk2", "bencana banjir"]),
        ("banjir_bandang", "", "int", ["r601ck2", "banjir bandang"]),
        ("gempa_bumi", "", "int", ["r601dk2", "gempa bumi"]),
        ("tsunami", "", "int", ["r601ek2", "tsunami"]),
        ("gelombang_pasang", "", "int", ["r601fk2", "gelombang pasang"]),
        ("angin_puyuh", "", "int", ["r601gk2", "angin puyuh"]),
        ("gunung_meletus", "", "int", ["r601hk2", "gunung meletus", "letusan gunung"]),
        ("karhutla", "", "int", ["r601ik2", "kebakaran hutan"]),
        ("kekeringan", "", "int", ["r601jk2", "kekeringan"]),
        ("abrasi", "", "int", ["r601kk2", "abrasi"]),
        ("tidak_ada", "", "int", ["tanpa_bencana", "tidak ada bencana"]),
    ],
    "8.3": [
        ("penggundulan_hutan", "", "int", ["r603a", "penggundulan hutan"]),
        ("pupuk_kimia", "", "int", ["r603b", "pupuk kimia"]),
        ("bakar_sampah", "", "int", ["r603c", "pembakaran", "perilaku"]),
        ("pabrik_industri", "", "int", ["r603d", "jumlah pabrik"]),
        ("kendaraan_roda4", "", "int", ["r603e", "kendaraan", "jumlah warga"]),
    ],
    "8.4": [
        ("kelangkaan_air", "", "int", ["kelangkaan_air", "kelangkaan air"]),
        ("sulit_bertani", "", "int", ["sulit_bertani", "kesulitan bertani"]),
        ("hilang_matapencaharian", "", "int", ["hilang_matapencaharian", "kehilangan mata"]),
        ("gangguan_kesehatan", "", "int", ["gangguan_kesehatan", "gangguan kesehatan"]),
        ("kerusakan_rumah", "", "int", ["kerusakan_rumah", "kerusakan rumah"]),
        ("gagal_panen", "", "int", ["gagal_panen", "gagal panen"]),
    ],
    "8.5": [
        ("ada", "", "int", ["ada"]),
        ("tidak_ada", "", "int", ["tidak ada"]),
        ("jumlah", "jumlah_baris", "int", ["jumlah", "total"]),
    ],
    "8.6": [
        ("meninggal_ada", "", "int", ["meninggal|ada", "r1101c1|ada", "r1001c1|ada"]),
        ("meninggal_tidak", "", "int", ["meninggal|tidak", "r1101c1|tidak", "r1001c1|tidak"]),
        ("meninggal_jml", "jumlah_grup", "int", ["meninggal|jumlah", "r1101c1|jumlah", "r1001c1|jumlah"]),
        ("luka_ada", "", "int", ["luka|ada", "r1101c2|ada", "r1001c2|ada"]),
        ("luka_tidak", "", "int", ["luka|tidak", "r1101c2|tidak", "r1001c2|tidak"]),
        ("luka_jml", "jumlah_grup", "int", ["luka|jumlah", "r1101c2|jumlah", "r1001c2|jumlah"]),
    ],
    "8.7": [
        ("aparat_keamanan", "", "int", ["inisiator_aparat_keamanan", "aparat keamanan"]),
        ("aparat_pemerintah", "", "int", ["inisiator_aparat_pemerintah", "aparat pemerintah"]),
        ("tokoh_masyarakat", "", "int", ["inisiator_tokoh_masyarakat", "tokoh masyarakat"]),
        ("tokoh_agama", "", "int", ["inisiator_tokoh_agama", "tokoh agama"]),
        ("lainnya", "", "int", ["inisiator_lainnya", "lainnya"]),
        ("tidak_ada", "", "int", ["inisiator_tidakada", "tidak ada inisiator"]),
    ],
    "8.8": [
        ("pos_keamanan", "", "int", ["r1103a", "r1003a", "pos keamanan", "pembangunan"]),
        ("regu_keamanan", "", "int", ["r1103b", "r1003b", "regu keamanan", "pembentukan"]),
        ("hansip_linmas", "", "int", ["r1103c", "r1003c", "hansip", "penambahan"]),
        ("pelaporan_tamu", "", "int", ["r1103d", "r1003d", "pelaporan tamu"]),
        ("siskamling", "", "int", ["r1103e", "r1003e", "pengaktifan sistem"]),
    ],
    "9.1": [
        ("sd_negeri", "", "int", ["jumlah sd negeri", "r701ck2"]),
        ("sd_swasta", "", "int", ["jumlah sd swasta", "r701ck7", "r701ck3"]),
        ("sd_jml", "jumlah_grup", "int", ["total_sd"]),
        ("mi_negeri", "", "int", ["jumlah mi negeri", "r701dk2"]),
        ("mi_swasta", "", "int", ["jumlah mi swasta", "r701dk7", "r701dk3"]),
        ("mi_jml", "jumlah_grup", "int", ["total_mi"]),
        ("sdmi_negeri", "sum:sd_negeri,mi_negeri", "int", ["sdmi_negeri"]),
        ("sdmi_swasta", "sum:sd_swasta,mi_swasta", "int", ["sdmi_swasta"]),
        ("sdmi_jml", "sum:sd_negeri,sd_swasta,mi_negeri,mi_swasta", "int", ["total_sdmi"]),
    ],
    "9.2": [
        ("smp_negeri", "", "int", ["jumlah smp negeri", "r701ek2"]),
        ("smp_swasta", "", "int", ["jumlah smp swasta", "r701ek7", "r701ek3"]),
        ("smp_jml", "jumlah_grup", "int", ["total_smp"]),
        ("mts_negeri", "", "int", ["jumlah mts negeri", "r701fk2"]),
        ("mts_swasta", "", "int", ["jumlah mts swasta", "r701fk7", "r701fk3"]),
        ("mts_jml", "jumlah_grup", "int", ["total_mts"]),
        ("smpmts_negeri", "sum:smp_negeri,mts_negeri", "int", ["smpmts_negeri"]),
        ("smpmts_swasta", "sum:smp_swasta,mts_swasta", "int", ["smpmts_swasta"]),
        ("smpmts_jml", "sum:smp_negeri,smp_swasta,mts_negeri,mts_swasta", "int", ["total_smpmts"]),
    ],
    "9.3": [
        ("sma_negeri", "", "int", ["jumlah sma negeri", "r701gk2"]),
        ("sma_swasta", "", "int", ["jumlah sma swasta", "r701gk7", "r701gk3"]),
        ("sma_jml", "jumlah_grup", "int", ["total_sma"]),
        ("ma_negeri", "", "int", ["jumlah ma negeri", "r701hk2"]),
        ("ma_swasta", "", "int", ["jumlah ma swasta", "r701hk7", "r701hk3"]),
        ("ma_jml", "jumlah_grup", "int", ["total_ma"]),
        ("smama_negeri", "sum:sma_negeri,ma_negeri", "int", ["smama_negeri"]),
        ("smama_swasta", "sum:sma_swasta,ma_swasta", "int", ["smama_swasta"]),
        ("smama_jml", "sum:sma_negeri,sma_swasta,ma_negeri,ma_swasta", "int", ["total_smama"]),
    ],
    "9.4": [
        ("smk_negeri", "", "int", ["jumlah smk negeri", "r701ik2"]),
        ("smk_swasta", "", "int", ["jumlah smk swasta", "r701ik7", "r701ik3"]),
        ("jumlah", "jumlah_baris", "int", ["total_smk", "jumlah"]),
    ],
    "9.5": [
        ("pt_negeri", "", "int", ["tinggi negeri", "r701jk2"]),
        ("pt_swasta", "", "int", ["tinggi swasta", "r701jk7", "r701jk3"]),
        ("jumlah", "jumlah_baris", "int", ["total_akademi_pt", "jumlah"]),
    ],
    "10.1": [
        ("rs", "", "int", ["rumah sakit", "r704ak2", "r702ak2"]),
        ("klinik_utama", "", "int", ["klinik utama", "r704bk2", "r702bk2"]),
        ("balai_kesehatan", "", "int", ["balai kesehatan", "r704ck2", "r702ck2"]),
    ],
    "10.2": [
        ("rawat_inap", "", "int", ["dengan rawat inap", "r704dk2", "r702dk2"]),
        ("tanpa_rawat_inap", "", "int", ["tanpa rawat inap", "r704ek2", "r702ek2"]),
        ("jumlah", "jumlah_baris", "int", ["total_puskesmas", "jumlah"]),
    ],
    "10.3": [
        ("klinik_pratama", "", "int", ["klinik pratama", "r704gk2", "r702gk2"]),
        ("praktik_dokter", "", "int", ["praktik mandiri dokter", "praktik dokter", "r704hk2", "r702hk2"]),
        ("praktik_bidan", "", "int", ["praktik mandiri bidan", "praktik bidan", "r704ik2", "r702ik2"]),
        ("apotek", "", "int", ["apotek", "r704lk2", "r702lk2"]),
    ],
    "11.1": [
        ("kelompok_toko", "", "int", ["kelompok pertokoan", "r1007ak2", "r905ak2"]),
        ("pasar_permanen", "", "int", ["bangunan permanen", "r1007bk2", "r905bk2"]),
        ("pasar_semi", "", "int", ["semi permanen", "r1007ck2", "r905ck2"]),
        ("pasar_tanpa_bangunan", "", "int", ["tanpa bangunan", "r1007dk2", "r905dk2"]),
    ],
    "11.2": [
        ("minimarket", "", "int", ["minimarket", "r1007ek2", "r905ek2"]),
        ("restoran", "", "int", ["restoran", "r1007fk2", "r905fk2"]),
    ],
    "11.3": [
        ("hotel", "", "int", ["hotel", "r1007hk2", "r905hk2"]),
        ("penginapan", "", "int", ["penginapan", "r1007ik2", "r905ik2"]),
    ],
    "11.4": [
        ("bank_pemerintah", "", "int", ["total_bankpemerintah", "r902a1", "bank umum pemerintah"]),
        ("bank_swasta", "", "int", ["total_bankswasta", "r902a2", "bank umum swasta"]),
        ("bpr", "", "int", ["total_bpr", "r902a3", "bank perekonomian"]),
    ],
    "11.5": [
        ("kud", "", "int", ["kud", "unit desa", "r1005b", "r903a"]),
        ("kopinkra", "", "int", ["kopinkra", "industri kecil", "r1005c", "r903b"]),
        ("kospin", "", "int", ["kospin", "simpan pinjam", "r1005d", "r903c"]),
        ("koperasi_lainnya", "", "int", ["lainnya", "r1005e", "r903d"]),
    ],
    "lampiran_1": [
        ("berhasil", "", "int", ["berhasil dicacah"]),
        ("tidak_berhasil", "", "int", ["tidak berhasil dicacah"]),
        ("jumlah", "jumlah_grup", "int", ["jumlah"]),
        ("persen_berhasil", "persen_cakupan", "persen", ["persentase berhasil"]),
        ("persen_tidak", "persen_tidak", "persen", ["persentase tidak"]),
        ("persen_total", "persen_total", "persen", ["persentase jumlah"]),
    ],
}

PENJELASAN_STORIES = {
    "umum": ("Stories/Story_uf1ef.xml", "Stories/Story_uf206.xml"),
    "bab1": ("Stories/Story_uf32e.xml", "Stories/Story_uf346.xml"),
    "bab2": ("Stories/Story_uf460.xml", "Stories/Story_uf477.xml"),
    "bab3": ("Stories/Story_u10f52.xml", "Stories/Story_u10f69.xml"),
    "bab4": ("Stories/Story_u113e8.xml", "Stories/Story_u113ff.xml"),
    "bab5": ("Stories/Story_u11cbe.xml", "Stories/Story_u11cd5.xml"),
    "bab6": ("Stories/Story_u11f56.xml", "Stories/Story_u11f6d.xml"),
    "bab7": ("Stories/Story_u12605.xml", "Stories/Story_u1261c.xml"),
    "bab8": ("Stories/Story_u1315e.xml", "Stories/Story_u13175.xml"),
    "bab9": ("Stories/Story_u182a5.xml", "Stories/Story_u182bc.xml"),
    "bab10": ("Stories/Story_u1837c.xml", "Stories/Story_u18393.xml"),
    "bab11": ("Stories/Story_u1401b.xml", "Stories/Story_u14032.xml"),
}

SLOT_HALAMAN_PDF25 = {
    "sampul_depan": 1,
    "judul_dalam": 3,
    "bab1": 27,
    "bab2": 39,
    "bab3": 57,
    "bab4": 69,
    "bab5": 83,
    "bab6": 95,
    "bab7": 103,
    "bab8": 115,
    "bab9": 135,
    "bab10": 145,
    "bab11": 155,
    "pembatas_lampiran": 167,
    "sampul_belakang": 180,
}


def _split_id_en_cell(cell: ET.Element) -> tuple[str, str]:
    id_parts, en_parts = [], []
    for psr in cell.findall(".//ParagraphStyleRange"):
        ps = psr.attrib.get("AppliedParagraphStyle", "").lower()
        for csr in psr.findall(".//CharacterStyleRange"):
            fstyle = csr.attrib.get("FontStyle", "").lower()
            txts = [c.text for c in csr.findall(".//Content") if c.text]
            t = " ".join(" ".join(txts).split())
            if not t:
                continue
            if "eng" in ps or "italic" in fstyle:
                en_parts.append(t)
            else:
                id_parts.append(t)
    return " ".join(id_parts).strip(), " ".join(en_parts).strip()


def _extract_story_id_en(root: ET.Element) -> tuple[str, str]:
    id_parts, en_parts = [], []
    for psr in root.findall(".//ParagraphStyleRange"):
        ps = psr.attrib.get("AppliedParagraphStyle", "").lower()
        t = " ".join(" ".join(c.text for c in psr.iter("Content") if c.text).split())
        if not t:
            continue
        if "eng" in ps:
            en_parts.append(t)
        else:
            id_parts.append(t)
    return " ".join(id_parts).strip(), " ".join(en_parts).strip()


def _extract_paragraphs(root: ET.Element) -> list[dict]:
    """Ekstrak paragraf Penjelasan Teknis dengan memecah tiap <Br/> dan mempertahankan level poin."""
    hasil = []
    for psr in root.findall(".//ParagraphStyleRange"):
        ps = psr.attrib.get("AppliedParagraphStyle", "").lower()
        parags: list[list[str]] = [[]]
        for elem in psr.iter():
            tag = elem.tag.split("}")[-1]
            if tag == "Br":
                parags.append([])
            elif tag == "Content" and elem.text:
                parags[-1].append(elem.text)
        for bagian in parags:
            t = " ".join("".join(bagian).split())
            if not t:
                continue
            # Ganti tahun 2026 menjadi token {tahun} pada konteks Podes 2026 (bukan nomor UU/PP)
            t = re.sub(r"\b(Podes|Desa|Potential|Update|Indonesia|Provinsi)\s+2026\b", r"\1 {tahun}", t)
            t = re.sub(r"2026\s*\(Potensi Desa 2026\)", "{tahun} (Potensi Desa {tahun})", t)
            t = re.sub(r"2026\s*\(Village Potential 2026\)", "{tahun} (Village Potential {tahun})", t)
            level = "sub" if ("sub" in ps or re.match(r"^[a-z]\.\s", t)) else "item"
            if "judul" in ps:
                level = "judul"
            hasil.append({"level": level, "teks": t})
    return hasil


def _tf_side(tf: ET.Element) -> str:
    tr = tf.attrib.get("ItemTransform", "1 0 0 1 0 0").split()
    tx = float(tr[4]) if len(tr) >= 5 else 0.0
    pts = [float(p.attrib["Anchor"].split()[0]) for p in tf.findall(".//PathPointType")]
    return "L" if (tx + (min(pts) if pts else 0.0)) < 0 else "R"


def _tf_y(tf: ET.Element) -> float:
    tr = tf.attrib.get("ItemTransform", "1 0 0 1 0 0").split()
    ty = float(tr[5]) if len(tr) >= 6 else 0.0
    pts = [float(p.attrib["Anchor"].split()[1]) for p in tf.findall(".//PathPointType")]
    return ty + (min(pts) if pts else 0.0)


def _salin_font_dan_indesign() -> None:
    font_dir = TPL / "fonts"
    font_dir.mkdir(parents=True, exist_ok=True)
    # Ekstrak Montserrat static TTF & Segoe UI TTF
    with zipfile.ZipFile(REF_2026 / "InDesign" / "Fonts" / "Montserrat.zip") as zf:
        pilih = {
            "Montserrat-Regular.ttf",
            "Montserrat-Italic.ttf",
            "Montserrat-SemiBold.ttf",
            "Montserrat-SemiBoldItalic.ttf",
            "Montserrat-Bold.ttf",
            "Montserrat-BoldItalic.ttf",
        }
        for name in zf.namelist():
            bn = Path(name).name
            if bn in pilih and "/static/" in name:
                (font_dir / bn).write_bytes(zf.read(name))
    with zipfile.ZipFile(REF_2026 / "InDesign" / "Fonts" / "segoe-ui.zip") as zf:
        for name in zf.namelist():
            if name.lower().endswith(".ttf"):
                (font_dir / Path(name).name).write_bytes(zf.read(name))

    idml_dir = TPL / "indesign"
    links_dir = idml_dir / "Links"
    links_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(IDML_2026, idml_dir / "Publikasi Podes 2026 - Kabko.idml")
    for fn in ("HEADER PODES 2026.png", "FOOTER PODES 2026.png"):
        src = REF_2026 / "InDesign" / "Links" / fn
        if src.exists():
            shutil.copy2(src, links_dir / fn)


def _ekstrak_aset_bawaan() -> None:
    aset_dir = TPL / "aset_bawaan"
    aset_dir.mkdir(parents=True, exist_ok=True)
    # Ekstrak gambar halaman penuh bawaan dari PDF publik 2025 (1408x2000)
    doc = fitz.open(PDF_2025)
    for slot, pno in SLOT_HALAMAN_PDF25.items():
        page = doc[pno - 1]
        imgs = page.get_images(full=True)
        if imgs:
            base = doc.extract_image(imgs[0][0])
            ext = "jpg" if base["ext"] == "jpeg" else base["ext"]
            # Hapus ekstensi lama jika ada
            for lama in aset_dir.glob(f"{slot}.*"):
                lama.unlink()
            (aset_dir / f"{slot}.{ext}").write_bytes(base["image"])
    doc.close()

    # Salin Kuesioner Podes 2026 kosong (publik) bila tersedia
    if KUESIONER_2026.exists():
        shutil.copy2(KUESIONER_2026, aset_dir / "kuesioner_2026.pdf")


def _bangun_katalog_dari_idml() -> dict:
    with zipfile.ZipFile(IDML_2026) as zf:
        dm = ET.fromstring(zf.read("designmap.xml"))
        spread_srcs = [
            el.attrib["src"]
            for el in dm.iter()
            if el.tag.endswith("Spread") and el.attrib.get("src", "").startswith("Spreads/")
        ]
        stories: dict[str, tuple[str, ET.Element]] = {}
        for st in zf.namelist():
            if st.startswith("Stories/"):
                root = ET.fromstring(zf.read(st))
                s_el = root.find(".//Story")
                if s_el is not None:
                    stories[s_el.attrib.get("Self", "")] = (st, root)

        panels_raw = []
        for sp_src in spread_srcs:
            sp_xml = ET.fromstring(zf.read(sp_src))
            for side in ("L", "R"):
                tfs = [tf for tf in sp_xml.iter("TextFrame") if _tf_side(tf) == side]
                if not tfs:
                    continue
                tfs.sort(key=_tf_y)
                tbl_tf = None
                for tf in tfs:
                    sid = tf.attrib.get("ParentStory", "")
                    if sid in stories and stories[sid][1].find(".//Table") is not None:
                        tbl_tf = tf
                        break
                if tbl_tf is None:
                    continue

                judul_id, judul_en = "", ""
                catatan_id, catatan_en = "", ""
                for tf in tfs:
                    if tf is tbl_tf:
                        continue
                    sid = tf.attrib.get("ParentStory", "")
                    if sid not in stories:
                        continue
                    _, st_root = stories[sid]
                    tid, ten = _extract_story_id_en(st_root)
                    if tid.startswith("Banyaknya") or tid.startswith("Realisasi"):
                        judul_id, judul_en = tid, ten
                    elif tid.startswith("Catatan:"):
                        catatan_id = tid
                    elif ten.startswith("Note:"):
                        catatan_en = ten

                st_name, st_root = stories[tbl_tf.attrib["ParentStory"]]
                tbl = st_root.find(".//Table")
                ncols = int(tbl.attrib["ColumnCount"])
                widths = [round(float(c.attrib.get("SingleColumnWidth", 60.0)), 1) for c in tbl.findall("Column")]
                cells: dict[tuple[int, int], tuple[int, int, str, str]] = {}
                for cell in tbl.findall("Cell"):
                    c_i, r_i = (int(x) for x in cell.attrib["Name"].split(":"))
                    cs = int(cell.attrib.get("ColumnSpan", 1))
                    rs = int(cell.attrib.get("RowSpan", 1))
                    cells[(r_i, c_i)] = (cs, rs, *_split_id_en_cell(cell))
                r_num = 1
                for r_i in range(5):
                    if any(re.fullmatch(r"\(\d+\)", cells.get((r_i, c), (1, 1, "", ""))[2]) for c in range(ncols)):
                        r_num = r_i
                        break

                # Ekstrak kolom leaf non-spacer (c >= 1, lebar > 5 pt)
                grup_per_col: dict[int, tuple[str, str]] = {}
                if r_num >= 2:
                    for c_i in range(1, ncols):
                        if (0, c_i) in cells:
                            cs, rs, gid, gen = cells[(0, c_i)]
                            if rs == 1 and cs >= 2:
                                for span_c in range(c_i, c_i + cs):
                                    grup_per_col[span_c] = (gid, gen)
                leaf_cols = []
                for c_i in range(1, ncols):
                    if widths[c_i] <= 5.0:
                        continue
                    if r_num >= 2 and (1, c_i) in cells:
                        _, _, lid, len_ = cells[(1, c_i)]
                        gid, gen = grup_per_col.get(c_i, ("", ""))
                    else:
                        _, _, lid, len_ = cells.get((0, c_i), (1, 1, "", ""))
                        gid, gen = "", ""
                    leaf_cols.append({
                        "label_id": lid,
                        "label_en": len_,
                        "grup_id": gid,
                        "grup_en": gen,
                        "lebar": widths[c_i],
                    })
                panels_raw.append({
                    "story_idml": st_name,
                    "lebar_kec": widths[0],
                    "judul_id": judul_id,
                    "judul_en": judul_en,
                    "catatan_id": catatan_id,
                    "catatan_en": catatan_en,
                    "leaf_cols": leaf_cols,
                })

    assert len(panels_raw) == len(URUTAN_PANEL), f"Jumlah panel IDML {len(panels_raw)} != {len(URUTAN_PANEL)}"

    tabel_map: dict[str, dict] = {}
    tabel_urutan: list[str] = []
    for idx, (raw, (tid, bab, lanj, khusus_desa, tahun_off)) in enumerate(zip(panels_raw, URUTAN_PANEL)):
        if tid not in tabel_map:
            tabel_urutan.append(tid)
            # Normalisasi tahun di judul ke {tahun}
            jid = re.sub(r",\s*2026\b", ", {tahun}", raw["judul_id"])
            jid = re.sub(r"Tahun\s+2025\b", "Tahun {tahun}", jid)
            jid = re.sub(r"Desa 2026 \(Potensi Desa 2026\)", "Desa {tahun} (Potensi Desa {tahun})", jid)
            jen = re.sub(r",\s*2026\b", ", {tahun}", raw["judul_en"])
            jen = re.sub(r"for\s+2025\b", "for {tahun}", jen)
            jen = re.sub(r"Update 2026 \(Village Potential 2026\)", "Update {tahun} (Village Potential {tahun})", jen)
            tabel_map[tid] = {
                "id": tid,
                "bab": bab,
                "judul_id": jid,
                "judul_en": jen,
                "baris_total": True,
                "catatan_id": raw["catatan_id"],
                "catatan_en": raw["catatan_en"],
                "khusus_desa": khusus_desa,
                "tahun_offset": tahun_off,
                "kolom_raw": [],
                "panel_raw": [],
            }
        else:
            if raw["catatan_id"] and not tabel_map[tid]["catatan_id"]:
                tabel_map[tid]["catatan_id"] = raw["catatan_id"]
            if raw["catatan_en"] and not tabel_map[tid]["catatan_en"]:
                tabel_map[tid]["catatan_en"] = raw["catatan_en"]
        start_col = len(tabel_map[tid]["kolom_raw"])
        tabel_map[tid]["kolom_raw"].extend(raw["leaf_cols"])
        tabel_map[tid]["panel_raw"].append({
            "index": len(tabel_map[tid]["panel_raw"]),
            "lanjutan": lanj,
            "start": start_col,
            "count": len(raw["leaf_cols"]),
            "lebar_kolom_kec": raw["lebar_kec"],
            "story_idml": raw["story_idml"],
        })

    tabel_final = []
    for tid in tabel_urutan:
        item = tabel_map[tid]
        spec = KOLOM_SPEC[tid]
        assert len(spec) == len(item["kolom_raw"]), f"Tabel {tid}: spec {len(spec)} != raw {len(item['kolom_raw'])}"
        kols = []
        for i, (rcol, (kunci, hitung, tipe, aliases)) in enumerate(zip(item["kolom_raw"], spec)):
            kols.append({
                "kunci": kunci,
                "nomor": i + 2,
                "label_id": rcol["label_id"],
                "label_en": rcol["label_en"],
                "grup_id": rcol["grup_id"],
                "grup_en": rcol["grup_en"],
                "lebar": rcol["lebar"],
                "tipe": tipe,
                "alias_spss": aliases,
                "hitung": hitung,
            })
        panels = []
        for pr in item["panel_raw"]:
            ck = [kols[j]["kunci"] for j in range(pr["start"], pr["start"] + pr["count"])]
            panels.append({
                "index": pr["index"],
                "lanjutan": pr["lanjutan"],
                "kolom_kunci": ck,
                "lebar_kolom_kec": pr["lebar_kolom_kec"],
                "story_idml": pr["story_idml"],
            })
        # Normalisasi tahun pada catatan kaki
        cid = item["catatan_id"].replace("2025 - May 2026", "{tahun_lalu} – Mei {tahun}").replace("Podes 2026", "Podes {tahun}")
        cen = item["catatan_en"].replace("January 2025 - May 2026", "January {tahun_lalu} – May {tahun}").replace("Podes 2026", "Podes {tahun}")
        tabel_final.append({
            "id": tid,
            "bab": item["bab"],
            "judul_id": item["judul_id"],
            "judul_en": item["judul_en"],
            "baris_total": item["baris_total"],
            "catatan_id": cid,
            "catatan_en": cen,
            "khusus_desa": item["khusus_desa"],
            "tahun_offset": item["tahun_offset"],
            "kolom": kols,
            "panel": panels,
        })

    return {
        "versi": 1,
        "wilayah_bawaan": WILAYAH_BAWAAN,
        "bab": DAFTAR_BAB,
        "tabel": tabel_final,
    }


def _bangun_penjelasan_teknis() -> dict:
    def _bersihkan_item(daftar: list[dict], bahasa: str) -> list[dict]:
        out: list[dict] = []
        for ent in daftar:
            t = ent["teks"].strip()
            # Hapus kutip ganda tersesat di akhir teks hasil ekstraksi IDML
            if t.endswith('"') and t.count('"') % 2 == 1:
                t = t[:-1].rstrip()
            # Ganti kalimat nasional '64 desa/kelurahan ... provinsi' menjadi cakupan kabupaten/kecamatan
            if bahasa == "id" and "64 desa/kelurahan" in t:
                t = "Cakupan desa/kelurahan yang berhasil dicacah di {kabupaten} menurut kecamatan disajikan pada Lampiran 1."
            if bahasa == "en" and "64 villages/subdistricts" in t:
                t = re.sub(
                    r"During the implementation of the Village Development Data Update.*?Appendix 1\.",
                    "The coverage of successfully enumerated villages/subdistricts in {kabupaten_en} by district is presented in Appendix 1.",
                    t,
                )
            if bahasa == "en":
                t = t.replace("April - Mei ", "April - May ")
            # Templatkan seluruh sisa referensi tahun 2026
            t = (
                t.replace("PODES2026", "PODES{tahun}")
                .replace("Mei 2026", "Mei {tahun}")
                .replace("May 2026", "May {tahun}")
                .replace("Province 2026", "Province {tahun}")
                .replace("2026", "{tahun}")
            )
            out.append({"level": ent["level"], "teks": t})
        return out

    hasil: dict[str, dict] = {}
    with zipfile.ZipFile(IDML_2026) as zf:
        for kunci, (st_id, st_en) in PENJELASAN_STORIES.items():
            hasil[kunci] = {
                "id": _bersihkan_item(_extract_paragraphs(ET.fromstring(zf.read(st_id))), "id"),
                "en": _bersihkan_item(_extract_paragraphs(ET.fromstring(zf.read(st_en))), "en"),
            }
        # Daftar Pustaka
        dp_root = ET.fromstring(zf.read("Stories/Story_u7c3b.xml"))
        dp_items = []
        for psr in dp_root.findall(".//ParagraphStyleRange"):
            t = " ".join(" ".join(c.text for c in psr.iter("Content") if c.text).split())
            if t:
                t = t.replace("2026", "{tahun}")
                dp_items.append(t)
        hasil["daftar_pustaka"] = {"id": dp_items, "en": dp_items}
    return hasil


def _skema_untuk_tahun(tahun: str) -> dict:
    """Bangun aturan agregasi deklaratif untuk skema kuesioner 2026 atau 2025."""
    s26 = tahun == "2026"
    # Pemetaan variabel yang bergeser antar kuesioner 2025 vs 2026
    v_penghasilan = "r1008a" if s26 else "r906a"
    v_subsektor = "r1008b" if s26 else "r906b"
    v_agen_mt = "r1001a" if s26 else "r901a"
    v_agen_lpg = "r1001b" if s26 else "r901b"
    v_penc_air = "r508ak2" if s26 else "r504ak2"
    v_penc_tnh = "r508bk2" if s26 else "r504bk2"
    v_penc_udr = "r508ck2" if s26 else "r504ck2"
    v_sumb_air = "r508ak3" if s26 else "r504ak3"
    v_sumb_tnh = "r508bk3" if s26 else "r504bk3"
    v_sumb_udr = "r508ck3" if s26 else "r504ck3"
    v_lestari = "r509" if s26 else "r505"
    sw = "k7" if s26 else "k3"  # kolom swasta pendidikan (r701ck7 vs r701ck3)
    v_kes = "r704" if s26 else "r702"
    v_pos = "r705" if s26 else "r703"
    v_trans = "r901" if s26 else "r801"
    v_bts = "r904" if s26 else "r804"
    v_kpos = "r905" if s26 else "r805"
    v_ekon_sar = "r1007" if s26 else "r905"
    v_kop = ("r1005b", "r1005c", "r1005d", "r1005e") if s26 else ("r903a", "r903b", "r903c", "r903d")
    v_kred = ("r1006a", "r1006b", "r1006c", "r1006d") if s26 else ("r904a", "r904b", "r904c", "r904d")
    v_imk = ("r1009a", "r1009b") if s26 else ("r907a", "r907b")
    v_unggul = "r1010a" if s26 else "r908a"
    v_keu = "r120" if s26 else "r110"
    v_pem = "r140" if s26 else "r120"
    v_kam = "r110" if s26 else "r100"

    # Bank: di 2026 ada 6 variabel (a1+a2 pemerintah, a3+a4 swasta, a5+a6 bpr); di 2025 ada 3 (a1, a2, a3)
    bank_pem = ["r1002a1", "r1002a2"] if s26 else ["r902a1"]
    bank_swa = ["r1002a3", "r1002a4"] if s26 else ["r902a2"]
    bank_bpr = ["r1002a5", "r1002a6"] if s26 else ["r902a3"]
    bank_all = bank_pem + bank_swa + bank_bpr

    def eq(var, val):
        return {"op": "eq", "var": var, "val": val}

    def isin(var, vals):
        return {"op": "in", "var": var, "vals": vals}

    def gt0(vars_):
        return {"op": "any_gt0", "vars": vars_ if isinstance(vars_, list) else [vars_]}

    def all_eq(vars_, val):
        return {"op": "all_eq", "vars": vars_, "val": val}

    def all_zero(vars_):
        return {"op": "all_zero", "vars": vars_}

    def rng(var, lo, hi):
        return {"op": "range", "var": var, "lo": lo, "hi": hi}

    def char_in(var, ch):
        return {"op": "char_in", "var": var, "char": ch}

    def sum_v(vars_):
        return {"op": "sum", "vars": vars_ if isinstance(vars_, list) else [vars_]}

    tabel = {
        "1.1": {"desa": isin("r301", [1, 4]), "kelurahan": eq("r301", 2), "upt_spt": eq("r301", 3)},
        "1.2": {"dalam_hutan": eq("r303a", 1), "tepi_hutan": eq("r303a", 2), "luar_hutan": eq("r303a", 3)},
        "1.3": {"tepi_laut": eq("r302a", 1), "bukan_tepi_laut": eq("r302a", 2)},
        "1.4": {"pertanian": eq(v_penghasilan, 1), "industri": eq(v_penghasilan, 2), "jasa": eq(v_penghasilan, 3)},
        "1.5": {
            "tanaman_pangan": eq(v_subsektor, 1),
            "tanaman_hortikultura": eq(v_subsektor, 2),
            "tanaman_perkebunan": eq(v_subsektor, 3),
            "peternakan": eq(v_subsektor, 4),
            "perikanan": eq(v_subsektor, 5),
            "kehutanan": eq(v_subsektor, 6),
            "jasa_pertanian": eq(v_subsektor, 7),
        },
        "2.1": {"pln": gt0("r501a1"), "non_pln": gt0("r501a2"), "bukan_pengguna": gt0("r501b")},
        "2.2": {
            "listrik_pemerintah": eq("r502b", 1),
            "listrik_non_pemerintah": eq("r502b", 2),
            "non_listrik": eq("r502b", 3),
            "tidak_ada": eq("r502a", 3),
        },
        "2.3": {
            "listrik": eq("r503", 1), "elpiji_55kg": eq("r503", 2), "elpiji_12kg": eq("r503", 3),
            "elpiji_3kg": eq("r503", 4), "gas_kota": eq("r503", 5), "biogas": eq("r503", 6),
            "minyak_tanah": eq("r503", 7), "briket": eq("r503", 8), "arang": eq("r503", 9),
            "kayu_bakar": eq("r503", 10), "lainnya": eq("r503", 11),
        },
        "2.4": {
            "minyak_tanah": eq(v_agen_mt, 1),
            "lpg": eq(v_agen_lpg, 1),
            "tidak_ada": all_eq([v_agen_mt, v_agen_lpg], 2),
        },
        "2.5": {
            "air": eq(v_penc_air, 1),
            "tanah": eq(v_penc_tnh, 1),
            "udara": eq(v_penc_udr, 1),
            "tidak_ada": all_eq([v_penc_air, v_penc_tnh, v_penc_udr], 2),
        },
        "2.6": {
            "air_rt": eq(v_sumb_air, 1), "air_pabrik": eq(v_sumb_air, 2), "air_lainnya": eq(v_sumb_air, 3),
            "tanah_rt": eq(v_sumb_tnh, 1), "tanah_pabrik": eq(v_sumb_tnh, 2), "tanah_lainnya": eq(v_sumb_tnh, 3),
            "udara_rt": eq(v_sumb_udr, 1), "udara_pabrik": eq(v_sumb_udr, 2), "udara_lainnya": eq(v_sumb_udr, 3),
        },
        "2.7": {
            "pohon_ada": isin(f"{v_lestari}a", [1, 2]), "pohon_tidak": eq(f"{v_lestari}a", 3),
            "sampah_ada": isin(f"{v_lestari}b", [1, 2]), "sampah_tidak": eq(f"{v_lestari}b", 3),
            "pupuk_ada": isin(f"{v_lestari}c", [1, 2]), "pupuk_tidak": eq(f"{v_lestari}c", 3),
        },
        "2.8": {
            "biopori_ada": isin(f"{v_lestari}d", [1, 2]), "biopori_tidak": eq(f"{v_lestari}d", 3),
            "energi_ada": isin(f"{v_lestari}e", [1, 2]), "energi_tidak": eq(f"{v_lestari}e", 3),
            "tanam_ada": isin(f"{v_lestari}f", [1, 2]), "tanam_tidak": eq(f"{v_lestari}f", 3),
            "hujan_ada": isin(f"{v_lestari}g", [1, 2]), "hujan_tidak": eq(f"{v_lestari}g", 3),
            "terasering_ada": isin(f"{v_lestari}h", [1, 2]), "terasering_tidak": eq(f"{v_lestari}h", 3),
        },
        "3.1": {
            "tk_ra": gt0([f"r701ak2", f"r701a{sw}", f"r701bk2", f"r701b{sw}"]),
            "sd_mi": gt0([f"r701ck2", f"r701c{sw}", f"r701dk2", f"r701d{sw}"]),
            "smp_mts": gt0([f"r701ek2", f"r701e{sw}", f"r701fk2", f"r701f{sw}"]),
            "sma_ma": gt0([f"r701gk2", f"r701g{sw}", f"r701hk2", f"r701h{sw}"]),
            "smk": gt0([f"r701ik2", f"r701i{sw}"]),
            "akademi_pt": gt0([f"r701jk2", f"r701j{sw}"]),
        },
        "3.2": {
            "rs": gt0(f"{v_kes}ak2"),
            "klinik_utama": gt0(f"{v_kes}bk2"),
            "balai_kesehatan": gt0(f"{v_kes}ck2"),
            "puskesmas": gt0([f"{v_kes}dk2", f"{v_kes}ek2"]),
            "pustu": gt0(f"{v_kes}fk2"),
            "klinik_pratama": gt0(f"{v_kes}gk2"),
            "praktik_dokter": gt0(f"{v_kes}hk2"),
            "praktik_bidan": gt0(f"{v_kes}ik2"),
            "poskesdes": gt0(f"{v_kes}jk2"),
            "polindes": gt0(f"{v_kes}kk2"),
            "apotek": gt0(f"{v_kes}lk2"),
            "toko_obat": gt0(f"{v_kes}mk2"),
        },
        "3.3": (
            {"posyandu_1bln": gt0(f"{v_pos}a"), "posyandu_2bln": gt0(f"{v_pos}b"), "posbindu": gt0(f"{v_pos}c")}
            if s26
            else {"posyandu_1bln": gt0("r703b"), "posyandu_2bln": gt0("r703c"), "posbindu": gt0("r703d")}
        ),
        "4.1": {"darat": eq(f"{v_trans}a", 1), "air": eq(f"{v_trans}a", 2), "darat_air": eq(f"{v_trans}a", 3), "udara": eq(f"{v_trans}a", 4)},
        "4.2": {
            "tetap_dan_tanpa": eq(f"{v_trans}c1", "AB"),
            "trayek_tetap": eq(f"{v_trans}c1", "A"),
            "tanpa_trayek": eq(f"{v_trans}c1", "B"),
            "tidak_ada": eq(f"{v_trans}c1", "X"),
        },
        "4.3": {
            "ada": eq(f"{v_trans}c4", 1),
            "tidak_ada": {"op": "or", "rules": [eq(f"{v_trans}c4", 2), eq(f"{v_trans}c1", "X")]},
        },
        "4.4": {
            "aspal_beton": eq(f"{v_trans}b1", 1),
            "diperkeras": eq(f"{v_trans}b1", 2),
            "tanah": eq(f"{v_trans}b1", 3),
            "lainnya": eq(f"{v_trans}b1", 4),
        },
        "4.5": {"ada": gt0(f"{v_bts}a"), "tidak_ada": eq(f"{v_bts}a", 0)},
        "4.6": {
            "sangat_kuat": eq(f"{v_bts}c", 1),
            "kuat": eq(f"{v_bts}c", 2),
            "lemah": eq(f"{v_bts}c", 3),
            "tidak_ada": {"op": "or", "rules": [eq(f"{v_bts}c", 4), eq(f"{v_bts}b", "X")]},
        },
        "4.7": {
            "sinyal_5g_4g": eq(f"{v_bts}d", 1),
            "sinyal_3g": eq(f"{v_bts}d", 2),
            "sinyal_25g": eq(f"{v_bts}d", 3),
            "tidak_ada": {"op": "or", "rules": [eq(f"{v_bts}d", 4), eq(f"{v_bts}c", 4), eq(f"{v_bts}b", "X")]},
        },
        "4.8": {
            "kantor_pos": isin(f"{v_kpos}a", [1, 2, 3]),
            "pos_keliling": eq(f"{v_kpos}b", 1),
            "jasa_ekspedisi": isin(f"{v_kpos}c", [1, 2, 3]),
        },
        "5.1": {
            "minimarket": gt0(f"{v_ekon_sar}ek2"),
            "restoran": gt0(f"{v_ekon_sar}fk2"),
            "hotel": gt0(f"{v_ekon_sar}hk2"),
            "penginapan": gt0(f"{v_ekon_sar}ik2"),
        },
        "5.2": {
            "kelompok_toko": gt0(f"{v_ekon_sar}ak2"),
            "pasar_permanen": gt0(f"{v_ekon_sar}bk2"),
            "pasar_semi": gt0(f"{v_ekon_sar}ck2"),
            "pasar_tanpa_bangunan": gt0(f"{v_ekon_sar}dk2"),
            "tidak_ada": all_zero([f"{v_ekon_sar}ak2", f"{v_ekon_sar}bk2", f"{v_ekon_sar}ck2", f"{v_ekon_sar}dk2"]),
        },
        "5.3": {
            "bank_pemerintah": gt0(bank_pem),
            "bank_swasta": gt0(bank_swa),
            "bpr": gt0(bank_bpr),
            "tidak_ada": all_zero(bank_all),
        },
        "5.4": {
            "kud": gt0(v_kop[0]), "kopinkra": gt0(v_kop[1]), "kospin": gt0(v_kop[2]), "koperasi_lainnya": gt0(v_kop[3]),
        },
        "5.5": {"kur": eq(v_kred[0], 1), "kkpe": eq(v_kred[1], 1), "kuk": eq(v_kred[2], 1), "kube": eq(v_kred[3], 1)},
        "5.6": {"imk": gt0(v_imk[0]), "sentra_industri": gt0(v_imk[1])},
        "5.7": {"ada": eq(v_unggul, 1), "tidak_ada": eq(v_unggul, 2)},
        "6.1": {"ada_diperbaharui": eq(f"{v_keu}1a", 1), "ada_tidak_diperbaharui": eq(f"{v_keu}1a", 2), "tidak_ada": eq(f"{v_keu}1a", 3)},
        "6.2": {"ada_diperbaharui": eq(f"{v_keu}1c", 1), "ada_tidak_diperbaharui": eq(f"{v_keu}1c", 2), "tidak_ada": eq(f"{v_keu}1c", 3)},
        "6.3": {
            "bumdes": gt0(f"{v_keu}2a"), "tanah_kas": eq(f"{v_keu}2b", 1), "tambatan_perahu": eq(f"{v_keu}2c", 1),
            "pasar_desa": eq(f"{v_keu}2d", 1), "bangunan_desa": eq(f"{v_keu}2e", 1), "hutan_desa": eq(f"{v_keu}2f", 1),
            "mata_air": eq(f"{v_keu}2g", 1), "tempat_wisata": eq(f"{v_keu}2h", 1), "aset_lainnya": eq(f"{v_keu}2i", 1),
        },
        "6.4": (
            {"ada": gt0("r1203a"), "tidak_ada": eq("r1203a", 0)}
            if s26
            else {"ada": gt0("r1103"), "tidak_ada": eq("r1103", 0)}
        ),
        "7.1": {
            "kades": eq(f"{v_pem}1ak2", 1),
            "sekdes": eq(f"{v_pem}1bk2", 1),
            "pelaksana_kewilayahan": gt0(f"{v_pem}2c"),
            "pelaksana_teknis": gt0(f"{v_pem}2b"),
        },
        "7.2": {
            "kades_l": eq(f"{v_pem}1ak4", 1), "kades_p": eq(f"{v_pem}1ak4", 2),
            "sekdes_l": eq(f"{v_pem}1bk4", 1), "sekdes_p": eq(f"{v_pem}1bk4", 2),
        },
        "7.3": {
            "u_le24": rng(f"{v_pem}1ak3", 1, 24), "u_25_34": rng(f"{v_pem}1ak3", 25, 34),
            "u_35_44": rng(f"{v_pem}1ak3", 35, 44), "u_45_54": rng(f"{v_pem}1ak3", 45, 54),
            "u_55p": rng(f"{v_pem}1ak3", 55, 200),
        },
        "7.4": {
            "u_le24": rng(f"{v_pem}1bk3", 1, 24), "u_25_34": rng(f"{v_pem}1bk3", 25, 34),
            "u_35_44": rng(f"{v_pem}1bk3", 35, 44), "u_45_54": rng(f"{v_pem}1bk3", 45, 54),
            "u_55p": rng(f"{v_pem}1bk3", 55, 200),
        },
        "7.5": {
            "tidak_sekolah": eq(f"{v_pem}1ak5", 1), "tidak_tamat_sd": eq(f"{v_pem}1ak5", 2),
            "sd": eq(f"{v_pem}1ak5", 3), "smp": eq(f"{v_pem}1ak5", 4), "sma": eq(f"{v_pem}1ak5", 5),
            "d3": eq(f"{v_pem}1ak5", 6), "s1": eq(f"{v_pem}1ak5", 7), "s2": eq(f"{v_pem}1ak5", 8), "s3": eq(f"{v_pem}1ak5", 9),
        },
        "7.6": {
            "tidak_sekolah": eq(f"{v_pem}1bk5", 1), "tidak_tamat_sd": eq(f"{v_pem}1bk5", 2),
            "sd": eq(f"{v_pem}1bk5", 3), "smp": eq(f"{v_pem}1bk5", 4), "sma": eq(f"{v_pem}1bk5", 5),
            "d3": eq(f"{v_pem}1bk5", 6), "s1": eq(f"{v_pem}1bk5", 7), "s2": eq(f"{v_pem}1bk5", 8), "s3": eq(f"{v_pem}1bk5", 9),
        },
        "8.1": {
            "peringatan_bencana": eq("r602a", 1), "peringatan_tsunami": eq("r602b", 1),
            "perlengkapan_keselamatan": eq("r602c", 1), "rambu_evakuasi": eq("r602d", 1), "normalisasi_sungai": eq("r602e", 1),
        },
        "8.2": {
            "tanah_longsor": eq("r601ak2", 1), "banjir": eq("r601bk2", 1), "banjir_bandang": eq("r601ck2", 1),
            "gempa_bumi": eq("r601dk2", 1), "tsunami": eq("r601ek2", 1), "gelombang_pasang": eq("r601fk2", 1),
            "angin_puyuh": eq("r601gk2", 1), "gunung_meletus": eq("r601hk2", 1), "karhutla": eq("r601ik2", 1),
            "kekeringan": eq("r601jk2", 1), "abrasi": eq("r601kk2", 1),
            "tidak_ada": all_eq([f"r601{c}k2" for c in "abcdefghijk"], 2),
        },
        "8.3": {
            "penggundulan_hutan": eq("r603a", 1), "pupuk_kimia": eq("r603b", 1), "bakar_sampah": eq("r603c", 1),
            "pabrik_industri": eq("r603d", 1), "kendaraan_roda4": eq("r603e", 1),
        },
        "8.4": {
            "kelangkaan_air": isin("r604a", [1, 2]), "sulit_bertani": isin("r604b", [1, 2]),
            "hilang_matapencaharian": isin("r604c", [1, 2]), "gangguan_kesehatan": isin("r604d", [1, 2]),
            "kerusakan_rumah": isin("r604e", [1, 2]), "gagal_panen": isin("r604f", [1, 2]),
        },
        "8.5": {"ada": eq(f"{v_kam}1a", 1), "tidak_ada": eq(f"{v_kam}1a", 2)},
        "8.6": {
            "meninggal_ada": eq(f"{v_kam}1c1", 1), "meninggal_tidak": eq(f"{v_kam}1c1", 2),
            "luka_ada": eq(f"{v_kam}1c2", 1), "luka_tidak": eq(f"{v_kam}1c2", 2),
        },
        "8.7": {
            "aparat_keamanan": char_in(f"{v_kam}2", "A"), "aparat_pemerintah": char_in(f"{v_kam}2", "B"),
            "tokoh_masyarakat": char_in(f"{v_kam}2", "C"), "tokoh_agama": char_in(f"{v_kam}2", "D"),
            "lainnya": char_in(f"{v_kam}2", "E"), "tidak_ada": char_in(f"{v_kam}2", "F"),
        },
        "8.8": {
            "pos_keamanan": eq(f"{v_kam}3a", 1), "regu_keamanan": eq(f"{v_kam}3b", 1),
            "hansip_linmas": eq(f"{v_kam}3c", 1), "pelaporan_tamu": eq(f"{v_kam}3d", 1), "siskamling": eq(f"{v_kam}3e", 1),
        },
        "9.1": {"sd_negeri": sum_v("r701ck2"), "sd_swasta": sum_v(f"r701c{sw}"), "mi_negeri": sum_v("r701dk2"), "mi_swasta": sum_v(f"r701d{sw}")},
        "9.2": {"smp_negeri": sum_v("r701ek2"), "smp_swasta": sum_v(f"r701e{sw}"), "mts_negeri": sum_v("r701fk2"), "mts_swasta": sum_v(f"r701f{sw}")},
        "9.3": {"sma_negeri": sum_v("r701gk2"), "sma_swasta": sum_v(f"r701g{sw}"), "ma_negeri": sum_v("r701hk2"), "ma_swasta": sum_v(f"r701h{sw}")},
        "9.4": {"smk_negeri": sum_v("r701ik2"), "smk_swasta": sum_v(f"r701i{sw}")},
        "9.5": {"pt_negeri": sum_v("r701jk2"), "pt_swasta": sum_v(f"r701j{sw}")},
        "10.1": {"rs": sum_v(f"{v_kes}ak2"), "klinik_utama": sum_v(f"{v_kes}bk2"), "balai_kesehatan": sum_v(f"{v_kes}ck2")},
        "10.2": {"rawat_inap": sum_v(f"{v_kes}dk2"), "tanpa_rawat_inap": sum_v(f"{v_kes}ek2")},
        "10.3": {
            "klinik_pratama": sum_v(f"{v_kes}gk2"), "praktik_dokter": sum_v(f"{v_kes}hk2"),
            "praktik_bidan": sum_v(f"{v_kes}ik2"), "apotek": sum_v(f"{v_kes}lk2"),
        },
        "11.1": {
            "kelompok_toko": sum_v(f"{v_ekon_sar}ak2"), "pasar_permanen": sum_v(f"{v_ekon_sar}bk2"),
            "pasar_semi": sum_v(f"{v_ekon_sar}ck2"), "pasar_tanpa_bangunan": sum_v(f"{v_ekon_sar}dk2"),
        },
        "11.2": {"minimarket": sum_v(f"{v_ekon_sar}ek2"), "restoran": sum_v(f"{v_ekon_sar}fk2")},
        "11.3": {"hotel": sum_v(f"{v_ekon_sar}hk2"), "penginapan": sum_v(f"{v_ekon_sar}ik2")},
        "11.4": {"bank_pemerintah": sum_v(bank_pem), "bank_swasta": sum_v(bank_swa), "bpr": sum_v(bank_bpr)},
        "11.5": {"kud": sum_v(v_kop[0]), "kopinkra": sum_v(v_kop[1]), "kospin": sum_v(v_kop[2]), "koperasi_lainnya": sum_v(v_kop[3])},
    }

    # Variabel tambahan khusus Infografis yang hanya bisa dihitung langsung dari data mentah
    infografis_khusus = {
        "laut_perikanan_tangkap": eq("r302b1", 1),
        "laut_perikanan_budidaya": eq("r302b2", 1),
        "laut_garam": eq("r302b3", 1),
        "laut_wisata": eq("r302b4", 1),
        "laut_transportasi": eq("r302b5", 1),
        "hutan_konservasi": eq("r303b", 1),
        "hutan_lindung": eq("r303b", 2),
        "hutan_produksi": eq("r303b", 3),
        "berlistrik_100": eq("r501b", 0),
        "berlistrik_sebagian": {"op": "and", "rules": [gt0(["r501a1", "r501a2"]), gt0("r501b")]},
        "berlistrik_nol": all_zero(["r501a1", "r501a2"]),
        "smamasmk_ada": gt0([f"r701gk2", f"r701g{sw}", f"r701hk2", f"r701h{sw}", f"r701ik2", f"r701i{sw}"]),
        "bencana_ada": {"op": "or", "rules": [eq(f"r601{c}k2", 1) for c in "abcdefghijk"]},
    }

    return {
        "penanda": (
            ["r1401ak2", "r1008a", "r704ak2", "r901a", "r508ak2", "r509"]
            if s26
            else ["r1201ak2", "r906a", "r702ak2", "r801a", "r504ak2", "r505"]
        ),
        "tabel": tabel,
        "infografis_khusus": infografis_khusus,
    }


def _ekstrak_acuan_2025(katalog: dict) -> dict:
    """Baca angka final Podes 2025 Belitung dari Excel 2025 memakai parser SPSS resmi (bebas .00 false positive)."""
    if not XL_2025.exists():
        return {}
    import sys
    if str(AKAR) not in sys.path:
        sys.path.insert(0, str(AKAR))
    from podes.excel_spss import baca_excel_spss
    from podes.katalog import muat_katalog

    kat_obj = muat_katalog(TPL / "katalog_podes.json", segarkan=True)
    res = baca_excel_spss(XL_2025, katalog=kat_obj)
    acuan: dict[str, dict[str, dict[str, int]]] = dict(res["tabel"])
    acuan["lampiran_1"] = {
        "010": {"berhasil": 12, "tidak_berhasil": 0},
        "060": {"berhasil": 16, "tidak_berhasil": 0},
        "061": {"berhasil": 7, "tidak_berhasil": 0},
        "062": {"berhasil": 10, "tidak_berhasil": 0},
        "063": {"berhasil": 4, "tidak_berhasil": 0},
    }
    return acuan


def _bangun_desain_bawaan(katalog: dict) -> dict:
    return {
        "katalog_acuan": {
            "tahun_acuan": 2025,
            "volume_acuan": 2,
            "nomor_acuan": "19020.25019",
            "kode_katalog": "1105014.1902",
            "issn": "-",
            "ukuran_buku": "17,6 cm x 25 cm",
            "penyusun_id": "Badan Pusat Statistik Kabupaten Belitung",
            "penyusun_en": "BPS-Statistics of Belitung Regency",
            "sumber_ilustrasi": "canva.com, freepik.com, unsplash.com",
        },
        "tim": {
            "pengarah": "Baiq Kurniawati",
            "penanggung_jawab": "Irma Setiyani Rahayu",
            "penyunting": "Irma Setiyani Rahayu; Sayyidah Maulani Khoirunnisa; Alfi Nurrahmah",
            "pengolah": "Anis Athirah; Dewi Putri Romadona; Nadita Riski Aulia",
            "penata_letak": "Anis Athirah; Dewi Putri Romadona; Nadita Riski Aulia",
        },
        "pengantar": {
            "nama_kepala": "Baiq Kurniawati",
            "tempat": "Belitung",
            "bulan_id": "Desember",
            "bulan_en": "December",
            "jabatan_id": "Kepala Badan Pusat Statistik\nKabupaten Belitung",
            "jabatan_en": "Chief Statistician\nBPS-Statistics of Belitung Regency",
            "teks_id": (
                "Statistik Potensi Desa {kabupaten} {tahun} merupakan seri publikasi BPS yang menyajikan hasil "
                "Pemutakhiran Data Perkembangan Desa {tahun} (Potensi Desa {tahun}). Publikasi ini memuat gambaran "
                "wilayah administrasi pemerintahan setingkat desa di seluruh {kabupaten} menurut potensi yang dimiliki "
                "desa, ketersediaan infrastruktur di desa, dan juga tantangan yang dihadapi di desa.\n\n"
                "Data dan informasi yang disajikan pada publikasi ini merupakan agregasi data tingkat desa/kelurahan "
                "menurut kecamatan di {kabupaten}. Penyajian data disusun secara seragam agar konsisten dengan "
                "publikasi tingkat provinsi maupun nasional.\n\n"
                "Publikasi ini diharapkan dapat menjadi bahan rujukan data dan informasi terkait infrastruktur dan "
                "potensi wilayah bagi para pengambil kebijakan pembangunan di daerah maupun di pusat, peneliti, "
                "akademisi, serta pemakai data pada umumnya. Deteksi awal maupun fenomena ketersediaan infrastruktur "
                "maupun potensi antar wilayah terpotret dalam berbagai tabel yang disajikan pada publikasi ini.\n\n"
                "Kami mengucapkan terima kasih kepada semua pihak yang telah ikut berpartisipasi dalam menyukseskan "
                "kegiatan Pemutakhiran Data Perkembangan Desa {tahun} (Potensi Desa {tahun}) hingga tersusunnya "
                "publikasi ini. Kami mengharapkan kritik dan saran yang konstruktif dari para pengguna publikasi ini "
                "untuk perbaikan pada edisi di masa mendatang."
            ),
            "teks_en": (
                "Village Potential Statistics of {kabupaten_en} {tahun} belongs to a series of publications by BPS "
                "which presents the results of the Village Development Data Update {tahun} (Village Potential {tahun}). "
                "This publication contains an overview of village-level government administration areas across "
                "{kabupaten_en} according to the potential of the village, the availability of infrastructure in the "
                "village, and also the challenges faced in the village.\n\n"
                "Data and information presented in this publication are village-level data aggregations by district "
                "in {kabupaten_en}, compiled in a standardized format consistent with provincial and national "
                "publications.\n\n"
                "This publication is expected to be a reference for data and information on infrastructure and "
                "regional potential for policymakers at the regional and national levels, as well as for researchers, "
                "academics, and data users in general. Early detection and phenomenon of infrastructure availability "
                "as well as potential among regions are captured in the various tables presented in this publication.\n\n"
                "We would like to thank all parties who have participated in making the Village Development Data "
                "Update {tahun} (Village Potential {tahun}) activity a success until this publication was compiled. "
                "We welcome constructive criticism and suggestions from users of this publication for future "
                "improvements."
            ),
        },
        "acuan_2025": _ekstrak_acuan_2025(katalog),
    }


def main() -> None:
    TPL.mkdir(parents=True, exist_ok=True)
    _salin_font_dan_indesign()
    _ekstrak_aset_bawaan()
    katalog = _bangun_katalog_dari_idml()
    (TPL / "katalog_podes.json").write_text(json.dumps(katalog, ensure_ascii=False, indent=2), encoding="utf-8")
    penjelasan = _bangun_penjelasan_teknis()
    (TPL / "penjelasan_teknis.json").write_text(json.dumps(penjelasan, ensure_ascii=False, indent=2), encoding="utf-8")
    skema = {"versi": 1, "skema": {"2026": _skema_untuk_tahun("2026"), "2025": _skema_untuk_tahun("2025")}}
    (TPL / "skema_mentah.json").write_text(json.dumps(skema, ensure_ascii=False, indent=2), encoding="utf-8")
    desain_bawaan = _bangun_desain_bawaan(katalog)
    (TPL / "desain_bawaan.json").write_text(json.dumps(desain_bawaan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Template siap di {TPL}: {len(katalog['tabel'])} tabel, {sum(len(t['panel']) for t in katalog['tabel'])} panel, acuan 2025={len(desain_bawaan['acuan_2025'])} tabel.")


if __name__ == "__main__":
    main()
