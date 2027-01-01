"""Generate a system YAML file from Kubernetes manifests."""

import argparse
import sys
from pathlib import Path

import yaml

from digital_twin.ingestion.kubernetes import load_kubernetes_manifests
from digital_twin.twin.generator import generate_twin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifests", help="Kubernetes YAML file or directory")
    parser.add_argument("--name", required=True, help="Name of the system")
    parser.add_argument("--rps", required=True, type=float, help="Expected normal requests/second")
    parser.add_argument(
        "--profile", action="append", default=[], metavar="COMPONENT=PROFILE",
        help="Performance profile for a component; may be repeated",
    )
    parser.add_argument("--output", type=Path, help="Output file (default: print to stdout)")
    args = parser.parse_args()
    if any("=" not in item for item in args.profile):
        parser.error("--profile must look like COMPONENT=PROFILE")

    components = load_kubernetes_manifests(args.manifests)
    profiles = dict(item.split("=", 1) for item in args.profile)
    twin = generate_twin(args.name, args.rps, components, profiles)
    for component in components:
        for note in component.notes:
            print(f"note: {component.name}: {note}", file=sys.stderr)

    text = yaml.safe_dump(twin.model_dump(mode="json"), sort_keys=False)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
