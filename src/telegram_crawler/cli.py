import typer
from .config import settings
from importlib.metadata import version, PackageNotFoundError

app = typer.Typer()


def version_callback(value: bool) -> None:
    if value:
        try:
            print(f"Telegram Crawler version: {version('telegram-crawler')}")
        except PackageNotFoundError:
            print("Version information not available.")
        raise typer.Exit()


@app.callback()
def main(
    version_option: bool = typer.Option(
        None,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show the version of the Telegram Crawler and exit.",
    ),
):
    pass

@app.command()
def api_config() -> None:
    """Show the API configuration settings."""
    
    typer.echo(f"API ID: {settings.api_id}")
    typer.echo(f"API Hash: {settings.api_hash}")
    typer.echo(f"Session Name: {settings.session_name}")