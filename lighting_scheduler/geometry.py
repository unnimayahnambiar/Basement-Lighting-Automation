"""Geometry engine.

Turns raw polylines into validated :class:`Space` polygons, associates text
labels / blocks with the space that contains them, and provides the fixture
placement primitives (grid for open areas, perimeter for closed rooms).
"""

from __future__ import annotations

import logging
import math

from shapely.geometry import Point, Polygon
from shapely.validation import make_valid

from .config import Config
from .models import Space
from .parser import RawBlock, RawDrawing, RawPolyline, RawText

logger = logging.getLogger(__name__)


class GeometryEngine:
    def __init__(self, config: Config | None = None) -> None:
        self.config = config or Config()

    # ------------------------------------------------------------------
    # Closed-region detection
    # ------------------------------------------------------------------
    def build_spaces(self, raw: RawDrawing) -> list[Space]:
        """Detect closed regions and return them as :class:`Space` objects."""
        spaces: list[Space] = []
        index = 0
        boundary_layers = {ly.lower() for ly in self.config.boundary_layers}

        for poly in raw.polylines:
            if boundary_layers and poly.layer.lower() not in boundary_layers:
                continue
            polygon = self._to_polygon(poly)
            if polygon is None:
                continue
            area_m2 = polygon.area * (raw.units_to_m**2)
            if area_m2 < self.config.min_space_area_m2:
                logger.debug("Dropping tiny polygon (%.3f m^2)", area_m2)
                continue
            index += 1
            spaces.append(
                Space(
                    id=f"{index:02d}",
                    polygon=polygon,
                    layer=poly.layer,
                    units_to_m=raw.units_to_m,
                )
            )

        self._assign_metadata(spaces, raw.texts, raw.blocks)
        return spaces

    def _to_polygon(self, poly: RawPolyline) -> Polygon | None:
        points = poly.points
        if len(points) < 3:
            return None

        is_closed = poly.closed or self._endpoints_coincident(points)
        if not is_closed:
            return None

        # Drop a duplicated closing vertex if present.
        if len(points) > 1 and self._coincident(points[0], points[-1]):
            points = points[:-1]
        if len(points) < 3:
            return None

        try:
            polygon = Polygon(points)
        except (ValueError, TypeError):
            return None
        if polygon.is_empty:
            return None
        if not polygon.is_valid:
            polygon = make_valid(polygon)
            if polygon.geom_type == "MultiPolygon":
                polygon = max(polygon.geoms, key=lambda g: g.area)
            if polygon.geom_type != "Polygon" or polygon.is_empty:
                return None
        return polygon

    def _endpoints_coincident(self, points: list[tuple[float, float]]) -> bool:
        return self._coincident(points[0], points[-1])

    def _coincident(self, a: tuple[float, float], b: tuple[float, float]) -> bool:
        return math.dist(a, b) <= self.config.polyline_close_tolerance

    # ------------------------------------------------------------------
    # Label / block association (spatial relationship)
    # ------------------------------------------------------------------
    def _assign_metadata(
        self,
        spaces: list[Space],
        texts: list[RawText],
        blocks: list[RawBlock],
    ) -> None:
        for text in texts:
            space = self._containing_space(spaces, text.x, text.y)
            if space is not None:
                space.labels.append(text.text)
        for block in blocks:
            space = self._containing_space(spaces, block.x, block.y)
            if space is not None:
                space.block_names.append(block.name)
                for value in block.attributes.values():
                    if value:
                        space.labels.append(value)

    @staticmethod
    def _containing_space(spaces: list[Space], x: float, y: float) -> Space | None:
        point = Point(x, y)
        # Prefer the smallest containing space (handles nested rooms).
        candidates = [s for s in spaces if s.polygon.contains(point)]
        if not candidates:
            return None
        return min(candidates, key=lambda s: s.polygon.area)

    # ------------------------------------------------------------------
    # Placement primitives
    # ------------------------------------------------------------------
    def grid_points(self, polygon: Polygon, spacing_units: float) -> list[Point]:
        """Return interior points on a regular grid spaced ``spacing_units``.

        The grid is centred within the polygon's bounding box so the fixtures
        keep an even margin from the walls.
        """
        if spacing_units <= 0:
            raise ValueError("spacing must be positive")
        minx, miny, maxx, maxy = polygon.bounds
        width = maxx - minx
        height = maxy - miny

        xs = self._centered_axis(minx, width, spacing_units)
        ys = self._centered_axis(miny, height, spacing_units)

        points = [
            Point(x, y)
            for x in xs
            for y in ys
            if polygon.contains(Point(x, y))
        ]
        return points

    @staticmethod
    def _centered_axis(start: float, length: float, spacing: float) -> list[float]:
        if length <= 0:
            return [start]
        n = max(1, int(round(length / spacing)))
        # n intervals -> place at interval centres for even wall margins.
        step = length / n
        return [start + (i + 0.5) * step for i in range(n)]

    def perimeter_points(
        self,
        polygon: Polygon,
        spacing_units: float,
        offset_units: float,
        min_count: int,
    ) -> list[Point]:
        """Place points along the polygon perimeter, offset inward.

        Used for wall-mounted fixtures in closed rooms.
        """
        ring = polygon.exterior
        length = ring.length
        if length == 0:
            return [polygon.centroid]
        count = max(min_count, int(round(length / spacing_units)) if spacing_units > 0 else min_count)
        count = max(count, 1)
        centroid = polygon.centroid
        points: list[Point] = []
        for i in range(count):
            distance = (i + 0.5) * length / count
            pt = ring.interpolate(distance)
            points.append(self._offset_toward(pt, centroid, offset_units, polygon))
        return points

    @staticmethod
    def _offset_toward(
        pt: Point, target: Point, offset: float, polygon: Polygon
    ) -> Point:
        dx = target.x - pt.x
        dy = target.y - pt.y
        dist = math.hypot(dx, dy)
        if dist == 0 or offset <= 0:
            return pt
        moved = Point(pt.x + dx / dist * offset, pt.y + dy / dist * offset)
        # Guard against overshoot in thin rooms.
        return moved if polygon.contains(moved) else pt
