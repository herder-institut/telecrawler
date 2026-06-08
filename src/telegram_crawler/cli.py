import typer
from .config import settings

app = typer.Typer()


@app.command()
def version() -> None:
    """Show the version of the Telegram Crawler."""
    from . import __version__
    typer.echo(f"Telegram Crawler version {__version__}")

@app.command()
def api_config() -> None:
    """Show the API configuration settings."""
    
    typer.echo(f"API ID: {settings.api_id}")
    typer.echo(f"API Hash: {settings.api_hash}")
    typer.echo(f"Session Name: {settings.session_name}")