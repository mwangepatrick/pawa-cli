"""Shared Rich console instances for pawa-cli."""

from rich.console import Console

err_console = Console(stderr=True)


def make_console(quiet: bool = False) -> Console:
    """Return a Rich console, silenced when quiet is True."""

    return Console(quiet=quiet)

