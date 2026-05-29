"""Session-scoped test fixtures for pawa-cli tests."""

from __future__ import annotations

import io
from pathlib import Path

import fitz
import pytest
from PIL import Image as PILImage


def _make_png(color: tuple[int, int, int]) -> bytes:
    image = PILImage.new("RGB", (60, 60), color=color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture(scope="session")
def sample_pdf(tmp_path_factory) -> Path:
    tmp = tmp_path_factory.mktemp("pdf_fixtures")
    pdf_path = tmp / "sample.pdf"

    doc = fitz.open()
    page1 = doc.new_page(width=595, height=842)
    page1.insert_text((50, 80), "Hello World", fontsize=18)
    page1.insert_text((50, 110), "This is a test PDF document.", fontsize=12)
    page1.insert_image(fitz.Rect(50, 140, 150, 240), stream=_make_png((220, 50, 50)))

    page2 = doc.new_page(width=595, height=842)
    page2.insert_text((50, 80), "Second page content.", fontsize=12)

    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


@pytest.fixture(scope="session")
def sample_docx(tmp_path_factory) -> Path:
    from docx import Document
    from docx.shared import Inches

    tmp = tmp_path_factory.mktemp("docx_fixtures")
    docx_path = tmp / "sample.docx"

    doc = Document()
    doc.add_heading("Hello World", level=1)
    doc.add_paragraph("This is a test Word document.")

    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Header 1"
    table.cell(0, 1).text = "Header 2"
    table.cell(1, 0).text = "Value 1"
    table.cell(1, 1).text = "Value 2"

    image = PILImage.new("RGB", (60, 60), color=(50, 100, 220))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    doc.add_picture(buffer, width=Inches(1))

    doc.save(str(docx_path))
    return docx_path

