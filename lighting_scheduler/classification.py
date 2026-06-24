"""Space classification engine.

Determines the :class:`RoomType` (and therefore :class:`SpaceCategory`) of each
space using a strict priority of evidence:

    1. Text labels inside the polygon   (highest trust)
    2. Block names / block attributes
    3. Layer name
    4. Closed-polygon geometry heuristic (area based)
    5. Machine-learning fallback         (only if enabled & still unknown)

This mirrors the requirement: *use existing CAD metadata first, rule-based
classification whenever possible, ML only as a last resort.*
"""

from __future__ import annotations

import logging

from .config import Config
from .models import (
    ROOM_CATEGORY,
    ClassificationMethod,
    RoomType,
    Space,
    SpaceCategory,
)

logger = logging.getLogger(__name__)


class SpaceClassifier:
    def __init__(self, config: Config | None = None, ml_classifier=None) -> None:
        self.config = config or Config()
        self._ml = ml_classifier

    def classify_all(self, spaces: list[Space]) -> list[Space]:
        for space in spaces:
            self.classify(space)
        return spaces

    def classify(self, space: Space) -> Space:
        # A human-readable label from CAD text becomes the room tag when present.
        if not space.tag and space.labels:
            space.tag = space.labels[0]

        # 1. Text labels --------------------------------------------------
        match = self._match_any(space.labels, self.config.text_keywords)
        if match is not None:
            room_type, label = match
            space.tag = label
            self._apply(space, room_type, ClassificationMethod.TEXT_LABEL, 0.95)
            return space

        # 2. Block names --------------------------------------------------
        match = self._match_any(space.block_names, self.config.block_keywords)
        if match is not None:
            room_type, _ = match
            self._apply(space, room_type, ClassificationMethod.BLOCK, 0.85)
            return space

        # 3. Layer name ---------------------------------------------------
        match = self._match_any([space.layer], self.config.layer_keywords)
        if match is not None:
            room_type, _ = match
            self._apply(space, room_type, ClassificationMethod.LAYER, 0.75)
            return space

        # 4. Geometry heuristic ------------------------------------------
        if self._classify_by_geometry(space):
            return space

        # 5. ML fallback --------------------------------------------------
        if self.config.enable_ml_fallback and self._ml is not None:
            room_type = self._ml.predict(space)
            if room_type is not None and room_type != RoomType.UNKNOWN:
                self._apply(
                    space, room_type, ClassificationMethod.MACHINE_LEARNING, 0.5
                )
                return space

        # Default ---------------------------------------------------------
        space.room_type = RoomType.UNKNOWN
        space.category = SpaceCategory.UNKNOWN
        space.classification_method = ClassificationMethod.DEFAULT
        space.confidence = 0.0
        logger.warning("Space %s could not be classified", space.id)
        return space

    # ------------------------------------------------------------------
    def _match_any(self, texts, keyword_map) -> tuple[RoomType, str] | None:
        candidates = [(t, t.lower()) for t in texts if t]
        if not candidates:
            return None
        # Preserve the room-type priority defined in the keyword map order.
        for room_type, keywords in keyword_map.items():
            for kw in keywords:
                for original, lowered in candidates:
                    if kw in lowered:
                        return room_type, original
        return None

    def _classify_by_geometry(self, space: Space) -> bool:
        area = space.area_m2
        if area >= self.config.open_space_area_threshold_m2:
            space.room_type = RoomType.OPEN_BASEMENT
            space.category = SpaceCategory.OPEN_SPACE
            space.classification_method = ClassificationMethod.GEOMETRY
            space.confidence = 0.4
            return True
        # Small enclosed polygon with no metadata -> treat as a closed room.
        space.room_type = RoomType.UNKNOWN
        space.category = SpaceCategory.CLOSED_ROOM
        space.classification_method = ClassificationMethod.GEOMETRY
        space.confidence = 0.3
        return True

    def _apply(
        self,
        space: Space,
        room_type: RoomType,
        method: ClassificationMethod,
        confidence: float,
    ) -> None:
        space.room_type = room_type
        space.category = ROOM_CATEGORY.get(room_type, SpaceCategory.UNKNOWN)
        space.classification_method = method
        space.confidence = confidence
