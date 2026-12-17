"""Pemasangan & penghapusan aplikasi Otomasi Podes di Windows (tanpa hak admin).

Dipasang ke %LOCALAPPDATA%\\Programs\\Otomasi Podes, pintasan Desktop & Start Menu,
dan terdaftar di Settings -> Apps (HKCU\\...\\Uninstall\\OtomasiPodes).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

NAMA = "Otomasi Podes"
EXE = f"{NAMA}.exe"
PENANDA = ".otomasi-podes"
KUNCI_UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\OtomasiPodes"
PENERBIT = "BPS Kabupaten Belitung"
TANPA_JENDELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

UJI = os.environ.get("PODES_UJI_PASANG") == "1"


def folder_pasang() -> Path:
    if os.environ.get("PODES_FOLDER_PASANG"):
        return Path(os.environ["PODES_FOLDER_PASANG"])
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Programs" / NAMA


def _folder_khusus(csidl: int, cadangan: Path) -> Path:
    try:
        import ctypes
        from ctypes import wintypes

        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    except Exception:
        pass
    return cadangan


def pintasan_desktop() -> Path:
    return _folder_khusus(0x10, Path.home() / "Desktop") / f"{NAMA}.lnk"


def pintasan_start() -> Path:
    return _folder_khusus(0x02, Path.home() / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs") / f"{NAMA}.lnk"


def buat_pintasan(lnk: Path, target: Path, ikon: Path | None = None) -> None:
    lnk.parent.mkdir(parents=True, exist_ok=True)
    q = lambda s: str(s).replace("'", "''")
    sumber_ikon = ikon if ikon and ikon.exists() else target
    ps = (
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(lnk)}');"
        f"$s.TargetPath='{q(target)}';$s.WorkingDirectory='{q(target.parent)}';"
        f"$s.IconLocation='{q(sumber_ikon)},0';$s.Description='Statistik Potensi Desa — BPS Kabupaten Belitung';$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        check=True,
        capture_output=True,
        creationflags=TANPA_JENDELA,
    )


def _catat_uninstall(folder: Path, versi: str, ukuran_kb: int, ikon: Path | None = None) -> None:
    import winreg

    exe = folder / EXE
    sumber_ikon = ikon if ikon and ikon.exists() else exe
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KUNCI_UNINSTALL) as k:
        for nama, nilai in (
            ("DisplayName", NAMA),
            ("DisplayVersion", versi),
            ("Publisher", PENERBIT),
            ("DisplayIcon", f'"{sumber_ikon}",0'),
            ("InstallLocation", str(folder)),
            ("UninstallString", f'"{exe}" --hapus'),
        ):
            winreg.SetValueEx(k, nama, 0, winreg.REG_SZ, nilai)
        for nama, nilai in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", ukuran_kb)):
            winreg.SetValueEx(k, nama, 0, winreg.REG_DWORD, nilai)


def sedang_berjalan(pid: int | None = None) -> bool:
    filter_ = f"PID eq {pid}" if pid else f"IMAGENAME eq {EXE}"
    r = subprocess.run(["tasklist", "/FI", filter_, "/NH"], capture_output=True, text=True, creationflags=TANPA_JENDELA)
    keluar = (r.stdout or "").lower()
    return (str(pid) in keluar) if pid else EXE.lower() in keluar


def tunggu_tertutup(pid: int | None, batas_detik: float = 40) -> bool:
    import time

    akhir = time.time() + batas_detik
    while time.time() < akhir:
        if not (pid and sedang_berjalan(pid)) and not sedang_berjalan():
            return True
        time.sleep(0.5)
    return False


def pasang(payload_zip: Path, versi: str, pintasan_di_desktop: bool = True, kabar=lambda persen, teks: None) -> Path:
    folder = folder_pasang()
    if sedang_berjalan():
        raise RuntimeError("Otomasi Podes sedang terbuka. Tutup dulu aplikasinya, lalu pasang ulang.")
    kabar(3, "Menyiapkan folder…")
    if folder.exists():
        milik_kita = (folder / PENANDA).exists() or (folder / EXE).exists() or not any(folder.iterdir())
        if not milik_kita:
            raise RuntimeError(f"Folder {folder} sudah ada tetapi bukan milik Otomasi Podes; pemasangan dibatalkan.")
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    with zipfile.ZipFile(payload_zip) as z:
        anggota = z.infolist()
        total = sum(i.file_size for i in anggota) or 1
        selesai = 0
        for i in anggota:
            z.extract(i, folder)
            selesai += i.file_size
            kabar(5 + int(85 * selesai / total), "Menyalin berkas program…")
    (folder / PENANDA).write_text(versi, encoding="utf-8")
    exe = folder / EXE
    ikon_tujuan: Path | None = None
    ikon_sumber = payload_zip.parent / "ikon.ico"
    if ikon_sumber.exists():
        ikon_tujuan = folder / f"ikon-{versi}.ico"
        shutil.copy2(ikon_sumber, ikon_tujuan)
    if not UJI:
        kabar(92, "Membuat pintasan…")
        pintasan_dibuat = [pintasan_start()]
        buat_pintasan(pintasan_start(), exe, ikon_tujuan)
        if pintasan_di_desktop:
            pintasan_dibuat.append(pintasan_desktop())
            buat_pintasan(pintasan_desktop(), exe, ikon_tujuan)
        ukuran = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) // 1024
        _catat_uninstall(folder, versi, ukuran, ikon_tujuan)
        try:
            import ctypes

            for lnk in pintasan_dibuat:
                ctypes.windll.shell32.SHChangeNotify(0x00002000, 0x0005, str(lnk), None)
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
        except Exception:
            pass
    kabar(100, "Selesai.")
    return exe


def _kotak_pesan(judul: str, teks: str, gaya: int) -> int:
    if sys.platform == "win32":
        import ctypes

        return ctypes.windll.user32.MessageBoxW(0, teks, judul, gaya)
    return 0


def hapus(tanya: bool = True) -> None:
    folder = Path(sys.executable).resolve().parent
    if not (folder / PENANDA).exists() or folder.name != NAMA:
        _kotak_pesan(
            NAMA,
            "Aplikasi ini tidak dipasang lewat Setup, jadi tidak ada yang perlu dihapus.\n"
            "Cukup hapus foldernya secara manual.",
            0x10,
        )
        return
    if (
        tanya
        and _kotak_pesan(
            f"Hapus {NAMA}",
            f"Hapus {NAMA} dari komputer ini?\n\nPublikasi hasil susunan di folder Documents\\{NAMA} tidak ikut dihapus.",
            0x24,
        )
        != 6
    ):
        return
    for lnk in (pintasan_desktop(), pintasan_start()):
        try:
            lnk.unlink(missing_ok=True)
        except OSError:
            pass
    try:
        import winreg

        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KUNCI_UNINSTALL)
    except OSError:
        pass
    _kotak_pesan(NAMA, f"{NAMA} sudah dihapus.", 0x40)
    subprocess.Popen(
        f'cmd /c for /L %i in (1,1,6) do (if exist "{folder}" (ping 127.0.0.1 -n 2 > nul & rmdir /s /q "{folder}"))',
        creationflags=TANPA_JENDELA | getattr(subprocess, "DETACHED_PROCESS", 0),
        close_fds=True,
    )
