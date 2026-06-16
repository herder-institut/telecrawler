from pathlib import Path
import toml
from platformdirs import user_config_dir
from pydantic import BaseModel

APP_NAME = "telegram-crawler"

CONFIG_DIR = Path(user_config_dir(APP_NAME))
CONFIG_FILE = CONFIG_DIR / "config.toml"


class TelegramConfig(BaseModel):
    api_id: int
    api_hash: str


class CrawlerConfig(BaseModel):
    channels: set[str]
    keywords: set[str]


class Config(BaseModel):
    telegram: TelegramConfig
    crawler: CrawlerConfig


def init_config() -> None:
    """Creates the config file if it doesn't exist."""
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
    """Get the current configuration settings."""
    with CONFIG_FILE.open("r") as f:
        api_config = toml.load(f)
    return Config.model_validate(api_config)


def set_config(
    api_id: int = None,
    api_hash: str = None,
    channels: set = None, 
    keywords: set = None
    ) -> None:
    """Configure API or crawler settings. Only updates the provided fields."""
    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        api_config = toml.load(f)

    if api_id is not None:
        api_config["telegram"]["api_id"] = api_id
    if api_hash is not None:
        api_config["telegram"]["api_hash"] = api_hash
    if channels is not None:
        import re
        api_config["crawler"]["channels"] = set(re.split(r"; |, |\s|\n", channels))
    if keywords is not None:
        api_config["crawler"]["keywords"] = set(re.split(r"; |, |\s|\n", keywords))
    
    with CONFIG_FILE.open("w", encoding="utf-8") as f:
        toml.dump(api_config, f)
        