"""pawa convert word."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import mammoth
import typer
from PIL import Image as PILImage
from markdownify import markdownify as md

from pawa.commands.convert import app
from pawa.commands.convert._paths import resolve_paths
from pawa.console import err_console, make_console

_MIME_TO_EXT = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
}
_TIFF_MIMES = {"image/tiff", "image/tif", "image/x-tiff"}
_VECTOR_MIMES = {"image/svg+xml", "image/svg", "application/postscript"}


def _relative_path(path: Path, base_dir: Path) -> str:
    try:
        return str(path.relative_to(base_dir))
    except ValueError:
        return str(path)


def _make_image_handler(resolved_output: Path, resolved_images_dir: Path, warnings: list[str]):
    counter = 0

    def convert_image(image: mammoth.images.Image) -> dict[str, str]:
        nonlocal counter
        content_type = image.content_type or ""

        if content_type in _VECTOR_MIMES:
            counter += 1
            warnings.append(f"Skipped vector image (not supported): image_{counter:03d}")
            return {"src": ""}

        if content_type in _TIFF_MIMES:
            with image.open() as handle:
                raw = handle.read()
            try:
                with PILImage.open(io.BytesIO(raw)) as pil_img:
                    buf = io.BytesIO()
                    pil_img.save(buf, format="PNG")
                    image_bytes = buf.getvalue()
                ext = "png"
            except Exception:
                counter += 1
                warnings.append(f"Skipped image (TIFF conversion failed): image_{counter:03d}")
                return {"src": ""}
        else:
            ext = _MIME_TO_EXT.get(content_type)
            if ext is None:
                counter += 1
                warnings.append(f"Skipped unsupported image format: {content_type}")
                return {"src": ""}
            with image.open() as handle:
                image_bytes = handle.read()

        counter += 1
        resolved_images_dir.mkdir(parents=True, exist_ok=True)
        image_path = resolved_images_dir / f"image_{counter:03d}.{ext}"
        image_path.write_bytes(image_bytes)
        return {"src": _relative_path(image_path, resolved_output.parent)}

    return mammoth.images.img_element(convert_image)


@app.command("word")
def word(
    input_file: Path = typer.Argument(..., help="Path to the .docx file to convert."),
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

    suffix = input_file.suffix.lower()
    if suffix == ".doc":
        err_console.print(
            "[red]Error:[/red] Legacy .doc format is not supported. Please open the file in Word or LibreOffice and save as .docx first."
        )
        raise typer.Exit(1)
    if suffix != ".docx":
        err_console.print(
            f"[red]Error:[/red] Expected a .docx file, got '{input_file.suffix}'. Did you mean 'pawa convert pdf'?"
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

    warnings: list[str] = []
    image_handler = _make_image_handler(resolved_output, resolved_images_dir, warnings)

    with console.status("[bold green]Converting Word document...[/bold green]"):
        with input_file.open("rb") as handle:
            result = mammoth.convert_to_html(handle, convert_image=image_handler)

    markdown = md(result.value, heading_style="ATX")
    resolved_output.write_text(markdown, encoding="utf-8")

    for warning in warnings:
        err_console.print(f"[yellow]Warning:[/yellow] {warning}")

    if not quiet:
        console.print(f"[green]Converted to[/green] [bold]{resolved_output}[/bold]")

