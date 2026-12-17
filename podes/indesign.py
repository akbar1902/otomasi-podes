"""Ekspor PDF lewat Adobe InDesign (bila terpasang di komputer Windows ini).

Membuka berkas .idml di InDesign secara senyap, memperbarui tautan gambar di folder Links/,
mengekspor PDF (preset "[High Quality Print]") dan opsional menyimpan .indd, lalu menutup dokumen.
"""
from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

PRESET = "[High Quality Print]"


def indesign_tersedia() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "InDesign.Application"):
            return True
    except Exception:
        return False


@dataclass
class HasilInDesign:
    ok: bool
    pesan: str
    pdf: Path | None = None
    indd: Path | None = None
    meluap: int = 0


def _js_path(p: Path) -> str:
    return str(p.resolve()).replace("\\", "/").replace('"', '\\"')


def ekspor_indesign(
    idml: Path,
    pdf: Path,
    indd: Path | None = None,
    batas_detik: int = 420,
) -> HasilInDesign:
    if not indesign_tersedia():
        return HasilInDesign(False, "Adobe InDesign tidak ditemukan di komputer ini.")
    simpan_indd = f'doc.save(File("{_js_path(indd)}"));' if indd else ""
    js = f"""(function () {{
  var lama = app.scriptPreferences.userInteractionLevel;
  app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
  var hasil;
  try {{
    var doc = app.open(File("{_js_path(idml)}"), false);
    for (var i = 0; i < doc.links.length; i++) {{
      try {{ if (doc.links[i].status == LinkStatus.LINK_OUT_OF_DATE) doc.links[i].update(); }} catch (e1) {{}}
    }}
    try {{
      var tocAct = app.menuActions.itemByName("$ID/Update Table of Contents");
      if (tocAct.isValid && tocAct.enabled) tocAct.invoke();
    }} catch (e2) {{}}
    var meluap = 0;
    for (var s = 0; s < doc.stories.length; s++) {{ if (doc.stories[s].overflows) meluap++; }}
    var preset = app.pdfExportPresets.itemByName("{PRESET}");
    if (!preset.isValid) preset = app.pdfExportPresets[0];
    doc.exportFile(ExportFormat.PDF_TYPE, File("{_js_path(pdf)}"), false, preset);
    {simpan_indd}
    doc.close(SaveOptions.NO);
    hasil = "OK|" + meluap;
  }} catch (e) {{
    hasil = "GAGAL|" + e;
  }}
  app.scriptPreferences.userInteractionLevel = lama;
  return hasil;
}})();"""
    vbs = """Set app = CreateObject("InDesign.Application")
Set fso = CreateObject("Scripting.FileSystemObject")
Set f = fso.OpenTextFile(WScript.Arguments(0), 1, False, -1)
kode = f.ReadAll
f.Close
hasil = app.DoScript(kode, 1246973031)
WScript.Echo hasil
"""
    pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        f_js = Path(tmp) / "ekspor.jsx"
        f_vbs = Path(tmp) / "ekspor.vbs"
        f_js.write_text(js, encoding="utf-16")
        f_vbs.write_text(vbs, encoding="ascii")
        try:
            r = subprocess.run(
                ["cscript", "//nologo", str(f_vbs), str(f_js)],
                capture_output=True,
                text=True,
                timeout=batas_detik,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return HasilInDesign(False, "InDesign terlalu lama merespons. Coba buka InDesign dulu, lalu ulangi.")
        keluar = (r.stdout or "").strip().splitlines()
        hasil = keluar[-1] if keluar else (r.stderr or "").strip()

    if hasil.startswith("OK|"):
        meluap = int(hasil.split("|", 1)[1] or 0)
        pesan = "PDF berhasil diekspor lewat Adobe InDesign."
        if meluap:
            pesan += f" Ada {meluap} bingkai teks yang meluap; buka .indd untuk memeriksa tanda + merah."
        return HasilInDesign(
            pdf.exists(),
            pesan,
            pdf if pdf.exists() else None,
            indd if indd and indd.exists() else None,
            meluap,
        )
    return HasilInDesign(False, "Ekspor InDesign gagal: " + (hasil.removeprefix("GAGAL|") or "tidak ada jawaban."))
