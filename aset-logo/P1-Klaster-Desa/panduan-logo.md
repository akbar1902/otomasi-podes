# Panduan Singkat Identitas Logo — Otomasi Podes

Dokumen ini merangkum aturan pemakaian **Kit Logo Otomasi Podes** (BPS Kabupaten Belitung) untuk arah terpilih: **P1 · Klaster Desa**.

---

## 1. Struktur Berkas Kit

```text
aset-logo/P1-Klaster-Desa/
├── panduan-logo.md          ← Panduan pemakaian ini
├── ikon.ico                 ← Ikon desktop Windows (16, 32, 48, 64, 128, 256 px)
├── ikon-1024.png            ← Ikon resolusi tinggi (1024×1024 px)
├── master/                  ← Master vektor SVG (mono, kecil, warna terang/gelap, ikon terang/gelap)
└── varian/                  ← Varian hitam, putih, monokrom, favicon, PNG & webmanifest
```

Berkas yang sudah dipasang langsung ke aplikasi:
- `podes/static/favicon.svg` — favicon tab browser (ikon terang `#F7F6F2`).
- `podes/static/index.html` — logo di bilah atas (adaptif otomatis mode terang & gelap).
- `kemasan/ikon.ico` — ikon aplikasi desktop Windows dan pemasang (`Setup Otomasi Podes`).

---

## 2. Palet Warna Resmi

Selaras dengan keluarga aplikasi BPS Kabupaten Belitung (**Otomasi BRS** · **Otomasi KCDA** · **Otomasi Podes**):

| Peran | Nama | HEX | Pemakaian |
|---|---|---|---|
| **Utama** | Tinta Obsidian | `#141413` | 3 petak wilayah (latar terang) & latar ikon desktop |
| **Aksen Terang** | Terakota Podes | `#C95B12` | 1 titik potensi desa pada latar terang |
| **Aksen Gelap** | Terakota Hangat | `#E07224` | 1 titik potensi desa pada latar gelap & ikon desktop |
| **Netral Terang** | Kertas Hangat | `#F7F6F2` | Latar *favicon* terang (selaras Otomasi KCDA) |
| **Putih Simbol** | Kertas Alvor | `#FCFCFB` | 3 petak wilayah versi terbalik di latar gelap |

---

## 3. Ruang Aman & Ukuran Minimum

- **Ruang aman:** sisakan minimal **1/4 tinggi simbol** di keempat sisi logo.
- **Ukuran minimum layar:** simbol **16 px** (gunakan `p1-symbol-small.svg` untuk ukuran ≤ 20 px).
- **Ukuran minimum cetak:** simbol minimal **8 mm**.

---

## 4. Yang Boleh & Jangan Dilakukan

| Boleh | Jangan |
|---|---|
| Memakai versi hitam atau putih satu warna untuk stempel, kop, dan dokumen monokrom. | Meregangkan/memipihkan proporsi kotak dan lingkaran. |
| Menyesuaikan warna 3 petak secara otomatis mengikuti teks bilah atas (`--tinta`). | Menambahkan gradasi, bayangan tebal, atau garis tepi tambahan. |
| Menggabungkan ikon terang bersama ikon **Otomasi BRS** dan **Otomasi KCDA**. | Mengubah posisi titik terakota dari kanan atas. |
