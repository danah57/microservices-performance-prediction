"""Validate the team's system configuration before running experiments."""

import argparse

from digital_twin.ingestion.system_yaml import load_system_config


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default="examples/demo_shop/system.yaml")
    args = parser.parse_args()
    config = load_system_config(args.path)
    print(f"Configuration OK: {config.system_name} ({len(config.services)} nodes)")
    for name, service in config.services.items():
        print(
            f"- {name}: kind={service.kind}, workers={service.workers}, "
            f"replicas={service.replicas}, dependencies={service.depends_on}, "
            f"service_time={service.service_time_ms}ms "
            f"({service.service_time_source}, {service.service_time_confidence} confidence)"
        )


if __name__ == "__main__":
    main()
