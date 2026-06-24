"""Configuration for the lighting scheduler.

Everything tunable lives here so the engines stay free of magic numbers and the
behaviour can be adapted per project without code changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import FixtureType, RoomType

# ezdxf $INSUNITS code -> meters conversion factor.
# Reference: AutoCAD drawing units enumeration.
INSUNITS_TO_METERS: dict[int, float] = {
    0: 1.0,  # Unitless -> assume meters (overridable)
    1: 0.0254,  # Inches
    2: 0.3048,  # Feet
    4: 0.001,  # Millimeters
    5: 0.01,  # Centimeters
    6: 1.0,  # Meters
    7: 1000.0,  # Kilometers
    8: 2.54e-5,  # Microinches
    9: 0.0000254,  # Mils
    10: 0.9144,  # Yards
    14: 0.1,  # Decimeters
}


# Keyword -> RoomType maps used by the rule-based classifier.
# Order matters only within a single source; more specific terms first.
ROOM_TYPE_KEYWORDS: dict[RoomType, tuple[str, ...]] = {
    RoomType.ELECTRICAL_ROOM: (
        "electrical",
        "elec",
        "switchgear",
        "switch gear",
        "transformer",
        "trafo",
        "lv room",
        "mv room",
        "panel room",
        "substation",
        "genset",
        "generator",
        "ups",
    ),
    RoomType.SERVICE_ROOM: (
        "service",
        "mechanical",
        "mech",
        "hvac",
        "plant",
        "pump",
        "ahu",
        "fcu",
        "fire pump",
        "boiler",
        "chiller",
    ),
    RoomType.STORAGE_ROOM: (
        "storage",
        "store room",
        "store",
        "stores",
        "godown",
        "archive",
    ),
    RoomType.UTILITY_ROOM: (
        "utility",
        "util",
        "water tank",
        "tank room",
        "tank",
        "meter room",
        "telecom",
        "bms",
        "shaft",
        "duct",
    ),
    RoomType.CIRCULATION: (
        "circulation",
        "driveway",
        "drive way",
        "drive",
        "ramp",
        "aisle",
        "pathway",
        "path",
        "lane",
        "roadway",
        "road",
        "corridor",
        "vehicle",
        "traffic",
    ),
    RoomType.PARKING: (
        "parking",
        "car park",
        "carpark",
        "park",
        "bay",
        "stall",
    ),
    RoomType.OPEN_BASEMENT: (
        "open",
        "basement",
        "void",
    ),
}


@dataclass
class Config:
    """Runtime configuration object passed through the pipeline."""

    # --- Spacing / placement (Rule 3) -------------------------------------
    open_space_spacing_m: float = 3.0
    """Grid spacing for suspended fixtures in open areas (Rule 3: 3 m)."""

    wall_fixture_spacing_m: float = 4.0
    """Perimeter spacing for wall-mounted fixtures in closed rooms."""

    wall_offset_m: float = 0.3
    """How far inward from the wall a wall-mounted fixture is placed."""

    min_wall_fixtures: int = 2
    """Minimum wall-mounted fixtures per closed room."""

    min_open_fixtures: int = 1
    """Minimum suspended fixtures per open space."""

    # --- Units ------------------------------------------------------------
    units_to_m: float | None = None
    """Override drawing-unit -> meter factor. If None, derived from header."""

    assume_unitless_is_m: bool = True
    """If the drawing is unitless, treat coordinates as meters."""

    # --- Geometry ---------------------------------------------------------
    min_space_area_m2: float = 1.0
    """Polygons smaller than this (in m^2) are ignored as noise."""

    open_space_area_threshold_m2: float = 60.0
    """Geometry-only heuristic: spaces larger than this are 'open' when no
    metadata is available."""

    polyline_close_tolerance: float = 1e-6
    """Distance tolerance to treat a polyline's endpoints as coincident."""

    # --- Classification ---------------------------------------------------
    layer_keywords: dict[RoomType, tuple[str, ...]] = field(
        default_factory=lambda: ROOM_TYPE_KEYWORDS
    )
    text_keywords: dict[RoomType, tuple[str, ...]] = field(
        default_factory=lambda: ROOM_TYPE_KEYWORDS
    )
    block_keywords: dict[RoomType, tuple[str, ...]] = field(
        default_factory=lambda: ROOM_TYPE_KEYWORDS
    )
    enable_ml_fallback: bool = False
    """Only used when rule-based classification yields UNKNOWN."""

    # --- Fixture catalogue (extensible) -----------------------------------
    fixture_descriptions: dict[FixtureType, str] = field(
        default_factory=lambda: {
            FixtureType.WALL_MOUNTED: "Wall Mounted Light",
            FixtureType.SUSPENDED: "Suspended Light",
        }
    )

    # --- Layers to consider as room/boundary candidates -------------------
    boundary_layers: tuple[str, ...] = ()
    """If set, only polylines on these layers are treated as boundaries.
    Empty means consider all closed polylines."""

    def description_for(self, fixture_type: FixtureType) -> str:
        return self.fixture_descriptions.get(
            fixture_type, fixture_type.value.replace("_", " ").title()
        )
