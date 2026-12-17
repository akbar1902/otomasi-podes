"""Server lokal dengan port eksklusif (mencegah bentrok port di Windows)."""
from __future__ import annotations

import socket

from werkzeug.serving import make_server


def buka_soket(host: str = "127.0.0.1", port_awal: int = 5195, percobaan: int = 40) -> socket.socket:
    """port_awal = 0 -> port acak yang bebas."""
    daftar = [0] if port_awal == 0 else range(port_awal, port_awal + percobaan)
    for port in daftar:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind((host, port))
            s.listen(128)
            return s
        except OSError:
            s.close()
    raise OSError(f"Tidak ada port bebas mulai {port_awal}.")


def buat_server(app, port_awal: int = 5195, host: str = "127.0.0.1"):
    """-> (server werkzeug, port). Jalankan dengan server.serve_forever()."""
    soket = buka_soket(host, port_awal)
    port = soket.getsockname()[1]
    server = make_server(host, port, app, threaded=True, fd=soket.fileno())
    server._soket_asli = soket
    return server, port
