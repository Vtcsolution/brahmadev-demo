"""Settings, read from the environment (and from .env when it is there)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _get(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _int(name: str, default: int) -> int:
    value = _get(name)
    return int(value) if value.isdigit() else default


@dataclass(frozen=True)
class Settings:
    database_url: str
    # chat agent: the OpenAI key is used; an Anthropic key works too when there is no OpenAI key
    openai_api_key: str
    openai_model: str
    anthropic_api_key: str
    chat_model: str
    ai_replies_per_day: int
    # who the demo is for: greeted by name in the first chat line. Empty = no hello.
    client_name: str
    # footer
    greatodeal_whatsapp: str
    greatodeal_url: str


def settings() -> Settings:
    """Read fresh each time, so tests see changes."""
    return Settings(
        database_url=_get("DATABASE_URL", f"sqlite:///{(ROOT / 'data' / 'demo.db').as_posix()}"),
        openai_api_key=_get("OPENAI_API_KEY"),
        openai_model=_get("OPENAI_MODEL", "gpt-4.1"),
        anthropic_api_key=_get("ANTHROPIC_API_KEY"),
        chat_model=_get("CHAT_MODEL", "claude-haiku-5-5"),
        ai_replies_per_day=_int("AI_REPLIES_PER_DAY", 2000),
        client_name=_get("CLIENT_NAME"),
        greatodeal_whatsapp="".join(ch for ch in _get("GREATODEAL_WHATSAPP", "923011060841") if ch.isdigit()),
        greatodeal_url=_get("GREATODEAL_URL", "https://greatodeal.tech"),
    )
