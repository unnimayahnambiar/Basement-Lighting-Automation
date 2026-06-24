"""Optional machine-learning classification fallback.

This is intentionally a thin, dependency-free hook. The rule-based engine
handles the overwhelming majority of real drawings; ML is only consulted when
:attr:`Config.enable_ml_fallback` is true *and* no CAD metadata resolved the
room type.

To plug in a real model, implement :meth:`predict` to return a
:class:`RoomType`. Feature ideas (already available on :class:`Space`):
area, perimeter, aspect ratio, rectangularity, layer token embeddings, and
nearest-neighbour text tokens. A gradient-boosted tree or a small MLP over
these features trained on a few labelled projects works well in practice.
"""

from __future__ import annotations

from .models import RoomType, Space


class MLClassifier:
    """Default no-op classifier. Replace :meth:`predict` with a trained model."""

    def __init__(self, model=None) -> None:
        self.model = model

    def predict(self, space: Space) -> RoomType:  # noqa: ARG002 - interface stub
        # Without a trained model we cannot improve on the rule-based result.
        return RoomType.UNKNOWN

    def features(self, space: Space) -> dict[str, float]:
        """Example feature extraction usable for training a real model."""
        minx, miny, maxx, maxy = space.polygon.bounds
        width = (maxx - minx) or 1e-9
        height = (maxy - miny) or 1e-9
        bbox_area = width * height
        return {
            "area_m2": space.area_m2,
            "perimeter_m": space.perimeter_m,
            "aspect_ratio": max(width, height) / min(width, height),
            "rectangularity": space.polygon.area / bbox_area if bbox_area else 0.0,
        }
