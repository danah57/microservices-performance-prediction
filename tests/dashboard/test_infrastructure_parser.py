from dashboard.services.infrastructure_parser import parse_infrastructure_files


class UploadedFile:
    def __init__(self, name: str, content: str) -> None:
        self.name = name
        self._content = content.encode("utf-8")

    def getvalue(self) -> bytes:
        return self._content


def test_parse_mixed_infrastructure_files() -> None:
    files = [
        UploadedFile(
            "payment.yaml",
            """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payment
  template:
    metadata:
      labels:
        app: payment
    spec:
      containers:
        - name: payment
          image: payment:latest
          resources:
            requests:
              cpu: 250m
            limits:
              memory: 512Mi
---
apiVersion: v1
kind: Service
metadata:
  name: payment
spec:
  selector:
    app: payment
  ports:
    - port: 80
""",
        ),
        UploadedFile(
            "compose.yml",
            """
services:
  checkout:
    image: checkout:latest
    depends_on:
      - payment
""",
        ),
        UploadedFile(
            "Dockerfile",
            """
FROM python:3.12-slim
EXPOSE 8000
ENV APP_ENV=production
CMD ["python", "app.py"]
""",
        ),
    ]

    model = parse_infrastructure_files(files)

    assert model["files"] == ["payment.yaml", "compose.yml", "Dockerfile"]
    assert model["kubernetes_resources"][0]["replicas"] == 2
    assert model["kubernetes_resources"][0]["containers"][0]["requests"]["cpu"] == "250m"
    assert model["kubernetes_resources"][1]["kind"] == "Service"
    assert model["compose_services"][0]["depends_on"] == ["payment"]
    assert model["dockerfiles"][0]["base_images"] == ["python:3.12-slim"]
    assert model["dockerfiles"][0]["environment_variables"] == ["APP_ENV"]
    assert not model["errors"]


def test_parse_reports_invalid_yaml() -> None:
    model = parse_infrastructure_files([UploadedFile("broken.yaml", "services: [")])

    assert model["errors"]
    assert model["errors"][0].startswith("broken.yaml: Invalid YAML - ")
