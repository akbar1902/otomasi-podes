# Panduan Otomasi Podes — BPS Kabupaten Belitung

Aplikasi desktop lokal untuk menyusun publikasi tahunan **Statistik Potensi Desa Kabupaten Belitung** dalam dua format sekaligus: **PDF B5 siap cetak tanpa Adobe InDesign** dan **paket Adobe InDesign (`.idml` + folder `Links/` + `.zip`)**.

---

## 1. Pemasangan di Windows

Anda dapat memilih salah satu cara berikut (keduanya **tidak memerlukan hak Administrator** dan berjalan 100% offline):

1. **Pemasang otomatis (disarankan):** Jalankan `Rilis/Setup Otomasi Podes <versi>.exe`, klik **Pasang**. Aplikasi terpasang di `%LOCALAPPDATA%\Programs\Otomasi Podes` dengan pintasan di Start Menu & Desktop. Untuk menghapusnya, cukup melalui *Windows Settings → Apps → Otomasi Podes → Uninstall* (publikasi hasil di `Documents\Otomasi Podes` tidak ikut terhapus).
2. **Versi portabel:** Ekstrak `Rilis/Otomasi Podes <versi> (portabel).zip`, lalu jalankan `Otomasi Podes.exe`.
3. **Dari kode sumber (pengembang):** Klik ganda `jalankan.bat` atau jalankan `python desktop.py`.

---

## 2. Alur Kerja Harian (3 Langkah)

### Langkah 01 — Unggah & Periksa Data (plus Infografis Canva)

Buka menu **01 Data** lalu klik **Unggah Data Mentah / SPSS** (atau seret berkas langsung ke jendela aplikasi). Dua jalur sumber diterima otomatis:

- **Jalur A — Data Mikro Mentah (paling praktis, tanpa SPSS):**
  - Unggah berkas Excel mentah multi-sheet (`part-1` & `part-2`, misalnya `podes2026_desa_1902.xlsx`), Excel gabungan satu sheet, **atau** pilih bersamaan pasangan berkas DBF (`part-1.dbf` + `part-2.dbf`).
  - Aplikasi langsung menyaring wilayah Kabupaten Belitung (`1902`), menghitung seluruh **62 tabel utama + Lampiran 1**, serta menghitung **100% angka Infografis Bab 1–11**.
  - Demi keamanan data mikro BPS, berkas mentah hanya diproses sementara di folder temporer lalu segera dibersihkan dan tidak pernah ikut tersimpan ke berkas aplikasi.
- **Jalur B — Excel Hasil Olahan SPSS:**
  - Unggah berkas Excel keluaran SPSS baik yang sudah dipisah **62 sheet** (`1.1`..`11.5` / `tabel 1.1`..`tabel 11.5`) maupun **1 sheet mentah** (`HASIL OLAHAN SPSS`).
  - Semua angka tetap dapat diperiksa, disunting langsung seperti Excel (termasuk tempel blok `Ctrl+V` dan urung/ulangi `Ctrl+Z`/`Ctrl+Y`), dibandingkan dengan angka acuan tahun lalu, atau diekspor ulang menjadi Excel 62 sheet rapi lewat tombol **Unduh Excel 62 Tabel**.

**Menyalin Angka Infografis ke Canva:**
Klik kartu **Angka Infografis Bab 1–11** di panel kiri tahap 01 Data, lalu klik **Salin Bab** untuk menempel angka ke desain pembatas bab di Canva.

### Langkah 02 — Atur Desain & Naskah

Buka menu **02 Desain**. Seluruh aset bawaan sudah terpasang—Anda hanya perlu mengganti bagian yang berubah di edisi tahun ini:

- **Halaman & Kuesioner:** Unggah gambar (PNG/JPG) atau 1 berkas PDF multi-halaman ukuran B5 (17,6 × 25 cm) dari Canva untuk 15 slot (Sampul Depan, Judul Dalam, Pembatas Bab 1–11, Pembatas Lampiran, Sampul Belakang). Unggah PDF Kuesioner Podes terbaru di bagian bawah; berapa pun jumlah halamannya akan disisipkan otomatis ke buku PDF.
- **Ringkasan Eksekutif:** Tersusun otomatis (Bahasa Indonesia & Inggris) langsung dari angka 62 tabel Anda, dan tetap bisa disunting atau dikembalikan ke otomatis kapan saja.
- **Kata Pengantar:** Ubah nama Kepala BPS, jabatan, bulan, teks, serta unggah opsional PNG Foto Kepala (otomatis diletakkan simetris kiri-kanan) & Tanda Tangan.
- **Tim & Katalog:** Perbarui daftar Tim Penyusun dan cek Nomor Publikasi resmi. Volume dan 2 digit tahun nomor publikasi maju otomatis setiap ganti tahun edisi, sedangkan jumlah halaman (`romawi+arab`) dihitung otomatis saat menyusun PDF.
- **Warna Tema:** Pilih salah satu dari 8 preset atau atur 5 peran warna yang otomatis diterapkan pada PDF B5 sekaligus swatch Adobe InDesign.
- **Template IDML:** Unggah berkas `.idml` baru jika BPS Pusat merilis pembaruan tata letak di tahun mendatang.

### Langkah 03 — Periksa & Susun Publikasi

Buka menu **03 Susun**, tinjau daftar kesiapan, lalu pilih:

- **Susun PDF + IDML Sekaligus** (disarankan)
- **Susun PDF B5 Saja** — langsung jadi buku B5 siap cetak/rilis tanpa Adobe InDesign, dengan pratinjau halaman berhadapan langsung di aplikasi.
- **Buat Paket IDML Saja** — menghasilkan berkas `.idml` siap buka di InDesign + folder `Links/` + arsip `.zip` siap dibagikan.
- **Ekspor PDF lewat Adobe InDesign** — tombol ini muncul otomatis jika Adobe InDesign terpasang di komputer Anda.

Seluruh berkas tersimpan rapi di `Documents\Otomasi Podes\<tahun>\` (klik **Buka Folder Hasil**).

---

## 3. Mode Latihan

Klik **Coba dulu di mode latihan** di Beranda untuk mencoba seluruh fitur memakai data contoh publik tanpa menyentuh data produksi asli. PDF yang disusun di mode latihan otomatis diberi cap air `LATIHAN`.

---

## 4. Menambah atau Mengubah Tabel di Tahun Mendatang

Seluruh daftar tabel, judul, susunan kolom, dan aturan agregasi data mentah tidak ditanam mati di dalam kode, melainkan tersimpan secara terpisah pada dua berkas konfigurasi JSON:

1. `template/katalog_podes.json` — daftar 11 Bab, 62 Tabel + Lampiran 1, judul ID/EN, susunan kolom & grup header 2 tingkat, lebar kolom, catatan kaki, dan pemetaan panel.
2. `template/skema_mentah.json` — aturan agregasi variabel kuesioner mentah (per skema tahun, mis. `2026`, `2025`, atau blok baru `2027`) ke kolom-kolom tabel & indikator Infografis.

Jika BPS Pusat menambah tabel baru, mengubah nama variabel kuesioner, atau mengganti template `.idml` di tahun mendatang, cukup perbarui entri pada kedua berkas JSON tersebut (dan unggah `.idml` baru di tahap 02 Desain) lalu bangun ulang kemasan bila ingin membagikan pembaruan.
