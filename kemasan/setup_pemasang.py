"""Pemasang 'Setup Otomasi Podes.exe' (dibangun oleh kemasan/bangun.py)."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from pasang import NAMA, folder_pasang, pasang, pintasan_desktop, tunggu_tertutup

SUMBER = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
VERSI = (SUMBER / "versi.txt").read_text(encoding="utf-8").strip() if (SUMBER / "versi.txt").exists() else "dev"

KERTAS, KARTU, TINTA, REDUP, GARIS, AKSEN = "#EFEEEA", "#FFFFFF", "#141311", "#54524C", "#E3DFD7", "#C95B12"


class Pemasang(tk.Tk):
    def __init__(self, perbarui_pid: int | None = None, perbarui: bool = False):
        super().__init__()
        self.perbarui = perbarui
        self.pid_lama = perbarui_pid
        self.title(f"{'Memperbarui' if perbarui else 'Pasang'} {NAMA}")
        self.configure(bg=KERTAS)
        self.resizable(False, False)
        try:
            self.iconbitmap(str(SUMBER / "ikon.ico"))
        except tk.TclError:
            pass
        lebar, tinggi = 600, 420
        self.geometry(
            f"{lebar}x{tinggi}+{(self.winfo_screenwidth() - lebar) // 2}+{(self.winfo_screenheight() - tinggi) // 3}"
        )
        self.exe: Path | None = None

        gaya = ttk.Style(self)
        gaya.theme_use("clam")
        gaya.configure(
            "Podes.Horizontal.TProgressbar",
            troughcolor=GARIS,
            background=AKSEN,
            bordercolor=GARIS,
            lightcolor=AKSEN,
            darkcolor=AKSEN,
            thickness=6,
        )

        kartu = tk.Frame(self, bg=KARTU, padx=36, pady=30)
        kartu.place(x=24, y=24, width=lebar - 48, height=tinggi - 48)
        tk.Label(
            kartu,
            text=f"{'PEMBARUAN' if perbarui else 'PEMASANG'} · VERSI {VERSI}",
            bg=KARTU,
            fg=REDUP,
            font=("Consolas", 10),
        ).pack(anchor="w")
        tk.Label(kartu, text=NAMA, bg=KARTU, fg=TINTA, font=("Segoe UI Semibold", 28)).pack(anchor="w", pady=(10, 0))
        tk.Label(
            kartu,
            text="Statistik Potensi Desa (PDF B5 & paket InDesign) — BPS Kabupaten Belitung.",
            bg=KARTU,
            fg=REDUP,
            font=("Segoe UI", 11),
            wraplength=480,
            justify="left",
        ).pack(anchor="w", pady=(4, 18))
        tk.Label(kartu, text="DIPASANG DI", bg=KARTU, fg=REDUP, font=("Consolas", 9)).pack(anchor="w")
        tk.Label(
            kartu,
            text=str(folder_pasang()),
            bg=KARTU,
            fg=TINTA,
            font=("Consolas", 10),
            wraplength=480,
            justify="left",
        ).pack(anchor="w", pady=(2, 14))
        self.desktop = tk.BooleanVar(value=pintasan_desktop().exists() if perbarui else True)
        tk.Checkbutton(
            kartu,
            text="Buat pintasan di Desktop",
            variable=self.desktop,
            bg=KARTU,
            fg=TINTA,
            activebackground=KARTU,
            selectcolor=KARTU,
            font=("Segoe UI", 11),
            bd=0,
            highlightthickness=0,
        ).pack(anchor="w")

        self.status = tk.Label(kartu, text="", bg=KARTU, fg=REDUP, font=("Segoe UI", 10))
        self.status.pack(anchor="w", side="bottom", pady=(8, 0))
        self.bar = ttk.Progressbar(kartu, style="Podes.Horizontal.TProgressbar", maximum=100)
        self.bar.pack(fill="x", side="bottom")

        baris = tk.Frame(kartu, bg=KARTU)
        baris.pack(anchor="w", side="bottom", pady=(0, 16))
        self.tombol = tk.Button(
            baris,
            text="Pasang",
            command=self.mulai,
            bg=AKSEN,
            fg="#FFFFFF",
            activebackground="#A6480B",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI Semibold", 11),
            padx=26,
            pady=8,
            cursor="hand2",
        )
        self.tombol.pack(side="left")
        self.batal = tk.Button(
            baris,
            text="Batal",
            command=self.destroy,
            bg=KARTU,
            fg=REDUP,
            relief="flat",
            activebackground=KARTU,
            font=("Segoe UI", 11),
            padx=16,
            pady=8,
            cursor="hand2",
        )
        self.batal.pack(side="left", padx=(10, 0))
        if perbarui:
            self.after(300, self.mulai)

    def kabar(self, persen: int, teks: str) -> None:
        self.after(0, lambda: (self.bar.configure(value=persen), self.status.configure(text=teks)))

    def mulai(self) -> None:
        self.tombol.configure(state="disabled", text="Memasang…")
        self.batal.configure(state="disabled")

        def kerja():
            try:
                if self.perbarui:
                    self.kabar(1, "Menunggu Otomasi Podes tertutup…")
                    if not tunggu_tertutup(self.pid_lama):
                        raise RuntimeError("Otomasi Podes masih terbuka. Tutup semua jendelanya, lalu klik Coba lagi.")
                self.exe = pasang(SUMBER / "payload.zip", VERSI, self.desktop.get(), self.kabar)
                self.after(0, self.selesai)
            except Exception as e:
                pesan = str(e)
                self.after(0, lambda m=pesan: self.gagal(m))

        threading.Thread(target=kerja, daemon=True).start()

    def selesai(self) -> None:
        if self.perbarui:
            self.status.configure(text=f"Diperbarui ke versi {VERSI}. Membuka Otomasi Podes…")
            self.after(1200, self.buka)
            return
        self.status.configure(
            text='Terpasang. Cari "Otomasi Podes" di Start Menu' + (" atau Desktop." if self.desktop.get() else ".")
        )
        self.tombol.configure(state="normal", text="Buka Otomasi Podes", command=self.buka)
        self.batal.configure(state="normal", text="Tutup")

    def gagal(self, pesan: str) -> None:
        self.bar.configure(value=0)
        self.status.configure(text=pesan, fg="#B43B2E")
        self.tombol.configure(state="normal", text="Coba lagi")
        self.batal.configure(state="normal")

    def buka(self) -> None:
        if self.exe and os.environ.get("PODES_UJI_PASANG") != "1":
            subprocess.Popen([str(self.exe)], cwd=str(self.exe.parent), close_fds=True)
        self.destroy()


if __name__ == "__main__":
    if os.name != "nt":
        sys.exit("Pemasang ini hanya untuk Windows.")
    pid = None
    perbarui = "--perbarui" in sys.argv
    if perbarui:
        i = sys.argv.index("--perbarui")
        if len(sys.argv) > i + 1 and sys.argv[i + 1].isdigit():
            pid = int(sys.argv[i + 1])
    Pemasang(pid, perbarui).mainloop()
