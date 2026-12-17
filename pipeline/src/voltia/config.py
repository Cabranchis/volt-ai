"""Runtime configuration, read from environment variables and an optional .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS_DIR = REPO_ROOT / "db" / "migrations"


class Settings(BaseSettings):
    """Settings for the pipeline. Nothing here is a secret by default."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str | None = Field(
        default=None, description="PostgreSQL URL; SQLite is used if unset"
    )
    voltia_local_db: Path = Field(default=REPO_ROOT / "pipeline" / "data" / "voltia.sqlite")
    voltia_models_dir: Path = Field(default=REPO_ROOT / "pipeline" / "models_store")
    google_generative_ai_api_key: str | None = None

    xm_base_url: str = "https://servapibi.xm.com.co"
    http_timeout_s: float = 120.0
    xm_dataset_budget_s: float = Field(
        default=300.0,
        description=(
            "Seconds one XM dataset may spend per 31-day window in a normal update, retries "
            "included. A backfill and the first load of a dataset have no limit."
        ),
    )
    xm_timeouts_before_skip: int = Field(
        default=2,
        ge=1,
        description=(
            "XM datasets that may run out of time in a row before the rest of the XM datasets "
            "are skipped: XM is hanging, and each one would wait its whole budget."
        ),
    )
    weather_forecast_ready_hour: int = Field(
        default=7,
        ge=0,
        le=24,
        description=(
            "Bogota hour from which an Open-Meteo forecast missing only its last day counts as a "
            "failure. Before it, the last day is not published yet and the run just waits."
        ),
    )
    history_start: str = "2018-01-01"
    hourly_retention_days: int = 90
    revision_window_days: int = 7
    ml_threads: int = Field(default=2, description="LightGBM threads; fixed for reproducibility")
    keep_forecast_runs: int = 10
    voltia_gate_mode: Literal["enforce", "warn", "off"] = Field(
        default="enforce",
        description="Publication gate: enforce stops a bad run, warn logs it and publishes",
    )

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            url = self.database_url
            if url.startswith("postgres://"):
                url = "postgresql://" + url.removeprefix("postgres://")
            if url.startswith("postgresql://"):
                url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
            return url
        self.voltia_local_db.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{self.voltia_local_db.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
