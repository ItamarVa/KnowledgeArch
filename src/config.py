from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
IMAGES_DIR = DATA_DIR / "images"
AUDIO_DIR = DATA_DIR / "audio"
DB_PATH = DATA_DIR / "knowledge.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    telegram_bot_token: str
    gemini_api_key: str
    tavily_api_key: str = ""

    digest_days: str = "sunday,wednesday"
    digest_hour: str = "09:00"

    authorized_user_id: int | None = None

    gemini_primary_model: str = "gemini-2.5-flash"
    gemini_lite_model: str = "gemini-2.0-flash-lite"

    @property
    def digest_day_list(self) -> list[str]:
        return [d.strip().lower() for d in self.digest_days.split(",")]

    @property
    def digest_hour_int(self) -> int:
        return int(self.digest_hour.split(":")[0])

    @property
    def digest_minute_int(self) -> int:
        parts = self.digest_hour.split(":")
        return int(parts[1]) if len(parts) > 1 else 0


def ensure_dirs() -> None:
    for d in (DATA_DIR, IMAGES_DIR, AUDIO_DIR):
        d.mkdir(parents=True, exist_ok=True)


settings = Settings()  # type: ignore[call-arg]
ensure_dirs()
