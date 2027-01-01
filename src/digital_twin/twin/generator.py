"""Build a SystemConfig, the twin used by later modules, from ingested components."""

from collections.abc import Mapping

from digital_twin.contracts import InfrastructureComponent, ServiceDefinition, SystemConfig
from digital_twin.performance.profiles import DEFAULT_SERVICE_TIME_MS


def generate_twin(
    system_name: str,
    normal_traffic_rps: float,
    components: list[InfrastructureComponent],
    profiles: Mapping[str, str] | None = None,
) -> SystemConfig:
    """Combine configuration with default profiles.

    `profiles` maps component names to profile names. Other components use `database` or
    `small_crud`. Every resulting service time is marked as a low-confidence default.
    """
    profiles = profiles or {}
    unknown = set(profiles) - {component.name for component in components}
    if unknown:
        raise ValueError(f"Profiles given for unknown components: {sorted(unknown)}")

    services = {}
    for component in components:
        fallback = "database" if component.kind == "database" else "small_crud"
        profile = profiles.get(component.name, fallback)
        if profile not in DEFAULT_SERVICE_TIME_MS:
            raise ValueError(f"Unknown performance profile: {profile!r}")
        # Values missing from the manifests fall back to the ServiceDefinition defaults.
        configured = component.model_dump(
            include={"kind", "replicas", "cpu_limit_millicores", "memory_limit_mb", "depends_on"},
            exclude_none=True,
        )
        services[component.name] = ServiceDefinition(
            **configured,
            service_time_ms=DEFAULT_SERVICE_TIME_MS[profile],
            service_time_source="default_profile",
            service_time_confidence="low",
        )
    return SystemConfig(
        system_name=system_name, normal_traffic_rps=normal_traffic_rps, services=services
    )
