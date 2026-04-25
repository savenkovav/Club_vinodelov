from dataclasses import dataclass
from typing import List
import os

from dotenv import load_dotenv


@dataclass
class Settings:
    bot_token: str
    database_url: str
    admin_ids: List[int]
    manager_ids: List[int]


def _parse_ids(raw: str) -> List[int]:
    if not raw:
        return []
    values = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            values.append(int(part))
    return values


def load_settings() -> Settings:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("BOT_TOKEN is required in .env")

    return Settings(
        bot_token=token,
        database_url=os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://club_user:club_pass@localhost:5432/club_vinodelov",
        ),
        admin_ids=_parse_ids(os.getenv("ADMIN_IDS", "")),
        manager_ids=_parse_ids(os.getenv("MANAGER_IDS", "")),
    )
