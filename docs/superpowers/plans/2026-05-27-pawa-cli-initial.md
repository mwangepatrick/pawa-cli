# pawa-cli Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `pawa-cli`, a pipx-installable Python CLI with a `convert` command group containing `pdf` and `word` subcommands that convert documents to Markdown with image extraction.

**Architecture:** Typer sub-app per tool group mounted to a root CLI; `pawa convert pdf` and `pawa convert word` share a path resolution utility. PDF conversion uses pymupdf4llm + fitz; DOCX conversion uses mammoth (with image callback) + markdownify. Images extracted to a designated folder and referenced with relative paths in the output markdown.

**Tech Stack:** Python 3.11+, Typer[all] (includes Rich + Click), pymupdf4llm, PyMuPDF (fitz), mammoth, markdownify, Pillow, hatchling, pytest, python-docx (dev only for test fixtures)

---

## File Map

| File | Responsibility |
|------|---------------|
| `pyproject.toml` | Packaging, deps, entry point |
| `.gitignore` | Standard Python ignores |
| `README.md` | Install + usage documentation |
| `src/pawa/__init__.py` | Package marker |
| `src/pawa/main.py` | Root Typer app, `--version` flag, mounts convert sub-app |
| `src/pawa/console.py` | `make_console(quiet)` factory + `err_console` (stderr, never suppressed) |
| `src/pawa/commands/__init__.py` | Package marker |
| `src/pawa/commands/convert/__init__.py` | Convert Typer sub-app instance |
| `src/pawa/commands/convert/_paths.py` | `resolve_paths()` — shared path resolution logic |
| `src/pawa/commands/convert/pdf.py` | `pawa convert pdf` command implementation |
| `src/pawa/commands/convert/word.py` | `pawa convert word` command implementation |
| `tests/__init__.py` | Package marker |
| `tests/test_main.py` | Tests for root CLI (`--version`, `--help`) |
| `tests/conftest.py` | Session fixtures: `sample_pdf`, `sample_docx` (generated programmatically) |
| `tests/convert/__init__.py` | Package marker |
| `tests/convert/test_paths.py` | Unit tests for `resolve_paths()` |
| `tests/convert/test_pdf.py` | Tests for `pawa convert pdf` (happy path + error cases) |
| `tests/convert/test_word.py` | Tests for `pawa convert word` (happy path + error cases) |

---

## Task 1: Project Scaffold

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `src/pawa/__init__.py`
- Create: `src/pawa/commands/__init__.py`
- Create: `src/pawa/commands/convert/__init__.py` (stub — populated in Task 4)
- Create: `tests/__init__.py`
- Create: `tests/convert/__init__.py`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[project]
name = "pawa-cli"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "typer[all]",       # includes rich + click
    "pymupdf4llm",      # PDF → markdown (bundles PyMuPDF/fitz)
    "mammoth",          # DOCX → HTML
    "markdownify",      # HTML → markdown
    "Pillow",           # TIFF → PNG conversion for extracted images
]

[project.optional-dependencies]
dev = [
    "pytest",
    "pytest-cov",
    "python-docx",      # generating test fixtures only — not used in production code
]

[project.scripts]
pawa = "pawa.main:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/pawa"]
```

- [ ] **Step 2: Create `.gitignore`**

```
__pycache__/
*.py[cod]
*.egg-info/
dist/
build/
.venv/
venv/
.pytest_cache/
.coverage
htmlcov/
*.egg
```

- [ ] **Step 3: Create all package marker files (all empty)**

```
src/pawa/__init__.py
src/pawa/commands/__init__.py
src/pawa/commands/convert/__init__.py
tests/__init__.py
tests/convert/__init__.py
```

- [ ] **Step 4: Install in editable mode with dev deps**

```bash
cd /home/pixel/projects/personal/tools/pawa-cli
pip install -e ".[dev]"
```

Expected: pip resolves and installs typer, pymupdf4llm, mammoth, markdownify, Pillow, pytest, python-docx with no errors.

- [ ] **Step 5: Verify install**

```bash
python -c "import typer, pymupdf4llm, mammoth, markdownify, PIL, fitz; print('all deps OK')"
```

Expected: `all deps OK`

- [ ] **Step 6: Commit**

```bash
git add .
git commit -m "chore: project scaffold — pyproject.toml and package structure"
```

---

## Task 2: Shared Console

**Files:**
- Create: `src/pawa/console.py`

- [ ] **Step 1: Create `src/pawa/console.py`**

```python
# src/pawa/console.py
"""Shared Rich console instances for pawa-cli.

Usage:
    from pawa.console import make_console, err_console

    console = make_console(quiet=quiet_flag)
    console.print("[green]Done![/green]")          # suppressed when quiet=True
    err_console.print("[red]Error:[/red] ...")     # always prints to stderr
"""

from rich.console import Console

# Always-on stderr console — used for all error output, never suppressed
err_console = Console(stderr=True)


def make_console(quiet: bool = False) -> Console:
    """
    Return a Rich Console.

    When quiet=True the console silently discards all print() calls.
    Always use err_console directly for errors — it is never suppressed.
    """
    return Console(quiet=quiet)
```

- [ ] **Step 2: Verify import and quiet behaviour**

```bash
python -c "
from pawa.console import make_console, err_console
c = make_console(quiet=False)
c.print('visible')
q = make_console(quiet=True)
q.print('this should NOT appear')
print('console OK')
"
```

Expected: prints `visible`, skips the quiet print, then prints `console OK`.

- [ ] **Step 3: Commit**

```bash
git add src/pawa/console.py
git commit -m "feat: add shared Rich console utility"
```

---

## Task 3: Path Resolution Utility (TDD)

**Files:**
- Create: `src/pawa/commands/convert/_paths.py`
- Create: `tests/convert/test_paths.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/convert/test_paths.py
from pathlib import Path
from pawa.commands.convert._paths import resolve_paths


def test_defaults_derive_from_input():
    inp = Path("/some/dir/report.pdf")
    out, out_dir, imgs = resolve_paths(inp, None, None)
    assert out == Path("/some/dir/report.md")
    assert out_dir == Path("/some/dir")
    assert imgs == Path("/some/dir/assets")


def test_stem_used_not_full_name():
    """report.pdf → report.md, not report.pdf.md"""
    inp = Path("/dir/report.pdf")
    out, _, _ = resolve_paths(inp, None, None)
    assert out.name == "report.md"


def test_explicit_output_overrides_default():
    inp = Path("/some/dir/report.pdf")
    out, out_dir, imgs = resolve_paths(inp, Path("/other/dir/out.md"), None)
    assert out == Path("/other/dir/out.md")
    assert out_dir == Path("/other/dir")
    assert imgs == Path("/other/dir/assets")


def test_explicit_images_dir_overrides_default():
    inp = Path("/some/dir/report.pdf")
    _, _, imgs = resolve_paths(inp, None, Path("/custom/imgs"))
    assert imgs == Path("/custom/imgs")


def test_both_explicit():
    inp = Path("/some/dir/report.pdf")
    out, out_dir, imgs = resolve_paths(
        inp, Path("/out/doc.md"), Path("/imgs/folder")
    )
    assert out == Path("/out/doc.md")
    assert out_dir == Path("/out")
    assert imgs == Path("/imgs/folder")
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
pytest tests/convert/test_paths.py -v
```

Expected: `ImportError` — `_paths` module does not exist yet.

- [ ] **Step 3: Implement `resolve_paths`**

```python
# src/pawa/commands/convert/_paths.py
"""Shared path resolution logic for the convert command group."""

from pathlib import Path
from typing import Optional


def resolve_paths(
    input_file: Path,
    output: Optional[Path],
    images_dir: Optional[Path],
) -> tuple[Path, Path, Path]:
    """
    Resolve output and images_dir per spec resolution order:

    1. output     — if not given: input_dir / input_stem.md
    2. output_dir — parent of resolved output
    3. images_dir — if not given: output_dir / assets

    Returns:
        (resolved_output, output_dir, resolved_images_dir)
    """
    resolved_output: Path = (
        output if output is not None else input_file.with_suffix(".md")
    )
    output_dir: Path = resolved_output.parent
    resolved_images_dir: Path = (
        images_dir if images_dir is not None else output_dir / "assets"
    )
    return resolved_output, output_dir, resolved_images_dir
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
pytest tests/convert/test_paths.py -v
```

Expected: 5 tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add src/pawa/commands/convert/_paths.py tests/convert/test_paths.py
git commit -m "feat: add path resolution utility with tests"
```

---

## Task 4: Root CLI + Convert Sub-App + Command Stubs

**Files:**
- Modify: `src/pawa/commands/convert/__init__.py`
- Create: `src/pawa/commands/convert/pdf.py` (stub)
- Create: `src/pawa/commands/convert/word.py` (stub)
- Create: `src/pawa/main.py`
- Create: `tests/test_main.py`

- [ ] **Step 1: Write failing root CLI tests**

```python
# tests/test_main.py
from typer.testing import CliRunner
from pawa.main import app

runner = CliRunner(mix_stderr=False)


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
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
pytest tests/test_main.py -v
```

Expected: `ImportError` — `pawa.main` does not exist yet.

- [ ] **Step 3: Create the convert sub-app**

```python
# src/pawa/commands/convert/__init__.py
"""Convert command group — converts documents to Markdown."""

import typer

app = typer.Typer(
    name="convert",
    help="Convert documents (PDF, Word) to Markdown.",
    no_args_is_help=True,
)
```

- [ ] **Step 4: Create stub `pdf.py`**

```python
# src/pawa/commands/convert/pdf.py
"""pawa convert pdf — stub (full implementation in Task 6)."""

from pathlib import Path
from typing import Optional

import typer

from pawa.commands.convert import app


@app.command("pdf")
def pdf(
    input_file: Path = typer.Argument(..., help="Path to the PDF file to convert."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output .md file path."
    ),
    images_dir: Optional[Path] = typer.Option(
        None, "--images-dir", help="Directory to store extracted images."
    ),
    force: bool = typer.Option(
        False, "--force", help="Overwrite existing output file without prompting."
    ),
    quiet: bool = typer.Option(
        False, "--quiet", "-q", help="Suppress decorative output (useful in scripts)."
    ),
) -> None:
    """Convert a PDF file to Markdown."""
    typer.echo("Not yet implemented.")
    raise typer.Exit(1)
```

- [ ] **Step 5: Create stub `word.py`**

```python
# src/pawa/commands/convert/word.py
"""pawa convert word — stub (full implementation in Task 8)."""

from pathlib import Path
from typing import Optional

import typer

from pawa.commands.convert import app


@app.command("word")
def word(
    input_file: Path = typer.Argument(..., help="Path to the .docx file to convert."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output .md file path."
    ),
    images_dir: Optional[Path] = typer.Option(
        None, "--images-dir", help="Directory to store extracted images."
    ),
    force: bool = typer.Option(
        False, "--force", help="Overwrite existing output file without prompting."
    ),
    quiet: bool = typer.Option(
        False, "--quiet", "-q", help="Suppress decorative output (useful in scripts)."
    ),
) -> None:
    """Convert a Word (.docx) file to Markdown."""
    typer.echo("Not yet implemented.")
    raise typer.Exit(1)
```

- [ ] **Step 6: Create `main.py`**

```python
# src/pawa/main.py
"""pawa-cli — conglomerate of CLI tools for the pawa ecosystem."""

from importlib.metadata import version as pkg_version
from typing import Optional

import typer

from pawa.commands.convert import app as convert_app
import pawa.commands.convert.pdf   # noqa: F401 — registers 'pdf' command with convert_app
import pawa.commands.convert.word  # noqa: F401 — registers 'word' command with convert_app

app = typer.Typer(
    name="pawa",
    help="pawa-cli — a suite of CLI tools for the pawa ecosystem.",
    no_args_is_help=True,
)

app.add_typer(convert_app, name="convert")


def _version_callback(value: bool) -> None:
    if value:
        v = pkg_version("pawa-cli")
        typer.echo(f"pawa-cli {v}")
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-V",
        help="Show version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """pawa-cli — a suite of CLI tools for the pawa ecosystem."""
```

- [ ] **Step 7: Run tests — verify they pass**

```bash
pytest tests/test_main.py -v
```

Expected: 3 tests PASSED.

- [ ] **Step 8: Commit**

```bash
git add src/pawa/ tests/test_main.py
git commit -m "feat: root CLI, convert sub-app, and command stubs"
```

---

## Task 5: Test Fixtures

**Files:**
- Create: `tests/conftest.py`

These session-scoped fixtures generate small but realistic PDFs and DOCXs (with embedded images) before any tests run.

- [ ] **Step 1: Create `tests/conftest.py`**

```python
# tests/conftest.py
"""Session-scoped test fixtures for pawa-cli tests."""

import io
from pathlib import Path

import pytest
import fitz  # PyMuPDF
from PIL import Image as PILImage


def _make_red_png() -> bytes:
    """Return bytes of a 60x60 red PNG image."""
    img = PILImage.new("RGB", (60, 60), color=(220, 50, 50))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="session")
def sample_pdf(tmp_path_factory) -> Path:
    """
    Two-page PDF with:
      - Page 1: heading + body text + embedded PNG image
      - Page 2: body text only
    """
    tmp = tmp_path_factory.mktemp("pdf_fixtures")
    pdf_path = tmp / "sample.pdf"

    doc = fitz.open()

    # Page 1
    page1 = doc.new_page(width=595, height=842)  # A4
    page1.insert_text((50, 80), "Hello World", fontsize=18)
    page1.insert_text((50, 110), "This is a test PDF document.", fontsize=12)
    # Embed a red PNG image
    img_bytes = _make_red_png()
    rect = fitz.Rect(50, 140, 150, 240)
    page1.insert_image(rect, stream=img_bytes)

    # Page 2
    page2 = doc.new_page(width=595, height=842)
    page2.insert_text((50, 80), "Second page content.", fontsize=12)

    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


@pytest.fixture(scope="session")
def sample_docx(tmp_path_factory) -> Path:
    """
    DOCX with:
      - Heading (level 1)
      - Body paragraph
      - 2×2 table
      - Embedded PNG image
    """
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

    # Embed a blue PNG image
    img = PILImage.new("RGB", (60, 60), color=(50, 100, 220))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    img_buf.seek(0)
    doc.add_picture(img_buf, width=Inches(1))

    doc.save(str(docx_path))
    return docx_path
```

- [ ] **Step 2: Verify fixtures generate without errors**

```bash
pytest tests/conftest.py --collect-only -q
```

Then run a quick smoke test:

```bash
python -c "
import pytest, sys
# Just import conftest to check for import errors
import importlib.util, pathlib
spec = importlib.util.spec_from_file_location('conftest', 'tests/conftest.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
print('conftest OK')
"
```

Expected: `conftest OK`

- [ ] **Step 3: Commit**

```bash
git add tests/conftest.py
git commit -m "test: add session-scoped PDF and DOCX test fixtures"
```

---

## Task 6: PDF Converter — Happy Path (TDD)

**Files:**
- Create: `tests/convert/test_pdf.py` (happy path cases)
- Modify: `src/pawa/commands/convert/pdf.py` (full implementation)

- [ ] **Step 1: Write the failing happy-path tests**

```python
# tests/convert/test_pdf.py
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pawa.main import app

runner = CliRunner(mix_stderr=False)


# ── Happy Path ────────────────────────────────────────────────────────────────

def test_pdf_creates_markdown_file(tmp_path, sample_pdf):
    """Output .md file is created at the default path (same dir as input)."""
    output = tmp_path / "output.md"
    result = runner.invoke(app, [
        "convert", "pdf", str(sample_pdf),
        "--output", str(output),
    ])
    assert result.exit_code == 0, result.output
    assert output.exists()
    content = output.read_text()
    assert len(content.strip()) > 0


def test_pdf_extracts_images(tmp_path, sample_pdf):
    """Images are extracted to the assets directory."""
    output = tmp_path / "out.md"
    assets = tmp_path / "imgs"
    result = runner.invoke(app, [
        "convert", "pdf", str(sample_pdf),
        "--output", str(output),
        "--images-dir", str(assets),
    ])
    assert result.exit_code == 0, result.output
    extracted = list(assets.glob("image_*.*"))
    assert len(extracted) >= 1
    for f in extracted:
        assert f.stem.startswith("image_")


def test_pdf_image_references_in_markdown(tmp_path, sample_pdf):
    """Markdown contains relative image references pointing at the assets dir."""
    output = tmp_path / "out.md"
    assets = tmp_path / "assets"
    runner.invoke(app, [
        "convert", "pdf", str(sample_pdf),
        "--output", str(output),
        "--images-dir", str(assets),
    ])
    content = output.read_text()
    assert "![" in content  # at least one image reference
    assert "assets/" in content or "image_" in content


def test_pdf_default_output_path(tmp_path, sample_pdf):
    """When --output is omitted, .md is created next to the input file."""
    import shutil
    local_pdf = tmp_path / sample_pdf.name
    shutil.copy(sample_pdf, local_pdf)
    result = runner.invoke(app, ["convert", "pdf", str(local_pdf)])
    assert result.exit_code == 0, result.output
    expected_md = tmp_path / local_pdf.with_suffix(".md").name
    assert expected_md.exists()


def test_pdf_explicit_output_and_images_dir(tmp_path, sample_pdf):
    """Explicit --output and --images-dir are both respected."""
    output = tmp_path / "custom" / "report.md"
    assets = tmp_path / "custom_assets"
    result = runner.invoke(app, [
        "convert", "pdf", str(sample_pdf),
        "--output", str(output),
        "--images-dir", str(assets),
    ])
    assert result.exit_code == 0, result.output
    assert output.exists()


def test_pdf_force_overwrites_existing(tmp_path, sample_pdf):
    """--force allows overwriting an existing output file."""
    output = tmp_path / "out.md"
    output.write_text("old content")
    result = runner.invoke(app, [
        "convert", "pdf", str(sample_pdf),
        "--output", str(output),
        "--force",
    ])
    assert result.exit_code == 0, result.output
    assert output.read_text() != "old content"


def test_pdf_quiet_suppresses_decorative_output(tmp_path, sample_pdf):
    """--quiet produces no stdout decorative output."""
    output = tmp_path / "out.md"
    result = runner.invoke(app, [
        "convert", "pdf", str(sample_pdf),
        "--output", str(output),
        "--quiet",
    ])
    assert result.exit_code == 0
    assert result.output.strip() == ""
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
pytest tests/convert/test_pdf.py -v -k "happy or creates or extracts or references or default or explicit or force or quiet"
```

Expected: all tests FAIL — the stub returns exit code 1.

- [ ] **Step 3: Implement `pdf.py`**

```python
# src/pawa/commands/convert/pdf.py
"""pawa convert pdf — convert a PDF file to Markdown."""

import io
import re
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF — bundled with pymupdf4llm
import pymupdf4llm
import typer
from PIL import Image as PILImage

from pawa.commands.convert import app
from pawa.commands.convert._paths import resolve_paths
from pawa.console import err_console, make_console

# Image formats that can be extracted as-is or converted
_RASTER_EXTS = {".jpg", ".jpeg", ".png"}
_TIFF_EXTS = {".tif", ".tiff"}
_VECTOR_EXTS = {".svg", ".eps"}


def _extract_and_rename_images(
    tmp_dir: Path,
    resolved_images_dir: Path,
    resolved_output: Path,
) -> tuple[dict[str, str], list[str]]:
    """
    Rename images from tmp_dir → image_001.ext in resolved_images_dir.

    Returns:
        ref_map   — {original_filename: relative_path_from_output_dir}
        warnings  — list of warning strings for skipped images
    """
    ref_map: dict[str, str] = {}
    warnings: list[str] = []
    counter = 0

    for img_file in sorted(tmp_dir.glob("*")):
        suffix = img_file.suffix.lower()

        if suffix in _VECTOR_EXTS:
            warnings.append(
                f"Skipped vector image (not supported): {img_file.name}"
            )
            continue

        if suffix in _TIFF_EXTS:
            try:
                pil_img = PILImage.open(img_file)
                buf = io.BytesIO()
                pil_img.save(buf, format="PNG")
                counter += 1
                new_name = f"image_{counter:03d}.png"
                (resolved_images_dir / new_name).write_bytes(buf.getvalue())
            except Exception:
                warnings.append(
                    f"Skipped image (TIFF conversion failed): {img_file.name}"
                )
                continue
        elif suffix in _RASTER_EXTS:
            counter += 1
            ext = ".jpg" if suffix in (".jpg", ".jpeg") else suffix
            new_name = f"image_{counter:03d}{ext}"
            shutil.copy2(img_file, resolved_images_dir / new_name)
        else:
            warnings.append(
                f"Skipped unsupported image format: {img_file.name}"
            )
            continue

        # Relative path from the output markdown's directory to the image
        try:
            rel = (resolved_images_dir / new_name).relative_to(
                resolved_output.parent
            )
        except ValueError:
            rel = resolved_images_dir / new_name

        ref_map[img_file.name] = str(rel)

    return ref_map, warnings


def _rewrite_image_refs(markdown: str, ref_map: dict[str, str]) -> str:
    """Replace image src attributes in markdown using ref_map."""
    if not ref_map:
        return markdown

    def replacer(m: re.Match) -> str:
        alt, src = m.group(1), m.group(2)
        # Match by filename only (pymupdf4llm may embed relative paths)
        new_src = ref_map.get(src) or ref_map.get(Path(src).name)
        return f"![{alt}]({new_src})" if new_src else m.group(0)

    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", replacer, markdown)


@app.command("pdf")
def pdf(
    input_file: Path = typer.Argument(..., help="Path to the PDF file to convert."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output .md file path."
    ),
    images_dir: Optional[Path] = typer.Option(
        None, "--images-dir", help="Directory to store extracted images."
    ),
    force: bool = typer.Option(
        False, "--force", help="Overwrite existing output file without prompting."
    ),
    quiet: bool = typer.Option(
        False, "--quiet", "-q", help="Suppress decorative output (useful in scripts)."
    ),
) -> None:
    """Convert a PDF file to Markdown."""
    console = make_console(quiet)

    # ── Validate input ──────────────────────────────────────────────────────
    if not input_file.exists():
        err_console.print(f"[red]Error:[/red] File not found: {input_file}")
        raise typer.Exit(1)
    if not input_file.is_file():
        err_console.print(f"[red]Error:[/red] Not a file: {input_file}")
        raise typer.Exit(1)
    if input_file.suffix.lower() != ".pdf":
        err_console.print(
            f"[red]Error:[/red] Expected a .pdf file, got '{input_file.suffix}'. "
            "Did you mean 'pawa convert word'?"
        )
        raise typer.Exit(1)

    # ── Resolve paths ───────────────────────────────────────────────────────
    resolved_output, output_dir, resolved_images_dir = resolve_paths(
        input_file, output, images_dir
    )

    # ── Overwrite guard ─────────────────────────────────────────────────────
    if resolved_output.exists() and not force:
        err_console.print(
            f"[red]Error:[/red] Output file already exists: {resolved_output}. "
            "Use --force to overwrite."
        )
        raise typer.Exit(1)

    # ── Create output directories ───────────────────────────────────────────
    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        console.print(f"[yellow]Created directory:[/yellow] {output_dir}")

    # ── Check encryption ────────────────────────────────────────────────────
    try:
        doc = fitz.open(str(input_file))
    except Exception as exc:
        err_console.print(f"[red]Error:[/red] Could not open PDF: {exc}")
        raise typer.Exit(1)

    if doc.is_encrypted:
        doc.close()
        err_console.print(
            "[red]Error:[/red] This PDF is password-protected. "
            "Please unlock it before converting."
        )
        raise typer.Exit(1)
    doc.close()

    # ── Convert ─────────────────────────────────────────────────────────────
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)

        with console.status("[bold green]Converting PDF...[/bold green]"):
            markdown = pymupdf4llm.to_markdown(
                str(input_file),
                write_images=True,
                image_path=str(tmp),
                image_format="png",
            )

        # ── Scanned PDF warning ─────────────────────────────────────────
        if not markdown.strip():
            err_console.print(
                "[yellow]Warning:[/yellow] This PDF appears to be a scanned "
                "image with no text layer. The output markdown will be empty."
            )

        # ── Extract + rename images ─────────────────────────────────────
        tmp_images = list(tmp.glob("*"))
        warnings: list[str] = []

        if tmp_images:
            resolved_images_dir.mkdir(parents=True, exist_ok=True)
            ref_map, warnings = _extract_and_rename_images(
                tmp, resolved_images_dir, resolved_output
            )
            markdown = _rewrite_image_refs(markdown, ref_map)

    # ── Write output ────────────────────────────────────────────────────────
    resolved_output.write_text(markdown, encoding="utf-8")

    for warning in warnings:
        err_console.print(f"[yellow]Warning:[/yellow] {warning}")

    console.print(
        f"[green]✓[/green] Converted to [bold]{resolved_output}[/bold]"
    )
```

- [ ] **Step 4: Run happy-path tests — verify they pass**

```bash
pytest tests/convert/test_pdf.py -v -k "creates or extracts or references or default or explicit or force or quiet"
```

Expected: all happy-path tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add src/pawa/commands/convert/pdf.py tests/convert/test_pdf.py
git commit -m "feat: implement PDF → Markdown converter with image extraction"
```

---

## Task 7: PDF Converter — Error Handling (TDD)

**Files:**
- Modify: `tests/convert/test_pdf.py` (add error cases)
- Modify: `src/pawa/commands/convert/pdf.py` if any gap found

- [ ] **Step 1: Add error-handling tests to `test_pdf.py`**

Append these to the existing `tests/convert/test_pdf.py`:

```python
# ── Error Handling ────────────────────────────────────────────────────────────

def test_pdf_missing_file(tmp_path):
    """Missing input file → exit 1."""
    result = runner.invoke(app, [
        "convert", "pdf", str(tmp_path / "nonexistent.pdf"),
    ])
    assert result.exit_code == 1


def test_pdf_wrong_extension(tmp_path):
    """Non-PDF file extension → exit 1 with helpful message."""
    fake = tmp_path / "doc.docx"
    fake.write_bytes(b"fake")
    result = runner.invoke(app, ["convert", "pdf", str(fake)])
    assert result.exit_code == 1
    assert "docx" in result.output.lower() or "word" in result.output.lower()


def test_pdf_no_force_existing_output(tmp_path, sample_pdf):
    """Existing output without --force → exit 1 with --force hint."""
    output = tmp_path / "out.md"
    output.write_text("existing")
    result = runner.invoke(app, [
        "convert", "pdf", str(sample_pdf),
        "--output", str(output),
    ])
    assert result.exit_code == 1
    assert "--force" in result.output


def test_pdf_encrypted(tmp_path):
    """Password-protected PDF → exit 1 with clear message."""
    # Create an encrypted PDF with fitz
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
    """Scanned PDF (no text layer) writes empty .md and exits 0."""
    # Create PDF with only a drawn rectangle — no insertable text
    pdf_path = tmp_path / "scanned.pdf"
    doc = fitz.open()
    page = doc.new_page()
    # Draw a rect to simulate an image-only page — pymupdf4llm gets no text
    page.draw_rect(fitz.Rect(10, 10, 100, 100), color=(0, 0, 0))
    doc.save(str(pdf_path))
    doc.close()

    output = tmp_path / "scanned.md"
    result = runner.invoke(app, [
        "convert", "pdf", str(pdf_path),
        "--output", str(output),
    ])
    # exit 0 even for empty output
    assert result.exit_code == 0
    assert output.exists()
```

- [ ] **Step 2: Run error tests — verify they pass**

```bash
pytest tests/convert/test_pdf.py -v -k "missing or wrong or force or encrypted or scanned"
```

Expected: all error-handling tests PASSED. If any fail, fix `pdf.py` before proceeding.

- [ ] **Step 3: Run the full PDF test suite**

```bash
pytest tests/convert/test_pdf.py -v
```

Expected: all tests PASSED.

- [ ] **Step 4: Commit**

```bash
git add tests/convert/test_pdf.py src/pawa/commands/convert/pdf.py
git commit -m "test: add PDF error-handling tests"
```

---

## Task 8: DOCX Converter — Happy Path (TDD)

**Files:**
- Create: `tests/convert/test_word.py` (happy path cases)
- Modify: `src/pawa/commands/convert/word.py` (full implementation)

- [ ] **Step 1: Write the failing happy-path tests**

```python
# tests/convert/test_word.py
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pawa.main import app

runner = CliRunner(mix_stderr=False)


# ── Happy Path ────────────────────────────────────────────────────────────────

def test_word_creates_markdown_file(tmp_path, sample_docx):
    """Output .md file is created."""
    output = tmp_path / "output.md"
    result = runner.invoke(app, [
        "convert", "word", str(sample_docx),
        "--output", str(output),
    ])
    assert result.exit_code == 0, result.output
    assert output.exists()
    content = output.read_text()
    assert len(content.strip()) > 0


def test_word_contains_heading(tmp_path, sample_docx):
    """The heading from the DOCX appears in the output markdown."""
    output = tmp_path / "output.md"
    runner.invoke(app, [
        "convert", "word", str(sample_docx),
        "--output", str(output),
    ])
    content = output.read_text()
    assert "Hello World" in content


def test_word_extracts_images(tmp_path, sample_docx):
    """Images are extracted to the assets directory."""
    output = tmp_path / "out.md"
    assets = tmp_path / "imgs"
    result = runner.invoke(app, [
        "convert", "word", str(sample_docx),
        "--output", str(output),
        "--images-dir", str(assets),
    ])
    assert result.exit_code == 0, result.output
    extracted = list(assets.glob("image_*.*"))
    assert len(extracted) >= 1


def test_word_image_references_in_markdown(tmp_path, sample_docx):
    """Markdown contains relative image references."""
    output = tmp_path / "out.md"
    assets = tmp_path / "assets"
    runner.invoke(app, [
        "convert", "word", str(sample_docx),
        "--output", str(output),
        "--images-dir", str(assets),
    ])
    content = output.read_text()
    assert "![" in content
    assert "image_" in content


def test_word_default_output_path(tmp_path, sample_docx):
    """When --output is omitted, .md is created next to the input file."""
    local_docx = tmp_path / sample_docx.name
    shutil.copy(sample_docx, local_docx)
    result = runner.invoke(app, ["convert", "word", str(local_docx)])
    assert result.exit_code == 0, result.output
    expected_md = tmp_path / local_docx.with_suffix(".md").name
    assert expected_md.exists()


def test_word_force_overwrites_existing(tmp_path, sample_docx):
    """--force allows overwriting an existing output file."""
    output = tmp_path / "out.md"
    output.write_text("old content")
    result = runner.invoke(app, [
        "convert", "word", str(sample_docx),
        "--output", str(output),
        "--force",
    ])
    assert result.exit_code == 0, result.output
    assert output.read_text() != "old content"


def test_word_quiet_suppresses_decorative_output(tmp_path, sample_docx):
    """--quiet produces no stdout decorative output."""
    output = tmp_path / "out.md"
    result = runner.invoke(app, [
        "convert", "word", str(sample_docx),
        "--output", str(output),
        "--quiet",
    ])
    assert result.exit_code == 0
    assert result.output.strip() == ""
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
pytest tests/convert/test_word.py -v
```

Expected: all tests FAIL — the stub returns exit code 1.

- [ ] **Step 3: Implement `word.py`**

```python
# src/pawa/commands/convert/word.py
"""pawa convert word — convert a .docx file to Markdown."""

import io
from pathlib import Path
from typing import Optional

import mammoth
import typer
from markdownify import markdownify as md
from PIL import Image as PILImage

from pawa.commands.convert import app
from pawa.commands.convert._paths import resolve_paths
from pawa.console import err_console, make_console

_MIME_TO_EXT: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
}
_TIFF_MIMES = {"image/tiff", "image/tif", "image/x-tiff"}
_VECTOR_MIMES = {"image/svg+xml", "image/svg", "application/postscript"}


def _make_image_handler(
    resolved_output: Path,
    resolved_images_dir: Path,
    warnings: list[str],
) -> tuple[mammoth.images.ImageConverter, list[int]]:
    """
    Return a mammoth image converter that writes images as image_001.ext.

    Also returns a mutable counter list so the caller can check how many
    images were extracted.
    """
    counter = [0]

    def convert_image(image: mammoth.images.Image) -> dict:
        content_type: str = image.content_type or ""

        if content_type in _VECTOR_MIMES:
            counter[0] += 1
            warnings.append(
                f"Skipped vector image (not supported): image_{counter[0]:03d}"
            )
            return {"src": ""}

        if content_type in _TIFF_MIMES:
            with image.open() as f:
                raw = f.read()
            try:
                pil_img = PILImage.open(io.BytesIO(raw))
                buf = io.BytesIO()
                pil_img.save(buf, format="PNG")
                image_bytes = buf.getvalue()
                ext = "png"
            except Exception:
                counter[0] += 1
                warnings.append(
                    f"Skipped image (TIFF conversion failed): image_{counter[0]:03d}"
                )
                return {"src": ""}
        else:
            ext = _MIME_TO_EXT.get(content_type)
            if ext is None:
                counter[0] += 1
                warnings.append(
                    f"Skipped unsupported image format: {content_type}"
                )
                return {"src": ""}
            with image.open() as f:
                image_bytes = f.read()

        counter[0] += 1
        resolved_images_dir.mkdir(parents=True, exist_ok=True)
        new_name = f"image_{counter[0]:03d}.{ext}"
        (resolved_images_dir / new_name).write_bytes(image_bytes)

        try:
            rel = (resolved_images_dir / new_name).relative_to(
                resolved_output.parent
            )
        except ValueError:
            rel = resolved_images_dir / new_name

        return {"src": str(rel)}

    return mammoth.images.img_element(convert_image), counter


@app.command("word")
def word(
    input_file: Path = typer.Argument(..., help="Path to the .docx file to convert."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output .md file path."
    ),
    images_dir: Optional[Path] = typer.Option(
        None, "--images-dir", help="Directory to store extracted images."
    ),
    force: bool = typer.Option(
        False, "--force", help="Overwrite existing output file without prompting."
    ),
    quiet: bool = typer.Option(
        False, "--quiet", "-q", help="Suppress decorative output (useful in scripts)."
    ),
) -> None:
    """Convert a Word (.docx) file to Markdown."""
    console = make_console(quiet)

    # ── Validate input ──────────────────────────────────────────────────────
    if not input_file.exists():
        err_console.print(f"[red]Error:[/red] File not found: {input_file}")
        raise typer.Exit(1)
    if not input_file.is_file():
        err_console.print(f"[red]Error:[/red] Not a file: {input_file}")
        raise typer.Exit(1)

    suffix = input_file.suffix.lower()
    if suffix == ".doc":
        err_console.print(
            "[red]Error:[/red] Legacy .doc format is not supported. "
            "Please open the file in Word or LibreOffice and save as .docx first."
        )
        raise typer.Exit(1)
    if suffix != ".docx":
        err_console.print(
            f"[red]Error:[/red] Expected a .docx file, got '{input_file.suffix}'. "
            "Did you mean 'pawa convert pdf'?"
        )
        raise typer.Exit(1)

    # ── Resolve paths ───────────────────────────────────────────────────────
    resolved_output, output_dir, resolved_images_dir = resolve_paths(
        input_file, output, images_dir
    )

    # ── Overwrite guard ─────────────────────────────────────────────────────
    if resolved_output.exists() and not force:
        err_console.print(
            f"[red]Error:[/red] Output file already exists: {resolved_output}. "
            "Use --force to overwrite."
        )
        raise typer.Exit(1)

    # ── Create output directory ─────────────────────────────────────────────
    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        console.print(f"[yellow]Created directory:[/yellow] {output_dir}")

    # ── Convert ─────────────────────────────────────────────────────────────
    warnings: list[str] = []
    image_handler, _counter = _make_image_handler(
        resolved_output, resolved_images_dir, warnings
    )

    with console.status("[bold green]Converting Word document...[/bold green]"):
        with open(input_file, "rb") as f:
            result = mammoth.convert_to_html(f, convert_image=image_handler)

    html = result.value
    markdown = md(html, heading_style="ATX")

    # ── Write output ────────────────────────────────────────────────────────
    resolved_output.write_text(markdown, encoding="utf-8")

    for warning in warnings:
        err_console.print(f"[yellow]Warning:[/yellow] {warning}")

    console.print(
        f"[green]✓[/green] Converted to [bold]{resolved_output}[/bold]"
    )
```

- [ ] **Step 4: Run happy-path tests — verify they pass**

```bash
pytest tests/convert/test_word.py -v -k "creates or heading or extracts or references or default or force or quiet"
```

Expected: all happy-path tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add src/pawa/commands/convert/word.py tests/convert/test_word.py
git commit -m "feat: implement DOCX → Markdown converter with image extraction"
```

---

## Task 9: DOCX Converter — Error Handling (TDD)

**Files:**
- Modify: `tests/convert/test_word.py` (add error cases)

- [ ] **Step 1: Add error-handling tests to `test_word.py`**

Append these to the existing `tests/convert/test_word.py`:

```python
# ── Error Handling ────────────────────────────────────────────────────────────

def test_word_missing_file(tmp_path):
    """Missing input file → exit 1."""
    result = runner.invoke(app, [
        "convert", "word", str(tmp_path / "nonexistent.docx"),
    ])
    assert result.exit_code == 1


def test_word_dot_doc_rejected(tmp_path):
    """.doc file → exit 1 with 'save as .docx' message."""
    fake = tmp_path / "brief.doc"
    fake.write_bytes(b"fake")
    result = runner.invoke(app, ["convert", "word", str(fake)])
    assert result.exit_code == 1
    assert "docx" in result.output.lower()
    assert "libreoffice" in result.output.lower() or "word" in result.output.lower()


def test_word_wrong_extension(tmp_path):
    """Non-.docx file (e.g. .pdf) → exit 1 with helpful message."""
    fake = tmp_path / "report.pdf"
    fake.write_bytes(b"fake")
    result = runner.invoke(app, ["convert", "word", str(fake)])
    assert result.exit_code == 1
    assert "pdf" in result.output.lower() or "docx" in result.output.lower()


def test_word_no_force_existing_output(tmp_path, sample_docx):
    """Existing output without --force → exit 1 with --force hint."""
    output = tmp_path / "out.md"
    output.write_text("existing content")
    result = runner.invoke(app, [
        "convert", "word", str(sample_docx),
        "--output", str(output),
    ])
    assert result.exit_code == 1
    assert "--force" in result.output
```

- [ ] **Step 2: Run error tests — verify they pass**

```bash
pytest tests/convert/test_word.py -v -k "missing or dot_doc or wrong or force"
```

Expected: all error-handling tests PASSED.

- [ ] **Step 3: Run the full DOCX test suite**

```bash
pytest tests/convert/test_word.py -v
```

Expected: all tests PASSED.

- [ ] **Step 4: Run the complete test suite**

```bash
pytest tests/ -v
```

Expected: all tests across test_main, test_paths, test_pdf, test_word PASSED.

- [ ] **Step 5: Commit**

```bash
git add tests/convert/test_word.py
git commit -m "test: add DOCX error-handling tests"
```

---

## Task 10: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write `README.md`**

```markdown
# pawa-cli

A conglomerate of CLI tools for the pawa ecosystem — installable globally via `pipx`.

## Install

```bash
pipx install git+https://github.com/mwangepatrick/pawa-cli.git
```

## Upgrade

```bash
pipx upgrade pawa-cli
```

## Usage

```bash
pawa --help
pawa --version

# Convert a PDF to Markdown
pawa convert pdf report.pdf
pawa convert pdf report.pdf --output docs/report.md --images-dir docs/assets

# Convert a Word document to Markdown
pawa convert word brief.docx
pawa convert word brief.docx --output docs/brief.md --images-dir docs/assets

# Force overwrite an existing output file
pawa convert pdf report.pdf --force

# Suppress decorative output (for use in scripts/pipelines)
pawa convert pdf report.pdf --quiet
```

## Options (convert commands)

| Flag | Default | Description |
|------|---------|-------------|
| `--output` / `-o` | Same dir as input, `.md` extension | Output markdown file path |
| `--images-dir` | `<output_dir>/assets/` | Directory to store extracted images |
| `--force` | off | Overwrite existing output file |
| `--quiet` / `-q` | off | Suppress decorative terminal output |

## Contributing

```bash
git clone https://github.com/mwangepatrick/pawa-cli.git
cd pawa-cli
pip install -e ".[dev]"
pytest tests/
```

## Planned Tools

- `pawa wp` — WordPress site management (via pawa-wp-mcp)
- `pawa fleet` — pawafleet utilities
- `pawa vault` — pawavault utilities
- `pawa env` — environment/secret helpers
```

- [ ] **Step 2: Run the full test suite one final time**

```bash
pytest tests/ -v --tb=short
```

Expected: all tests PASSED, 0 failures.

- [ ] **Step 3: Final commit**

```bash
git add README.md
git commit -m "docs: add README with install and usage instructions"
```

- [ ] **Step 4: Push to GitHub**

```bash
git push -u origin main
```

---

## Self-Review

### Spec Coverage Check

| Spec requirement | Task covering it |
|-----------------|-----------------|
| pipx installable from GitHub | Task 1 — pyproject.toml with hatchling + entry point |
| `pawa --version` | Task 4 — `_version_callback` in main.py |
| `pawa convert pdf` command | Tasks 4, 6, 7 |
| `pawa convert word` command | Tasks 4, 8, 9 |
| `--output` / `--images-dir` / `--force` / `--quiet` flags | Tasks 6, 8 |
| Path resolution order (5-step spec) | Task 3 — `resolve_paths()` |
| Image naming: `image_001.ext` | Tasks 6, 8 |
| Relative image refs in markdown | Tasks 6, 8 |
| TIFF → PNG conversion | Tasks 6, 8 |
| Vector image skip + warning | Tasks 6, 8 |
| Overwrite guard without `--force` | Tasks 7, 9 |
| Encrypted PDF detection | Task 7 |
| Scanned PDF warning (empty text) | Task 7 |
| `.doc` rejected with clear message | Task 9 |
| Wrong extension for command | Tasks 7, 9 |
| Missing file → exit 1 | Tasks 7, 9 |
| Auto-create output/images dirs | Tasks 6, 8 |
| `--quiet` suppresses decorative output | Tasks 6, 8 (tested in 6, 8) |
| Shared `err_console` for errors | Task 2 |
| pytest + fixtures | Task 5 |
| dev deps (pytest, python-docx) | Task 1 |
| README | Task 10 |

No gaps found.
