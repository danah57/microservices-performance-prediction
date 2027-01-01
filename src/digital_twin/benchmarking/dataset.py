"""Stable CSV writer for benchmark runs."""

import csv
from pathlib import Path

from digital_twin.contracts import BenchmarkRecord


def append_benchmark_record(path: str | Path, record: BenchmarkRecord) -> None:
    """Append one validated row, writing a header only for a new/empty file."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    row = record.model_dump(mode="json")
    write_header = not output_path.exists() or output_path.stat().st_size == 0
    with output_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row.keys()))
        if write_header:
            writer.writeheader()
        writer.writerow(row)
