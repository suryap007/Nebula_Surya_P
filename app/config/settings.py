import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    APP_NAME: str = "Supermarket Ops Agent"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "sqlite:///./supermarket_ops.db"

    # Telegram
    TELEGRAM_BOT_TOKEN: str = "MOCK_TELEGRAM_BOT_TOKEN"
    OWNER_TELEGRAM_ID: Optional[int] = 123456789
    WEBHOOK_URL: Optional[str] = None

    # LLM Settings
    LLM_PROVIDER: str = "openai"  # "openai", "gemini", or "mock"
    LLM_API_KEY: str = "MOCK_LLM_KEY"
    LLM_MODEL: str = "gemini-2.5-flash"  # or "gpt-4o", "gemini-2.0-flash", etc.
    LLM_BASE_URL: Optional[str] = None

    # Shop Information
    SHOP_NAME: str = "Sri Lakshmi Stores"
    SHOP_GSTIN: str = "33AAAAA0000A1Z5"
    SHOP_ADDRESS: str = "12, Main Road, T. Nagar, Chennai - 600017"

settings = Settings()
