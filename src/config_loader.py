"""Load and validate configuration from YAML files."""

from __future__ import annotations

from pathlib import Path

import yaml
from loguru import logger

from src.models.schemas import AppSettings


def load_settings(config_path: str = "config/settings.yaml") -> AppSettings:
    """Load application settings from YAML config."""
    path = Path(config_path)
    if not path.exists():
        logger.warning(f"Config not found at {config_path}, using defaults")
        return AppSettings()

    with open(path) as f:
        raw = yaml.safe_load(f) or {}

    settings = AppSettings(**raw)
    logger.info(f"Loaded config: niche={settings.niche}, lang={settings.language}, mode={settings.visual_mode}")
    return settings
