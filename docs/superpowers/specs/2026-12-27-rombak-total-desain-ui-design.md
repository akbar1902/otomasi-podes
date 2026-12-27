# Rancangan Rombak Total Desain UI: Otomasi Podes

**Tanggal:** 27 Desember 2026 *(Diperbarui dengan standar craft 10 repositori desain & audit kontras/UX/motion)*  
**Lingkup:** Rombak total antarmuka aplikasi web/desktop `Otomasi Podes` (`podes/static/` & sinkronisasi latar awal `desktop.py`), mempertahankan 100% fitur, API backend, dan kemasan offline PyInstaller.

---

## 1. Tujuan, Mode & Arah Desain

Mengubah tampilan **Otomasi Podes** dari antarmuka berbilah atas + sidebar ganda yang padat teks menjadi ruang kerja desktop yang tenang, taktil, dan minimalis mengikuti karakter visual rujukan pengguna (**Tessera** dan **Pouch**), dengan standar rekayasa antarmuka kelas studio.

### Klasifikasi Sistem
- **Surface Mode / Register:** **Operate · Register R1 Utility** + **I3 Live-Preview Depth** (fokus langsung pada tugas, kecepatan kerja, ergonomi papan ketik, dan pratinjau cetak nyata).
- **Komitmen Referensi:** Referensi eksplisit pengguna (**Tessera & Pouch** — sidebar kiri mengambang berujung membulat, pengalih mode segmen cekung, pil aktif putih mengambang, meteran *tick-bar*, ikon solid kustom) menjadi jangkar visual utama, dipadukan secara ketat dengan disiplin kontras, stabilitas layout, UX aksesibel, dan minim teks.

### Arah Utama (5 Garis)
- **Produk:** Aplikasi desktop offline BPS Kabupaten Belitung untuk mengolah data Potensi Desa, mengatur desain & naskah, dan menyusun publikasi buku B5 PDF + paket InDesign.
- **Karakter:** Tenang, taktil, ringkas.
- **Dunia visual:** Studio terbitan modern — kanvas abu-kertas lembut, sidebar & pil aktif putih mengambang dengan bayangan tipis, tinta arang solid, dan satu aksen terakota Podes.
- **Momen visual utama (Aturan Chanel — fokus di titik bernilai, buang ornamen lain):**
  1. **Halaman buku B5 sesungguhnya** (sampul di Beranda, pratinjau langsung di Desain, *facing-pages spread* di Susun) tampil sebagai objek kertas nyata (hairline + bayangan kontak rapat + bayangan ambien lembut) tanpa bingkai ramai.
  2. **Meteran progres *tick-bar* 31 ruas** di dasar sidebar (terinspirasi meteran *Credits* Tessera) sebagai penanda sistematis kelengkapan 62 tabel.
- **Detail penanda (*signature*):** Set ~28 ikon SVG solid kustom bergaya *lunicons* (siluet tegas + potongan ruang negatif ≥ 1.8px) + pil aktif putih mengambang di atas sidebar `#F8F8F6`.

### Voice Card (Aturan Mikro-Teks)
- **Suara:** Ringkas, *bukan dingin* · Presisi, *bukan birokratis* · Tenang, *bukan pasif*.
- **Bukan kita:** Bukan brosur pemasaran, bukan chatbot ramah berlebihan, bukan log teknis mentah.
- **Kaidah teks:**
  - *Sentence case* di seluruh UI (nol huruf kapital penuh berjarak lebar, nol *eyebrow/kicker* di atas judul, nol tanda seru `!`, nol titik di akhir label/tombol).
  - Tombol memakai pola **kata kerja + objek** (`Unggah data`, `Susun PDF + IDML`, `Reset latihan`) dan kata kerja aksi selaras dengan konfirmasi (`Simpan` → `Tersimpan`, `Salin` → `Tersalin`, `Susun` → `Tersusun`).
  - Lulus uji **"Potong 30%"**: hapus kalimat pengantar repetitif, rantai titik-tengah (`A · B · C`), dan subjudul yang sudah jelas dari nama kontrolnya.
  - Gunakan elipsis tipografis asli `…` (`U+2026`), bukan `...`.
  - Pesan galat menyebut *apa yang terjadi + cara memperbaiki* secara persisten di tempat (`role="alert"`), bukan hanya toast yang lenyap.
  - Konfirmasi destruktif menyebut objek & dampak secara spesifik (nol dialog generik `Ya`/`Tidak`/`OK`).

### Goals, Non-Goals & Anti-Goals
- **Goals:**
  - Satu struktur **sidebar kiri menyatu mengambang** (`256px`) menggantikan bilah atas + sidebar ganda di layar Data dan Desain.
  - Tipografi **DM Sans** (variable `.woff2` dibundel offline) dengan angka tabular seragam dan penyesuaian bobot optik mode gelap.
  - Set lengkap **~28 ikon SVG solid kustom bergaya *lunicons*** yang lolos uji siluet & potongan ruang negatif pada ukuran `16px / 20px / 24px` (Mode Terang & Gelap).
  - Seluruh token warna lulus batas ganda **WCAG 2.2 AA (`≥4.5:1` teks/meta, `≥3:1` tepi input/ikon/fokus)** dan **APCA (`Lc ≥75` isi, `Lc ≥60` meta)**.
  - Seluruh 8 status kontrol, ergonomi keyboard (`Ctrl+K` 0ms, *roving focus*, WCAG 2.2 `focus-not-obscured` & `dragging-alternative`), dan seluruh fitur backend/UI berjalan 100% tanpa regresi.
- **Non-Goals:**
  - Tidak mengubah kontrak API backend (`/podes/api/*`), logika perhitungan data, generator PDF, atau pengisi IDML.
  - Tidak mengubah logo resmi **P1 Klaster Desa** maupun aset cetak buku B5 (`template/`).
  - Tidak menambahkan bundler/framework JS (tetap vanilla HTML/CSS/JS agar ringan dan langsung dikemas PyInstaller).
- **Anti-Goals:**
  - Nol kartu bersarang di dalam kartu (*maksimal dua tingkat permukaan*), nol *eyebrow* di atas judul, nol garis aksen vertikal satu sisi (`border-left`) pada kotak membulat, nol emoji/entitas HTML sebagai ikon, nol *icon rainbow*, nol `transition: all`, nol pergeseran layout (*layout shift*) saat hover/aktif/simpan.
  - Nol ketergantungan CDN eksternal — 100% identik saat offline.
  - Tidak mematahkan presisi lipatan baris cetak pada editor Penjelasan Teknis (`174.2pt` / `152.3pt` × `--pt-skala` memakai `Segoe UI`).

---

## 2. Pendekatan yang Dipertimbangkan

| Pendekatan | Ringkasan | Trade-off | Keputusan |
|---|---|---|---|
| **Pilihan 1 — Sidebar Kiri Menyatu (ala Tessera & Pouch)** | Menghilangkan bilah atas; menyatukan merek, pengalih mode segmen, navigasi kontekstual (pohon tabel Data / menu Desain / ringkasan), kontrol utilitas, dan *tick-bar* progres di satu sidebar mengambang kiri. | Perubahan kebiasaan posisi menu dari atas ke kiri, namun menghasilkan rombak total sejati dan memberi ruang kerja jauh lebih lebar & tinggi untuk spreadsheet, editor 2 kolom, dan pratinjau B5. | **Dipilih pengguna** |
| **Pilihan 2 — Bilah Atas Tetap + Rombak Gaya Visual** | Mempertahankan topbar + sidebar kedua, hanya mengganti warna, font, ikon, dan memendekkan teks. | Lebih familier bagi pengguna lama, tetapi masih menyisakan navigasi ganda bertumpuk dan hanya menangkap sebagian kecil karakter rujukan. | Ditolak |

---

## 3. Sistem Visual, Token & Rekayasa Gerak

### 3.1 Arsitektur Token 3 Lapisan & Palet Terkalibrasi Kontras
Seluruh gaya mengalir melalui 3 lapisan (**Primitif → Semantik → Komponen**), tanpa kode warna literal di aturan komponen.

> **Tema awal & Zero-FOUC:** Palet dasar `:root` adalah Mode Terang dengan `color-scheme: light dark`. Preferensi awal tetap **`sistem`** (mengikuti tema terang/gelap Windows dan sinkron dengan *titlebar* WebView2), diterapkan lewat skrip sinkron 4 baris di `<head>` sebelum CSS dirender agar tidak pernah berkedip putih saat dibuka di Windows Mode Gelap.

| Peran Semantik | Mode Terang | Mode Gelap | Kontras & Pemakaian |
|---|---|---|---|
| `--kanvas` | `#EFEFED` | `#121210` | Latar luar aplikasi (netral bertint hangat halus; gelap di batas L 0.18–0.24, bukan `#000`) |
| `--sidebar` | `#F8F8F6` | `#181816` | Kartu sidebar kiri mengambang (`+0.03 L` di mode gelap) |
| `--permukaan` | `#FFFFFF` | `#20201D` | Panel ruang kerja utama & pil aktif mengambang (`+0.03 L` lagi di mode gelap) |
| `--permukaan-halus` | `#F4F4F0` | `#272723` | Kepala tabel lengket, sel hitung (`readonly`), blok sekunder datar |
| `--kontrol` | `#E9E9E4` | `#2E2E2A` | Wadah segmen cekung (*recessed pill*) & tombol sekunder halus |
| `--tinta` | `#181816` | `#F2F1EC` | Teks utama & warna dasar ikon solid (`16.7:1` / `14.4:1`) |
| `--sekunder` | `#52504B` | `#AEACA4` | Teks pendukung & label input (`7.6:1` / `7.2:1`) |
| `--redup` | `#696760` | `#96948C` | Meta, label seksi, angka sekunder (**`5.3:1`** di atas `--sidebar` & `--permukaan`, lulus WCAG AA + APCA) |
| `--garis` | `rgba(24, 24, 22, 0.08)` | `rgba(242, 241, 236, 0.09)` | Hairline pemisah halus antar panel/baris |
| `--garis-input` | `rgba(24, 24, 22, 0.26)` | `rgba(242, 241, 236, 0.26)` | Tepi input/select/checkbox (**`≥3.1:1`** lulus WCAG 1.4.11) |
| `--garis-kuat` | `rgba(24, 24, 22, 0.18)` | `rgba(242, 241, 236, 0.20)` | Batas hover kontrol & tombol sekunder |
| `--aksen` | `#C24610` | `#EC6B2F` | Isi tombol utama (terang + teks putih **`5.03:1`**; gelap + teks `--tinta-di-aksen` **`5.79:1`**) |
| `--aksen-cerah` | `#D9551A` | `#EC6B2F` | Titik logo P1, ruas terisi *tick-bar*, cincin fokus (elemen grafis tanpa teks putih) |
| `--aksen-hover` | `#A93B0C` | `#F47C44` | Hover tombol utama |
| `--aksen-tekan` | `#913108` | `#D95C22` | Tekan (`:active`) tombol utama |
| `--tinta-di-aksen` | `#FFFFFF` | `#161614` | Teks & ikon di atas isi `--aksen` (**wajib ≥4.5:1**) |
| `--aksen-tinta` | `#B03E0D` | `#F68D58` | Teks aksen di atas latar terang/gelap maupun di atas `--aksen-lembut` (nol teks abu netral di atas tint!) |
| `--aksen-lembut` | `rgba(217, 85, 26, 0.10)` | `rgba(236, 107, 47, 0.15)` | Sorotan sel fokus & status terpilih halus |
| `--ok` / `--peringatan` / `--bahaya` | `#1B7D48` / `#9A5F0C` / `#BF3526` | `#4AC282` / `#E3A74A` / `#E86A5D` | Semantik status (selalu dipasangkan dengan ikon/label, tidak pernah warna saja) |
| `--ok-lembut` / `--peringatan-lembut` / `--bahaya-lembut` | tint `10%` | tint `14%` | Latar lencana/alert semantik |

- **Tangga Kedalaman & Permukaan (Maksimal 2 Tingkat — Nol Kartu Bersarang):**
  - Mode terang: sidebar mengambang memakai `1px solid rgba(24,24,22,0.06)` + bayangan lembut `0 2px 12px rgba(0,0,0,0.03)`; pil aktif memakai `#FFFFFF` + hairline `0.06` + bayangan 2 lapis tipis `0 1px 2px rgba(0,0,0,0.06), 0 4px 10px rgba(0,0,0,0.03)`; pratinjau kertas B5 memakai hairline + bayangan kontak rapat + ambien lembut. Panel isi dalam ruang kerja tetap datar (dipisah ruang kosong `16–24px`, blok `--permukaan-halus`, atau hairline `--garis` — **tidak ada kartu berbingkai di dalam kartu**).
  - Mode gelap: **bayangan jatuh dimatikan total** (kecuali scrim modal & kertas B5); kedalaman dibangun murni lewat tangga kecerahan `+0.03 L`, hairline, dan sorotan atas `inset 0 1px 0 rgba(255,255,255,0.07)` pada pil aktif.
- **Skala Z-Index Tetap:** `1` dasar · `10` terangkat · `100` popover · `200` sticky konten · `300` sidebar · `400` modal · `500` toast · `600` tooltip.
- **Permukaan Browser Bertema:** `::selection` memakai `--aksen-lembut` + `--tinta`; `caret-color: var(--aksen-cerah)`; scrollbar tipis tenang; `text-underline-offset: 3px`.

### 3.2 Radius Konsentris & Grid Spasi
- Grid spasi ketat `4px`: `4, 8, 12, 16, 20, 24, 32`.
- Rumus radius bersarang (`inner = max(2px, outer − padding)`):
  - Sidebar mengambang: `20px` (padding dalam `8px`) → baris pil aktif di dalamnya: **`12px`**.
  - Wadah segmen mode cekung (`.segmen-mode`): `14px` (padding `4px`) → pil mode aktif di dalamnya: **`10px`**.
  - Panel ruang kerja utama: `16px` (padding `20–24px`) → kontrol/tombol/input di dalamnya: **`10px`**, chip/thumbnail kecil: **`8px`**, badge hitung bulat: `999px`.

### 3.3 Tipografi (Offline Bundled + Stabilitas Optik)
- **Keluarga utama:** **DM Sans** (variable `.woff2` `latin` + `latin-ext`, `font-optical-sizing: auto`, `font-synthesis: none`, `font-display: swap`) di `podes/static/fonts/`. Font lama tak terpakai (`Urbanist`, `BricolageGrotesque`, `Inter`) dihapus agar bundel `.exe` tetap ramping.
- **Keluarga pendamping:** **IBM Plex Mono** terbatas murni untuk kode `#HEX`, token `{tahun}`, dan keycap pintasan. Seluruh angka UI (progres `48/62`, nomor tabel, isi spreadsheet, nomor halaman) menggunakan **DM Sans** + `font-variant-numeric: tabular-nums`.
- **Skala & Bobot:**
  - Maks 3 bobot: `400` (isi/meta), `500` (menu, label, tombol, angka), `600` (judul halaman & merek).
  - **Kompensasi optik mode gelap:** Pada mode gelap, bobot teks isi variabel diturunkan tipis ke `370` agar huruf terang di atas latar gelap tidak tampak menebal (*blooming*).
  - **Dilarang mengubah `font-weight` saat hover/aktif/terpilih** (mencegah pergeseran lebar huruf horizontal).
  - `text-wrap: balance` pada judul; `text-wrap: pretty` pada teks panduan/paragraf (`45–75ch`).
  - Pengecualian presisi cetak: textarea editor Penjelasan Teknis tetap memakai `"Segoe UI", system-ui, sans-serif` (`10pt × --pt-skala`) agar pemenggalan baris identik dengan PDF B5.

### 3.4 Set Ikon Solid Kustom (Gaya `lunicons`)
- Modul terpusat `podes/static/js/ikon.js` (`window.PodesIkon(nama, ukuran)`) tanpa dependensi eksternal.
- **Standar ketajaman:** Grid `24×24`, massa optik diseragamkan di area aktif `20×20`, siluet penuh (`fill="currentColor"`), potongan ruang negatif (`fill-rule="evenodd"`) selebar **`≥1.8px`** agar lubang detail tidak menutup pada layar Windows `1×` di ukuran `16–18px`. Diverifikasi lewat lembar uji `16px / 20px / 24px` (Terang & Gelap).
- **Hukum warna monokrom:** Semua ~28 ikon UI memakai `--tinta` (aktif/utama) atau `--sekunder` (pasif) — nol *icon rainbow*. Warna khusus hanya pada logo resmi P1 Klaster Desa dan ikon status semantik (selalu berpasangan dengan teks).
- **Aksesibilitas kontekstual:** Ikon di samping teks memakai `aria-hidden="true"`; tombol ikon tunggal wajib membawa `aria-label`, tooltip, serta `aria-pressed` / `aria-expanded`. Menggantikan 100% karakter HTML mentah (`&#8630;`, `&#8249;`, `&times;`, `&#9888;`).

### 3.5 Rekayasa Gerak, 8 Status Kontrol & Nol Pergeseran Layout
- **Gerbang Frekuensi (Emil Kowalski):**
  - **Aksi cepat & seluruh aksi papan ketik (`Ctrl+K`, navigasi sel tabel, pindah mode/tab lewat keyboard) = `0ms` (tanpa animasi).**
  - Aksi sering (hover, pindah baris sidebar, toggle): warna/permukaan halus `140ms`, tekan tombol `:active { transform: scale(0.97); }` (`120ms`).
  - Aksi berkala (modal/popover dibuka klik mouse): `220ms` masuk (`scale(0.96) + opacity: 0` → `1`), `150ms` keluar (`65–70%` durasi masuk, lintasan sama). **Tidak pernah `scale(0)`**.
- **Kurva & properti:** `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`, `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)`. Hanya `transform`, `opacity`, `color`, `background-color`, `border-color`. **Dilarang keras:** `transition: all`, `translateX` saat hover nav, `scale` saat hover kartu, lebih dari 1 animasi serentak per area, serta spinner untuk proses `<300ms` (tunda tampilan loader agar respons lokal cepat tidak berkedip).
- **Kontrak 8 Status & Aksesibilitas:**
  - Prioritas: `disabled > loading > active > focus > hover > default` + `error` & `success`.
  - Hover dikurung di `@media (hover: hover) and (pointer: fine)`.
  - `:focus-visible` instan (`0ms`), cincin `2px solid var(--aksen-cerah)` + offset `2px` (inset `-3px` pada input/sel).
  - Overlay tertutup yang tetap di DOM memakai `visibility: hidden` + `inert` agar tidak mencegat klik atau Tab.
  - `@media (prefers-reduced-motion: reduce)` meniadakan `transform` menjadi pergantian cepat/crossfade singkat.
- **Anti Layout Shift:** `html, body { overflow-x: clip; }`, `scrollbar-gutter: stable`, `min-width: 0` pada anak flex/grid, `aspect-ratio` eksplisit pada pratinjau B5, `border-width` konstan pada input, lebar tombol/status terkunci (`Simpan` ↔ `Menyimpan…`, `Salin` ↔ `Tersalin`), serta slot pesan validasi `min-height: 1lh`.

---

## 4. Arsitektur Tata Letak & Layar

### 4.1 Kerangka Utama (Floating Sidebar + Ruang Kerja)
- Desktop lebar: `display: grid; grid-template-columns: 256px minmax(0, 1fr); gap: 16px; padding: 12px 16px 12px 12px;`.
- **Sidebar Kiri Mengambang (`.sidebar`):**
  1. **Kepala merek:** Logo resmi P1 Klaster Desa (`22px`) + `Podes` (`15px`, `600`); di kanan chip tahun `2026` (buka modal edisi) + tombol ikon solid `Cari` (`Ctrl+K`, tooltip + `aria-label`).
  2. **Pengalih Mode Segmen (ala Tessera):** Wadah cekung `.segmen-mode` berisi 4 mode (`Beranda`, `Data`, `Desain`, `Susun`, `aria-current="page"` pada yang aktif). Mode aktif melebar menjadi pil putih mengambang dengan **ikon solid + label**; 3 lainnya ikon solid dengan tooltip cepat (`aria-label`) — sekaligus diperkuat daftar berlabel di Beranda agar pengguna baru (*Jordan*) langsung paham.
  3. **Isi Sidebar Kontekstual (scroll mandiri + `scroll-padding-bottom`, navigasi `↑`/`↓`):**
     - **Beranda / Susun / Panduan:** Grup `Alur kerja` (≤4 baris: `Data`, `Desain`, `Susun`, `Infografis` dengan angka/status rata kanan tanpa pengulangan berlebih) + grup `Ruang` (`Mode latihan`, `Panduan`).
     - **Data:** Input `Cari tabel` (dengan `border: 1px solid var(--garis-input)`), baris `Infografis`, lalu pohon **Bab 1–11 + Lampiran 1** (`<button aria-expanded>` untuk kepala bab, `inert` bila terlipat, baris tabel `34px`, aktif terangkat jadi pil putih).
     - **Desain:** Grup `Tampilan` (`Sampul`, `Hiasan`, `Warna`, `Kuesioner` — 4 item), grup `Tulisan` (`Ringkasan`, `Pengantar`, `Naskah`, `Tim & Katalog` — 4 item), grup `Lanjutan` (`InDesign` — 1 item). Mematuhi aturan **Cowan ≤4 item per grup**.
  4. **Kaki Sidebar (Pinned Bottom):**
     - Pita kompak **Mode Latihan** (tampil hanya saat aktif, tombol langsung `Ulang` & `Keluar` tanpa teks panjang).
     - **Meteran Progres *Tick-Bar* (ala Tessera Credits — satu-satunya sumber angka progres `48/62` di chrome):** Label `Tabel lengkap` + `48/62` rata kanan + **31 batang vertikal** (`3px × 14px`, `border-radius: 2px`, ruas terisi `--aksen-cerah`, sisa `--kontrol`).
     - **Bilah utilitas mini:** Tombol `Tema` (ikon solid + status singkat `Sistem`/`Terang`/`Gelap`), tombol `Panduan`, dan nomor versi `v2026.12.3` rata kanan.

### 4.2 Perombakan Tiap Layar (Super Minim Teks & Zero Buried Actions)

1. **Beranda (`#layar-beranda`)**
   - Grid asimetris **44% : 56%** (bukan 50/50) agar pratinjau Sampul Depan B5 menjadi pusat gravitasi visual.
   - **Kiri:** Judul singkat `Podes 2026`, konteks wilayah tenang **di bawah judul** (`BPS Kabupaten Belitung` — bukan *eyebrow* di atas!), 3 baris tahapan ringkas ala Pouch (ikon solid + 2 kata judul + status rata kanan, nol paragraf penjelas), lalu 1 tombol utama (`Buka data`) dan 1 tombol sekunder tenang (`Mode latihan`).
   - **Kanan:** Pratinjau **Sampul Depan B5** dengan bayangan kertas 2 lapis di atas panggung tenang.

2. **Layar Data (`#layar-data`)**
   - 100% lebar ruang kerja milik editor tabel atau grid infografis (nol sidebar kedua).
   - Header 1 baris: `Data 2026` + chip sumber impor padat (muncul hanya jika sudah ada impor, nama berkas di-*middle-truncate* dengan `title` penuh) di kiri; tombol `Unduh Excel` + tombol utama `Unggah data` di kanan.
   - Kartu editor tabel putih bersih (1 tingkat, nol kartu di dalam kartu):
     - Header tabel: kode `Bab 1 — Tabel 1.1` (tanpa rantai titik-tengah) + indikator simpan terkunci lebarnya (`aria-live="polite"`: `Tersimpan` / `Menyimpan…`), judul ID, judul EN 1 baris, dan segmen `Isi | Format BPS`.
     - Bar alat tipis: centang `Acuan tahun lalu`, aksi `Edit teks`, dan ikon solid `Urungkan`, `Ulangi`, `Sebelumnya`, `Berikutnya`.
     - Spreadsheet: header lengket `--permukaan-halus`, kolom Kecamatan lengket kiri, sel memakai `scroll-margin-top`/`scroll-margin-left` agar fokus keyboard tidak tertutup header lengket, beda visual tegas antara sel rumus (`readonly`) dan sel input, nilai kosong tampil `—`, tempel blok Excel tetap pemaaf.
     - Empty state sebelum unggah: tampilkan apa yang belum ada + 1 tombol langsung `Unggah Excel atau DBF`.
   - Tampilan Infografis: header singkat (`Angka Infografis` + tombol `Salin semua`) + grid kartu bab datar rapi.

3. **Layar Desain (`#layar-desain`)**
   - 2 kolom lega: `[Editor Desain (minmax(0, 1fr))]` + `[Pratinjau B5 Langsung (clamp(296px, 25vw, 352px) sticky)]`. Pada desktop `1280×800`, editor mendapat >`640px` sehingga 2 kolom Penjelasan Teknis (`174.2pt × 2`) muat penuh di `--pt-skala: 1`.
   - Tidak ada header layar duplikat; tiap tab langsung membuka judul singkatnya. Semua kalimat bantuan repetitif dipangkas.
   - **Sampul & Pembatas (15 slot):** Drag-and-drop tukar posisi tetap jalan **ditambah tombol tukar/geser (`←` / `→`) saat fokus/hover** sebagai alternatif non-drag (**WCAG 2.2 AA `dragging-alternative`**).
   - **Mode Fokus Penjelasan Teknis:** Menyembunyikan sidebar utama + pratinjau kanan sekaligus untuk ruang tulis 2 kolom lebar, tetap menjaga rasio cetak PDF asli (`174.2pt` / `152.3pt` × `--pt-skala`).

4. **Layar Susun Buku (`#layar-susun`)**
   - Header 1 baris: `Susun Buku 2026` di kiri; tombol `Buka folder` di kanan.
   - Grid 2 kolom:
     - Kiri (`340px`): Bagian `Kesiapan` (daftar periksa kompak — ikon status sejajar 1 garis kiri + label + **tombol lompat langsung di baris yang belum lengkap**, mis. `Lengkapi` → langsung buka layar Data/Desain, nol aksi terkubur!) dipisah hairline dari bagian `Terbitkan` (centang `Tandai sel kosong`, tombol utama `Susun PDF + IDML`, 2 tombol kecil `PDF`, `IDML`, tombol InDesign bila terpasang, area status `aria-live="polite"`, kotak unduh tersembunyi sampai berkas benar-benar ada).
     - Kanan (`1fr`): Panggung pratinjau *spread* B5 dengan kontrol ringkas (`Lompat bagian`, ikon `Kiri`/`Kanan`, nomor halaman tabular, tombol `Perbesar`).

5. **Layar Panduan (`#layar-panduan`) & Modal**
   - Panduan 3 langkah super ringkas (maks 2 baris per langkah).
   - Modal `Cari cepat (Ctrl+K)` (0ms buka/tutup, roving `↑`/`↓` + `Enter`), `Pilih tahun`, `Edit teks tabel`, dan `Perbesar halaman (Zoom)` memakai focus trap, `Esc` tutup, `inert` latar, dan mengembalikan fokus ke tombol pemicu saat ditutup.

6. **Responsif & Breakpoint**
   - `1160px – 1259px`: lebar pratinjau B5 menyempit ke `284px` dan `--pt-skala` turun proporsional ke `0.88` (lebar & font berskala bersama sehingga pemenggalan baris tetap identik dengan PDF tanpa *overflow*).
   - `< 1160px`: pratinjau B5 turun rapi di bawah editor (`grid-template-columns: 1fr`), `--pt-skala` kembali `1`.
   - `< 960px`: sidebar kiri beralih menjadi bilah atas kompak + drawer geser (`--ease-drawer`) dengan `inert` saat tertutup.

---

## 5. File yang Disentuh

- `podes/static/fonts/`: bundel offline `DMSans-latin.woff2` & `DMSans-latin-ext.woff2` (variable weight 300–700, OFL Google Fonts), perbarui `fonts.css`, hapus font lama tak terpakai (`Urbanist`, `BricolageGrotesque`, `Inter`).
- `podes/static/js/ikon.js` *(baru)*: pustaka ~28 ikon SVG solid kustom bergaya *lunicons* + helper aksesibilitas kontekstual.
- `podes/static/index.html`: skrip anti-FOUC tema di `<head>`, kerangka baru berbasis floating sidebar menyatu, pemangkasan seluruh copy berlebih sesuai Voice Card, tetap menjaga ID DOM inti agar alur JS bersih.
- `podes/static/css/podes.css`: sistem gaya baru 3-lapisan token (Terang & Gelap terkalibrasi kontras AA + APCA), sidebar mengambang, segmen mode ala Tessera, pil aktif mengambang, *tick-bar* progres, 8 status kontrol, hukum gerak Emil Kowalski, anti layout shift.
- `podes/static/js/podes.js` & `podes/static/js/naskah.js`: sinkronisasi sidebar kontekstual & *tick-bar* progres, pembaruan status Beranda, tombol lompat langsung pada daftar periksa Susun, alternatif keyboard/klik untuk tukar 15 slot desain, *roving focus* & pemulihan fokus modal, loader tunda `>=300ms`, migrasi ikon ke `PodesIkon`, dan mode fokus naskah yang menyembunyikan sidebar utama.
- `desktop.py`: perbarui warna latar awal WebView2 agar selaras dengan `--kanvas` baru (`#EFEFED` terang / `#121210` gelap).

---

## 6. Rencana Verifikasi & Gerbang Kualitas

1. **Tes Otomatis:** Jalankan `python -m unittest discover -s tests` (nol regresi backend/API/static) + skrip cek pasangan kontras token (WCAG 2.2 AA & APCA) dan cek bebas pola terlarang CSS (`transition: all`, raw entity icon, dll.).
2. **Inspeksi Browser `dpr 2` (Mode Terang & Mode Gelap terpisah):**
   - Uji di `1440×900`, `1280×800`, `1160×800`, dan `940×800` untuk semua layar (**Beranda**, **Data — Tabel, Kosong, Infografis**, **Desain — Sampul, Warna, Naskah, Mode Fokus**, **Susun Buku**, **Panduan**, **Modal Ctrl+K/Edisi/Edit/Zoom**).
   - Verifikasi lembar uji ikon solid `16px / 20px / 24px` (Terang & Gelap), nol galat konsol, nol *horizontal overflow*, nol *sticky focus clipping*, dan kepatuhan `prefers-reduced-motion`.
3. **Impeccable Dual Assessment + 4 Persona + Gerbang PASS/REVISE:**
   - **Assessment A (Kritik Direktur Desain)** sebelum **Assessment B (Scan Deterministik)**, uji 4 persona (*Alex* pengguna cepat/keyboard, *Jordan* pengguna baru, *Sam* keyboard/aksesibilitas, *Riley* uji stres/kosong/teks panjang).
   - **PASS** hanya jika `0` pelanggaran berat (kontras/hard bans), `<2` temuan kecil, dan semua alur utama terverifikasi nyata; jika belum, masuk putaran **REVISE** secara subtraktif.
