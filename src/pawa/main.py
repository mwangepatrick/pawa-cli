"""pawa-cli root application."""

from importlib.metadata import version as pkg_version
from typing import Optional

import typer

from pawa.commands.convert import app as convert_app
import pawa.commands.convert.pdf  # noqa: F401
import pawa.commands.convert.word  # noqa: F401

app = typer.Typer(
    name="pawa",
    help="pawa-cli - a suite of CLI tools for the pawa ecosystem.",
    no_args_is_help=True,
)

app.add_typer(convert_app, name="convert")


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"pawa-cli {pkg_version('pawa-cli')}")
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
    """Root CLI callback."""

