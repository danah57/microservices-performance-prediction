from pathlib import Path

import pytest
from pydantic import ValidationError

from digital_twin.contracts import SystemConfig
from digital_twin.ingestion.system_yaml import load_system_config

ROOT = Path(__file__).resolve().parents[2]


def test_example_system_config_loads() -> None:
    config = load_system_config(ROOT / "examples" / "demo_shop" / "system.yaml")
    assert config.system_name == "demo-shop"
    assert {"catalog", "checkout", "payment", "postgres"} <= set(config.services)
    assert config.services["catalog"].depends_on == ["postgres"]
    assert config.services["checkout"].depends_on == ["catalog", "payment", "postgres"]


def test_unknown_dependency_is_rejected() -> None:
    with pytest.raises(ValidationError, match="undeclared services"):
        SystemConfig.model_validate(
            {
                "system_name": "bad-system",
                "normal_traffic_rps": 1,
                "services": {
                    "checkout": {"depends_on": ["missing-service"]},
                },
            }
        )
