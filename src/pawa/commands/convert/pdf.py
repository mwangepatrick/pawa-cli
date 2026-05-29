"""pawa convert pdf."""

from __future__ import annotations

import io
import re
import tempfile
from pathlib import Path
from typing import Optional

import fitz
import pymupdf4llm
import typer
from PIL import Image as PILImage

from pawa.commands.convert import app
from pawa.commands.convert._paths import resolve_paths
from pawa.console import err_console, make_console

_SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
_VECTOR_HINTS = {".svg", ".eps"}


def _relative_path(path: Path, base_dir: Path) -> str:
    try:
        return str(path.relative_to(base_dir))
    except ValueError:
        return str(path)


def _extract_pdf_images(doc: fitz.Document, images_dir: Path, output_dir: Path) -> tuple[list[str], list[str]]:
    warnings: list[str] = []
    image_paths: list[str] = []
    counter = 0

    images_dir.mkdir(parents=True, exist_ok=True)

    for page_index in range(doc.page_count):
        page = doc.load_page(page_index)
        for image_info in page.get_images(full=True):
            xref = image_info[0]
            try:
                extracted = doc.extract_image(xref)
            except Exception:
                warnings.append(f"Skipped image extraction failure: xref {xref}")
                continue

            ext = f".{extracted.get('ext', '').lower()}" if extracted.get("ext") else ""
            if ext in _VECTOR_HINTS or not ext:
                warnings.append(f"Skipped vector image (not supported): image_{counter + 1:03d}")
                continue
            if ext not in _SUPPORTED_EXTS:
                warnings.append(f"Skipped unsupported image format: image_{counter + 1:03d}{ext}")
                continue

            counter += 1
            output_name = f"image_{counter:03d}{'.png' if ext in {'.tif', '.tiff'} else ext}"
            output_path = images_dir / output_name

            if ext in {".tif", ".tiff"}:
                try:
                    with PILImage.open(io.BytesIO(extracted["image"])) as img:
                        img.save(output_path, format="PNG")
                except Exception:
                    counter -= 1
                    warnings.append(f"Skipped image (TIFF conversion failed): image_{counter + 1:03d}")
                    continue
            else:
                output_path.write_bytes(extracted["image"])

            image_paths.append(_relative_path(output_path, output_dir))

    return image_paths, warnings


def _rewrite_markdown_image_refs(markdown: str, image_paths: list[str]) -> tuple[str, list[str]]:
    warnings: list[str] = []
    refs = list(re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)", markdown))
    if not refs:
        if image_paths:
            warnings.append("Extracted images were not referenced in the markdown.")
        return markdown, warnings

    result = []
    last = 0
    for index, match in enumerate(refs):
        result.append(markdown[last:match.start()])
        alt_text = match.group(1)
        src = match.group(2)
        if index < len(image_paths):
            result.append(f"![{alt_text}]({image_paths[index]})")
        else:
            result.append(match.group(0))
        last = match.end()
    result.append(markdown[last:])

    if len(image_paths) > len(refs):
        warnings.append("Extracted images were not referenced in the markdown.")
    if len(refs) > len(image_paths):
        warnings.append("Markdown image references exceeded extracted images; unmatched references were left unchanged.")

    return "".join(result), warnings


@app.command("pdf")
def pdf(
    input_file: Path = typer.Argument(..., help="Path to the PDF file to convert."),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output .md file path."),
    images_dir: Optional[Path] = typer.Option(None, "--images-dir", help="Directory to store extracted images."),
    force: bool = typer.Option(False, "--force", help="Overwrite existing output file without prompting."),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress decorative output."),
) -> None:
    console = make_console(quiet)

    if not input_file.exists():
        err_console.print(f"[red]Error:[/red] File not found: {input_file}")
        raise typer.Exit(1)
    if not input_file.is_file():
        err_console.print(f"[red]Error:[/red] Not a file: {input_file}")
        raise typer.Exit(1)
    if input_file.suffix.lower() != ".pdf":
        err_console.print(
            f"[red]Error:[/red] Expected a .pdf file, got '{input_file.suffix}'. Did you mean 'pawa convert word'?"
        )
        raise typer.Exit(1)

    resolved_output, output_dir, resolved_images_dir = resolve_paths(input_file, output, images_dir)
    if resolved_output.exists() and not force:
        err_console.print(
            f"[red]Error:[/red] Output file already exists: {resolved_output}. Use --force to overwrite."
        )
        raise typer.Exit(1)

    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        if not quiet:
            console.print(f"[yellow]Created directory:[/yellow] {output_dir}")

    try:
        doc = fitz.open(str(input_file))
    except Exception as exc:
        err_console.print(f"[red]Error:[/red] Could not open PDF: {exc}")
        raise typer.Exit(1)

    try:
        if doc.needs_pass:
            err_console.print(
                "[red]Error:[/red] This PDF is password-protected. Please unlock it before converting."
            )
            raise typer.Exit(1)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            with console.status("[bold green]Converting PDF...[/bold green]"):
                markdown = pymupdf4llm.to_markdown(
                    str(input_file),
                    write_images=True,
                    image_path=str(tmp_path),
                    image_format="png",
                )

            if not markdown.strip():
                err_console.print(
                    "[yellow]Warning:[/yellow] This PDF appears to be a scanned image with no text layer. The output markdown will be empty."
                )

            extracted_paths, warnings = _extract_pdf_images(doc, resolved_images_dir, output_dir)
            markdown, rewrite_warnings = _rewrite_markdown_image_refs(markdown, extracted_paths)
            warnings.extend(rewrite_warnings)
    finally:
        doc.close()

    resolved_output.write_text(markdown, encoding="utf-8")

    for warning in warnings:
        err_console.print(f"[yellow]Warning:[/yellow] {warning}")

    if not quiet:
        console.print(f"[green]Converted to[/green] [bold]{resolved_output}[/bold]")

