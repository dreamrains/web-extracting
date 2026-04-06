"""Configuration loader for Data Hunter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "default.yaml"


def _deep_merge(base: dict, override: dict) -> dict:
    """Deep merge override into base dict."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(config_path: Path | str | None = None) -> dict[str, Any]:
    """Load configuration by merging default with user override.

    Args:
        config_path: Optional path to user config YAML. If None, only defaults are loaded.

    Returns:
        Merged configuration dict.
    """
    # Load defaults
    with open(_DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    # Load and merge user override
    if config_path is not None:
        user_path = Path(config_path)
        if user_path.exists():
            with open(user_path, "r", encoding="utf-8") as f:
                user_config = yaml.safe_load(f) or {}
            config = _deep_merge(config, user_config)

    return config


def get_default_config_path() -> Path:
    """Return path to the default config file."""
    return _DEFAULT_CONFIG_PATH
