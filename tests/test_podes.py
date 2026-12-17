"""Penguji terpadu seluruh modul Otomasi Podes + pagar keamanan kemasan (bebas data mikro)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
if str(AKAR) not in sys.path:
    sys.path.insert(0, str(AKAR))


class TestKemasanGuardrail(unittest.TestCase):
    def test_packaging_excludes_microdata(self):
        """Review Focus #5: template/ & build sources contain zero .dbf/.sav/raw microdata files."""
        from kemasan.bangun import kumpulkan_berkas_template

        berkas = kumpulkan_berkas_template()
        self.assertGreater(len(berkas), 10)
        terlarang = [
            p
            for p in berkas
            if p.suffix.lower() in (".dbf", ".sav", ".spv")
            or "podes2026_desa" in p.name.lower()
            or "gabungan" in p.name.lower()
        ]
        self.assertEqual(terlarang, [], f"Berkas data mikro tidak boleh ikut dikemas: {terlarang}")


def main() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover(str(Path(__file__).resolve().parent), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
