# Rancangan Sistem: Otomasi Podes (BPS Kabupaten Belitung)

**Tanggal:** 16 Desember 2026  
**Target:** Aplikasi desktop Windows lokal (`Otomasi Podes`) untuk menyusun publikasi *Statistik Potensi Desa Kabupaten Belitung* secara otomatis menjadi **PDF siap unggah (tanpa Adobe InDesign)** dan **paket `.idml` InDesign** dari **data mentah (raw)** maupun **Excel hasil olahan SPSS**.

---

## 1. Tujuan & Latar Belakang

Penyusunan publikasi *Statistik Potensi Desa* (Podes) tahunan saat ini membutuhkan pekerjaan manual yang sangat berulang:
- Memecah ekspor SPSS (`HASIL OLAHAN SPSS`, >3.100 baris) menjadi 62 tabel.
- Mengedit template InDesign resmi BPS Pusat (`Publikasi Podes 2026 - Kabko.idml`) yang berisi **72 panel tabel** (62 tabel utama + 1 tabel Lampiran, 9 tabel lebar terpecah sebagai *Lanjutan Tabel*), masing-masing memiliki **43–44 baris kosong** yang harus dipangkas manual menjadi 5 kecamatan + 1 baris total Belitung, lalu diisi ulang, diformat ribuan (`.`), dan angka nol diubah menjadi *em-dash* (`–`).
- Memperbarui tahun, header/footer, halaman katalog, tim penyusun, kata pengantar (ID/EN), Ringkasan Eksekutif (ID/EN), 15 gambar Canva (sampul + 11 pembatas infografis bab + pembatas lampiran), serta menyisipkan PDF kuesioner terbaru yang jumlah halamannya berubah antar tahun (8 halaman di 2025 → 11 halaman di 2026).

Aplikasi **Otomasi Podes** bertujuan memangkas seluruh proses repetitif tersebut menjadi alur 3 langkah (**01 Data → 02 Desain → 03 Susun**) dengan gaya antarmuka dan kemasan desktop yang konsisten dengan **Otomasi KCDA** dan **Otomasi BRS**, sekaligus dirancang mudah diperbarui jika BPS Pusat menambah/mengubah tabel di tahun-tahun mendatang.

---

## 2. Lingkup: Goals, Non-Goals, & Anti-Goals

### Goals (Harus Tercapai)
1. **Aplikasi desktop mandiri (Windows 10/11)** — Flask lokal + pywebview (WebView2, fallback Edge `--app`), server port eksklusif (`5195`), dikemas menjadi `Setup Otomasi Podes <versi>.exe` dan versi portabel `.zip` tanpa butuh Python, hak admin, atau internet.
2. **Dua jalur input data + editor manual:**
   - **Data Mentah (Raw):** unggah Excel multi-sheet (`part-1`, `part-2`, opsional `infrastruktur` seperti `podes2026_desa_1902.xlsx`), Excel gabungan 1 sheet (`Data Gabungan Podes Excel.xlsx`), atau sepasang berkas `.dbf` (`part-1.dbf` + `part-2.dbf`). Mendeteksi otomatis skema kuesioner (**2026** dan **2025** bawaan, deklaratif & mudah ditambah) dan menghitung langsung seluruh **62 tabel + Lampiran 1 + 100% angka Infografis Bab 1–11** tanpa perlu membuka SPSS.
   - **Excel Hasil Olahan SPSS:** unggah ekspor mentah 1 sheet (`HASIL OLAHAN SPSS`) maupun workbook 62 sheet terpisah (`1.1`..`11.5` atau `tabel 1.1`..`tabel 11.5`). Memetakan kolom berdasarkan **nama/label kategori** (tahan terhadap kolom kategori bernilai `0` yang dihilangkan SPSS), membulatkan angka *floating-point* SPSS (`2.9999999999999996` → `3`), dan menormalisasi nama kecamatan & baris total.
   - **Editor Grid & Ekspor Excel:** setiap sel dari 62 tabel + Lampiran 1 dapat diperiksa, dibandingkan dengan tahun sebelumnya, dan diedit langsung di layar; data juga dapat diunduh ulang sebagai berkas `.xlsx` 62 sheet yang bersih untuk arsip/konfirmasi ke BPS Provinsi.
3. **Panel Angka Infografis Bab 1–11:** menghitung dan menampilkan angka serta persentase (format koma desimal Indonesia) untuk bahan salin ke template Canva BPS Pusat — 100% lengkap saat input dari data mentah, dan ~90% lengkap saat input dari Excel olahan (dengan penanda jelas untuk indikator yang memerlukan data mentah).
4. **Menu Desain lengkap (ala KCDA):**
   - 15 slot gambar/PDF halaman penuh B5 (`sampul_depan`, `judul_dalam`, `bab1`..`bab11`, `pembatas_lampiran`, `sampul_belakang`) dengan unggah banyak sekaligus & tukar urutan.
   - Slot unggah **PDF Kuesioner** (Lampiran 2), otomatis diskalakan ke margin B5 (`17,6 × 25 cm`), diberi header/footer & nomor halaman berkelanjutan, serta memperbarui *Jumlah Halaman* di Katalog secara otomatis.
   - **Ringkasan Eksekutif (ID & EN):** angka dihitung otomatis dari 62 tabel memakai nama kabupaten (tidak pernah menyisakan *"Indonesia"*), dapat diedit langsung oleh pengguna dengan tombol kembalikan ke otomatis.
   - **Kata Pengantar (ID & EN)** + upload Foto Kepala BPS & TTD PNG, **Tim Penyusun**, **Katalog** (volume, nomor publikasi, ISSN, jumlah halaman otomatis), **Warna Tema 5 Peran** (diterapkan ke PDF maupun IDML), dan **Unggah Template IDML Baru** (jika BPS Pusat merilis template baru tahun depan).
5. **Keluaran Ganda (PDF Langsung + IDML):**
   - **PDF Langsung (tanpa InDesign):** merender penuh buku B5 (*facing pages*) memakai font resmi BPS (*Montserrat* & *Segoe UI* yang dibundel), warna tema aktif, *Daftar Isi / Daftar Tabel / Daftar Lampiran* bernomor halaman dinamis, *Penjelasan Teknis* 2 kolom (ID/EN), seluruh 72 panel tabel, dan Lampiran Kuesioner.
   - **Paket `.idml` InDesign (+ `Links/` & `.zip`):** mengisi template `.idml` resmi BPS Pusat dengan memangkas otomatis baris kosong (43 → jumlah kecamatan aktual + total), mengisi seluruh 72 tabel, memperbarui tahun/nama kabupaten/teks depan/warna swatch/tautan gambar. Ditambah tombol **Ekspor lewat InDesign** bila Adobe InDesign terpasang di komputer pengguna.
6. **Mode Latihan & Daftar Periksa Sebelum Menyusun:** ruang kerja latihan terpisah (bercap `LATIHAN` di PDF) agar tim bisa mencoba tanpa merusak data asli, ditambah pemeriksa kesiapan sebelum menyusun.

### Non-Goals (Di Luar Lingkup v1)
- Tidak menggambar ulang ilustrasi infografis Canva secara otomatis (mengikuti ketentuan BPS Pusat bahwa infografis dibuat dari salinan template Canva Pusat; aplikasi menyediakan angka siap salin + slot unggah gambar).
- Tidak mengirim data mikro atau hasil olahan ke server eksternal / cloud (menjaga kerahasiaan data mikro sesuai Surat Pengiriman Data Podes `B-1374/19000/PK.310/2026`).
- Tidak membuat interpreter penuh bahasa sintaks SPSS `.sps` secara generik (skema raw didefinisikan secara deklaratif dan mudah diperbarui; unggah Excel olahan SPSS selalu menjadi jalur universal jika skema raw belum diperbarui).
- Fitur auto-update & rilis data GitHub tidak menjadi prasyarat v1 (modul `pembaruan.py` tetap disiapkan nonaktif secara default bila repo belum dikonfigurasi, agar sama dengan struktur KCDA/BRS).

### Anti-Goals (Kegagalan yang Harus Dicegah)
- Salah geser kolom saat SPSS tidak mencetak kategori bernilai nol (terjadi nyata di 10 tabel 2026, mis. Tabel 1.5, 2.3, 2.6, 4.1, 4.4, 6.1, 6.2).
- Bocornya angka pecahan SPSS (`2.9999999999999996`), angka `0` tercetak sebagai `0` alih-alih `–`, atau lupa pemisah ribuan `.` pada angka ≥ 1.000.
- Tertinggalnya kata `"Indonesia"` atau `"X"` dari template BPS Pusat di Ringkasan Eksekutif, Katalog, atau judul tabel.
- Merusak atau mengubah berkas arsip pengguna yang sudah ada di folder kerja (`Publikasi Podes 2025/`, `Bahan Publikasi Daerah 2026/`, `BPS1902-*.pdf`, `*.zip`).

---

## 3. Pendekatan Arsitektur yang Dipertimbangkan & Dipilih

| Pendekatan | Cara Kerja | Trade-off | Status |
|---|---|---|---|
| **Pilihan 1 — Katalog Tabel Terpusat → Render PDF Sendiri + Pengisi IDML** | Satu katalog tabel deklaratif (`katalog_podes.json`) menggerakkan pembaca data, editor UI, dan generator halaman tabel/daftar/teks PDF (PyMuPDF + font resmi BPS). Jalur `.idml` mengisi template IDML BPS Pusat secara struktural. | Penempatan tabel di PDF langsung bisa selisih ±1–2 mm dari ekspor InDesign, namun **sangat mudah gonta-ganti / tambah tabel**, halaman & Daftar Tabel selalu sinkron otomatis, dan tidak terikat PDF tahun lalu. | **Dipilih pengguna** |
| **Pilihan 2 — Patch PDF Edisi 2025 (ala KCDA) + Pengisi IDML** | PDF langsung menimpa angka di atas PDF 2025 dengan redaksi teks; IDML mengisi template 2026. | Presisi piksel 100% sama dengan 2025, tapi kaku: perubahan jumlah tabel/kolom atau siklus Sensus 21 Bab memaksa edit PDF dasar di InDesign dulu. | Ditolak |
| **Pilihan 3 — IDML Saja + Ekspor via InDesign COM** | Hanya membangun `.idml` lalu memanggil InDesign untuk membuat PDF. | Gagal di komputer tanpa Adobe InDesign dan terlalu lambat untuk pratinjau langsung. | Ditolak |

---

## 4. Arsitektur Modul & Struktur Folder

Seluruh kode baru berada di dalam root workspace `c:\Users\muhak\Documents\BRS\Otomasi Podes\` tanpa mengubah folder arsip yang ada.

```text
Otomasi Podes/
├── app_podes.py               # Flask host (port default 5195), CSRF origin check, /podes/api/versi|tema
├── desktop.py                 # Peluncur desktop WebView2 / Edge --app, log file, DWM dark titlebar
├── server.py                  # Werkzeug server dengan SO_EXCLUSIVEADDRUSE (Windows)
├── pasang.py                  # Installer/uninstaller Windows tanpa hak admin (%LOCALAPPDATA%\Programs\Otomasi Podes)
├── jalankan.bat               # Pintasan mode pengembang
├── podes/                     # Flask Blueprint mandiri (url_prefix="/podes")
│   ├── __init__.py            # Routes API HTTP, ruang() (asli vs latihan), singleton state, validasi sebelum susun
│   ├── lokasi.py              # Resolusi path dev vs PyInstaller (BEKU, AKAR, STATIC, TEMPLATE_BAWAAN, DATA, HASIL)
│   ├── katalog.py             # Pemuat & model katalog Bab, Tabel, PanelTabel, Kolom, Wilayah dari template/katalog_podes.json
│   ├── data.py                # Penyimpanan data tabel (isian, acuan tahun lalu, Lampiran 1), format angka BPS, validasi
│   ├── mentah.py              # Pembaca raw Excel (part-1+part-2 / gabungan) & pure-Python DBF + agregasi skema 2026 & 2025
│   ├── excel_spss.py          # Parser Excel olahan SPSS (1-sheet HASIL OLAHAN SPSS & 62-sheet) + ekspor Excel bersih 62 sheet
│   ├── infografis.py          # Kalkulator angka & persentase Infografis Bab 1–11 (dari raw atau fallback 62 tabel)
│   ├── ringkasan.py           # Generator & penyimpanan Ringkasan Eksekutif ID/EN berbasis angka 62 tabel
│   ├── desain.py              # Pengelola 15 slot gambar halaman, PDF Kuesioner, Pengantar, Foto/TTD, Tim, Katalog, Penjelasan Teknis
│   ├── warna.py               # Palet 5 peran warna (aksen, header, sub_total, belang1, belang2), turunan HLS, konversi RGB/CMYK
│   ├── pdf_buku.py            # Mesin render PDF buku B5 lengkap (facing pages, TOC dinamis, 2-kolom Penjelasan Teknis, 72 tabel, Kuesioner)
│   ├── idml.py                # Pengisi template .idml (trim baris 43->K, isi 72 tabel, teks depan, swatch warna, relink Links/)
│   ├── indesign.py            # Opsional: ekspor PDF/INDD lewat Adobe InDesign COM (cscript + ExtendScript)
│   └── static/                # SPA vanilla HTML/CSS/JS tanpa bundler (index.html, css/podes.css, js/podes.js, fonts/)
├── template/                  # Aset bawaan yang ikut dikemas ke aplikasi (disalin bersih saat bangun)
│   ├── katalog_podes.json     # Sumber tunggal definisi 11 Bab, 62 Tabel + Lampiran 1, 72 panel, multi-header, alias SPSS, catatan kaki
│   ├── skema_mentah.json      # Pemetaan variabel raw kuesioner -> aturan agregasi untuk skema 2026 & 2025 (mudah ditambah)
│   ├── penjelasan_teknis.json # Teks terstruktur Penjelasan Teknis Umum, Bab 1–11 (ID/EN), dan Daftar Pustaka (diekstrak dari IDML 2026)
│   ├── desain_bawaan.json     # Nilai bawaan Katalog, Tim Penyusun, Kata Pengantar ID/EN, contoh acuan 2025 Belitung
│   ├── aset_bawaan/           # Ekstrak sampul, 11 pembatas bab, pembatas lampiran, swoosh/header/footer, contoh Kuesioner 2026
│   ├── fonts/                 # Montserrat (SemiBold/Bold/Italic) & Segoe UI (Regular/Italic/Bold/BoldItalic/Light)
│   └── indesign/              # Publikasi Podes 2026 - Kabko.idml (+ Links bawaan)
├── kemasan/                   # bangun.py, setup_pemasang.py, ikon.ico, catatan_rilis.md
├── tests/                     # test_podes.py (unittest regresi end-to-end)
└── docs/superpowers/specs/    # Dokumen rancangan ini
```

> **Isolasi Berkas Asli:** Saat membangun `template/`, aset yang dibutuhkan (`Montserrat`, `Segoe UI`, `Publikasi Podes 2026 - Kabko.idml`, `HEADER/FOOTER`, ekstrak teks `penjelasan_teknis.json`, dan gambar bawaan dari PDF 2025) disalin/diekstrak sekali ke `template/`. Folder arsip asli milik pengguna tidak pernah ditulis atau dimodifikasi saat runtime.

---

## 5. Rincian Desain Komponen Kunci

### 5.1 Katalog Tabel Deklaratif (`template/katalog_podes.json` & `podes/katalog.py`)
Agar gonta-ganti atau menambah tabel sangat mudah, seluruh struktur publikasi didefinisikan dalam 1 berkas JSON terstruktur (diubah pada level sumber/developer saat struktur BPS berubah, lalu dibundel ulang ke `.exe`; bukan editor skema runtime di UI):
- **Lingkup geografis (BPS Kabupaten Belitung `1902`):** profil utama adalah **Kabupaten Belitung (`1902`)** dengan 5 kecamatan bawaan (`010` Membalong, `060` Tanjungpandan, `061` Badau, `062` Sijuk, `063` Selat Nasik). Jika di masa depan terjadi pemekaran/perubahan jumlah kecamatan pada berkas Belitung (`K <= 39`), jumlah baris tabel PDF dan IDML otomatis menyesuaikan urutan kode kecamatan dari data (PDF otomatis memecah tabel secara vertikal bila baris melebihi 1 halaman). Untuk file raw multi-kabupaten (mis. se-provinsi), pembaca otomatis memfilter ke `kode_kab` aktif (`1902`, dapat diubah lewat `pengaturan.json` bila dibutuhkan).
- **`bab` (1–11)**: nomor, judul ID, judul EN, kunci slot pembatas (`bab1`..`bab11`).
- **`tabel` (62 tabel utama + `lampiran_1`)**:
  - `id` (mis. `"2.3"`), `bab` (`2`), `judul_id`, `judul_en`, `catatan_id`, `catatan_en` (opsional, untuk catatan kaki superskrip seperti `1` di Tabel 2.1, 3.2, 8.2, Lampiran 1).
  - `baris_total`: apakah memiliki baris total kabupaten (`true` untuk semua 62 tabel + Lampiran 1) dan apakah memiliki kolom `Jumlah` di kanan.
  - `kolom`: daftar kolom leaf (mulai dari kolom `(2)` hingga `(N)`), masing-masing memuat:
    - `kunci` (unik dalam tabel, mis. `elpiji_3kg`), `nomor` (`2..N`), `label_id`, `label_en`, `grup_id`, `grup_en` (jika 2 tingkat header tergabung seperti Tabel 2.1, 2.6, 2.7, 2.8, 3.3, 5.1, 5.3, 7.2, 8.6, 9.1–9.3, Lampiran 1), `lebar` (bobot lebar relatif), `tipe` (`int` atau `persen`), `alias_spss` (daftar pola/nama kolom untuk mencocokkan ekspor SPSS dari berbagai versi sintaks), dan `hitung` (opsional rumus otomatis mis. `jumlah_baris` untuk kolom `Jumlah` atau `persen_cakupan` untuk Lampiran 1).
  - `panel`: pemecahan halaman untuk tabel lebar (`9` tabel yang terpecah 2 halaman: `2.3`, `2.8`, `3.2`, `6.3`, `7.5`, `7.6`, `8.2`, `8.3`, `8.4`), masing-masing mencantumkan daftar `kunci` kolom yang tampil di panel tersebut serta flag `lanjutan: true` untuk panel kedua.

> **Keputusan Desain (Builder):** Karena 100% tata letak tabel PDF, nomor kolom `(1)..(n)`, Daftar Tabel, dan pemetaan kolom SPSS membaca dari `katalog_podes.json`, menambah tabel baru (mis. `Tabel 1.6`) atau menambah kolom baru cukup dengan menambah satu entri di JSON (dan opsional aturan raw di `skema_mentah.json`).

### 5.2 Mesin Data Mentah (`podes/mentah.py` & `template/skema_mentah.json`)
Mendukung unggahan:
- **1 berkas `.xlsx` multi-sheet** (`part-1` + `part-2`, seperti `podes2026_desa_1902.xlsx`), digabung berdasarkan `IDDESA` (`kodedesa`).
- **1 berkas `.xlsx` gabungan 1 sheet** (seperti `Data Gabungan Podes Excel.xlsx`).
- **Banyak berkas `.dbf` sekaligus** (`*part*1*.dbf` + `*part*2*.dbf`), dibaca menggunakan pembaca biner dBASE III/IV pure-Python (tanpa dependensi eksternal) dan digabung berdasarkan `IDDESA`.

**Deteksi skema & filter kabupaten:**
- Skema otomatis terdeteksi dari keberadaan kolom penanda:
  - Skema **`2026`**: memiliki `r1401ak2`, `r1008a`, `r704ak2`, `r901a`.
  - Skema **`2025`**: memiliki `r1201ak2`, `r906a`, `r702ak2`, `r801a`.
- Jika berkas berisi lebih dari 1 kabupaten (mis. data se-provinsi), filter default memakai kode kabupaten aktif (`1902`), atau otomatis memakai kode kabupaten tunggal yang ditemukan jika hanya ada 1 kabupaten di berkas.
- **Aturan agregasi deklaratif** (berbasis `skema_mentah.json`, mereplikasi 100% logika resmi `Syntax publikasi podes 2026_kabkot_rev.sps` dan `3 [Kabkot] Syntax Publikasi Podes 2025_v2.sps`):
  - `count_eq(var, val)` / `count_in(var, [vals])` (mis. Tabel 1.1–1.5, 2.3, 4.1, 4.4, 5.7, 6.1–6.2, 7.2, 7.5–7.6, 8.5–8.6)
  - `count_expr(kondisi_boolean)` (mis. `r501a1 >= 1`, `r701ck2 > 0 or r701ck7 > 0`, `tanpa_bencana` semua `r601*k2 == 2`, `r1102` mengandung huruf `"A".."F"`, rentang umur `<=24`, `25..34`, dst.)
  - `sum_vars([vars])` (untuk Bab 9, 10, 11 — mis. `Total_SD = r701ck2 + r701ck7`, `Total_bankpemerintah = r1002a1 + r1002a2`)
  - **Penanganan Bab 6 (khusus Desa):** variabel `r1201..r1203` (2026) / `r1101..r1103` (2025) hanya dihitung pada baris yang terisi (non-null / status bukan kelurahan), identik dengan `CTABLES` SPSS.
  - **Lampiran 1 (Realisasi Cakupan):** otomatis mengisi jumlah desa berhasil dicacah per kecamatan dari jumlah record valid di data mentah (tidak berhasil dicacah default `0`, bisa diedit manual bila ada desa non-operasional/tidak tercacah).

### 5.3 Parser & Ekspor Excel Olahan SPSS (`podes/excel_spss.py`)
- **Deteksi otomatis format workbook:**
  1. Jika workbook memiliki sheet per tabel (`1.1`..`11.5` atau `tabel 1.1`..`tabel 11.5` ≥ 20 sheet), baca masing-masing sheet berdasarkan nomor tabel.
  2. Jika workbook hanya memiliki 1 sheet ekspor mentah SPSS (`HASIL OLAHAN SPSS` atau sheet pertama berisi blok-blok `* Tabel X.Y` / `Tabel X.Y` diikuti baris `kode_namakec`), pecah blok tabel secara otomatis berdasarkan penanda judul tabel + baris data kecamatan (`MEMBALONG`, `TANJUNGPANDAN`, dst. atau pola `^\d{3,7}\s+[A-Z]`).
  3. Jika workbook memiliki **keduanya** (seperti `1902_Output Olah Podes 2026.xlsx` yang punya `HASIL OLAHAN SPSS` sekaligus sheet `1.1`..`11.5`), prioritaskan sheet per tabel jika lengkap, dan otomatis fallback ke `HASIL OLAHAN SPSS` untuk tabel yang kosong/kurang.
- **Pemetaan kolom tahan-kolom-hilang:**
  - Menggabungkan teks header vertikal (baris variabel + baris label kategori, mis. `r508ak3` + `Pabrik/industri/usaha` pada Tabel 2.6, atau `Penanaman` + `Ada`/`Tidak` pada Tabel 2.7) lalu mencocokkan terhadap `alias_spss` tiap kolom katalog.
  - Jika sebuah kolom kategori di katalog tidak muncul di output SPSS (karena nilainya `0` di semua kecamatan, mis. Tabel 1.5, 2.3, 2.6, 4.1, 4.4, 6.1, 6.2), otomatis diisi `0` (dicetak `–`) dan dilaporkan secara transparan pada ringkasan unggahan (*"10 tabel memiliki kategori nol yang dilengkapi otomatis"*).
- **Normalisasi nilai & validasi:**
  - Membulatkan *floating-point* SPSS (`abs(x - round(x)) < 1e-4` → `int(round(x))`).
  - Mengenali baris kecamatan baik format `010 MEMBALONG`, `1902010 MEMBALONG`, maupun `Membalong`; mengabaikan baris total mentah (`Total`, `Kab/Kota`, `BELITUNG`, `Indonesia`) lalu menghitung ulang total kabupaten dari jumlah kecamatan serta memberi peringatan bila berbeda dengan baris total pada berkas SPSS.
- **Ekspor Excel 62 Sheet:** tombol *Unduh Excel Olahan* menghasilkan 1 berkas `.xlsx` rapi berisi lembar `Ringkasan` + 62 lembar `1.1`..`11.5` + `Lampiran 1` siap diserahkan/diperiksa silang dengan BPS Provinsi.

### 5.4 Kalkulator Angka Infografis (`podes/infografis.py`)
Menyediakan data terstruktur untuk **11 kartu Bab Infografis** (sesuai `Syntax infografis publikasi podes 2026_KABUPATEN.sps` & tampilan Canva Podes):
- Bila data berasal dari **Data Mentah (Raw)**: seluruh 100% indikator infografis dihitung langsung dan disimpan di `data/infografis.json` (termasuk indikator khusus raw seperti *pemanfaatan laut* `r302b1..5`, *status hutan* `r303b`, *desa 100% berlistrik/sebagian/tidak*, dan *gabungan keberadaan SMA/MA/SMK*).
- Bila data berasal dari **Excel Olahan SPSS**: indikator yang tersedia dari 62 tabel (~90% dari total indikator infografis) dihitung otomatis (jumlah & persentase 2 desimal berkoma), sementara indikator khusus raw diberi tanda *"Hanya tersedia jika unggah data mentah"*.
- Setiap kartu Bab dilengkapi tombol **Salin ringkasan Bab** untuk mempermudah pengisian di Canva.

### 5.5 Ringkasan Eksekutif Otomatis (`podes/ringkasan.py`)
Menyusun draf otomatis **Ringkasan Eksekutif (ID)** dan **Executive Summary (EN)** mengikuti struktur resmi 6–7 paragraf BPS Podes dengan seluruh angka diambil langsung dari 62 tabel aktif:
- Jumlah wilayah administrasi (total, desa, kelurahan, UPT/SPT bila > 0) — Tabel 1.1 & periode pendataan (dapat disesuaikan, default `15 April – 14 Mei <tahun>`).
- Sektor penghasilan utama (pertanian, jasa, industri — diurutkan atau disebutkan lengkap sesuai data) — Tabel 1.4.
- Produk unggulan (Tabel 5.7), fasilitas perkreditan KUR/KUBE/KUK (Tabel 5.5), sinyal telepon seluler & internet 5G/4G/LTE (Tabel 4.6 & 4.7; otomatis menyesuaikan kalimat bila 100% desa punya sinyal vs sebagian).
- Pencemaran air/tanah/udara (Tabel 2.5; otomatis merangkai frasa *"tidak terdapat pencemaran..."* jika 0) dan kejadian bencana alam terbanyak (Tabel 8.2, otomatis menyebut bencana yang > 0).
- Infrastruktur pendidikan (SD, MI, SMP, MTs, SMA, MA, SMK, PT negeri/swasta — Tabel 9.1–9.5) dan kesehatan (RS, Puskesmas rawat inap & tanpa rawat inap — Tabel 10.1–10.2).
- Seluruh penyebutan wilayah otomatis memakai nama kabupaten aktif (`Kabupaten Belitung` / `Belitung Regency`). Pengguna bebas menyunting teks ID/EN di layar `02 Desain`, dengan indikator *Disunting manual* dan tombol *Kembalikan ke otomatis*.

### 5.6 Mesin Render PDF Buku B5 (`podes/pdf_buku.py` & `podes/warna.py`)
Merender berkas PDF akhir (`Statistik Potensi Desa Kabupaten Belitung <tahun>.pdf`) secara deterministik memakai PyMuPDF (`pymupdf`) + font tertanam `Montserrat` & `Segoe UI`:
- **Geometri B5 JIS (`498.90 × 708.66 pt` = `17,6 × 25,0 cm`), facing pages:**
  - Halaman genap (kiri): area konten `x = 39.7 .. 442.2 pt` (lebar `402.5 pt`), hiasan sudut kiri atas, running header kiri (`STATISTIK POTENSI DESA KABUPATEN BELITUNG <TAHUN>`), pil nomor halaman kiri bawah + footer EN (`VILLAGE POTENTIAL STATISTICS OF BELITUNG REGENCY <TAHUN>`).
  - Halaman ganjil (kanan): area konten `x = 56.7 .. 459.2 pt` (lebar `402.5 pt`), hiasan sudut kanan atas, running header kanan (nama bab ID), pil nomor halaman kanan bawah + footer EN (nama bab EN).
- **Urutan halaman otomatis (2-pass untuk penomoran Daftar Isi/Tabel/Lampiran akurat):**
  - *Pass 1* menyusun urutan halaman dan mencatat nomor halaman Romawi (`v..xxiv`) dan Arab (`1..N`) aktual setiap Bab, setiap 62 Tabel, Daftar Pustaka, Lampiran 1, dan Lampiran 2.
  - *Pass 2* (atau injeksi halaman daftar) merender **Daftar Isi**, **Daftar Tabel**, **Daftar Lampiran**, dan **Halaman Katalog** (`xxiv + <N> Halaman/Pages`) dengan angka halaman yang 100% tepat.
  - Aturan *facing-page*: setiap Pembatas Bab (1–11), Daftar Isi, Daftar Tabel, Daftar Lampiran, Penjelasan Teknis Umum, Daftar Pustaka, dan Pembatas Lampiran dimulai di halaman ganjil (kanan), dengan halaman genap kosong ber-background putih otomatis disisipkan bila perlu; Cover Belakang selalu berakhir di halaman genap terakhir.
- **Renderer Tabel (`gambar_tabel`):**
  - Judul `Tabel` / *`Table`* (atau `Lanjutan Tabel` / *`Continued Table`*) + nomor tabel (`1.1`) + judul dwibahasa ID (bold) & EN (bold-italic).
  - Header 1-baris atau 2-baris dengan *column span* dan *row span* (warna `header`), baris nomor kolom `(1)..(n)` (warna `sub_total`), garis pemisah tipis, baris kecamatan dengan *zebra striping* (`belang1` / `belang2`), baris total kabupaten bold (warna `sub_total`), catatan kaki di bawah tabel bila ada.
  - Format angka BPS ketat: bilangan bulat tanpa desimal, pemisah ribuan titik (`.`), nilai `0` dicetak *em-dash* (`–`), sel kosong ditandai sorotan merah lembut saat pratinjau jika *Tandai sel kosong* aktif.
- **Renderer Penjelasan Teknis 2 Kolom (`gambar_penjelasan_teknis`):**
  - Merender teks ID (kolom kiri) dan EN (kolom kanan) dari `template/penjelasan_teknis.json` (hasil ekstraksi bersih dari IDML 2026, otomatis menggeser tahun & nama kabupaten), dengan pemenggalan baris rapi dan nomor poin menggantung (*hanging indent*). **Keputusan v1:** *Penjelasan Teknis* dan *Daftar Pustaka* bersifat *read-only* di UI (otomatis menggeser tahun/nama wilayah); jika BPS Pusat mengubah definisi di tahun mendatang, cukup perbarui `template/penjelasan_teknis.json`.
- **Tata Letak Kata Pengantar (`v`/`vi`) di PDF Langsung:**
  - Mengikuti tata letak resmi Podes 2025 Belitung: paragraf 1 membentang penuh di atas, foto *cutout* Kepala BPS dipasang di sisi kiri bawah halaman `v` (ID) dan dicerminkan di sisi kanan bawah halaman `vi` (EN), paragraf 2–4 mengalir di sisi sebelahnya, diikuti blok tempat/bulan/jabatan, gambar TTD PNG, dan nama Kepala BPS. Jika foto Kepala BPS dikosongkan, seluruh paragraf otomatis memakai lebar penuh.
- **Penyisipan Lampiran 2 (Kuesioner PDF):**
  - Mengambil halaman-halaman PDF kuesioner unggahan (bawaan: `Kuesioner Podes2026-Desa [Kondisi Infra].pdf`, 11 halaman), menempelkan masing-masing halaman secara proporsional (`show_pdf_page`) di dalam area konten B5 lengkap dengan header/footer & nomor halaman Arab lanjutan.
- **Warna Tema (`podes/warna.py`):**
  - 5 peran warna (`aksen` `#F89039`, `header` `#FBAF25`, `sub_total` `#FECD64`, `belang1` `#FFEFBC`, `belang2` `#FFFBEF`) dengan fitur pilih 1 warna utama → turunkan keluarga warna harmonis secara otomatis (HLS), plus pilihan preset warna BPS.
  - Hiasan sudut kiri/kanan atas dirender sebagai bentuk vektor/tint warna tema sehingga ikut berubah selaras saat pengguna mengganti warna!

### 5.7 Mesin Pengisi IDML & Jembatan InDesign (`podes/idml.py` & `podes/indesign.py`)
- **Sumber template:** default `template/indesign/Publikasi Podes 2026 - Kabko.idml`, dan pengguna dapat mengunggah berkas `.idml` baru (dari BPS Pusat tahun mendatang) di tab `02 Desain → Template IDML`. Saat unggah IDML baru, aplikasi memetakan tabel terhadap katalog aktif (`template/katalog_podes.json`) dan memberi peringatan daftar tabel yang tidak cocok/berlebih tanpa mengubah katalog secara otomatis.
- **Pemetaan 72 tabel secara struktural:** memetakan setiap `Story` bertabel melalui teks judul di spread yang sama + pola nomor kolom `(1)..(n)` / header kolom (bukan ID story kaku), sehingga tetap bekerja bila ID story berubah pada template tahun baru.
- **Pemangkasan & pengisian baris tabel IDML:**
  - Mempertahankan baris header (`Row 0`, dan `Row 1` bila 2 tingkat), baris nomor kolom `(1)..(n)`, dan baris pemisah tipis (`spacer`).
  - Mempertahankan tepat `K` baris isi kecamatan (5 untuk Belitung) + 1 baris total di akhir, membuang sisa baris kosong template (`39 - K` baris), memperbarui atribut `BodyRowCount`, dan mengindeks ulang `Row/@Name` serta `Cell/@Name` (`col:row`) secara berurutan agar valid 100% saat dibuka di Adobe InDesign.
  - Mengisi teks nama kecamatan, total kabupaten, dan nilai angka terformat BPS (`.` & `–`) sembari mempertahankan `ParagraphStyleRange` asli (`Podes Isi Tabel`, `Podes Isi Tabel angka`, `Podes Isi Tabel Total`).
- **Pembaruan teks, warna, & tautan (batasan eksplisit IDML):**
  - Mengganti placeholder `X`, tahun lama, nama kabupaten pada Katalog, Tim Penyusun, Kata Pengantar, Ringkasan Eksekutif, dan MasterSpreads (header/footer).
  - Memperbarui swatch warna tema di `Resources/Graphic.xml`.
  - Menyalin seluruh aset gambar aktif (sampul, 11 pembatas bab, pembatas lampiran, header/footer, PDF kuesioner) ke folder `Links/` di sebelah `.idml`, memperbarui atribut `LinkResourceURI` menjadi jalur relatif/lokal yang valid, serta mengemasnya menjadi arsip `.zip` siap pindah komputer.
  - **Kuesioner PDF variabel pada IDML:** template 2026 memiliki tepat 11 bingkai `<PDF PageNumber="1..11">` (sesuai Kuesioner 2026). `idml.py` me-relink seluruh bingkai yang ada hingga `min(jumlah_hal_kuesioner, slot_template)` dan mengosongkan sisa slot bila kuesioner lebih pendek; jika kuesioner baru melebihi slot template, aplikasi memberi peringatan jelas agar halaman tambahannya ditambah di InDesign (tidak mensintesis spread XML baru secara berisiko). Sementara itu, **PDF Langsung (`pdf_buku.py`)** otomatis mendukung berapa pun jumlah halaman kuesioner.
  - **Foto Kepala BPS & TTD pada IDML:** karena template IDML resmi BPS Pusat tidak memiliki bingkai gambar pada spread Kata Pengantar (`v`/`vi`), `idml.py` memperbarui teks Kata Pengantar & nama Kepala BPS saja tanpa menyuntikkan bingkai *text-wrap* sintetis; Foto Kepala & TTD penuh otomatis terpasang pada **PDF Langsung** (dan berkas PNG-nya tetap ikut disalin ke folder `Links/` agar mudah ditempel manual bila pengguna membuka `.idml`).
- **Jembatan InDesign COM (`podes/indesign.py`):** mendeteksi apakah Adobe InDesign terpasang via registry Windows (`InDesign.Application`); jika ada, menampilkan tombol opsional **Ekspor lewat InDesign** pada layar `03 Susun` untuk membuka `.idml`, memperbarui links, memeriksa teks meluap, dan mengekspor PDF `[High Quality Print]` + `.indd`.

### 5.8 Antarmuka Pengguna (`podes/static/`) & Penyimpanan Data
Mengikuti bahasa visual dan alur ergonomis **Otomasi KCDA** (SPA vanilla HTML/CSS/JS, tema terang/gelap, pintasan keyboard `Ctrl+K` cari cepat, `Ctrl+Z`/`Ctrl+Y` undo/redo grid, seret-lepas berkas di mana saja):
- **Navigasi 3 Tahap:** `Beranda` · `01 Data` · `02 Desain` · `03 Susun` + `Panduan` + indikator `Mode Latihan` + pengalih tahun edisi (default `2026`).
- **Layar `01 Data`:**
  - Tombol utama **Unggah Data** (mendukung drag-and-drop sekaligus: `.xlsx` mentah, `.dbf` mentah, atau `.xlsx` olahan SPSS — aplikasi mendeteksi jenis berkas otomatis dan menampilkan ringkasan hasil impor), ditambah tombol **Unduh Excel Olahan**.
  - Bilah kiri: pencarian cepat, daftar 11 Bab → 62 Tabel + Lampiran 1 (dengan indikator progres terisi), plus item khusus **Angka Infografis (Bab 1–11)**.
  - Panel kanan: editor grid bergaya Excel (copy/paste multi-sel `Ctrl+V`, toggle tampilkan acuan tahun lalu, tombol isi nol `–`, filter lihat hasil terformat BPS) **atau** tampilan kartu **Angka Infografis** siap salin ke Canva.
- **Layar `02 Desain`:** sub-tab `Halaman & Kuesioner` (15 slot gambar + slot PDF Kuesioner + unggah massal), `Ringkasan Eksekutif` (ID/EN otomatis & dapat disunting), `Kata Pengantar` (ID/EN + Foto Kepala & TTD), `Tim & Katalog`, `Warna` (studio 5 warna), `Template IDML` — dilengkapi panel **Pratinjau langsung** di sisi kanan.
- **Layar `03 Susun`:**
  - Panel kanan: daftar pemeriksa **Sebelum menyusun** (kelengkapan 62 tabel + Lampiran 1, status Ringkasan Eksekutif, slot gambar sampul/bab, Kuesioner terpasang, nomor publikasi) & daftar lompat halaman/bab.
  - Panel kiri: panggung pratinjau spread buku 2 halaman + penampil layar penuh (zoom & pan), dengan tombol aksi **Susun PDF**, **Buat Paket IDML**, **Susun Keduanya (PDF + IDML)**, dan tombol opsional **Ekspor via InDesign**.
- **Penyimpanan Lokal (`DATA/` atau `DATA/latihan/` saat Mode Latihan) & Cakupan Multi-Edisi:**
  - Pengalih edisi mendukung tahun bebas (default `2026`, dapat beralih ke `2025`, `2027`, dst.). Acuan tahun lalu untuk edisi `E` otomatis mengambil data `E-1` dari `isian.json` (data Podes 2025 Belitung di-seed sebagai baseline bawaan di `template/desain_bawaan.json` sehingga edisi `2026` langsung memiliki pembanding `2025`, dan `2027` otomatis membandingkan dengan `2026`; untuk `2025` acuan kosong karena struktur Sensus 2024 berbeda).
  - **Tersimpan per edisi (keyed by tahun):** `isian.json` (nilai 62 tabel + Lampiran 1), `infografis.json` (hasil hitung 11 bab infografis), `ringkasan.json` (draf & suntingan Ringkasan Eksekutif ID/EN), serta nilai Katalog spesifik edisi (nomor publikasi & volume, otomatis maju bila edisi baru belum diisi).
  - **Tersimpan bersama / dipakai terus sampai diganti (mengikuti pola KCDA):** `desain.json` + folder `aset/` (15 slot sampul/pembatas bab, PDF Kuesioner, Foto Kepala, TTD, teks dasar Kata Pengantar ber-token `{tahun}`, Tim Penyusun, IDML kustom) dan `warna.json` (palet 5 peran).
  - **Preferensi global:** `pengaturan.json` (edisi aktif, kode kabupaten `1902`, sumber impor terakhir per edisi), `mode.json` (`latihan: true/false`), `preferensi.json` (`tema: sistem|light|dark`).
- **Output (`HASIL/<edisi>/` atau `HASIL/Latihan/<edisi>/`):**
  - `Statistik Potensi Desa Kabupaten Belitung <edisi>.pdf`
  - `Paket IDML Podes <edisi>/` (berisi `.idml` + folder `Links/`) dan `Paket IDML Podes <edisi>.zip`
  - `Hasil Olahan Podes <edisi>_1902.xlsx` (bila diekspor)

---

## 6. Strategi Verifikasi, Kerahasiaan Data, & Kemasan

1. **Kebijakan Aset Bawaan vs Data Mikro Rahasia:**
   - **Boleh dibundel di `template/aset_bawaan/`:** `Kuesioner Podes2026-Desa [Kondisi Infra].pdf` (kuesioner kosong yang memang dimuat di publikasi umum, disalin sekali dari `..\Otomasi KDA\Podes\` saat penyiapan template agar PDF 2026 langsung lengkap tanpa unggah ulang), serta ekstrak gambar bawaan (cover/pembatas dari PDF 2025 publik) dan `Publikasi Podes 2026 - Kabko.idml`.
   - **Dilarang masuk repo atau bundel `.exe`/`.zip`:** data mikro mentah (`podes2026_desa_1902.xlsx`, berkas `.dbf` 2026/2025, `.sav`). `kemasan/bangun.py` hanya mengemas `template/` dan `podes/static/`.
   - **Pengujian paritas 2026 di `tests/test_podes.py`:** membaca berkas raw 2026 melalui variabel lingkungan `PODES_RAW_2026_DIR` (default relatif ke `..\Otomasi KDA\Podes\Fwd Perbaikan Data Mikro Podes 2026\1902`), menjalankan uji paritas penuh di komputer pengembangan ini, dan melewatinya secara bersih (`skipTest`) bila berkas tidak ada di komputer lain.

2. **Uji Regresi Otomatis (`tests/test_podes.py`, `unittest`):**
   - **Paritas Data Mentah 2026 (Wajib 100%):** memproses `podes2026_desa_1902.xlsx` dan 3 berkas `.dbf` 2026 melalui `podes/mentah.py` lalu membandingkan **setiap sel dari seluruh 62 tabel** terhadap `1902_Output Olah Podes 2026.xlsx` (menguji 0 selisih!).
   - **Paritas Data Mentah 2025:** memproses `Data Gabungan Podes Excel.xlsx` dan `.dbf` 2025 lalu membandingkan terhadap `Tabel Hasil Olahan Podes 2025_1902.xlsx`.
   - **Parser Excel SPSS (3 variasi):** menguji pembacaan 1-sheet `HASIL OLAHAN SPSS`, 62-sheet `1.1`..`11.5` (2026), dan 62-sheet `tabel 1.1`..`tabel 11.5` (2025), termasuk 10 tabel berkolom nol hilang dan angka *floating-point*.
   - **Infografis & Ringkasan Eksekutif:** memverifikasi perhitungan persentase Bab 1–11 dan tidak adanya kata `"Indonesia"` atau placeholder `"X"`.
   - **Penyusunan PDF Langsung:** memverifikasi PDF 2026 terbaca bersih oleh PyMuPDF, ukuran B5 tepat, nomor halaman Daftar Isi/Daftar Tabel cocok dengan halaman aktual, Lampiran 2 Kuesioner (11 halaman) tersemat benar, tema warna berubah, dan cap `LATIHAN` muncul di mode latihan.
   - **Pembuatan IDML:** memverifikasi zip valid, seluruh XML terurai bersih, setiap 72 tabel memiliki tepat `5 kecamatan + 1 total` baris data (bukan 43 baris), indeks `Cell/@Name` urut, angka terformat `.` dan `–`, serta folder `Links/` lengkap.
   - **Uji API Flask:** seluruh alur unggah, simpan sel, desain, pratinjau, susun PDF+IDML, dan isolasi Mode Latihan.
3. **Kemasan Desktop (`kemasan/bangun.py`):**
   - 3 tahap PyInstaller mengikuti `Otomasi KCDA`: build `--onedir` (`Otomasi Podes.exe` + bundle `template/` & `podes/static/`), arsip portabel `Rilis/Otomasi Podes <versi> (portabel).zip`, dan installer onefile `Rilis/Setup Otomasi Podes <versi>.exe`.

---

## 7. Keputusan yang Diserahkan ke Implementer (Builder)
- Skema detail endpoint REST (`/podes/api/...`) dan struktur CSS/komponen JS di `podes/static/`.
- Implementasi eksak algoritma *word-wrap* dan *page-break* pada `podes/pdf_buku.py` selama mematuhi geometri B5, facing pages, dan font resmi BPS.
- Penamaan kunci internal kolom di `template/katalog_podes.json` selama konsisten antara `katalog.py`, `mentah.py`, `excel_spss.py`, `pdf_buku.py`, dan `idml.py`.
- Desain ikon aplikasi (`kemasan/ikon.ico` & `favicon.svg`) dengan karakter khas Podes/BPS yang serasi dengan Otomasi KCDA & BRS.
