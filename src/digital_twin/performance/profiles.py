"""Starting estimates for components that have not been benchmarked.

These numbers are placeholders, not measurements. Replace them with benchmark results
before relying on a prediction.
"""

DEFAULT_SERVICE_TIME_MS: dict[str, float] = {
    "small_crud": 20.0,
    "medium_crud": 50.0,
    "image_processing": 250.0,
    "ml_inference": 300.0,
    "database": 10.0,
}
