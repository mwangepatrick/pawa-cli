# pawa-cli

A conglomerate of CLI tools for the pawa ecosystem - installable globally via `pipx`.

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

## Options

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

- `pawa wp` - WordPress site management (via pawa-wp-mcp)
- `pawa fleet` - pawafleet utilities
- `pawa vault` - pawavault utilities
- `pawa env` - environment/secret helpers

