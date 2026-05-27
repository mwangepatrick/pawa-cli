# pawa-cli Design Spec

**Date:** 2026-05-27  
**Status:** Approved

---

## Overview

`pawa-cli` is a conglomerate of CLI tools serving the pawa ecosystem. It combines:
- **Ecosystem tools** — CLIs that interact with pawa projects (pawafleet, pawavault, pawa-wp-mcp, etc.)
- **General utilities** — shared devops/scripting tools usable across the whole pawa stack

The CLI is written in Python, installable globally via `pipx` directly from GitHub.

---

## Architecture

### Structure: Sub-apps per tool group (Option B)

Each domain is a Typer sub-application mounted to the root CLI. Adding a new tool group means adding one folder under `commands/` and registering it in `main.py`.

```
pawa-cli/
├── pyproject.toml          # packaging, deps, entry point
├── README.md
├── .gitignore
├── src/
│   └── pawa/
│       ├── __init__.py
│       ├── main.py         # root Typer app, mounts sub-apps
│       ├── console.py      # shared Rich console instance
│       └── commands/
│           └── convert/
│               ├── __init__.py   # sub-app definition
│               ├── pdf.py        # `pawa convert pdf`
│               └── word.py       # `pawa convert word`
└── tests/
    └── convert/
        ├── test_pdf.py
        └── test_word.py
```

### Root CLI (`main.py`)

- Creates the root `typer.Typer()` app
- Mounts each command group sub-app: `app.add_typer(convert_app, name="convert")`
- Entry point defined in `pyproject.toml` as `pawa = "pawa.main:app"`

### Shared console (`console.py`)

- Single `rich.console.Console()` instance imported by all commands
- Ensures consistent styling, colors, and error panels across every tool

---

## Tool Group 1: `convert`

Converts documents to Markdown. Two commands: `pdf` and `word`.

### Commands

```bash
# PDF to Markdown
pawa convert pdf <input.pdf> [--output PATH] [--images-dir PATH]

# Word to Markdown
pawa convert word <input.docx> [--output PATH] [--images-dir PATH]
```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--output` | Same dir as input, `.md` extension | Path for the output `.md` file |
| `--images-dir` | `<output_dir>/assets/` | Directory to store extracted images |

### Output Contract

1. Produces a single `.md` file at the resolved output path
2. If images are present in the source document, they are extracted to `--images-dir`
3. Image references in the markdown are rewritten to relative paths pointing at `--images-dir`
4. Rich progress bar shown during conversion; success panel on completion

### Libraries

| Job | Library |
|-----|---------|
| PDF → Markdown | `pymupdf4llm` (wraps PyMuPDF — handles text, tables, images) |
| DOCX → HTML | `mammoth` |
| HTML → Markdown | `markdownify` |
| DOCX image extraction | `python-docx` |
| Terminal UI | `rich` |

### Error Handling

- Missing or unreadable input file → Rich error panel, exit code 1
- Wrong file type for command (e.g. `.pdf` passed to `word`) → helpful message suggesting correct command, exit code 1
- Output directory doesn't exist → auto-create it, warn the user
- Image extraction failure → warn but continue; note which images were skipped

---

## Packaging & Distribution

### `pyproject.toml`

```toml
[project]
name = "pawa-cli"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "typer[all]",
    "rich",
    "pymupdf4llm",
    "mammoth",
    "markdownify",
    "python-docx",
]

[project.scripts]
pawa = "pawa.main:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

### Install

```bash
# Install
pipx install git+https://github.com/mwangepatrick/pawa-cli.git

# Upgrade
pipx upgrade pawa-cli
```

After install, `pawa` is available globally in the terminal.

---

## Usage Examples

```bash
# See all tool groups
pawa --help

# See convert commands
pawa convert --help

# Convert a PDF (output next to source)
pawa convert pdf ~/Downloads/report.pdf

# Convert with explicit output and image directory
pawa convert pdf ~/Downloads/report.pdf --output ~/docs/report.md --images-dir ~/docs/assets

# Convert a Word doc
pawa convert word ~/Downloads/brief.docx --output ~/docs/brief.md
```

---

## Future Tool Groups (planned, not in scope now)

- `pawa wp` — interact with sites from `pawa-wp-mcp/sites.json`
- `pawa fleet` — pawafleet management commands
- `pawa vault` — pawavault utilities
- `pawa env` — environment/secret helpers shared across projects

---

## Testing

- Unit tests in `tests/convert/` using `pytest`
- Each converter tested with a sample fixture file (small PDF, small DOCX)
- Tests verify: output file exists, images extracted to correct dir, markdown contains expected headings
