"""LibreOffice 版の描画（render_check_lo.py）。LibreOffice が無い環境（CI など）では飛ばす。"""
import json
import subprocess
import sys

import pytest

import render_check_lo as lo

try:
    SOFFICE = lo.find_soffice()
except SystemExit:
    SOFFICE = None

need_lo = pytest.mark.skipif(SOFFICE is None, reason="LibreOffice が無い")


def test_soffice_from_env(monkeypatch, tmp_path):
    fake = tmp_path / "soffice.exe"
    fake.write_text("")
    monkeypatch.setenv("SOFFICE", str(fake))
    assert lo.find_soffice() == str(fake)


@need_lo
def test_renders_and_exports(two_slides, tmp_path):
    import pymupdf as fitz
    out = tmp_path / "render"
    r = subprocess.run([sys.executable, "-X", "utf8", str(lo.__file__), "-Pptx", str(two_slides), "-OutDir", str(out)],
                       capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stderr
    data = json.loads((out / "shapes.json").read_text(encoding="utf-8"))
    assert data["engine"] == "libreoffice" and data["slides"] == 2 == len(list(out.glob("slide-*.png")))
    assert fitz.open(lo.export_pdf(two_slides, tmp_path / "slides.pdf")).page_count == 2
