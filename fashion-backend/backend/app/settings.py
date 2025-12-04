from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional


BASE_DIR = Path(__file__).resolve().parents[2]


def _resolve_path(value: Optional[str], default_relative: str) -> Path:
    candidate = (value or "").strip() or default_relative
    path = Path(candidate)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path.resolve()


def _env_bool(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    """Runtime configuration for the backend service."""

    supabase_url: str = field(default_factory=lambda: os.getenv("SUPABASE_URL", ""))
    supabase_anon_key: str = field(default_factory=lambda: os.getenv("SUPABASE_ANON_KEY", ""))
    supabase_service_key: str = field(default_factory=lambda: os.getenv("SUPABASE_SERVICE_KEY", ""))
    api_host: str = field(default_factory=lambda: os.getenv("API_HOST", "0.0.0.0"))
    api_port: int = field(default_factory=lambda: int(os.getenv("API_PORT", "9002")))
    api_reload: bool = field(default_factory=lambda: _env_bool("API_RELOAD", False))
    hybrid_mmr_lambda: float = field(default_factory=lambda: float(os.getenv("HYBRID_MMR_LAMBDA", "0.2")))

    artifacts_run_dir: Path = field(init=False)
    data_root: Path = field(init=False)
    seed_inference_run: Optional[Path] = field(init=False)
    seed_inference_run_enabled: bool = field(default_factory=lambda: _env_bool("SEED_INFERENCE_RUN_ENABLED", True))

    def __post_init__(self) -> None:
        self.artifacts_run_dir = _resolve_path(os.getenv("ARTIFACTS_RUN_DIR"), "backend/inference")
        self.data_root = _resolve_path(os.getenv("DATA_ROOT"), "backend/data_snapshot")

        seed_value = os.getenv("SEED_INFERENCE_RUN")
        if seed_value is None or not seed_value.strip():
            self.seed_inference_run = _resolve_path("backend/run_0", "backend/run_0")
        else:
            self.seed_inference_run = _resolve_path(seed_value, seed_value)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


