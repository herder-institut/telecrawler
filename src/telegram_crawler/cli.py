import typer
from importlib.metadata import version, PackageNotFoundError
from enum import Enum
from typing import Annotated, Literal
from .config import CONFIG_FILE, init_config, get_config, set_config
import asyncio
from pathlib import Path

app = typer.Typer()
config_app = typer.Typer(help="Manage configuration settings for the Telegram Crawler.")
app.add_typer(config_app, name="config")


class ConfigType(str, Enum):
    api = "api"
    crawler = "crawler"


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
        False,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show the version of the Telegram Crawler and exit.",
    ),
):
    pass


@config_app.command()
def get(
    config_type: Annotated[ConfigType, typer.Argument(
        help="The type of configuration to show. Options: 'api' for API settings, 'crawler' for crawler settings.",
    )]
) -> None:
    """Show the current configuration settings."""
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


@config_app.command()
def set(
    config_type: Annotated[ConfigType, typer.Argument(
        help="The type of configuration to set. Options: 'api' for API settings, 'crawler' for crawler settings.",
    )],
) -> None:
    """Interactively configure API or crawler settings."""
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
        channels = typer.prompt("Enter channels (separated by commas, semicolons, or whitespace)", default=config.crawler.channels)
        keywords = typer.prompt("Enter keywords (separated by commas, semicolons, or whitespace)", default=config.crawler.keywords)

        set_config(channels=channels, keywords=keywords)

        if not get_config().crawler.channels or not get_config().crawler.keywords:
            raise Exception("Crawler-Konfiguration nicht gültig")
    
    print(f"Configuration saved to: {CONFIG_FILE}")


    # """Edit the configuration settings. Creates the config file if it doesn't exist."""
    # init_config()  # Ensure config file exists before editing

    # # Choose the editor based on the environment variable or default to vim
    # editor = os.environ.get("EDITOR", "vim")  # Default to nano if EDITOR is not set

    # # Open the config file in the chosen editor
    # try:
    #     subprocess.run([editor, str(CONFIG_FILE)], check=True)
    #     print(f"Edited config file at: {CONFIG_FILE}")
    # except subprocess.CalledProcessError as e:
    #     print(f"Failed to edit config file: {e}")
    #     raise typer.Exit(code=1)
    # except FileNotFoundError:
    #     print(f"Editor not found: {editor}. Please set the EDITOR environment variable to a valid text editor.")
    #     raise typer.Exit(code=1)


@app.command("login")
def cli_login() -> None:
    """Login to Telegram using the configured API credentials."""
    from .crawler import login
    asyncio.run(login())


@app.command("logout")
def cli_logout() -> None:
    """Logout from Telegram and remove the session file."""
    from .crawler import logout
    asyncio.run(logout())


@app.command("crawl")
def cli_crawl(
    output_format: Literal["json", "csv"] = typer.Argument(
        ..., help = "Output format: json or csv"
    ),
    path: Path | None = typer.Option(
        None, "--path", "-p", help = "Optional ouptut path. Default: directory in Downloads folder"
    ),
) -> None:
    """Start searching Telegram channels based on the configuration."""
    from .crawler import crawl, save_results
    results = asyncio.run(crawl())

    save_results(
        results = results[0],
        crawled = results[1],
        discovered = results[2],
        format = output_format,
        path = path)
