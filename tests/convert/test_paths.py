from pathlib import Path

from pawa.commands.convert._paths import resolve_paths


def test_defaults_derive_from_input():
    inp = Path("/some/dir/report.pdf")
    out, out_dir, imgs = resolve_paths(inp, None, None)
    assert out == Path("/some/dir/report.md")
    assert out_dir == Path("/some/dir")
    assert imgs == Path("/some/dir/assets")


def test_stem_used_not_full_name():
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
    out, out_dir, imgs = resolve_paths(inp, Path("/out/doc.md"), Path("/imgs/folder"))
    assert out == Path("/out/doc.md")
    assert out_dir == Path("/out")
    assert imgs == Path("/imgs/folder")

