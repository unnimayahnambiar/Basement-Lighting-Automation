"""Lighting placement engine.

Applies the lighting rules:

* Rule 1 (closed rooms)  -> Wall Mounted fixtures along the walls.
* Rule 2 (open spaces)   -> Suspended fixtures.
* Rule 3 (spacing)       -> Suspended fixtures on a 3 m grid in open areas.

All spacing values in :class:`Config` are expressed in *meters* and are
converted to drawing units here via ``Space.units_to_m``.
"""

from __future__ import annotations

import logging

from shapely.geometry import Point

from .config import Config
from .geometry import GeometryEngine
from .models import Fixture, FixtureType, Space, SpaceCategory

logger = logging.getLogger(__name__)


class LightingPlanner:
    def __init__(
        self, config: Config | None = None, geometry: GeometryEngine | None = None
    ) -> None:
        self.config = config or Config()
        self.geometry = geometry or GeometryEngine(self.config)
        self._counter = 0

    def place_all(self, spaces: list[Space]) -> list[Fixture]:
        self._counter = 0
        fixtures: list[Fixture] = []
        for space in spaces:
            fixtures.extend(self.place(space))
        logger.info("Placed %d fixtures across %d spaces", len(fixtures), len(spaces))
        return fixtures

    def place(self, space: Space) -> list[Fixture]:
        if space.category == SpaceCategory.OPEN_SPACE:
            return self._place_suspended(space)
        # Closed rooms and unknown spaces default to wall-mounted (safe).
        if space.category == SpaceCategory.UNKNOWN:
            logger.info("Space %s unknown; defaulting to wall-mounted", space.id)
        return self._place_wall_mounted(space)

    # ------------------------------------------------------------------
    def _place_suspended(self, space: Space) -> list[Fixture]:
        units_to_m = space.units_to_m or 1.0
        spacing_units = self.config.open_space_spacing_m / units_to_m
        points = self.geometry.grid_points(space.polygon, spacing_units)
        if len(points) < self.config.min_open_fixtures:
            points = self._ensure_minimum(space, points, self.config.min_open_fixtures)
        return self._materialize(space, points, FixtureType.SUSPENDED)

    def _place_wall_mounted(self, space: Space) -> list[Fixture]:
        units_to_m = space.units_to_m or 1.0
        spacing_units = self.config.wall_fixture_spacing_m / units_to_m
        offset_units = self.config.wall_offset_m / units_to_m
        points = self.geometry.perimeter_points(
            space.polygon,
            spacing_units,
            offset_units,
            self.config.min_wall_fixtures,
        )
        return self._materialize(space, points, FixtureType.WALL_MOUNTED)

    # ------------------------------------------------------------------
    @staticmethod
    def _ensure_minimum(
        space: Space, points: list[Point], minimum: int
    ) -> list[Point]:
        if not points:
            points = [space.polygon.centroid]
        return points

    def _materialize(
        self, space: Space, points: list[Point], fixture_type: FixtureType
    ) -> list[Fixture]:
        fixtures: list[Fixture] = []
        tag = space.display_tag()
        for pt in points:
            self._counter += 1
            fixtures.append(
                Fixture(
                    id=f"F{self._counter:04d}",
                    fixture_type=fixture_type,
                    x=float(pt.x),
                    y=float(pt.y),
                    space_id=space.id,
                    room_tag=tag,
                )
            )
        return fixtures
