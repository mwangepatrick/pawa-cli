import shutil

from typer.testing import CliRunner

from pawa.main import app

runner = CliRunner()


def test_word_creates_markdown_file(tmp_path, sample_docx):
    output = tmp_path / "output.md"
    result = runner.invoke(app, ["convert", "word", str(sample_docx), "--output", str(output)])
    assert result.exit_code == 0, result.output
    assert output.exists()
    assert output.read_text().strip()


def test_word_contains_heading(tmp_path, sample_docx):
    output = tmp_path / "output.md"
    runner.invoke(app, ["convert", "word", str(sample_docx), "--output", str(output)])
    assert "Hello World" in output.read_text()


def test_word_extracts_images(tmp_path, sample_docx):
    output = tmp_path / "out.md"
    assets = tmp_path / "imgs"
    result = runner.invoke(
        app,
        [
            "convert",
            "word",
            str(sample_docx),
            "--output",
            str(output),
            "--images-dir",
            str(assets),
        ],
    )
    assert result.exit_code == 0, result.output
    assert list(assets.glob("image_*.*"))


def test_word_image_references_in_markdown(tmp_path, sample_docx):
    output = tmp_path / "out.md"
    assets = tmp_path / "assets"
    runner.invoke(
        app,
        [
            "convert",
            "word",
            str(sample_docx),
            "--output",
            str(output),
            "--images-dir",
            str(assets),
        ],
    )
    content = output.read_text()
    assert "![" in content
    assert "image_" in content


def test_word_default_output_path(tmp_path, sample_docx):
    local_docx = tmp_path / sample_docx.name
    shutil.copy(sample_docx, local_docx)
    result = runner.invoke(app, ["convert", "word", str(local_docx)])
    assert result.exit_code == 0, result.output
    expected_md = tmp_path / local_docx.with_suffix(".md").name
    assert expected_md.exists()


def test_word_force_overwrites_existing(tmp_path, sample_docx):
    output = tmp_path / "out.md"
    output.write_text("old content")
    result = runner.invoke(
        app, ["convert", "word", str(sample_docx), "--output", str(output), "--force"]
    )
    assert result.exit_code == 0, result.output
    assert output.read_text() != "old content"


def test_word_quiet_suppresses_decorative_output(tmp_path, sample_docx):
    output = tmp_path / "out.md"
    result = runner.invoke(
        app, ["convert", "word", str(sample_docx), "--output", str(output), "--quiet"]
    )
    assert result.exit_code == 0
    assert result.output.strip() == ""


def test_word_missing_file(tmp_path):
    result = runner.invoke(app, ["convert", "word", str(tmp_path / "nonexistent.docx")])
    assert result.exit_code == 1


def test_word_dot_doc_rejected(tmp_path):
    fake = tmp_path / "brief.doc"
    fake.write_bytes(b"fake")
    result = runner.invoke(app, ["convert", "word", str(fake)])
    assert result.exit_code == 1
    assert "docx" in result.output.lower()
    assert "libreoffice" in result.output.lower() or "word" in result.output.lower()


def test_word_wrong_extension(tmp_path):
    fake = tmp_path / "report.pdf"
    fake.write_bytes(b"fake")
    result = runner.invoke(app, ["convert", "word", str(fake)])
    assert result.exit_code == 1
    assert "pdf" in result.output.lower() or "docx" in result.output.lower()


def test_word_no_force_existing_output(tmp_path, sample_docx):
    output = tmp_path / "out.md"
    output.write_text("existing content")
    result = runner.invoke(
        app, ["convert", "word", str(sample_docx), "--output", str(output)]
    )
    assert result.exit_code == 1
    assert "--force" in result.output
