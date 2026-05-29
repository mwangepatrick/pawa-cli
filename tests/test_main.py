from typer.testing import CliRunner

from pawa.main import app

runner = CliRunner()


def test_version_flag():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "pawa-cli" in result.output
    assert "0.1.0" in result.output


def test_help_mentions_convert():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "convert" in result.output


def test_convert_help_mentions_pdf_and_word():
    result = runner.invoke(app, ["convert", "--help"])
    assert result.exit_code == 0
    assert "pdf" in result.output
    assert "word" in result.output
