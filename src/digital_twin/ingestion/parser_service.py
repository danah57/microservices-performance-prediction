"""Public infrastructure parser and JSON command line interface."""

import argparse
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import yaml

from .docker_compose_parser import parse_compose
from .dockerfile_parser import parse_dockerfile
from .evidence import Evidence, env_entry
from .file_detector import Loader, check_tree, detect_file, discover
from .kubernetes_parser import parse_kubernetes
from .models import Infrastructure, Performance, Source, Workload
from .normalizer import normalize
from .validator import validate

BAD_INPUT = (
    ValueError,
    TypeError,
    AttributeError,
    KeyError,
    IndexError,
    OverflowError,
    RecursionError,
    yaml.YAMLError,
)


def _document(doc, file, out):
    if not isinstance(doc, dict):
        raise ValueError("Expected mapping")
    if doc.get("kind") == "List":
        for item in doc["items"]:
            _document(item, file, out)
    elif "kind" in doc:
        parse_kubernetes(doc, file, out)
    elif "services" in doc and "system_name" not in doc:
        if not isinstance(doc["services"], dict):
            raise ValueError("Expected service mapping")
        parse_compose(doc, file, out)
    elif any(k in doc for k in ("workload_profile", "performance_profiles", "application")):
        out.profiles.append((file, doc))
    else:
        kind = (
            "Terraform"
            if "resource_changes" in doc or "planned_values" in doc
            else "unrecognized document"
        )
        out.unsupported.append(Source(source_file=file, resource_kind=kind, resource_name=file))


def _read(path, file, out):
    if path.is_symlink() or not path.is_file():
        out.errors.append(file + ": missing file or unsupported link")
        return
    kind = detect_file(path)
    if kind in {"unsupported", "terraform"}:
        out.unsupported.append(Source(source_file=file, resource_kind=kind, resource_name=file))
        return
    text = path.read_text(encoding="utf-8-sig")
    if kind == "dockerfile":
        parse_dockerfile(text, file, out)
    elif kind == "env":
        for number, line in enumerate(text.splitlines(), 1):
            line = line.strip().removeprefix("export ").strip()
            if line and not line.startswith("#"):
                key, _, value = line.partition("=")
                out.env_files.append(
                    {
                        **env_entry(key.strip(), value),
                        "source_metadata": Source(
                            source_file=file,
                            resource_kind="Environment",
                            resource_name=key.strip(),
                            property_path=f"line {number}",
                        ),
                    }
                )
    else:
        count = 0
        for doc in yaml.load_all(text, Loader=Loader):
            if doc is not None:
                count += 1
                check_tree(doc)
                _document(doc, file, out)
        if not count:
            out.errors.append(file + ": empty document")


def _profiles(out, model):
    sources = {}
    for file, doc in out.profiles:
        for key in ("application", "workload_profile", "performance_profiles"):
            if doc.get(key) is None:
                continue
            if key in sources:
                out.errors.append(f"{file}: duplicate {key}")
                continue
            ref = Source(
                source_file=file, resource_kind="ClientInput", resource_name=key, property_path=key
            )
            sources[key] = ref
            if key == "application":
                model.deployment_metadata[key] = {
                    k: str(doc[key][k]) for k in ("name", "description") if k in doc[key]
                }
            elif key == "workload_profile":
                model.workload_profile = Workload.model_validate(doc[key])
            else:
                model.performance_profiles = [Performance.model_validate(p) for p in doc[key]]
    model.deployment_metadata["profile_sources"] = sources


def parse_infrastructure(paths, *, name="infrastructure") -> Infrastructure:
    """Parse supplied files only. Invalid inputs return a diagnostic report."""
    out = Evidence()
    try:
        files = discover(paths)
    except (OSError, ValueError, TypeError):
        files = []
        out.errors.append("Cannot enumerate input paths")
    if not files:
        out.errors.append("No input files found")
    for file, path in files:
        try:
            _read(path, file, out)
        except (OSError, *BAD_INPUT):
            # Parser exceptions can contain secret literals or the entire YAML line.
            out.errors.append(f"{file}: invalid syntax or structure")
    model = Infrastructure(
        name=name,
        source_files=[f for f, _ in files],
        infrastructure_id=str(uuid5(NAMESPACE_URL, name + "|" + ",".join(f for f, _ in files))),
    )
    parts = {}
    try:
        _profiles(out, model)
    except BAD_INPUT:
        out.errors.append("Invalid application, workload or performance metadata")
    try:
        parts = normalize(out, model)
    except BAD_INPUT:
        out.errors.append("Invalid resource, port, relationship or component structure")
        model.components.clear()
        model.connections.clear()
    validate(model, out, parts)
    return model


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("paths", nargs="+", type=Path)
    cli.add_argument("--name", default="infrastructure")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    model = parse_infrastructure(args.paths, name=args.name)
    text = model.model_dump_json(indent=2)
    if args.output and any(args.output.resolve() == p.resolve() for p in args.paths):
        cli.error("Choose a separate output file")
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return int(model.validation.status == "invalid")


if __name__ == "__main__":
    raise SystemExit(main())
