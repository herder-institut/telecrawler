"""Command-line interface for the Telegram Crawler.

This module defines the Typer application and its CLI commands for crawling
Telegram channels, logging in and out, managing configuration settings, and
showing package version information.
"""
import typer
from importlib.metadata import version, PackageNotFoundError
from enum import Enum
from typing import Annotated
from .config import CONFIG_FILE, init_config, get_config, set_config
from .storage import save_results
import asyncio
from pathlib import Path

app = typer.Typer()
config_app = typer.Typer(help="Manage configuration settings for the Telegram Crawler.")
app.add_typer(config_app, name="config")


class ConfigType(str, Enum):
    """Configuration sections supported by the CLI.

    Attributes:
        api: Telegram API configuration.
        crawler: Crawler configuration.
    """

    api = "api"
    crawler = "crawler"


def version_callback(value: bool) -> None:
    """Print the package version and exit if requested.

    Args:
        value: Whether the version option was passed

    Raises:
        typer.Exit: If the version option was passed.
    """

    if value:
        try:
            print(f"telecrawler version: {version('telecrawler')}")
        except PackageNotFoundError:
            print("Version information not available.")
        raise typer.Exit()


@app.callback()
def main(
    version_option: bool = typer.Option(
        False,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show the version of the Telegram Crawler and exit.",
    ),
) -> None:
    """Telegram Crawler command-line interface."""

    pass


@config_app.command("get")
def cli_get_config(
    config_type: Annotated[ConfigType, typer.Argument(
        help="Configuration section to show. Use 'api' for Telegram API settings or 'crawler' for crawler settings.",
    )]
) -> None:
    """Show the current API or crawler configuration settings.
    
    Args:
        config_type: Configuration section to show. Use 'api' for Telegram API
            settings or 'crawler' for crawler settings.
    """

    try:
        config = get_config()
    except FileNotFoundError:
        print(f"Config file not found: {CONFIG_FILE}")
        raise typer.Exit(code=1)
    
    if config_type == ConfigType.api:
        print(f"API-ID: {config.telegram.api_id}")
        print(f"API-Hash: {config.telegram.api_hash}")
    elif config_type == ConfigType.crawler:
        print(f"Channels: {config.crawler.channels}")
        print(f"Keywords: {config.crawler.keywords}")


@config_app.command("set")
def cli_set_config(
    config_type: Annotated[ConfigType, typer.Argument(
        help="Configuration section to update. Use 'api' for API settings or 'crawler' for crawler settings.",
    )],
) -> None:
    """Interactively update API or crawler settings.
    
    Args:
        config_type: Configuration section to update. Use 'api' for API
            settings or 'crawler' for crawler settings.
    """

    init_config()  # Ensure config file exists before editing

    try:
        config = get_config()
    except Exception as e:
        print(f"Could not read existing config: {e}")
        raise typer.Exit(code=1)

    if config_type == ConfigType.api:
        api_id = typer.prompt("Enter API-ID", default=config.telegram.api_id)
        api_hash = typer.prompt("Enter API-Hash", default=config.telegram.api_hash)

        set_config(api_id=api_id, api_hash=api_hash)
        
        if get_config().telegram.api_id == 0 or get_config().telegram.api_hash == "":
            raise Exception("API-Konfiguration nicht gültig")
    
    elif config_type == ConfigType.crawler:
        channels = typer.prompt(
            "Enter channels (separated by commas, semicolons, or whitespace)",
            default=", ".join(sorted(config.crawler.channels)),
        )

        keywords = typer.prompt(
            "Enter keywords (separated by commas, semicolons, or whitespace)",
            default=", ".join(sorted(config.crawler.keywords)),
        )

        set_config(
            channels=channels,
            keywords=keywords,
        )

        updated_config = get_config()

        if (
            not updated_config.crawler.channels
            or not updated_config.crawler.keywords
        ):
            raise typer.BadParameter(
                "Need atleast one Channel and Keyword"
            )
    
    print(f"Configuration saved to: {CONFIG_FILE}")


@app.command("login")
def cli_login() -> None:
    """Log in to Telegram using the configured API credentials."""
    from .crawler import login

    asyncio.run(login())


@app.command("logout")
def cli_logout() -> None:
    """Log out of Telegram and remove the session file."""
    from .crawler import logout

    asyncio.run(logout())


@app.command("crawl")
def cli_crawl(
    path: Path | None = typer.Option(
        None, 
        "--path", "-p", 
        help="Optional output directory. Default: directory in Downloads folder."
    ),

    max_depth: Annotated[int, typer.Option(
        "--depth", "-d",
        help="Maximum crawling depth for channel links and forwards."
    )] = 2,
) -> None:
    """Crawl configured Telegram channels and save the results.

    Args:
        path: Optional output directory. If not provided, results are saved to a
            dated directory in the user's Downloads folder.
        depth: Maximum crawling depth for channel links and forwards. Defaults to 2.
    """
    from .crawler import crawl
    from .storage import save_results

    checkpoint_path = Path("checkpoint.json")

    # Only ask, if there already is a checkpoint

    resume = False

    if checkpoint_path.exists():
        resume = typer.confirm(
            "Found a Checkpoint, want to resume Crawl?",
            default=False,
        )

    if not resume:
        checkpoint_path.unlink(missing_ok=True)
        Path("checkpoint.json.tmp").unlink(missing_ok=True)
        typer.echo("Checkpoint got deleted. Starting fresh Crawl")

    
    results = asyncio.run(crawl(max_depth=max_depth))

    save_results(
        results=results[0],
        crawled=results[1],
        discovered=results[2],
        path=path)
