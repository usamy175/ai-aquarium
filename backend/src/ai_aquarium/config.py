from pathlib import Path
from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "backend" / "data" / "ai_aquarium.db"
DEFAULT_CAPTURE_DIRECTORY = PROJECT_ROOT / "captures" / "raw"
DEFAULT_SHORT_DIRECTORY = PROJECT_ROOT / "captures" / "shorts"


class Settings(BaseSettings):
    """Runtime configuration loaded from AQUARIUM_* environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="AQUARIUM_",
        env_file=PROJECT_ROOT / "backend" / ".env",
        extra="ignore",
    )

    app_name: str = "AI Aquarium"
    api_version: str = "0.1.0"
    database_url: str = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
    capture_directory: Path = DEFAULT_CAPTURE_DIRECTORY
    capture_max_upload_bytes: int = Field(default=64 * 1024 * 1024, ge=1)
    capture_metadata_header_max_bytes: int = Field(default=16 * 1024, ge=256)
    shorts_directory: Path = DEFAULT_SHORT_DIRECTORY
    short_manifest_limit: int = Field(default=256, ge=16, le=10_000)
    ffmpeg_path: Path | None = None
    ffprobe_path: Path | None = None
    ffprobe_timeout_seconds: float = Field(default=60.0, gt=0, allow_inf_nan=False)
    ffmpeg_render_timeout_seconds: float = Field(default=900.0, gt=0, allow_inf_nan=False)
    health_stale_tick_seconds: float = Field(default=10.0, gt=0, allow_inf_nan=False)
    health_stale_save_seconds: float = Field(default=30.0, gt=0, allow_inf_nan=False)
    health_recovered_error_seconds: float = Field(default=60.0, gt=0, allow_inf_nan=False)
    storage_raw_max_bytes: int = Field(default=10 * 1024**3, gt=0)
    storage_shorts_max_bytes: int = Field(default=20 * 1024**3, gt=0)
    storage_min_free_disk_bytes: int = Field(default=5 * 1024**3, gt=0)
    storage_warning_threshold: float = Field(default=0.8, gt=0, lt=1)
    storage_cache_seconds: float = Field(default=30.0, gt=0, allow_inf_nan=False)
    storage_sqlite_warning_bytes: int = Field(default=1024**3, gt=0)
    capture_recovery_min_age_seconds: float = Field(default=3600.0, ge=0)
    seed: int = 2026
    minutes_per_real_second: float = Field(default=5.0, gt=0)
    tick_seconds: float = Field(default=0.2, gt=0, le=5)
    save_interval_seconds: float = Field(default=2.0, gt=0)
    hunger_increase_per_sim_minute: float = Field(default=0.035, ge=0)
    energy_decrease_per_sim_minute: float = Field(default=0.025, ge=0)
    initial_agent_money_cents: int = Field(default=7_200, ge=0)
    initial_agent_food_units: int = Field(default=0, ge=0)
    food_unit_price_cents: int = Field(default=1_200, gt=0)
    food_purchase_units: int = Field(default=3, gt=0)
    food_hunger_recovery_per_unit: float = Field(default=70.0, gt=0, le=100)
    low_money_threshold_cents: int = Field(default=2_000, ge=0)
    low_food_threshold_units: int = Field(default=0, ge=0)
    recurring_expense_period_days: int = Field(default=7, ge=1, le=31)
    basic_recurring_expense_cents: int = Field(default=250, ge=0)
    financial_reserve_low_days: float = Field(default=14.0, ge=0)
    housing_evaluation_period_days: int = Field(default=7, ge=1, le=31)
    housing_moving_cost_cents: int = Field(default=500, ge=0)
    housing_move_cooldown_days: int = Field(default=42, ge=7, le=365)
    housing_upgrade_stable_periods: int = Field(default=3, ge=2, le=12)
    housing_downgrade_pressure_periods: int = Field(default=2, ge=2, le=12)
    housing_upgrade_reserve_days: float = Field(default=90.0, ge=0)
    housing_upgrade_projected_reserve_days: float = Field(default=84.0, ge=0)
    housing_upgrade_coverage_ratio: float = Field(default=1.05, ge=1.0, le=5.0)
    work_start_minute: int = Field(default=8 * 60, ge=0, lt=24 * 60)
    work_end_minute: int = Field(default=16 * 60, gt=0, le=24 * 60)
    work_commute_lead_minutes: int = Field(default=60, ge=0, le=4 * 60)
    work_latest_start_grace_minutes: int = Field(default=2 * 60, ge=0, le=8 * 60)
    work_salary_cents: int = Field(default=1_200, gt=0)
    social_perception_radius: float = Field(default=220.0, gt=0)
    social_conversation_distance: float = Field(default=20.0, gt=0)
    social_conversation_duration_minutes: float = Field(default=30.0, gt=0)
    social_general_cooldown_minutes: float = Field(default=180.0, ge=0)
    social_pair_cooldown_minutes: float = Field(default=12 * 60.0, ge=0)
    social_memory_limit: int = Field(default=12, ge=1, le=100)
    recent_event_limit: int = Field(default=80, ge=10, le=500)
    cors_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]

    @model_validator(mode="after")
    def validate_work_schedule(self) -> Self:
        if self.work_end_minute <= self.work_start_minute:
            raise ValueError("work_end_minute must be after work_start_minute")
        if self.housing_upgrade_projected_reserve_days > (
            self.housing_upgrade_reserve_days
        ):
            raise ValueError(
                "projected housing reserve cannot exceed the pre-move minimum"
            )
        return self
