from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from digital_twin.contracts import SystemConfig
from digital_twin.ingestion.system_yaml import load_system_config
from examples.demo_shop import database
from examples.demo_shop.checkout import main as checkout

ROOT = Path(__file__).resolve().parents[2]


def test_example_system_config_loads() -> None:
    config = load_system_config(ROOT / "examples" / "demo_shop" / "system.yaml")
    assert config.system_name == "demo-shop"
    assert {"catalog", "checkout", "payment", "postgres"} <= set(config.services)
    assert config.services["catalog"].depends_on == ["postgres"]
    assert config.services["checkout"].depends_on == ["catalog", "payment", "postgres"]


def test_timeouts_match_the_running_shop() -> None:
    services = load_system_config(ROOT / "examples" / "demo_shop" / "system.yaml").services
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]

    def waits(caller: str, variable: str, default: float) -> float:
        return float(compose[caller]["environment"].get(variable, default)) * 1000

    http = waits("checkout", "PAYMENT_TIMEOUT_SECONDS", checkout.TIMEOUT_SECONDS)
    assert services["catalog"].timeout_ms == services["payment"].timeout_ms == http
    for caller in ("catalog", "checkout"):
        sql = waits(caller, "DATABASE_TIMEOUT_SECONDS", database.TIMEOUT_SECONDS)
        assert services["postgres"].timeout_ms == sql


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
