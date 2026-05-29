from pathlib import Path
import shutil

import fitz
from typer.testing import CliRunner

from pawa.main import app

runner = CliRunner()


def test_pdf_creates_markdown_file(tmp_path, sample_pdf):
    output = tmp_path / "output.md"
    result = runner.invoke(app, ["convert", "pdf", str(sample_pdf), "--output", str(output)])
    assert result.exit_code == 0, result.output
    assert output.exists()
    assert output.read_text().strip()


def test_pdf_extracts_images(tmp_path, sample_pdf):
    output = tmp_path / "out.md"
    assets = tmp_path / "imgs"
    result = runner.invoke(
        app,
        [
            "convert",
            "pdf",
            str(sample_pdf),
            "--output",
            str(output),
            "--images-dir",
            str(assets),
        ],
    )
    assert result.exit_code == 0, result.output
    extracted = list(assets.glob("image_*.*"))
    assert extracted


def test_pdf_image_references_in_markdown(tmp_path, sample_pdf):
    output = tmp_path / "out.md"
    assets = tmp_path / "assets"
    runner.invoke(
        app,
        [
            "convert",
            "pdf",
            str(sample_pdf),
            "--output",
            str(output),
            "--images-dir",
            str(assets),
        ],
    )
    content = output.read_text()
    assert "![" in content
    assert "assets/" in content or "image_" in content


def test_pdf_default_output_path(tmp_path, sample_pdf):
    local_pdf = tmp_path / sample_pdf.name
    shutil.copy(sample_pdf, local_pdf)
    result = runner.invoke(app, ["convert", "pdf", str(local_pdf)])
    assert result.exit_code == 0, result.output
    expected_md = tmp_path / local_pdf.with_suffix(".md").name
    assert expected_md.exists()


def test_pdf_explicit_output_and_images_dir(tmp_path, sample_pdf):
    output = tmp_path / "custom" / "report.md"
    assets = tmp_path / "custom_assets"
    result = runner.invoke(
        app,
        [
            "convert",
            "pdf",
            str(sample_pdf),
            "--output",
            str(output),
            "--images-dir",
            str(assets),
        ],
    )
    assert result.exit_code == 0, result.output
    assert output.exists()


def test_pdf_force_overwrites_existing(tmp_path, sample_pdf):
    output = tmp_path / "out.md"
    output.write_text("old content")
    result = runner.invoke(
        app,
        ["convert", "pdf", str(sample_pdf), "--output", str(output), "--force"],
    )
    assert result.exit_code == 0, result.output
    assert output.read_text() != "old content"


def test_pdf_quiet_suppresses_decorative_output(tmp_path, sample_pdf):
    output = tmp_path / "out.md"
    result = runner.invoke(
        app,
        ["convert", "pdf", str(sample_pdf), "--output", str(output), "--quiet"],
    )
    assert result.exit_code == 0
    assert result.output.strip() == ""


def test_pdf_missing_file(tmp_path):
    result = runner.invoke(app, ["convert", "pdf", str(tmp_path / "nonexistent.pdf")])
    assert result.exit_code == 1


def test_pdf_wrong_extension(tmp_path):
    fake = tmp_path / "doc.docx"
    fake.write_bytes(b"fake")
    result = runner.invoke(app, ["convert", "pdf", str(fake)])
    assert result.exit_code == 1
    assert "word" in result.output.lower() or "docx" in result.output.lower()


def test_pdf_no_force_existing_output(tmp_path, sample_pdf):
    output = tmp_path / "out.md"
    output.write_text("existing")
    result = runner.invoke(
        app, ["convert", "pdf", str(sample_pdf), "--output", str(output)]
    )
    assert result.exit_code == 1
    assert "--force" in result.output


def test_pdf_encrypted(tmp_path):
    pdf_path = tmp_path / "locked.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 100), "secret", fontsize=12)
    doc.save(
        str(pdf_path),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="user",
    )
    doc.close()

    result = runner.invoke(app, ["convert", "pdf", str(pdf_path)])
    assert result.exit_code == 1
    assert "password" in result.output.lower() or "protected" in result.output.lower()


def test_pdf_scanned_writes_empty_md(tmp_path):
    pdf_path = tmp_path / "scanned.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.draw_rect(fitz.Rect(10, 10, 100, 100), color=(0, 0, 0))
    doc.save(str(pdf_path))
    doc.close()

    output = tmp_path / "scanned.md"
    result = runner.invoke(
        app, ["convert", "pdf", str(pdf_path), "--output", str(output)]
    )
    assert result.exit_code == 0
    assert output.exists()
