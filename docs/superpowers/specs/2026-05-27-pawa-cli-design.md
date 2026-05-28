# pawa-cli Design Spec

**Date:** 2026-05-27  
**Status:** Approved

---

## Overview

`pawa-cli` is a conglomerate of CLI tools serving the pawa ecosystem. It combines:
- **Ecosystem tools** — CLIs that interact with pawa projects (pawafleet, pawavault, pawa-wp-mcp, etc.)
- **General utilities** — shared devops/scripting tools usable across the whole pawa stack

The CLI is written in Python (>=3.11), installable globally via `pipx` directly from GitHub.

---

## Architecture

### Structure: Sub-apps per tool group (Option B)

Each domain is a Typer sub-application mounted to the root CLI. Adding a new tool group means adding one folder under `commands/` and registering it in `main.py`.

```
pawa-cli/
├── pyproject.toml          # packaging, deps, entry point
├── README.md
├── .gitignore              # standard Python gitignore (venv, __pycache__, *.egg-info, dist, .pytest_cache)
├── src/
│   └── pawa/
│       ├── __init__.py
│       ├── main.py         # root Typer app, mounts sub-apps, --version flag
│       ├── console.py      # shared Rich console instance
│       └── commands/
│           └── convert/
│               ├── __init__.py   # sub-app definition
│               ├── pdf.py        # `pawa convert pdf`
│               └── word.py       # `pawa convert word`
└── tests/
    ├── fixtures/
    │   ├── sample.pdf            # small multi-page PDF with embedded image
    │   └── sample.docx           # small DOCX with text, table, and embedded image
    └── convert/
        ├── test_pdf.py
        └── test_word.py
```

### Root CLI (`main.py`)

- Creates the root `typer.Typer()` app
- Mounts each command group sub-app: `app.add_typer(convert_app, name="convert")`
- Entry point defined in `pyproject.toml` as `pawa = "pawa.main:app"`
- Exposes `--version` flag that prints `pawa-cli <version>` and exits

### Shared console (`console.py`)

- Single `rich.console.Console()` instance imported by all commands
- Ensures consistent styling, colors, and error panels across every tool
- When `--quiet` is passed, the console instance is replaced with a no-op wrapper so all Rich decorative output is suppressed; errors still print to stderr

---

## Global Flags

These flags are available on every command:

| Flag | Description |
|------|-------------|
| `--version` | Print `pawa-cli <version>` and exit (root app only) |
| `--quiet` / `-q` | Suppress all Rich decorative output (progress, panels, success messages). Errors still print to stderr. Useful in scripts and pipelines. |

---

## Tool Group 1: `convert`

Converts documents to Markdown. Two commands: `pdf` and `word`.

### Supported Input Formats

| Command | Accepts | Rejects (with helpful error) |
|---------|---------|------------------------------|
| `pawa convert pdf` | `.pdf` | `.docx`, `.doc`, others |
| `pawa convert word` | `.docx` | `.doc` (with "please convert to .docx first" message), `.pdf`, others |

`.doc` (legacy Word format) is explicitly not supported. `mammoth` only handles `.docx`. If a `.doc` file is passed, the error message must say: _"Legacy .doc format is not supported. Please open the file in Word or LibreOffice and save as .docx first."_

### Commands

```bash
# PDF to Markdown
pawa convert pdf <input.pdf> [--output PATH] [--images-dir PATH] [--force] [--quiet]

# Word to Markdown
pawa convert word <input.docx> [--output PATH] [--images-dir PATH] [--force] [--quiet]
```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--output` | `<input_dir>/<input_stem>.md` | Path for the output `.md` file |
| `--images-dir` | `<resolved_output_dir>/assets/` | Directory to store extracted images |
| `--force` | `False` | Overwrite existing output file without prompting. Without this flag, if the output file already exists the command exits with an error. |
| `--quiet` / `-q` | `False` | Suppress Rich decorative output |

### Path Resolution Order

Paths are resolved in this explicit order to avoid circular dependency:

1. Resolve `--output`: if not provided, default to `<input_dir>/<input_stem>.md`
2. Derive `output_dir` from the resolved output path
3. Resolve `--images-dir`: if not provided, default to `<output_dir>/assets/`
4. If `output_dir` does not exist, auto-create it (with a warning unless `--quiet`)
5. If `images_dir` does not exist, auto-create it (same)

### Output Contract

1. Produces a single `.md` file at the resolved output path
2. If the output file already exists and `--force` is not set → exit with error code 1 and message: _"Output file already exists: <path>. Use --force to overwrite."_
3. If images are present in the source document, they are extracted to `--images-dir`
4. Extracted images are named `image_001.<ext>`, `image_002.<ext>`, etc. (zero-padded, preserving original format extension)
5. Image references in the markdown are rewritten to relative paths from the output `.md` file's directory to the extracted image files
6. A spinner is shown during conversion (not a progress bar — conversion is not page-by-page); success panel on completion (suppressed with `--quiet`)

### Image Format Handling

| Format found in document | Behaviour |
|--------------------------|-----------|
| JPEG / PNG | Extracted as-is |
| TIFF | Converted to PNG on extraction |
| SVG / EPS / vector | Skipped with a warning: _"Skipped vector image (not supported): image_N"_ |
| Other binary blobs | Skipped with a warning |

### DOCX Conversion Pipeline

The DOCX pipeline uses **`mammoth` only** for the full conversion — including images. `python-docx` is **not** used:

1. `mammoth.convert_to_html()` is called with a custom `convert_image` handler
2. The image handler receives each embedded image as bytes + content type → writes it to `--images-dir` as `image_001.<ext>` etc. in document order → returns the relative path from the output `.md` file's directory as the `src` attribute
3. The resulting HTML (with local image `src` paths) is passed to `markdownify` to produce the final `.md`

This keeps the pipeline single-pass and avoids dual-library coordination.

### PDF Conversion Pipeline

1. Check if the file is password-protected → if so, exit with error: _"This PDF is password-protected. Please unlock it before converting."_
2. Extract text + images via `pymupdf4llm.to_markdown()` — this returns markdown directly
3. If the markdown body is empty or contains only whitespace → warn: _"This PDF appears to be a scanned image with no text layer. The output markdown will be empty."_ — still write the file but exit with code 0 (not an error, just a warning)
4. Images embedded in the PDF are extracted separately via `fitz` (PyMuPDF) and written to `--images-dir`
5. Extraction order must be deterministic for a given input document: traverse pages in ascending page order, then images within each page in the order the library exposes them
6. The nth markdown image reference is rewritten to the nth extracted image file, so the output is stable even when the PDF contains multiple images on a page
7. The rewritten markdown must use relative paths from the output `.md` file's directory to the extracted image files
8. If the number of markdown image references and extracted images does not match exactly, preserve the original unmatched content and emit a warning
   - If there are more markdown image references than extracted images, rewrite only the references that have a corresponding extracted file and leave the remainder unchanged
   - If there are more extracted images than markdown image references, keep the extra files and warn that they were not referenced

### Error Handling

| Situation | Behaviour |
|-----------|-----------|
| Input file not found | Rich error panel, exit 1 |
| Input file unreadable (permissions) | Rich error panel, exit 1 |
| Wrong file type for command | Helpful message + suggestion, exit 1 |
| `.doc` passed to `word` | Specific "save as .docx" message, exit 1 |
| Output file exists, no `--force` | Error with `--force` hint, exit 1 |
| Password-protected PDF | Clear message, exit 1 |
| Scanned PDF (no text layer) | Warning to stderr, write empty `.md`, exit 0 |
| Image extraction failure | Warn which images were skipped, continue, exit 0 |
| Vector/unsupported image format | Warn and skip, continue, exit 0 |

---

## Packaging & Distribution

### `pyproject.toml`

```toml
[project]
name = "pawa-cli"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "typer[all]",      # includes rich, click
    "pymupdf4llm",     # PDF → markdown (includes PyMuPDF/fitz)
    "mammoth",         # DOCX → HTML
    "markdownify",     # HTML → markdown
    "Pillow",          # TIFF → PNG conversion for extracted images
]

[project.optional-dependencies]
dev = [
    "pytest",
    "pytest-cov",
]

[project.scripts]
pawa = "pawa.main:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

> Note: `rich` is not listed separately — it is a transitive dependency of `typer[all]`.  
> Note: `python-docx` is not needed — image extraction is handled by `mammoth`'s image callback.

### Install

```bash
# Install
pipx install git+https://github.com/mwangepatrick/pawa-cli.git

# Upgrade
pipx upgrade pawa-cli

# Install with dev dependencies (for contributing)
pip install -e ".[dev]"
```

After install, `pawa` is available globally in the terminal.

---

## Usage Examples

```bash
# Check version
pawa --version

# See all tool groups
pawa --help

# See convert commands
pawa convert --help

# Convert a PDF (output next to source, images in ./assets/)
pawa convert pdf ~/Downloads/report.pdf

# Convert with explicit output and image directory
pawa convert pdf ~/Downloads/report.pdf --output ~/docs/report.md --images-dir ~/docs/assets

# Force overwrite existing output
pawa convert pdf ~/Downloads/report.pdf --force

# Convert a Word doc, suppress output (for use in scripts)
pawa convert word ~/Downloads/brief.docx --output ~/docs/brief.md --quiet
```

---

## Testing

### Structure

```
tests/
├── fixtures/
│   ├── sample.pdf      # multi-page PDF with embedded JPEG image
│   └── sample.docx     # DOCX with text, table, and embedded PNG image
└── convert/
    ├── test_pdf.py
    └── test_word.py
```

### Coverage

Each test file covers:
- ✅ Happy path: output `.md` exists, images extracted to `assets/`, markdown references updated
- ✅ `--output` and `--images-dir` overrides respected
- ✅ `--force` allows overwrite; without it, existing file causes exit 1
- ✅ Missing input file → exit 1
- ✅ Wrong file type → exit 1 with correct message
- ✅ `.doc` passed to `word` → exit 1 with "save as .docx" message (pdf tests only: password-protected PDF → exit 1)
- ✅ Scanned PDF (mock empty output) → warning + empty `.md` + exit 0
- ✅ Image naming and link rewriting are stable for the same input

Fixtures should live in `tests/fixtures/` when checked in. If a generated-fixture approach is used instead, it must be documented in the test setup and kept stable across runs.

### Running Tests

```bash
pytest tests/
pytest tests/ --cov=pawa --cov-report=term-missing
```

---

## Future Tool Groups (planned, not in scope now)

- `pawa wp` — interact with sites from `pawa-wp-mcp/sites.json`
- `pawa fleet` — pawafleet management commands
- `pawa vault` — pawavault utilities
- `pawa env` — environment/secret helpers shared across projects
