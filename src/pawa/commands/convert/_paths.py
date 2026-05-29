"""Shared path resolution logic for convert commands."""

from pathlib import Path
from typing import Optional


def resolve_paths(
    input_file: Path,
    output: Optional[Path],
    images_dir: Optional[Path],
) -> tuple[Path, Path, Path]:
    """Resolve output and image paths according to the spec."""

    resolved_output = output if output is not None else input_file.with_suffix(".md")
    output_dir = resolved_output.parent
    resolved_images_dir = images_dir if images_dir is not None else output_dir / "assets"
    return resolved_output, output_dir, resolved_images_dir

