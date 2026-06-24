from __future__ import annotations

from shapely.geometry import Polygon

from lighting_scheduler.config import Config
from lighting_scheduler.geometry import GeometryEngine
from lighting_scheduler.parser import RawDrawing, RawPolyline, RawText


def _rect(x0, y0, x1, y1, layer="0", closed=True):
    return RawPolyline(
        points=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=closed, layer=layer
    )


def test_closed_polyline_becomes_space():
    raw = RawDrawing(polylines=[_rect(0, 0, 10, 10)], units_to_m=1.0)
    spaces = GeometryEngine().build_spaces(raw)
    assert len(spaces) == 1
    assert spaces[0].area_m2 == 100.0


def test_open_polyline_is_ignored():
    raw = RawDrawing(
        polylines=[
            RawPolyline(points=[(0, 0), (10, 0), (10, 10)], closed=False, layer="0")
        ],
        units_to_m=1.0,
    )
    assert GeometryEngine().build_spaces(raw) == []


def test_endpoint_coincidence_detected_as_closed():
    poly = RawPolyline(
        points=[(0, 0), (5, 0), (5, 5), (0, 5), (0, 0)], closed=False, layer="0"
    )
    spaces = GeometryEngine().build_spaces(RawDrawing(polylines=[poly], units_to_m=1.0))
    assert len(spaces) == 1


def test_tiny_polygons_dropped():
    cfg = Config(min_space_area_m2=1.0)
    raw = RawDrawing(polylines=[_rect(0, 0, 0.5, 0.5)], units_to_m=1.0)
    assert GeometryEngine(cfg).build_spaces(raw) == []


def test_units_conversion_to_m2():
    # 1000mm x 1000mm = 1 m^2
    raw = RawDrawing(polylines=[_rect(0, 0, 1000, 1000)], units_to_m=0.001)
    spaces = GeometryEngine().build_spaces(raw)
    assert abs(spaces[0].area_m2 - 1.0) < 1e-9


def test_label_assignment_uses_smallest_containing_space():
    big = _rect(0, 0, 20, 20, layer="big")
    small = _rect(2, 2, 6, 6, layer="small")
    raw = RawDrawing(
        polylines=[big, small],
        texts=[RawText(text="STORE", x=4, y=4, layer="t")],
        units_to_m=1.0,
    )
    spaces = GeometryEngine().build_spaces(raw)
    inner = min(spaces, key=lambda s: s.polygon.area)
    assert "STORE" in inner.labels


def test_grid_points_spacing_and_containment():
    poly = Polygon([(0, 0), (9, 0), (9, 9), (0, 9)])
    pts = GeometryEngine().grid_points(poly, spacing_units=3.0)
    assert len(pts) == 9  # 3x3 grid
    assert all(poly.contains(p) for p in pts)


def test_perimeter_points_count_and_inside():
    poly = Polygon([(0, 0), (8, 0), (8, 8), (0, 8)])
    eng = GeometryEngine()
    pts = eng.perimeter_points(poly, spacing_units=4.0, offset_units=0.3, min_count=2)
    assert len(pts) == 8  # perimeter 32 / 4
    assert all(poly.contains(p) for p in pts)


def test_perimeter_respects_min_count():
    poly = Polygon([(0, 0), (2, 0), (2, 2), (0, 2)])
    pts = GeometryEngine().perimeter_points(poly, 100.0, 0.1, min_count=2)
    assert len(pts) == 2
