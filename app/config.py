import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    TELEGRAM_BOT_TOKEN: str = os.getenv("8264316051:AAGGSpPLQGcCCREF45fQuIxTNGgvtqLI6Po", "")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///bot.db")


settings = Settings()