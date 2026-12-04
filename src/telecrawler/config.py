"""Manage the application's TOML configuration file.

This module defines Pydantic models for Telegram and crawler settings and provides
functions to create, load, validate, and update the configuration file.
"""

from pathlib import Path
import toml
from platformdirs import user_config_dir
from pydantic import BaseModel

APP_NAME = "telecrawler"

CONFIG_DIR = Path(user_config_dir(APP_NAME))
CONFIG_FILE = CONFIG_DIR / "config.toml"


class TelegramConfig(BaseModel):
    """Telegram API configuration.

    Attributes:
        api_id: The Telegram API ID.
        api_hash: The Telegram API hash.
    """

    api_id: int
    api_hash: str


class CrawlerConfig(BaseModel):
    """Crawler configuration.

    Attributes:
        channels: Unique channel names to crawl.
        keywords: Unique keywords to filter channel messages.
    """
    
    channels: list[str]
    keywords: list[str]

class Config(BaseModel):
    """Application configuration.

    Attributes:
        telegram: Telegram API configuration.
        crawler: Crawler configuration.
    """
    telegram: TelegramConfig
    crawler: CrawlerConfig


def init_config() -> None:
    """Create the config directory and default config file if needed.

    If the config file does not exist, create it with default values and print
    the path to the created file. Existing config files are not overwritten.
    """

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    if not CONFIG_FILE.exists():
        default_content = """
[telegram]
api_id = 0
api_hash = ""

[crawler]
channels = []
keywords = []
""".strip()

        CONFIG_FILE.write_text(default_content, encoding="utf-8")
        print(f"Created config file at: {CONFIG_FILE}")


def get_config() -> Config:
    """Load and validate the configuration from the config file.

    Returns:
        The validated configuration.
    """

    with CONFIG_FILE.open("r") as f:
        api_config = toml.load(f)
    return Config.model_validate(api_config)

    #### wo ablegen, nicht toml -- venv.

def set_config(
    api_id: int | None = None,
    api_hash: str | None = None,
    channels: str | None = None, 
    keywords: str | None = None
    ) -> None:
    """Update API and crawler settings in the config file.
     
    Only the provided values are updated. Values set to None are ignored.
    Duplicate channels and keywords are removed before writing the config file.

    Args:
        api_id: The Telegram API ID.
        api_hash: The Telegram API hash.
        channels: Channel names to crawl, separated by spaces, commas, semicolons,
            or newlines
        keywords: Keywords used to filter channel messages, separated by spaces,
            commas, semicolons, or newlines.
    """

    def split_values(value: str) -> list[str]:
        return sorted({
            item.strip().lstrip("@")
            for item in re.split(r"[,;\s]+", value)
            if item.strip()
        })

    import re

    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        api_config = toml.load(f)

    if api_id is not None:
        api_config["telegram"]["api_id"] = api_id

    if api_hash is not None:
        api_config["telegram"]["api_hash"] = api_hash

    if channels is not None:
        api_config["crawler"]["channels"] = sorted({
            item.strip().lstrip("@")
            for item in re.split(r"[,;\s]+", channels)
            if item.strip()
        })

    if keywords is not None:
        api_config["crawler"]["keywords"] = sorted({
            item.strip()
            for item in re.split(r"[,;\s]+", keywords)
            if item.strip()
        })
    
    with CONFIG_FILE.open("w", encoding="utf-8") as f:
        toml.dump(api_config, f)
        
