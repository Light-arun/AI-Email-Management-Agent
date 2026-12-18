"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


CATEGORIES = [
    "Work",
    "Personal",
    "Promotions",
    "Social",
    "Finance",
    "Important",
    "Spam / Unwanted",
    "Other",
]

URGENCY_LEVELS = ["Critical", "High", "Medium", "Low"]

REPLY_TONES = ["Professional", "Casual", "Concise", "Friendly"]


@dataclass(frozen=True)
class AppConfig:
    """Centralized configuration for the AI Email Management Agent."""

    app_name: str = os.getenv("APP_NAME", "AI Email Management Agent")
    database_path: Path = BASE_DIR / os.getenv("DATABASE_PATH", "data/email_agent.db")

    # Ollama Local LLM Settings
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    ollama_temperature: float = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))
    ollama_timeout: int = int(os.getenv("OLLAMA_TIMEOUT", "120"))

    # Gmail OAuth 2.0 Settings
    gmail_credentials_path: Path = BASE_DIR / os.getenv(
        "GMAIL_CREDENTIALS_PATH", "credentials/credentials.json"
    )
    gmail_token_path: Path = BASE_DIR / os.getenv(
        "GMAIL_TOKEN_PATH", "credentials/token.json"
    )
    gmail_max_sync_results: int = int(os.getenv("GMAIL_MAX_SYNC_RESULTS", "25"))


def get_config() -> AppConfig:
    """Return a fresh AppConfig instance reflecting current environment variables."""
    load_dotenv(BASE_DIR / ".env", override=True)
    return AppConfig(
        app_name=os.getenv("APP_NAME", "AI Email Management Agent"),
        database_path=BASE_DIR / os.getenv("DATABASE_PATH", "data/email_agent.db"),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
        ollama_temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.2")),
        ollama_timeout=int(os.getenv("OLLAMA_TIMEOUT", "120")),
        gmail_credentials_path=BASE_DIR
        / os.getenv("GMAIL_CREDENTIALS_PATH", "credentials/credentials.json"),
        gmail_token_path=BASE_DIR
        / os.getenv("GMAIL_TOKEN_PATH", "credentials/token.json"),
        gmail_max_sync_results=int(os.getenv("GMAIL_MAX_SYNC_RESULTS", "25")),
    )
