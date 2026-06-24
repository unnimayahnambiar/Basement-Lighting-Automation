from __future__ import annotations

from shapely.geometry import Polygon

from lighting_scheduler.config import Config
from lighting_scheduler.models import FixtureType, Space, SpaceCategory
from lighting_scheduler.placement import LightingPlanner


def _space(category, side=30.0, units_to_m=1.0):
    poly = Polygon([(0, 0), (side, 0), (side, side), (0, side)])
    return Space(id="01", polygon=poly, category=category, units_to_m=units_to_m)


def test_open_space_uses_suspended_on_3m_grid():
    s = _space(SpaceCategory.OPEN_SPACE, side=9.0)
    fixtures = LightingPlanner().place(s)
    assert all(f.fixture_type == FixtureType.SUSPENDED for f in fixtures)
    assert len(fixtures) == 9  # 3x3 grid at 3m


def test_closed_room_uses_wall_mounted():
    s = _space(SpaceCategory.CLOSED_ROOM, side=8.0)
    fixtures = LightingPlanner().place(s)
    assert all(f.fixture_type == FixtureType.WALL_MOUNTED for f in fixtures)
    assert len(fixtures) == 8  # perimeter 32 / 4m default


def test_spacing_respected_in_mm_drawing():
    # 9000mm x 9000mm with units_to_m=0.001 -> 9m x 9m -> 3x3 grid
    s = _space(SpaceCategory.OPEN_SPACE, side=9000.0, units_to_m=0.001)
    fixtures = LightingPlanner().place(s)
    assert len(fixtures) == 9


def test_custom_spacing_changes_count():
    cfg = Config(open_space_spacing_m=2.0)
    s = _space(SpaceCategory.OPEN_SPACE, side=8.0)
    fixtures = LightingPlanner(cfg).place(s)
    assert len(fixtures) == 16  # 4x4 grid at 2m


def test_unique_fixture_ids():
    planner = LightingPlanner()
    spaces = [
        _space(SpaceCategory.OPEN_SPACE, side=9.0),
        _space(SpaceCategory.CLOSED_ROOM, side=8.0),
    ]
    fixtures = planner.place_all(spaces)
    assert len({f.id for f in fixtures}) == len(fixtures)
