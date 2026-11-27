from datetime import date, datetime
from os import getenv
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
MAX_FILE_MB = 5
MAX_ROWS = 10_000
MAX_TOOL_CALLS = 8
MAX_PROMPT_LENGTH = 2_000


def settings() -> tuple[str, str]:
    load_dotenv(ROOT / ".env")
    return getenv("OPENAI_API_KEY", "").strip(), getenv("OPENAI_MODEL", "").strip() or "gpt-4.1-mini"


def business_date() -> date:
    return datetime.now(ZoneInfo("America/Fortaleza")).date()
