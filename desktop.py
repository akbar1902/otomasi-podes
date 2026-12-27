"""Otomasi Podes — versi aplikasi desktop (jendela WebView2 mandiri, fallback Edge --app)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import traceback
from pathlib import Path

from podes.lokasi import BEKU, DATA

DATA.mkdir(parents=True, exist_ok=True)
if BEKU or sys.stdout is None:
    _log = open(DATA / "otomasi-podes.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log

JUDUL = "Otomasi Podes"


def _edge() -> str | None:
    for akar in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if akar:
            p = Path(akar) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if p.exists():
                return str(p)
    return None


def _jendela_edge(url: str, aplikasi) -> bool:
    edge = _edge()
    if not edge:
        return False
    proses = subprocess.Popen(
        [
            edge,
            f"--app={url}",
            f"--user-data-dir={DATA / 'edge'}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-sync",
            "--start-maximized",
        ]
    )
    aplikasi.TUTUP_APLIKASI = proses.terminate
    proses.wait()
    return True


def _pesan(judul: str, teks: str) -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, teks, judul, 0x40)
            return
        except Exception:
            pass
    print(f"[{judul}] {teks}")


def _tema_gelap_awal() -> bool:
    tema = None
    try:
        pref = json.loads((DATA / "preferensi.json").read_text(encoding="utf-8"))
        tema = pref.get("tema")
        if tema == "dark":
            return True
        if tema == "light":
            return False
    except Exception:
        pass
    if tema in ("auto", "sistem") and sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as k:
                val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
                return val == 0
        except Exception:
            pass
    return False


def _atur_titlebar_gelap(jendela, gelap: bool) -> None:
    if sys.platform != "win32" or jendela is None:
        return
    try:
        import ctypes

        hwnd = None
        native = getattr(jendela, "native", None)
        if native is not None and hasattr(native, "Handle"):
            try:
                hwnd = int(native.Handle.ToInt64())
            except Exception:
                hwnd = int(native.Handle)
        if not hwnd:
            hwnd = ctypes.windll.user32.FindWindowW(None, JUDUL)
        if not hwnd:
            return
        val = ctypes.c_int(1 if gelap else 0)
        dwm = ctypes.windll.dwmapi
        for attr in (20, 19):
            if dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass


def _panaskan() -> None:
    """Muat katalog & simpanan awal di latar belakang agar tampilan awal responsif."""
    try:
        from podes import gudang, penyimpan_desain

        gudang()
        penyimpan_desain()
    except Exception:
        traceback.print_exc()


def main() -> None:
    if "--hapus" in sys.argv:
        from pasang import hapus

        hapus()
        return

    import app_podes as aplikasi
    from server import buat_server

    if "--server" in sys.argv:
        i = sys.argv.index("--server")
        port_awal = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 and sys.argv[i + 1].isdigit() else 5195
        server, port = buat_server(aplikasi.app, port_awal)
        print(f"Otomasi Podes (server saja) berjalan di http://127.0.0.1:{port}/podes/")
        server.serve_forever()
        return

    server, port = buat_server(aplikasi.app, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=_panaskan, daemon=True).start()
    url = f"http://127.0.0.1:{port}/podes/"
    print(f"Otomasi Podes {aplikasi.VERSI} berjalan di {url}")

    try:
        import webview

        gelap = _tema_gelap_awal()
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        jendela = webview.create_window(
            JUDUL,
            url,
            width=1280,
            height=800,
            min_size=(1000, 660),
            maximized=True,
            background_color="#121210" if gelap else "#EFEFED",
            text_select=True,
            zoomable=True,
        )
        aplikasi.TUTUP_APLIKASI = jendela.destroy
        aplikasi.ATUR_TEMA_UI = lambda g: _atur_titlebar_gelap(jendela, bool(g))
        storage = DATA / "webview"
        storage.mkdir(parents=True, exist_ok=True)

        def _siapkan():
            _atur_titlebar_gelap(jendela, gelap)
            try:
                jendela.maximize()
            except Exception:
                pass

        webview.start(
            func=_siapkan,
            gui="edgechromium",
            private_mode=False,
            storage_path=str(storage),
            localization={"windows.fileFilter.allFiles": "Semua berkas"},
        )
    except Exception:
        traceback.print_exc()
        if not _jendela_edge(url, aplikasi):
            import webbrowser

            webbrowser.open(url)
            _pesan(JUDUL, f"Otomasi Podes terbuka di browser ({url}).\n\nTekan OK untuk menutup aplikasi.")
    finally:
        server.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        try:
            _pesan(JUDUL, "Otomasi Podes gagal dibuka. Detail kesalahan ada di:\n" + str(DATA / "otomasi-podes.log"))
        except Exception:
            pass
