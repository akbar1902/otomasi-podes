"""Aplikasi Otomasi Podes — Statistik Potensi Desa, BPS Kabupaten Belitung.

Jalankan (pengembangan):  python app_podes.py      lalu buka  http://127.0.0.1:5195/podes/
Versi desktop (jendela sendiri): python desktop.py   — dikemas menjadi .exe.
"""
from __future__ import annotations

import json
import os
import threading
import webbrowser
from urllib.parse import urlparse

from flask import Flask, jsonify, redirect, request

from podes import bp
from server import buat_server

VERSI = "2026.12.3"
PORT = int(os.environ.get("PODES_PORT", "5195"))
TUTUP_APLIKASI = None
ATUR_TEMA_UI = None

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 80 * 1024 * 1024  # 80 MB untuk unggah data mikro / IDML / Kuesioner PDF
app.register_blueprint(bp)


@app.before_request
def _cek_asal_lokal():
    if request.method in ("POST", "DELETE") and "/api/" in request.path:
        asal = request.headers.get("Origin")
        if asal and (urlparse(asal).hostname or "").lower() not in ("127.0.0.1", "localhost", "::1"):
            return jsonify(galat="Permintaan dari asal tidak dikenal ditolak."), 403


@app.route("/")
def akar():
    return redirect("/podes/")


@app.get("/podes/api/versi")
def api_versi():
    return jsonify(versi=VERSI, desktop=TUTUP_APLIKASI is not None)


@app.post("/podes/api/tema")
def api_tema():
    data = request.get_json(silent=True) or {}
    gelap = bool(data.get("gelap"))
    if data.get("tema") in ("sistem", "light", "dark"):
        from podes.lokasi import DATA

        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "preferensi.json").write_text(json.dumps({"tema": data["tema"]}), encoding="utf-8")
    if callable(ATUR_TEMA_UI):
        try:
            ATUR_TEMA_UI(gelap)
        except Exception:
            pass
    return jsonify(ok=True)


if __name__ == "__main__":
    server, port = buat_server(app, PORT)
    url = f"http://127.0.0.1:{port}/podes/"
    print(f"Otomasi Podes berjalan di {url}")
    if not os.environ.get("PODES_TANPA_BROWSER"):
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    server.serve_forever()
