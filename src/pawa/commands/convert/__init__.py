"""Convert command group."""

import typer

app = typer.Typer(
    name="convert",
    help="Convert documents to Markdown.",
    no_args_is_help=True,
)

