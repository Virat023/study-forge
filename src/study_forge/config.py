from __future__ import annotations

import os
from pathlib import Path
from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseModel):
    ollama_host: str = Field(default="http://127.0.0.1:11434")
    model_name: str = Field(default="qwen3:1.7b")
    data_dir: Path = Field(default=PROJECT_ROOT / "data")
    temperature: float = Field(default=0.2, ge=0.0, le=1.5)

    @property
    def mastery_path(self) -> Path:
        return self.data_dir / "mastery.json"

    @property
    def sessions_dir(self) -> Path:
        return self.data_dir / "sessions"


def get_settings() -> Settings:
    data_dir_raw = os.environ.get("STUDY_FORGE_DATA_DIR", "").strip()
    if data_dir_raw:
        candidate = Path(data_dir_raw)
        data_dir = candidate if candidate.is_absolute() else PROJECT_ROOT / candidate
    else:
        data_dir = PROJECT_ROOT / "data"

    temp_raw = os.environ.get("STUDY_FORGE_TEMPERATURE", "").strip()
    temperature = float(temp_raw) if temp_raw else 0.2

    return Settings(
        ollama_host=os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").strip()
        or "http://127.0.0.1:11434",
        model_name=os.environ.get("STUDY_FORGE_MODEL", "qwen3:1.7b").strip()
        or "qwen3:1.7b",
        data_dir=data_dir,
        temperature=temperature,
    )
