from pathlib import Path

import pytest
import yaml

from digital_twin.ingestion.dockerfile import load_dockerfile
from digital_twin.ingestion.system_yaml import load_system_config
from digital_twin.twin.generator import generate_twin
from scripts.build_twin import main

ROOT = Path(__file__).resolve().parents[2]


def test_multistage_dockerfile(tmp_path):
    path = tmp_path / "Dockerfile"
    path.write_text(
        "# comment\nFROM --platform=linux/amd64 python:3.12-slim AS base\n"
        "EXPOSE 80 \\\n  123/udp\nENV TOKEN=private\n"
        "FROM base AS build\nEXPOSE 9999\n"
        "from BASE as web\nEXPOSE 80/tcp 8080\nCMD [\"private\"]\n"
    )
    app, = load_dockerfile(path)
    assert app.name == "web"
    assert app.images == ["python:3.12-slim"]
    assert app.exposed_ports == ["80/tcp", "123/udp", "8080/tcp"]
    assert app.startup_instructions == ["CMD"]
    assert "private" not in app.model_dump_json()
    assert app.depends_on == []
    assert app.cpu_limit_millicores is app.memory_limit_mb is None
    assert "9999/tcp" in load_dockerfile(path, target="build")[0].exposed_ports
    assert generate_twin("site", 10, [app]).services["web"].service_time_confidence == "low"


def test_database_and_unknown_port(tmp_path):
    path = tmp_path / "db.dockerfile"
    path.write_text("FROM registry:5000/team/postgres:16\nEXPOSE $PORT\n")
    db, = load_dockerfile(path, name="orders")
    assert (db.name, db.kind, db.exposed_ports) == ("orders", "database", [])
    assert "EXPOSE" in db.notes[0]


@pytest.mark.parametrize("source", ["", "RUN echo test", "FROM", "FROM app\nEXPOSE 99999"])
def test_invalid_input(tmp_path, source):
    path = tmp_path / "Dockerfile"
    path.write_text(source)
    with pytest.raises(ValueError):
        load_dockerfile(path)


def test_missing_target():
    with pytest.raises(ValueError, match="Unknown target"):
        load_dockerfile(ROOT / "Dockerfile", target="missing")


def test_cli_print_and_save(tmp_path, monkeypatch, capsys):
    result = tmp_path / "system.yaml"
    monkeypatch.setattr("sys.argv", [
        "build_twin", str(ROOT / "Dockerfile"), "--target", "shop", "--service", "checkout",
        "--name", "demo", "--rps", "10", "--show-steps", "--output", str(result),
    ])
    main()
    trace = capsys.readouterr().err
    assert "load_dockerfile()" in trace and "generate_twin()" in trace
    assert "python:3.12-slim" in trace
    assert set(load_system_config(result).services) == {"checkout"}


def test_kubernetes_stdout_is_still_yaml(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", [
        "build_twin", str(ROOT / "examples/demo_shop/k8s"), "--name", "demo",
        "--rps", "10", "--show-steps",
    ])
    main()
    out, err = capsys.readouterr()
    assert "load_kubernetes_manifests()" in err
    assert "checkout" in yaml.safe_load(out)["services"]
