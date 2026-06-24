"""Basement lighting schedule automation package.

Pipeline: parse DWG/DXF -> build geometry -> classify spaces ->
place lighting fixtures -> generate reports (PDF/CSV/Excel/DXF).
"""

from .config import Config
from .models import (
    Fixture,
    FixtureType,
    LightingSchedule,
    RoomType,
    ScheduleRow,
    Space,
    SpaceCategory,
)

__all__ = [
    "Fixture",
    "FixtureType",
    "LightingSchedule",
    "ScheduleRow",
    "Space",
    "SpaceCategory",
    "RoomType",
    "Config",
]

__version__ = "0.1.0"
