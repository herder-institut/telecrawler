import typer

app = typer.Typer()


@app.command()
def version() -> None:
    """Show the version of the Telegram Crawler."""
    from . import __version__
    typer.echo(f"Telegram Crawler version {__version__}")
