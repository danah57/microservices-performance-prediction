"""Load and validate the system YAML contract."""

from pathlib import Path
from typing import Any

import yaml

from digital_twin.contracts import SystemConfig


def load_system_config(path: str | Path) -> SystemConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        raw: Any = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"Expected a YAML mapping at the root of {config_path}")
    return SystemConfig.model_validate(raw)
