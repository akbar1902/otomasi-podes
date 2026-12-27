# Panduan Identitas Logo — Otomasi Podes

Dokumen ini merangkum aturan pemakaian **Kit Logo Otomasi Podes** (BPS Kabupaten Belitung) untuk arah final: **Tajuk Desa**.

---

## 1. Filosofi Bentuk

Abstraksi pohon desa yang disederhanakan menjadi dua tajuk elips lembut dan satu batang bulat yang menyatu — tenang, seimbang, dan tanpa sudut tajam.

Ketiga aplikasi keluarga BPS Kabupaten Belitung (**Otomasi BRS · Otomasi Podes · Otomasi KCDA**) kini memakai satu bahasa bentuk yang selaras: siluet organik-geometris lembut tanpa sudut tajam, dengan pencahayaan terakota *matte* dari kiri atas.

---

## 2. Struktur Berkas Kit

```text
aset-logo/Podes-Tajuk-Desa/
├── ikon.ico                     ← Ikon desktop Windows (16, 24, 32, 48, 64, 128, 256 px)
├── ikon-1024.png                ← Ikon aplikasi mode terang (1024×1024 px)
├── ikon-gelap-1024.png          ← Ikon aplikasi mode gelap (1024×1024 px)
├── podes-tajuk-lockup-horizontal.png ← Lockup mendatar latar terang (transparan)
├── podes-tajuk-lockup-horizontal-gelap.png ← Lockup mendatar latar gelap
├── podes-tajuk-lockup-stacked.png    ← Lockup bertumpuk latar terang (transparan)
├── master/                      ← Master vektor SVG (flat, light gradient, dark gradient, app tile)
├── varian/                      ← Varian hitam, putih, monokrom, favicon, PNG & webmanifest
└── papan-identitas.png          ← Papan ringkasan identitas & ukuran uji
```

---

## 3. Palet Warna Resmi (Selaras Otomasi BRS)

| Peran | Nama | HEX | RGB | Pemakaian |
|---|---|---|---|---|
| **Sorot Terang** | Terakota Cahaya | `#E6662B` | `230, 102, 43` | Bagian tengah/kiri-atas simbol (mode terang) |
| **Utama (Flat)** | Terakota BRS | `#D9551A` | `217, 85, 26` | Warna utama simbol flat & monokrom |
| **Tepi Terang** | Terakota Dalam | `#C24610` | `194, 70, 16` | Transisi tepi mode terang & tombol utama |
| **Ujung Terang** | Terakota Teduh | `#A63A0B` | `166, 58, 11` | Bayangan lembut ujung simbol (mode terang) |
| **Sorot Gelap** | Terakota Hangat | `#F6844E` | `246, 132, 78` | Sorotan simbol di mode gelap |
| **Utama Gelap** | Terakota Malam | `#EC6B2F` | `236, 107, 47` | Warna tengah simbol mode gelap |
| **Ujung Gelap** | Terakota Bakar | `#802A06` | `128, 42, 6` | Bayangan ujung simbol (mode gelap) |
| **Latar Ikon Terang** | Kertas Hangat | `#F7F6F2` | `247, 246, 242` | Latar tile ikon desktop & favicon (border `#DEDBD2`) |
| **Latar Ikon Gelap** | Obsidian | `#181816` | `24, 24, 22` | Latar tile gelap & teks utama mode terang (border `#2E2E2A`) |

---

## 4. Ruang Aman & Ukuran Minimum

- **Ruang aman:** sisakan minimal **1/4 tinggi simbol** di keempat sisi logo.
- **Ukuran minimum layar:** simbol **16 px** (gunakan `favicon.svg` / `favicon-16.png` untuk tab browser).
- **Ukuran minimum cetak:** simbol **8 mm**, *lockup* horizontal **35 mm**.

---

## 5. Yang Boleh & Jangan Dilakukan

| Boleh | Jangan |
|---|---|
| Memakai versi **gradasi ujung halus** untuk ikon desktop, sidebar aplikasi, dan materi presentasi. | Meregangkan/memipihkan proporsi simbol secara tidak simetris. |
| Memakai versi **flat (`*-symbol-flat.svg`)**, hitam, atau putih untuk cetak, kop, dan stempel 1 warna. | Memutar logo pada sudut acak atau menambahkan efek *drop shadow* / *glow* berlebihan. |
| Menampilkan ketiga ikon bersama (**BRS · Podes · KCDA**) dalam satu baris dengan tinggi seragam. | Mengubah palet terakota menjadi biru/hijau lama di ikon maupun favicon. |
