"""Generate a system YAML file from Kubernetes manifests or a Dockerfile."""

import argparse
import sys
from pathlib import Path

import yaml

from digital_twin.ingestion.dockerfile import load_dockerfile
from digital_twin.ingestion.kubernetes import load_kubernetes_manifests
from digital_twin.twin.generator import generate_twin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Dockerfile or Kubernetes YAML file/directory")
    parser.add_argument("--format", choices=["dockerfile", "kubernetes"], help="Override detection")
    parser.add_argument("--target", help="Dockerfile stage (default: final stage)")
    parser.add_argument("--service", help="Dockerfile service name (default: stage name or app)")
    parser.add_argument("--name", required=True, help="Name of the system")
    parser.add_argument("--rps", required=True, type=float, help="Expected normal requests/second")
    parser.add_argument(
        "--profile", action="append", default=[], metavar="COMPONENT=PROFILE",
        help="Performance profile for a component; may be repeated",
    )
    parser.add_argument("--output", type=Path, help="Output file (default: print to stdout)")
    parser.add_argument("--show-steps", action="store_true", help="Print parser and twin results")
    args = parser.parse_args()
    if any("=" not in item for item in args.profile):
        parser.error("--profile must look like COMPONENT=PROFILE")

    filename = args.source.name.lower()
    docker = args.format == "dockerfile" or (
        args.format is None and not args.source.is_dir()
        and (filename == "dockerfile" or filename.startswith("dockerfile.")
             or filename.endswith(".dockerfile"))
    )
    if not docker and (args.target or args.service):
        parser.error("--target and --service require Dockerfile input")
    try:
        if docker:
            components = load_dockerfile(args.source, name=args.service, target=args.target)
        else:
            components = load_kubernetes_manifests(args.source)
        profiles = dict(item.split("=", 1) for item in args.profile)
        twin = generate_twin(args.name, args.rps, components, profiles)
    except (OSError, ValueError, yaml.YAMLError) as error:
        parser.error(str(error))

    text = yaml.safe_dump(twin.model_dump(mode="json"), sort_keys=False)
    if args.show_steps:
        method = "load_dockerfile" if docker else "load_kubernetes_manifests"
        print(f"# 1. {method}()", file=sys.stderr)
        yaml.safe_dump([c.model_dump(mode="json") for c in components], sys.stderr, sort_keys=False)
        print("# 2. generate_twin()", file=sys.stderr)
        if args.output:
            print(text, file=sys.stderr, end="")
    else:
        for component in components:
            for note in component.notes:
                print(f"note: {component.name}: {note}", file=sys.stderr)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
