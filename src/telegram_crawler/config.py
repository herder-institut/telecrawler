from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """API Configuration settings for the Telegram Crawler."""
    model_config = SettingsConfigDict(
        env_prefix='TELEGRAM_',
        env_file=".env",
        env_file_encoding="utf-8",
        )
    api_id: int
    api_hash: str
    session_name: str = "telegram_crawler"

settings = Settings()