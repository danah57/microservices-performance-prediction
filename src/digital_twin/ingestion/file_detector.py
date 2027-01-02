"""Input discovery. Only traverse explicitly supplied roots; never chase build paths."""

import os
from pathlib import Path

import yaml


class Loader(yaml.SafeLoader):
    depth = 0

    def compose_node(self, parent, index):
        self.depth += 1
        if self.depth > 48:
            raise ValueError("YAML is nested too deeply")
        try:
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1

    def construct_mapping(self, node, deep=False):
        keys = set()
        for k, _ in node.value:
            if k.tag.endswith(":merge"):
                continue
            key = self.construct_object(k)
            if key in keys:
                raise ValueError("Duplicate key")
            keys.add(key)
        return super().construct_mapping(node, deep)


# Keep YAML timestamps as strings, including version tags.
Loader.yaml_implicit_resolvers = {
    k: [r for r in rules if not r[0].endswith(":timestamp")]
    for k, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def check_tree(value):
    pending = [(value, 0)]
    count = 0
    while pending:
        obj, depth = pending.pop()
        count += 1
        if depth > 48 or count + len(pending) > 100000:
            raise ValueError("Document too large or cyclic")
        if isinstance(obj, dict):
            if not all(isinstance(k, str) for k in obj):
                raise ValueError("Expected string keys")
            pending.extend((v, depth + 1) for v in obj.values())
        elif isinstance(obj, list):
            pending.extend((v, depth + 1) for v in obj)
        elif not isinstance(obj, (str, int, float, bool, type(None))):
            raise ValueError("Invalid value")


def detect_file(path: Path):
    name = path.name.lower()
    if name == "dockerfile" or name.startswith("dockerfile.") or name.endswith(".dockerfile"):
        return "dockerfile"
    if name == ".env" or name.startswith(".env.") or name.endswith(".env"):
        return "env"
    if name.endswith((".tf", ".tf.json", ".tfplan", "tfplan.json")):
        return "terraform"
    if path.suffix.lower() in {".yaml", ".yml", ".json"}:
        return "document"
    return "unsupported"


def discover(paths):
    if isinstance(paths, (str, Path)):
        paths = [paths]
    roots = [Path(p).absolute() for p in paths]
    if not roots:
        return []
    base = Path(os.path.commonpath([p if p.is_dir() else p.parent for p in roots]))
    files = set()
    for p in roots:
        if p.is_dir() and not p.is_symlink():
            for root, dirs, names in os.walk(p):
                dirs[:] = [
                    d
                    for d in dirs
                    if d not in {".git", ".venv", "node_modules", "__pycache__"}
                    and not (Path(root) / d).is_symlink()
                ]
                for name in names:
                    file = Path(root) / name
                    if detect_file(file) != "unsupported" and not file.is_symlink():
                        files.add(file)
        else:
            files.add(p)
    return [
        (p.relative_to(base).as_posix(), p)
        for p in sorted(files, key=lambda f: f.relative_to(base).as_posix())
    ]
