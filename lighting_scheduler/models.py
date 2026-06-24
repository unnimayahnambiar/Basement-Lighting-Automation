"""Core domain models for the lighting scheduler.

These dataclasses are deliberately decoupled from the CAD library so the
geometry/classification/placement/reporting engines can be unit tested in
isolation and reused across different parser backends.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from shapely.geometry import Point, Polygon


class FixtureType(str, Enum):
    """Lighting fixture categories.

    New fixture types can be added here without touching the placement or
    reporting engines, as long as a human-readable description is registered
    in :data:`lighting_scheduler.config.Config.fixture_descriptions`.
    """

    WALL_MOUNTED = "wall_mounted"
    SUSPENDED = "suspended"
    # Future examples (already supported by the architecture):
    # RECESSED = "recessed"
    # EMERGENCY = "emergency"


class SpaceCategory(str, Enum):
    """High-level spatial category that drives the lighting rule selection."""

    CLOSED_ROOM = "closed_room"
    OPEN_SPACE = "open_space"
    UNKNOWN = "unknown"


class RoomType(str, Enum):
    """Fine-grained room type derived from CAD metadata."""

    SERVICE_ROOM = "service_room"
    STORAGE_ROOM = "storage_room"
    UTILITY_ROOM = "utility_room"
    ELECTRICAL_ROOM = "electrical_room"
    PARKING = "parking"
    CIRCULATION = "circulation"
    OPEN_BASEMENT = "open_basement"
    UNKNOWN = "unknown"


# Mapping from fine-grained room type to high-level category.
ROOM_CATEGORY: dict[RoomType, SpaceCategory] = {
    RoomType.SERVICE_ROOM: SpaceCategory.CLOSED_ROOM,
    RoomType.STORAGE_ROOM: SpaceCategory.CLOSED_ROOM,
    RoomType.UTILITY_ROOM: SpaceCategory.CLOSED_ROOM,
    RoomType.ELECTRICAL_ROOM: SpaceCategory.CLOSED_ROOM,
    RoomType.PARKING: SpaceCategory.OPEN_SPACE,
    RoomType.CIRCULATION: SpaceCategory.OPEN_SPACE,
    RoomType.OPEN_BASEMENT: SpaceCategory.OPEN_SPACE,
    RoomType.UNKNOWN: SpaceCategory.UNKNOWN,
}


class ClassificationMethod(str, Enum):
    """Records *how* a space was classified (for auditing / debugging)."""

    TEXT_LABEL = "text_label"
    BLOCK = "block"
    LAYER = "layer"
    GEOMETRY = "geometry"
    MACHINE_LEARNING = "machine_learning"
    DEFAULT = "default"


@dataclass
class Space:
    """A single enclosed region detected in the drawing."""

    id: str
    polygon: Polygon
    tag: str = ""
    room_type: RoomType = RoomType.UNKNOWN
    category: SpaceCategory = SpaceCategory.UNKNOWN
    layer: str = ""
    labels: list[str] = field(default_factory=list)
    block_names: list[str] = field(default_factory=list)
    classification_method: ClassificationMethod = ClassificationMethod.DEFAULT
    confidence: float = 0.0
    # Conversion factor applied to turn drawing units into meters.
    units_to_m: float = 1.0

    @property
    def area_m2(self) -> float:
        """Polygon area expressed in square meters."""
        return self.polygon.area * (self.units_to_m**2)

    @property
    def perimeter_m(self) -> float:
        """Polygon perimeter expressed in meters."""
        return self.polygon.length * self.units_to_m

    @property
    def centroid(self) -> Point:
        return self.polygon.centroid

    def display_tag(self) -> str:
        """Human readable room tag used in reports."""
        if self.tag:
            return self.tag
        pretty = self.room_type.value.replace("_", " ").title()
        return f"{pretty} {self.id}"


@dataclass
class Fixture:
    """A single lighting fixture placed at a 2D position."""

    id: str
    fixture_type: FixtureType
    x: float
    y: float
    space_id: str
    room_tag: str

    @property
    def position(self) -> tuple[float, float]:
        return (self.x, self.y)


@dataclass
class ScheduleRow:
    """One row of the output lighting schedule table."""

    serial: int
    description: str
    room_tag: str
    quantity: int


@dataclass
class LightingSchedule:
    """The complete result of the pipeline."""

    spaces: list[Space] = field(default_factory=list)
    fixtures: list[Fixture] = field(default_factory=list)
    rows: list[ScheduleRow] = field(default_factory=list)
    source_file: str | None = None

    @property
    def total_fixtures(self) -> int:
        return len(self.fixtures)
